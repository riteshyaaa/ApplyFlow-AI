import { z } from 'zod';
import type { ObservedEvent } from '@workspace/api-client-react';

const nstr = (max = 400) => z.string().max(max).nullish();

/** Narrow validator matching the backend ObservedEvent projection. Unknown keys are stripped. */
export const observedEventSchema = z.object({
  schema_version: z.union([z.literal(1), z.literal(2)]),
  run_id: z.string().min(1).max(80),
  sequence_number: z.number().int().min(1),
  event_type: z.string().min(1).max(120),
  step_key: nstr(120),
  attempt_number: z.number().int().min(0).nullish(),
  workflow_status: z.string().min(1).max(60),
  step_status: nstr(60),
  attempt_status: nstr(60),
  duration_ms: z.number().min(0).nullish(),
  checkpoint_available: z.boolean().nullish(),
  created_at: z.string().min(1).max(64),
  description: z.string().max(4000),
  metadata: z.object({
    error_code: nstr(120),
    retry_eligible: z.boolean().nullish(),
    delay_seconds: z.number().min(0).nullish(),
    next_attempt_at: nstr(64),
    reason: nstr(400),
  }),
});

export function parseObservedEvent(raw: unknown): ObservedEvent | null {
  const r = observedEventSchema.safeParse(raw);
  return r.success ? (r.data as ObservedEvent) : null;
}

export function parseJson(text: unknown): unknown {
  if (typeof text !== 'string') return null;
  try { return JSON.parse(text); } catch { return null; }
}

export type StreamCloseReason = 'terminal' | 'authorization_revoked' | 'resynchronize' | 'reconnect';
const closeSchema = z.object({ reason: z.string() });

/** Unknown or malformed close reasons are treated as a plain reconnect request. */
export function parseStreamClosed(text: unknown): StreamCloseReason {
  const r = closeSchema.safeParse(parseJson(text));
  const reason = r.success ? r.data.reason : '';
  return reason === 'terminal' || reason === 'authorization_revoked' || reason === 'resynchronize' ? reason : 'reconnect';
}
