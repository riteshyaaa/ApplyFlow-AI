import { useEffect, useMemo, useState } from 'react';
import { getWorkflowObservations, type ObservedEvent } from '@workspace/api-client-react';
import { MAX_REPLAY_EVENTS, checkReplayIntegrity, deriveReplay, replayDelay, type ReplayIntegrity } from './replay';
import { parseObservedEvent } from './schema';

export interface ReplayHistory { status: 'idle' | 'loading' | ReplayIntegrity | 'error'; events: ObservedEvent[]; error: unknown }

/** GET-only loader of the complete, bounded history for replay. Separate from live state. */
export function useReplayHistory(runId: string, watermark: number | null, active: boolean): ReplayHistory & { reload: () => void } {
  const [h, setH] = useState<ReplayHistory>({ status: 'idle', events: [], error: null });
  const [nonce, setNonce] = useState(0);
  useEffect(() => {
    if (!active || watermark == null) return;
    const abort = new AbortController();
    let disposed = false;
    setH({ status: 'loading', events: [], error: null });
    (async () => {
      if (watermark > MAX_REPLAY_EVENTS) { setH({ status: 'too_large', events: [], error: null }); return; }
      const out: ObservedEvent[] = [];
      const seen = new Set<number>();
      let cursor = 0, truncated = false;
      for (let i = 0; i < Math.ceil(MAX_REPLAY_EVENTS / 200) + 1; i++) {
        const page = await getWorkflowObservations(runId, { cursor, limit: 200, through: watermark }, { signal: abort.signal });
        if (disposed) return;
        for (const raw of page.items ?? []) {
          const ev = parseObservedEvent(raw);
          if (ev && ev.run_id === runId && !seen.has(ev.sequence_number) && ev.sequence_number <= watermark) { seen.add(ev.sequence_number); out.push(ev); }
        }
        if (out.length > MAX_REPLAY_EVENTS) { truncated = true; break; }
        if (!page.has_more || page.next_cursor <= cursor) break;
        cursor = page.next_cursor;
      }
      out.sort((a, b) => a.sequence_number - b.sequence_number);
      setH({ status: checkReplayIntegrity(out, watermark, truncated), events: out, error: null });
    })().catch((error) => { if (!disposed && !abort.signal.aborted) setH({ status: 'error', events: [], error }); });
    return () => { disposed = true; abort.abort(); };
  }, [runId, watermark, active, nonce]);
  return { ...h, reload: () => setNonce((n) => n + 1) };
}

export const REPLAY_SPEEDS = [0.5, 1, 2] as const;

export function useReplayPlayer(events: ObservedEvent[]) {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<number>(1);
  const [compressedGaps, setCompressedGaps] = useState(0);

  useEffect(() => { setIndex(0); setPlaying(false); setCompressedGaps(0); }, [events]);

  useEffect(() => {
    if (!playing) return;
    if (index >= events.length) { setPlaying(false); return; }
    const d = index === 0 ? { delay: 250, compressed: false } : replayDelay(events[index - 1].created_at, events[index].created_at, speed);
    const t = window.setTimeout(() => {
      if (d.compressed) setCompressedGaps((c) => c + 1);
      setIndex((i) => Math.min(events.length, i + 1));
    }, d.delay);
    return () => window.clearTimeout(t);
  }, [playing, index, speed, events]);

  const view = useMemo(() => deriveReplay(events, index), [events, index]);
  return {
    index, playing, speed, view, compressedGaps, total: events.length,
    play: () => { if (index >= events.length) { setIndex(0); setCompressedGaps(0); } setPlaying(true); },
    pause: () => setPlaying(false),
    restart: () => { setPlaying(false); setIndex(0); setCompressedGaps(0); },
    prev: () => { setPlaying(false); setIndex((i) => Math.max(0, i - 1)); },
    next: () => { setPlaying(false); setIndex((i) => Math.min(events.length, i + 1)); },
    seek: (i: number) => { setPlaying(false); setIndex(Math.max(0, Math.min(events.length, i))); },
    setSpeed,
  };
}
