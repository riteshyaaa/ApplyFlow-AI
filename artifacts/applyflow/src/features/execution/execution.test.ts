import { describe, expect, it } from 'vitest';
import type { ObservedEvent, WorkflowSnapshot } from '@workspace/api-client-react';
import { MAX_TIMELINE_EVENTS, backoffDelay, initLiveState, liveReducer, type LiveState } from './reducer';
import { parseObservedEvent, parseStreamClosed } from './schema';
import { checkReplayIntegrity, deriveReplay, replayDelay } from './replay';
import { computeLayout } from './layout';
import { continuationKey, eventCategories, fmtMs } from './format';
import { eventsUrl } from './use-run-observability';

const RUN = '11111111-1111-4111-8111-111111111111';
const OTHER = '22222222-2222-4222-8222-222222222222';

function snapshot(seq: number, over: Partial<WorkflowSnapshot> = {}): WorkflowSnapshot {
  return {
    schema_version: 1,
    run: { id: RUN, workflow_type: 'resume_analysis', workflow_version: 1, status: 'RUNNING', created_at: '2025-01-01T00:00:00Z', started_at: null, completed_at: null, updated_at: '2025-01-01T00:00:00Z', heartbeat_at: null, next_attempt_at: null, cancellation_requested: false, error_code: null, error_message: null, final_result: null, last_event_sequence: seq },
    workflow_mode: 'deterministic_test', job_title: null, company: null, server_time: '2025-01-01T00:00:05Z', last_event_sequence: seq,
    definition_supported: true,
    definition: [{ step_key: 'parse', title: 'Parse', purpose: 'p', dependencies: [] }, { step_key: 'score', title: 'Score', purpose: 's', dependencies: ['parse'] }],
    steps: [
      { id: 'a', step_key: 'parse', step_order: 0, status: 'RUNNING', attempt_count: 1, cycle_attempt_count: 1, started_at: null, completed_at: null, duration_ms: null, error_code: null, error_message: null, checkpoint_available: false, safe_inputs: {}, safe_outputs: {}, attempts: [], attempts_truncated: false },
      { id: 'b', step_key: 'score', step_order: 1, status: 'PENDING', attempt_count: 0, cycle_attempt_count: 0, started_at: null, completed_at: null, duration_ms: null, error_code: null, error_message: null, checkpoint_available: false, safe_inputs: {}, safe_outputs: {}, attempts: [], attempts_truncated: false },
    ],
    completed_steps: 0, total_steps: 2, retry_count: 0, current_step_key: 'parse', policy: { max_attempts: 3 }, waiting_reason: null,
    timing: { wall_clock_ms: 5000, active_attempt_ms: 100, initial_queue_ms: 10, retry_wait_ms: 0, user_input_wait_ms: 0, slowest_step_key: null },
    can_retry: false, can_resume: false, can_cancel: true, results_available: false,
    ...over,
  };
}

function ev(seq: number, over: Partial<ObservedEvent> = {}): ObservedEvent {
  return { schema_version: 2, run_id: RUN, sequence_number: seq, event_type: 'step.succeeded', step_key: 'parse', attempt_number: 1, workflow_status: 'RUNNING', step_status: 'SUCCEEDED', attempt_status: 'SUCCEEDED', duration_ms: 42, checkpoint_available: true, created_at: '2025-01-01T00:00:06Z', description: 'Parse succeeded', metadata: {}, ...over };
}

function withSnap(seq = 5): LiveState {
  return liveReducer(initLiveState(RUN), { type: 'snapshot', snapshot: snapshot(seq) });
}

describe('event validation', () => {
  it('accepts a valid event and strips unknown keys', () => {
    const p = parseObservedEvent({ ...ev(1), secret: 'x' });
    expect(p?.sequence_number).toBe(1);
    expect(p && 'secret' in p).toBe(false);
  });
  it('rejects malformed events', () => {
    expect(parseObservedEvent(null)).toBeNull();
    expect(parseObservedEvent({ ...ev(1), sequence_number: 0 })).toBeNull();
    expect(parseObservedEvent({ ...ev(1), sequence_number: '3' })).toBeNull();
    expect(parseObservedEvent({ ...ev(1), schema_version: 9 })).toBeNull();
  });
  it('accepts unknown future event types', () => {
    expect(parseObservedEvent(ev(1, { event_type: 'future.thing' }))?.event_type).toBe('future.thing');
  });
  it('parses stream_closed reasons safely', () => {
    expect(parseStreamClosed('{"reason":"terminal"}')).toBe('terminal');
    expect(parseStreamClosed('{"reason":"authorization_revoked"}')).toBe('authorization_revoked');
    expect(parseStreamClosed('nonsense')).toBe('reconnect');
    expect(parseStreamClosed('{"reason":"weird"}')).toBe('reconnect');
  });
});

describe('live reducer', () => {
  it('applies the next ordered event to step and run state', () => {
    const s = liveReducer(withSnap(5), { type: 'events', items: [ev(6)], source: 'stream' });
    expect(s.appliedSeq).toBe(6);
    expect(s.snapshot?.steps[0].status).toBe('SUCCEEDED');
    expect(s.snapshot?.steps[0].duration_ms).toBe(42);
    expect(s.snapshot?.completed_steps).toBe(1);
    expect(s.events.map((e) => e.sequence_number)).toEqual([6]);
    expect(s.announcement?.text).toContain('Parse succeeded');
  });
  it('ignores duplicates by sequence', () => {
    let s = liveReducer(withSnap(5), { type: 'events', items: [ev(6)], source: 'stream' });
    const before = s;
    s = liveReducer(s, { type: 'events', items: [ev(6)], source: 'stream' });
    expect(s).toBe(before);
    expect(s.events).toHaveLength(1);
  });
  it('orders out-of-order batches before applying', () => {
    const s = liveReducer(withSnap(5), { type: 'events', items: [ev(7, { step_key: 'score', step_status: 'RUNNING' }), ev(6)], source: 'poll' });
    expect(s.appliedSeq).toBe(7);
    expect(s.snapshot?.current_step_key).toBe('score');
  });
  it('flags a sequence gap for resync without applying', () => {
    const s = liveReducer(withSnap(5), { type: 'events', items: [ev(9)], source: 'stream' });
    expect(s.resyncRequired).toBe(true);
    expect(s.appliedSeq).toBe(5);
    expect(s.snapshot?.steps[0].status).toBe('RUNNING');
  });
  it('invalid stream data forces resync and does not crash', () => {
    const s = liveReducer(withSnap(5), { type: 'events', items: [{ garbage: true }], source: 'stream' });
    expect(s.resyncRequired).toBe(true);
    expect(s.invalidEvents).toBe(1);
  });
  it('pre-snapshot history adds timeline entries without regressing live state', () => {
    let s = liveReducer(withSnap(5), { type: 'events', items: [ev(6)], source: 'stream' });
    s = liveReducer(s, { type: 'events', items: [ev(2, { step_status: 'RUNNING' }), ev(1, { step_status: 'PENDING' })], source: 'history' });
    expect(s.events.map((e) => e.sequence_number)).toEqual([1, 2, 6]);
    expect(s.snapshot?.steps[0].status).toBe('SUCCEEDED');
    expect(s.appliedSeq).toBe(6);
  });
  it('ignores stale snapshots and accepts newer ones while keeping the timeline', () => {
    let s = liveReducer(withSnap(5), { type: 'events', items: [ev(6)], source: 'stream' });
    const stale = liveReducer(s, { type: 'snapshot', snapshot: snapshot(4) });
    expect(stale).toBe(s);
    s = liveReducer(s, { type: 'snapshot', snapshot: snapshot(8, { completed_steps: 2 }) });
    expect(s.appliedSeq).toBe(8);
    expect(s.snapshot?.completed_steps).toBe(2);
    expect(s.events).toHaveLength(1);
    expect(s.resyncRequired).toBe(false);
  });
  it('ignores events and snapshots for another run', () => {
    let s = withSnap(5);
    s = liveReducer(s, { type: 'events', items: [ev(6, { run_id: OTHER })], source: 'stream' });
    expect(s.events).toHaveLength(0);
    const other = snapshot(9); other.run = { ...other.run, id: OTHER };
    expect(liveReducer(s, { type: 'snapshot', snapshot: other })).toBe(s);
  });
  it('terminal events clear current step and cancel eligibility', () => {
    const s = liveReducer(withSnap(5), { type: 'events', items: [ev(6, { event_type: 'workflow.completed', step_key: null, workflow_status: 'COMPLETED' })], source: 'stream' });
    expect(s.snapshot?.run.status).toBe('COMPLETED');
    expect(s.snapshot?.can_cancel).toBe(false);
    expect(s.snapshot?.current_step_key).toBeNull();
  });
  it('revocation clears private state', () => {
    const s = liveReducer(liveReducer(withSnap(5), { type: 'events', items: [ev(6)], source: 'stream' }), { type: 'revoked' });
    expect(s.snapshot).toBeNull();
    expect(s.events).toHaveLength(0);
    expect(s.revoked).toBe(true);
  });
  it('bounds timeline memory', () => {
    const items = Array.from({ length: MAX_TIMELINE_EVENTS + 10 }, (_, i) => ev(i + 1, { step_key: null }));
    const s = liveReducer(withSnap(MAX_TIMELINE_EVENTS + 10), { type: 'events', items, source: 'history' });
    expect(s.events).toHaveLength(MAX_TIMELINE_EVENTS);
    expect(s.droppedEvents).toBe(10);
    expect(s.events[0].sequence_number).toBe(11);
  });
  it('reset for a new run discards old state', () => {
    const s = liveReducer(withSnap(5), { type: 'reset', runId: OTHER });
    expect(s.runId).toBe(OTHER);
    expect(s.snapshot).toBeNull();
  });
});

describe('connection helpers', () => {
  it('backs off exponentially with a cap', () => {
    expect(backoffDelay(1)).toBe(1000);
    expect(backoffDelay(2)).toBe(2000);
    expect(backoffDelay(10)).toBe(15000);
  });
  it('builds a stream URL with cursor and run id, no tokens', () => {
    const u = eventsUrl(RUN, 12);
    expect(u).toBe(`/api/v1/runs/${RUN}/events?cursor=12&cursor_run_id=${RUN}`);
    expect(u).not.toMatch(/token/i);
  });
});

describe('replay', () => {
  const events = [
    ev(1, { event_type: 'step.started', step_status: 'RUNNING', attempt_status: 'RUNNING', duration_ms: null }),
    ev(2, { event_type: 'step.failed', step_status: 'RETRYING', attempt_status: 'FAILED', metadata: { error_code: 'TIMEOUT' }, duration_ms: 30 }),
    ev(3, { event_type: 'step.started', attempt_number: 2, step_status: 'RUNNING', attempt_status: 'RUNNING', duration_ms: null }),
    ev(4, { attempt_number: 2 }),
  ];
  it('derives step status and attempts only from events up to the cursor', () => {
    const v2 = deriveReplay(events, 2);
    expect(v2.steps.parse.status).toBe('RETRYING');
    expect(v2.steps.parse.attempts).toHaveLength(1);
    expect(v2.steps.parse.attempts[0].error_code).toBe('TIMEOUT');
    const v4 = deriveReplay(events, 4);
    expect(v4.steps.parse.status).toBe('SUCCEEDED');
    expect(v4.steps.parse.attempts.map((a) => a.status)).toEqual(['FAILED', 'SUCCEEDED']);
    expect(deriveReplay(events, 0).workflowStatus).toBeNull();
  });
  it('does not mutate input events or live state', () => {
    const live = liveReducer(withSnap(4), { type: 'events', items: [], source: 'history' });
    const copy = JSON.stringify(events);
    deriveReplay(events, 4);
    expect(JSON.stringify(events)).toBe(copy);
    expect(live.snapshot?.steps[0].status).toBe('RUNNING');
  });
  it('labels schema v1 replay as limited', () => {
    expect(deriveReplay([ev(1, { schema_version: 1, step_status: null })], 1).limited).toBe(true);
    expect(deriveReplay(events, 4).limited).toBe(false);
  });
  it('compresses idle gaps and scales by speed', () => {
    const d = replayDelay('2025-01-01T00:00:00Z', '2025-01-01T00:05:00Z', 1);
    expect(d.compressed).toBe(true);
    expect(d.delay).toBe(1500);
    expect(replayDelay('2025-01-01T00:00:00Z', '2025-01-01T00:00:01Z', 2).delay).toBe(500);
  });
  it('checks integrity before enabling replay', () => {
    expect(checkReplayIntegrity(events, 4, false)).toBe('ready');
    expect(checkReplayIntegrity([events[0], events[2]], 3, false)).toBe('incomplete');
    expect(checkReplayIntegrity([], 0, false)).toBe('empty');
    expect(checkReplayIntegrity(events, 5000, false)).toBe('too_large');
  });
});

describe('layout and formatting', () => {
  it('lays out by dependency depth with stable positions', () => {
    const def = [{ step_key: 'a', dependencies: [] }, { step_key: 'b', dependencies: ['a'] }, { step_key: 'c', dependencies: ['a'] }, { step_key: 'd', dependencies: ['b', 'c'] }];
    const l = computeLayout(def);
    expect([l.a.depth, l.b.depth, l.c.depth, l.d.depth]).toEqual([0, 1, 1, 2]);
    expect(l.c.y).toBeGreaterThan(l.b.y);
    expect(computeLayout(def)).toEqual(l);
  });
  it('shows unknown durations as unavailable, never zero', () => {
    expect(fmtMs(null)).toBe('unavailable');
    expect(fmtMs(0)).toBe('0 ms');
    expect(fmtMs(1530)).toBe('1.53 s');
  });
  it('categorizes events for timeline filters', () => {
    const c = eventCategories(ev(1, { event_type: 'step.retry_scheduled', metadata: { error_code: 'X' } }));
    expect(c.has('retries') && c.has('errors') && c.has('steps')).toBe(true);
    expect(eventCategories(ev(1, { event_type: 'workflow.resumed', step_key: null })).has('recovery')).toBe(true);
  });
  it('builds a stable, valid continuation key', () => {
    const k = continuationKey(RUN, ' some text ');
    expect(k).toBe(continuationKey(RUN, 'some text'));
    expect(k).toMatch(/^[A-Za-z0-9_.:-]{8,128}$/);
  });
});
