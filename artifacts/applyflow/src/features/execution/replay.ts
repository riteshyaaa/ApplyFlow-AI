import type { ObservedEvent } from '@workspace/api-client-react';

export const MAX_REPLAY_EVENTS = 2000;
export const IDLE_CAP_MS = 1500;

export interface ReplayAttempt { attempt_number: number; status: string; duration_ms: number | null; error_code: string | null; seq: number }
export interface ReplayStep { status: string; attempts: ReplayAttempt[]; durationMs: number | null; errorCode: string | null; lastSeq: number }
export interface ReplayView {
  workflowStatus: string | null;
  steps: Record<string, ReplayStep>;
  limited: boolean;
  current: ObservedEvent | null;
}

/** Infers an attempt status only from known step event semantics; never from step_status. */
export function inferAttemptStatus(eventType: string): string {
  const t = eventType.toLowerCase();
  if (t === 'step.started') return 'RUNNING';
  if (t === 'step.succeeded' || t === 'step.completed') return 'SUCCEEDED';
  if (t === 'step.failed' || t === 'step.attempt_failed') return 'FAILED';
  return 'UNKNOWN';
}

/** Derives step state from actual events only, up to `count` events. Pure and side-effect free. */
export function deriveReplay(events: ObservedEvent[], count: number): ReplayView {
  const steps: Record<string, ReplayStep> = {};
  let workflowStatus: string | null = null;
  let limited = false;
  const n = Math.max(0, Math.min(count, events.length));
  for (let i = 0; i < n; i++) {
    const ev = events[i];
    workflowStatus = ev.workflow_status;
    if (ev.schema_version === 1) limited = true;
    if (!ev.step_key) continue;
    const s = (steps[ev.step_key] ??= { status: 'PENDING', attempts: [], durationMs: null, errorCode: null, lastSeq: 0 });
    const type = ev.event_type.toLowerCase();
    if (type.endsWith('.started') || type === 'step.started') { s.durationMs = null; s.errorCode = null; }
    if (ev.step_status) s.status = ev.step_status;
    if (ev.step_status && ev.step_status.toUpperCase() === 'SUCCEEDED') s.errorCode = null;
    if (ev.duration_ms != null) s.durationMs = ev.duration_ms;
    if (ev.metadata?.error_code) s.errorCode = ev.metadata.error_code;
    s.lastSeq = ev.sequence_number;
    if (ev.attempt_number != null) {
      const a = s.attempts.find((x) => x.attempt_number === ev.attempt_number);
      const status = ev.attempt_status ?? inferAttemptStatus(type);
      if (!ev.attempt_status && status === 'UNKNOWN') limited = true;
      if (a) {
        a.status = status; a.seq = ev.sequence_number;
        if (ev.duration_ms != null) a.duration_ms = ev.duration_ms;
        if (ev.metadata?.error_code) a.error_code = ev.metadata.error_code;
      } else {
        s.attempts.push({ attempt_number: ev.attempt_number, status, duration_ms: ev.duration_ms ?? null, error_code: ev.metadata?.error_code ?? null, seq: ev.sequence_number });
      }
    }
  }
  return { workflowStatus, steps, limited, current: n > 0 ? events[n - 1] : null };
}

/** Delay before the next replay frame. Long idle gaps are compressed (and reported so the UI can label it). */
export function replayDelay(prevIso: string, nextIso: string, speed: number): { delay: number; compressed: boolean; realGapMs: number | null } {
  const a = Date.parse(prevIso), b = Date.parse(nextIso);
  const gap = Number.isFinite(a) && Number.isFinite(b) ? Math.max(0, b - a) : null;
  const base = gap == null ? 400 : Math.min(gap, IDLE_CAP_MS);
  return { delay: Math.max(60, base / (speed || 1)), compressed: gap != null && gap > IDLE_CAP_MS, realGapMs: gap };
}

export type ReplayIntegrity = 'ready' | 'empty' | 'incomplete' | 'too_large';
/** Replay is only offered for a complete, contiguous history from sequence 1 through the watermark. */
export function checkReplayIntegrity(events: ObservedEvent[], watermark: number, truncated: boolean): ReplayIntegrity {
  if (truncated || watermark > MAX_REPLAY_EVENTS) return 'too_large';
  if (watermark === 0) return 'empty';
  if (events.length !== watermark) return 'incomplete';
  for (let i = 0; i < events.length; i++) if (events[i].sequence_number !== i + 1) return 'incomplete';
  return 'ready';
}
