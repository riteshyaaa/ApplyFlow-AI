import type { ObservedEvent, ObservedStep, WorkflowSnapshot } from '@workspace/api-client-react';
import { humanizeKey, isTerminal, normStatus, statusLabel } from '@/lib/analysis';
import { parseObservedEvent } from './schema';

export const MAX_TIMELINE_EVENTS = 2000;

export interface Announcement { id: number; text: string }

export interface LiveState {
  runId: string;
  snapshot: WorkflowSnapshot | null;
  /** Highest sequence reflected in `snapshot` (snapshot watermark or contiguous live events applied after it). */
  appliedSeq: number;
  /** Deduplicated, ascending timeline (bounded). */
  events: ObservedEvent[];
  /** Number of oldest events dropped to stay within the memory bound. */
  droppedEvents: number;
  resyncRequired: boolean;
  invalidEvents: number;
  revoked: boolean;
  announcement: Announcement | null;
}

export type LiveAction =
  | { type: 'reset'; runId: string }
  | { type: 'snapshot'; snapshot: WorkflowSnapshot }
  | { type: 'events'; items: unknown[]; source: 'stream' | 'history' | 'poll' }
  | { type: 'revoked' };

export function initLiveState(runId: string): LiveState {
  return { runId, snapshot: null, appliedSeq: 0, events: [], droppedEvents: 0, resyncRequired: false, invalidEvents: 0, revoked: false, announcement: null };
}

function findIndex(events: ObservedEvent[], seq: number): { found: boolean; index: number } {
  let lo = 0, hi = events.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    const s = events[mid].sequence_number;
    if (s === seq) return { found: true, index: mid };
    if (s < seq) lo = mid + 1; else hi = mid;
  }
  return { found: false, index: lo };
}

export function hasEvent(events: ObservedEvent[], seq: number): boolean {
  return findIndex(events, seq).found;
}

/** Applies one ordered event onto the snapshot, touching only fields the event actually reports. */
export function applyEventToSnapshot(s: WorkflowSnapshot, ev: ObservedEvent): WorkflowSnapshot {
  const run = { ...s.run, status: ev.workflow_status, last_event_sequence: ev.sequence_number };
  if (ev.metadata?.next_attempt_at) run.next_attempt_at = ev.metadata.next_attempt_at;
  let steps: ObservedStep[] = s.steps;
  let current = s.current_step_key;
  if (ev.step_key) {
    steps = s.steps.map((st) => {
      if (st.step_key !== ev.step_key) return st;
      const status = ev.step_status ?? st.status;
      const succeeded = normStatus(status) === 'SUCCEEDED';
      return {
        ...st,
        status,
        attempt_count: Math.max(st.attempt_count, ev.attempt_number ?? 0),
        checkpoint_available: ev.checkpoint_available ?? st.checkpoint_available,
        duration_ms: ev.event_type === 'step.started' ? null : (ev.duration_ms ?? st.duration_ms),
      error_code: ev.metadata?.error_code ?? (succeeded || ev.event_type === 'step.started' ? null : st.error_code),
        error_message: succeeded ? null : st.error_message,
      };
    });
    const ns = normStatus(ev.step_status);
    if (ns === 'RUNNING' || ns === 'RETRYING') current = ev.step_key;
  }
  const terminal = isTerminal(ev.workflow_status);
  return {
    ...s,
    run,
    steps,
    last_event_sequence: ev.sequence_number,
    completed_steps: steps.filter((x) => normStatus(x.status) === 'SUCCEEDED').length,
    current_step_key: terminal ? null : current,
    can_cancel: terminal ? false : s.can_cancel,
  };
}

function describeChange(prev: WorkflowSnapshot, next: WorkflowSnapshot, ev: ObservedEvent): string | null {
  const parts: string[] = [];
  if (normStatus(prev.run.status) !== normStatus(next.run.status)) parts.push(`Workflow ${statusLabel(next.run.status).toLowerCase()}`);
  if (ev.step_key && ev.step_status) {
    const before = prev.steps.find((x) => x.step_key === ev.step_key);
    if (!before || normStatus(before.status) !== normStatus(ev.step_status)) {
      const title = prev.definition.find((d) => d.step_key === ev.step_key)?.title ?? humanizeKey(ev.step_key);
      parts.push(`${title} ${statusLabel(ev.step_status).toLowerCase()}`);
    }
  }
  return parts.length ? parts.join('. ') + '.' : null;
}

function insertEvent(state: LiveState, events: ObservedEvent[], ev: ObservedEvent): { events: ObservedEvent[]; dropped: number } {
  const { found, index } = findIndex(events, ev.sequence_number);
  if (found) return { events, dropped: 0 };
  const next = events.slice();
  next.splice(index, 0, ev);
  let dropped = 0;
  while (next.length > MAX_TIMELINE_EVENTS) { next.shift(); dropped++; }
  void state;
  return { events: next, dropped };
}

export function liveReducer(state: LiveState, action: LiveAction): LiveState {
  switch (action.type) {
    case 'reset':
      return initLiveState(action.runId);
    case 'revoked':
      return { ...initLiveState(state.runId), revoked: true };
    case 'snapshot': {
      const snap = action.snapshot;
      if (state.revoked || !snap || snap.run?.id !== state.runId) return state;
      // Never let an older (slower) snapshot response overwrite newer applied state.
      if (state.snapshot && snap.last_event_sequence < state.appliedSeq) return state;
      return { ...state, snapshot: snap, appliedSeq: snap.last_event_sequence, resyncRequired: false };
    }
    case 'events': {
      if (state.revoked) return state;
      let { snapshot, appliedSeq, events, droppedEvents, resyncRequired, invalidEvents, announcement } = state;
      const sorted: ObservedEvent[] = [];
      for (const raw of action.items) {
        const ev = parseObservedEvent(raw);
        if (!ev) { invalidEvents++; if (action.source === 'stream') resyncRequired = true; continue; }
        if (ev.run_id !== state.runId) continue; // late event from an old run
        sorted.push(ev);
      }
      sorted.sort((a, b) => a.sequence_number - b.sequence_number);
      for (const ev of sorted) {
        const seq = ev.sequence_number;
        if (hasEvent(events, seq) && seq <= appliedSeq) continue; // duplicate
        if (!snapshot || seq <= appliedSeq) {
          const r = insertEvent(state, events, ev); events = r.events; droppedEvents += r.dropped;
          continue;
        }
        if (seq === appliedSeq + 1) {
          const next = applyEventToSnapshot(snapshot, ev);
          const text = describeChange(snapshot, next, ev);
          if (text) announcement = { id: seq, text };
          snapshot = next; appliedSeq = seq;
          const r = insertEvent(state, events, ev); events = r.events; droppedEvents += r.dropped;
          continue;
        }
        // Sequence gap: do not apply; require authoritative snapshot + missed-history recovery.
        resyncRequired = true;
      }
      if (snapshot === state.snapshot && events === state.events && resyncRequired === state.resyncRequired && invalidEvents === state.invalidEvents) return state;
      return { ...state, snapshot, appliedSeq, events, droppedEvents, resyncRequired, invalidEvents, announcement };
    }
    default:
      return state;
  }
}

export function lastTimelineSeq(state: Pick<LiveState, 'events'>): number {
  return state.events.length ? state.events[state.events.length - 1].sequence_number : 0;
}

/** Bounded exponential backoff for stream reconnects. */
export function backoffDelay(failures: number, base = 1000, cap = 15_000): number {
  return Math.min(cap, base * 2 ** Math.max(0, failures - 1));
}
export const MAX_STREAM_FAILURES = 3;
