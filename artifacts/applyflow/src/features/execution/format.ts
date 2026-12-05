import type { ObservedEvent } from '@workspace/api-client-react';
import { normStatus } from '@/lib/analysis';

export function fmtMs(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return 'unavailable';
  if (ms < 1000) return `${Math.round(ms)} ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(2)} s`;
  const m = Math.floor(ms / 60_000);
  const s = Math.round((ms % 60_000) / 1000);
  if (m < 60) return `${m} min ${s} s`;
  return `${Math.floor(m / 60)} h ${m % 60} min`;
}

export function fmtTime(iso: string | null | undefined, withDate = false): string {
  if (!iso) return '-';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '-';
  return withDate ? d.toLocaleString() : d.toLocaleTimeString();
}

export const MODE_LABEL: Record<string, string> = {
  openai: 'Live AI (OpenAI)',
  deterministic_test: 'Deterministic test mode',
  synthetic_development: 'Synthetic development run',
  unknown: 'Unknown mode',
};
export function modeLabel(m: string | null | undefined): string {
  return MODE_LABEL[m ?? 'unknown'] ?? `Mode: ${m}`;
}
export function isSyntheticMode(m: string | null | undefined): boolean {
  return m === 'synthetic_development';
}

export type EventFilter = 'all' | 'steps' | 'errors' | 'retries' | 'recovery';
export const EVENT_FILTERS: { key: EventFilter; label: string }[] = [
  { key: 'all', label: 'All' }, { key: 'steps', label: 'Steps' }, { key: 'errors', label: 'Errors' },
  { key: 'retries', label: 'Retries' }, { key: 'recovery', label: 'Recovery' },
];

export function eventCategories(ev: ObservedEvent): Set<EventFilter> {
  const t = ev.event_type.toLowerCase();
  const out = new Set<EventFilter>(['all']);
  if (ev.step_key) out.add('steps');
  if (t.includes('fail') || t.includes('error') || ev.metadata?.error_code || normStatus(ev.attempt_status) === 'FAILED') out.add('errors');
  if (t.includes('retry') || t.includes('retri')) out.add('retries');
  if (['recover', 'resume', 'interrupt', 'lease', 'input', 'cancel', 'reclaim', 'restart'].some((k) => t.includes(k))) out.add('recovery');
  return out;
}

export function matchesFilter(ev: ObservedEvent, f: EventFilter): boolean {
  return eventCategories(ev).has(f);
}

/** Small deterministic hash, used to build a stable continuation idempotency key. */
export function stableHash(text: string): string {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = ((h << 5) + h + text.charCodeAt(i)) >>> 0;
  return h.toString(36);
}
export function continuationKey(runId: string, text: string): string {
  return `cont:${runId.replace(/[^A-Za-z0-9_.:-]/g, '').slice(0, 80)}:${stableHash(text.trim())}`;
}
