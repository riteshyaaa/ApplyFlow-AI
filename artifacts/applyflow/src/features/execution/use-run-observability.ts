import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { getWorkflowObservations, getWorkflowSnapshot, type WorkflowSnapshot } from '@workspace/api-client-react';
import { isTerminal } from '@/lib/analysis';
import { MAX_STREAM_FAILURES, backoffDelay, initLiveState, lastTimelineSeq, liveReducer } from './reducer';
import { parseJson, parseStreamClosed } from './schema';

export type ConnectionStatus = 'connecting' | 'live' | 'reconnecting' | 'polling' | 'offline' | 'closed' | 'revoked' | 'error';

export const POLL_INTERVAL_MS = 5000;
export const STREAM_RESTORE_MS = 30_000;
export const REFRESH_DEBOUNCE_MS = 900;
export const HISTORY_PAGE = 200;
export const HISTORY_MAX_PAGES = 10;

export function eventsUrl(runId: string, cursor: number): string {
  const id = encodeURIComponent(runId);
  return `/api/v1/runs/${id}/events?cursor=${Math.max(0, Math.floor(cursor))}&cursor_run_id=${id}`;
}

interface Controls {
  reconnect: () => void;
  forcePolling: () => void;
  resync: () => Promise<void>;
  reopen: () => void;
  loadMore: () => Promise<void>;
}

export interface HistoryLoad { loading: boolean; complete: boolean; error: unknown; nextCursor: number; watermark: number }

/**
 * Typed live subscription: snapshot first, bounded pre-snapshot history through the watermark,
 * then SSE from the watermark. Controlled reconnects, labeled polling fallback, cleanup on run change.
 */
export function useRunObservability(runId: string, enabled: boolean) {
  const [state, dispatch] = useReducer(liveReducer, runId, initLiveState);
  const [connection, setConnection] = useState<ConnectionStatus>('connecting');
  const [loadError, setLoadError] = useState<unknown>(null);
  const [history, setHistory] = useState<HistoryLoad>({ loading: false, complete: false, error: null, nextCursor: 0, watermark: 0 });
  const historyRef = useRef(history);
  historyRef.current = history;
  const [lastSyncAt, setLastSyncAt] = useState<number | null>(null);
  const [snapshotReceivedAt, setSnapshotReceivedAt] = useState<number | null>(null);
  const stateRef = useRef(state);
  stateRef.current = state;
  const controls = useRef<Controls | null>(null);

  useEffect(() => {
    if (!enabled || !runId) return;
    dispatch({ type: 'reset', runId });
    setConnection('connecting'); setLoadError(null); setHistory({ loading: false, complete: false, error: null, nextCursor: 0, watermark: 0 });
    setLastSyncAt(null); setSnapshotReceivedAt(null);

    let disposed = false;
    const abort = new AbortController();
    const timers = new Set<number>();
    let source: EventSource | null = null;
    let failures = 0;
    let mode: 'stream' | 'polling' | 'idle' = 'idle';
    let pollTimer = 0, restoreTimer = 0, refreshTimer = 0;
    let resyncing: Promise<void> | null = null;
    let loadingOlder = false;

    const set = (s: ConnectionStatus) => { if (!disposed) setConnection(s); };
    const later = (fn: () => void, ms: number) => {
      const id = window.setTimeout(() => { timers.delete(id); if (!disposed && !stopped) fn(); }, ms);
      timers.add(id); return id;
    };
    const clear = (id: number) => { if (id) { window.clearTimeout(id); timers.delete(id); } };

    async function fetchSnapshot(): Promise<WorkflowSnapshot | null> {
      const snap = await getWorkflowSnapshot(runId, { signal: abort.signal });
      if (disposed || stopped || snap?.run?.id !== runId) return null;
      dispatch({ type: 'snapshot', snapshot: snap });
      const now = Date.now();
      setLastSyncAt(now); setSnapshotReceivedAt(now);
      return snap;
    }

    async function fetchObservations(cursor: number, through: number | null, source: 'history' | 'poll') {
      let cur = cursor;
      let watermark = through ?? 0;
      for (let i = 0; i < HISTORY_MAX_PAGES; i++) {
        const page = await getWorkflowObservations(runId, { cursor: cur, limit: HISTORY_PAGE, ...(through != null ? { through } : {}) }, { signal: abort.signal });
        if (disposed) return { complete: false, nextCursor: cur, watermark };
        dispatch({ type: 'events', items: Array.isArray(page?.items) ? page.items : [], source });
        watermark = page?.watermark ?? watermark;
        if (!page?.has_more || page.next_cursor <= cur) return { complete: true, nextCursor: page?.next_cursor ?? cur, watermark };
        cur = page.next_cursor;
      }
      return { complete: cur >= watermark, nextCursor: cur, watermark };
    }

    function scheduleRefresh() {
      clear(refreshTimer);
      refreshTimer = later(() => { refreshTimer = 0; fetchSnapshot().catch(() => undefined); }, REFRESH_DEBOUNCE_MS);
    }

    function closeSource() {
      if (!source) return;
      source.onopen = null; source.onerror = null; source.close(); source = null;
    }

    function stopPolling() { clear(pollTimer); clear(restoreTimer); pollTimer = 0; restoreTimer = 0; }

    function resync(): Promise<void> {
      if (resyncing) return resyncing;
      resyncing = (async () => {
        try {
          const before = lastTimelineSeq(stateRef.current);
          const snap = await fetchSnapshot();
          if (snap) await fetchObservations(before, snap.last_event_sequence, 'history');
        } catch { /* surfaced through connection state */ }
        finally { resyncing = null; }
      })();
      return resyncing;
    }

    function finishIfTerminal(): boolean {
      const s = stateRef.current.snapshot;
      if (s && isTerminal(s.run.status) && !s.can_resume && !s.can_retry) { stopPolling(); closeSource(); mode = 'idle'; set('closed'); return true; }
      return false;
    }

    async function pollOnce() {
      if (disposed || mode !== 'polling') return;
      try {
        await fetchSnapshot();
        await fetchObservations(stateRef.current.appliedSeq, null, 'poll');
        if (disposed) return;
        const s = stateRef.current.snapshot;
        if (s && isTerminal(s.run.status)) { stopPolling(); mode = 'idle'; set('closed'); return; }
      } catch {
        if (disposed || abort.signal.aborted) return;
        if (!navigator.onLine) { goOffline(); return; }
      }
      if (mode === 'polling') pollTimer = later(pollOnce, POLL_INTERVAL_MS);
    }

    function startPolling() {
      if (stopped) return;
      closeSource(); stopPolling();
      mode = 'polling'; set('polling');
      void pollOnce();
      const tryRestore = () => { if (mode !== 'polling') return; openStream(true); restoreTimer = later(tryRestore, STREAM_RESTORE_MS); };
      restoreTimer = later(tryRestore, STREAM_RESTORE_MS);
    }

    let stopped = false;
    function revoke() {
      stopped = true; mode = 'idle';
      closeSource(); stopPolling();
      timers.forEach((t) => window.clearTimeout(t)); timers.clear();
      abort.abort();
      dispatch({ type: 'revoked' }); set('revoked');
      setLastSyncAt(null); setSnapshotReceivedAt(null);
      setHistory({ loading: false, complete: false, error: null, nextCursor: 0, watermark: 0 });
    }

    function goOffline() { closeSource(); stopPolling(); mode = 'idle'; set('offline'); }

    function openStream(isRestore = false) {
      closeSource();
      if (disposed || stopped) return;
      if (typeof navigator !== 'undefined' && !navigator.onLine) { goOffline(); return; }
      if (typeof EventSource === 'undefined') { startPolling(); return; }
      if (!isRestore) { mode = 'stream'; set(failures ? 'reconnecting' : 'connecting'); }
      const src = new EventSource(eventsUrl(runId, stateRef.current.appliedSeq));
      source = src;
      src.onopen = () => {
        if (source !== src) return;
        failures = 0; stopPolling(); mode = 'stream'; set('live');
      };
      src.addEventListener('workflow_event', (e) => {
        if (source !== src || disposed) return;
        dispatch({ type: 'events', items: [parseJson((e as MessageEvent).data)], source: 'stream' });
        scheduleRefresh();
      });
      src.addEventListener('stream_closed', (e) => {
        if (source !== src || disposed) return;
        const reason = parseStreamClosed((e as MessageEvent).data);
        closeSource(); stopPolling();
        if (reason === 'terminal') {
          mode = 'idle'; set('closed');
          fetchSnapshot().catch(() => undefined);
        } else if (reason === 'authorization_revoked') {
          revoke();
        } else {
          failures = Math.min(failures + 1, MAX_STREAM_FAILURES);
          set('reconnecting');
          void resync().then(() => { if (!disposed) later(() => openStream(), backoffDelay(failures)); });
        }
      });
      src.onerror = () => {
        if (source !== src) return;
        closeSource();
        if (isRestore && mode === 'polling') return; // restoration failed, keep polling
        failures++;
        if (!navigator.onLine) { goOffline(); return; }
        if (failures > MAX_STREAM_FAILURES) { startPolling(); return; }
        set('reconnecting');
        later(() => openStream(), backoffDelay(failures));
      };
    }

    const onOffline = () => { if (!stopped) goOffline(); };
    const onOnline = () => { if (stopped) return; failures = 0; set('reconnecting'); void resync().then(() => { if (!disposed && !finishIfTerminal()) openStream(); }); };
    window.addEventListener('offline', onOffline);
    window.addEventListener('online', onOnline);

    controls.current = {
      reconnect: () => { failures = 0; stopPolling(); set('reconnecting'); void resync().then(() => { if (!disposed) openStream(); }); },
      forcePolling: () => { failures = MAX_STREAM_FAILURES + 1; startPolling(); },
      resync,
      reopen: () => { failures = 0; void resync().then(() => { if (!disposed && !finishIfTerminal()) openStream(); }); },
      loadMore: async () => {
        if (disposed || stopped || historyRef.current.complete || historyRef.current.loading || loadingOlder) return;
        const prior = historyRef.current;
        if (prior.nextCursor >= prior.watermark) return;
        loadingOlder = true;
        setHistory({ ...prior, loading: true, error: null });
        try {
          const result = await fetchObservations(prior.nextCursor, prior.watermark, 'history');
          if (!disposed) setHistory({ ...result, loading: false, error: null });
        } catch (error) {
          if (!disposed && !abort.signal.aborted) setHistory({ ...prior, loading: false, error });
        } finally {
          loadingOlder = false;
        }
      },
    };

    (async () => {
      try {
        const snap = await fetchSnapshot();
        if (!snap) return;
        setHistory({ loading: true, complete: snap.last_event_sequence === 0, error: null, nextCursor: 0, watermark: snap.last_event_sequence });
        fetchObservations(0, snap.last_event_sequence, 'history')
          .then((result) => { if (!disposed) setHistory({ ...result, loading: false, error: null }); })
          .catch((error) => { if (!disposed && !abort.signal.aborted) setHistory((old) => ({ ...old, loading: false, error })); });
        if (isTerminal(snap.run.status)) { mode = 'idle'; set('closed'); }
        else openStream();
      } catch (err) {
        if (disposed || abort.signal.aborted) return;
        setLoadError(err); set('error');
      }
    })();

    return () => {
      disposed = true;
      controls.current = null;
      abort.abort();
      closeSource();
      timers.forEach((t) => window.clearTimeout(t));
      timers.clear();
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
    };
  }, [runId, enabled]);

  // Sequence gaps / invalid stream data force snapshot + missed-history recovery.
  useEffect(() => {
    if (state.resyncRequired) void controls.current?.resync();
  }, [state.resyncRequired]);

  const reconnect = useCallback(() => controls.current?.reconnect(), []);
  const forcePolling = useCallback(() => controls.current?.forcePolling(), []);
  const reopen = useCallback(() => controls.current?.reopen(), []);
  const retryLoad = useCallback(() => controls.current?.reopen(), []);
  const loadMoreHistory = useCallback(() => controls.current?.loadMore(), []);

  return {
    state: state.runId === runId ? state : initLiveState(runId),
    connection: state.runId === runId ? connection : ('connecting' as ConnectionStatus), loadError, history, lastSyncAt, snapshotReceivedAt,
    reconnect, forcePolling, reopen, retryLoad, loadMoreHistory,
  };
}
