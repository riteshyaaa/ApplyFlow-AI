import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Ban, History, LayoutList, Network, Play, RotateCw } from 'lucide-react';
import {
  getListRunSummariesQueryKey, useCancelRun, useProvideRunInput, useResumeRun, useRetryRun, type ObservedEvent,
} from '@workspace/api-client-react';
import { ErrorNotice, Kv, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { Textarea } from '@/components/ui/textarea';
import { useAppSession } from '@/hooks/use-app-session';
import { useIsMobile } from '@/hooks/use-mobile';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';
import { MIN_TEXT, humanizeKey, isTerminal, normStatus, statusLabel, statusTone } from '@/lib/analysis';
import { useRunObservability } from '@/features/execution/use-run-observability';
import { useReplayHistory, useReplayPlayer } from '@/features/execution/use-replay';
import { continuationKey, fmtMs, fmtTime, isSyntheticMode, modeLabel } from '@/features/execution/format';
import { ConnectionBadge, connectionDetail } from '@/features/execution/components/connection-badge';
import { WorkflowGraph, type GraphStep } from '@/features/execution/components/workflow-graph';
import { StepList } from '@/features/execution/components/step-list';
import { StepInspector } from '@/features/execution/components/step-inspector';
import { EventTimeline } from '@/features/execution/components/event-timeline';
import { PerformancePanel } from '@/features/execution/components/performance-panel';
import { ReplayBar } from '@/features/execution/components/replay-bar';
import { StatusGlyph } from '@/features/execution/components/status-glyph';

function useNow(active: boolean) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [active]);
  return now;
}

const btnBase = 'inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-xs font-medium disabled:opacity-50';

export default function RunStatusPage() {
  const { runId = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const replaying = params.get('view') === 'replay';
  usePageMeta('Run execution', 'Live, evidence-based view of a workflow run: steps, attempts, events and measured timing.');
  const qc = useQueryClient();
  const session = useAppSession();
  const csrf = session.data?.csrf_token;
  const headers = csrf ? { 'X-CSRF-Token': csrf } : undefined;
  const isMobile = useIsMobile();

  const live = useRunObservability(runId, !!session.data && !!runId);
  const { state, connection } = live;
  const snap = state.snapshot;

  const [view, setView] = useState<'graph' | 'list' | null>(null);
  const effectiveView = view ?? (isMobile ? 'list' : 'graph');
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [selectedSeq, setSelectedSeq] = useState<number | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [jd, setJd] = useState('');

  useEffect(() => { setSelectedKey(null); setSelectedSeq(null); setConfirmCancel(false); setJd(''); }, [runId]);

  const onSettled = () => { void qc.invalidateQueries({ queryKey: getListRunSummariesQueryKey() }); };
  const onSuccess = () => { live.reopen(); };
  const retry = useRetryRun({ request: { headers }, mutation: { onSuccess, onSettled } });
  const resume = useResumeRun({ request: { headers }, mutation: { onSuccess, onSettled } });
  const cancel = useCancelRun({ request: { headers }, mutation: { onSuccess, onSettled } });
  const provide = useProvideRunInput({ request: { headers }, mutation: { onSuccess, onSettled } });

  // Replay: separate GET-only state through the snapshot watermark.
  const watermarkRef = useRef<number | null>(null);
  if (replaying && watermarkRef.current == null && snap) watermarkRef.current = snap.last_event_sequence;
  if (!replaying) watermarkRef.current = null;
  const replayHistory = useReplayHistory(runId, watermarkRef.current, replaying);
  const replayEvents = useMemo(() => (replayHistory.status === 'ready' ? replayHistory.events : []), [replayHistory.status, replayHistory.events]);
  const player = useReplayPlayer(replayEvents);
  const replayActive = replaying && replayHistory.status === 'ready';

  const terminal = snap ? isTerminal(snap.run.status) : false;
  const now = useNow(!!snap && !terminal && !replaying);

  const steps: GraphStep[] = useMemo(() => {
    if (!snap) return [];
    const byKey = new Map(snap.steps.map((s) => [s.step_key, s]));
    const defs = snap.definition.length
      ? snap.definition
      : [...snap.steps].sort((a, b) => a.step_order - b.step_order).map((s) => ({ step_key: s.step_key, title: humanizeKey(s.step_key), purpose: 'Stored step; definition unavailable.', dependencies: [] }));
    return defs.map((d) => {
      const s = byKey.get(d.step_key);
      if (replayActive) {
        const r = player.view.steps[d.step_key];
         return { key: d.step_key, title: d.title, purpose: d.purpose, dependencies: d.dependencies, status: r?.status ?? 'PENDING', attempts: r?.attempts.length ?? 0, durationMs: r?.durationMs ?? null, checkpoint: false, errorCode: r?.errorCode };
      }
       return { key: d.step_key, title: d.title, purpose: d.purpose, dependencies: d.dependencies, status: s?.status ?? 'PENDING', attempts: s?.attempt_count ?? 0, durationMs: s?.duration_ms ?? null, checkpoint: !!s?.checkpoint_available, errorCode: s?.error_code };
    });
  }, [snap, replayActive, player.view]);

  const currentKey = replayActive ? (player.view.current?.step_key ?? null) : (snap?.current_step_key ?? null);
  const activeKey = selectedKey ?? currentKey ?? steps[0]?.key ?? null;

  const selectEvent = (ev: ObservedEvent) => {
    setSelectedSeq(ev.sequence_number);
    if (ev.step_key) setSelectedKey(ev.step_key);
    if (replayActive) {
      const idx = replayEvents.findIndex((e) => e.sequence_number === ev.sequence_number);
      if (idx >= 0) player.seek(idx + 1);
    }
  };

  if (!runId) return <ErrorNotice error="No run ID was given." title="Missing run" />;

  if (state.revoked || connection === 'revoked') {
    return (
      <div className="space-y-5">
        <PageHeader eyebrow="Run" title="Access to this run ended" description="The server reported that this session can no longer read the run. Private run state was cleared from this page." />
        <Link to="/history" className="text-sm font-medium text-primary hover:underline" data-testid="link-history">Go to history</Link>
      </div>
    );
  }

  if (live.loadError && !snap) {
    const status = (live.loadError as { status?: number } | null)?.status;
    return (
      <div className="space-y-5">
        <PageHeader eyebrow="Run" title={status === 404 ? 'Run not found' : 'Could not load run'} description={status === 404 ? 'This run does not exist or belongs to a different session.' : undefined} />
        {status !== 404 && <ErrorNotice error={live.loadError} title="Could not load run snapshot" onRetry={live.retryLoad} />}
        <div className="flex gap-4 text-sm">
          <Link to="/history" className="font-medium text-primary hover:underline" data-testid="link-history">Browse history</Link>
          <Link to="/new-analysis" className="font-medium text-primary hover:underline" data-testid="link-back-new">Start a new analysis</Link>
        </div>
      </div>
    );
  }

  if (!snap || session.isLoading) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-24 animate-pulse rounded-lg bg-muted" />
        <div className="h-16 animate-pulse rounded-lg bg-muted" />
        <div className="grid gap-4 lg:grid-cols-[1fr_340px]"><div className="h-[440px] animate-pulse rounded-lg bg-muted" /><div className="h-[440px] animate-pulse rounded-lg bg-muted" /></div>
      </div>
    );
  }

  const r = snap.run;
  const status = normStatus(r.status);
  const synthetic = isSyntheticMode(snap.workflow_mode);
  const needsJob = status === 'WAITING_FOR_INPUT' && r.error_code === 'JOB_INPUT_REQUIRED';
  const jdText = jd.trim();
  const jdValid = jdText.length >= MIN_TEXT && jdText.length <= 40000;
  const controlsDisabled = replaying || !csrf || connection === 'offline';
  const createdMs = Date.parse(r.created_at);
  const serverMs = Date.parse(snap.server_time);
  const wallEstimate = !terminal && live.snapshotReceivedAt != null && Number.isFinite(createdMs) && Number.isFinite(serverMs)
    ? Math.max(0, serverMs - createdMs + (now - live.snapshotReceivedAt)) : null;
  const def = snap.definition.find((d) => d.step_key === activeKey);
  const obsStep = snap.steps.find((s) => s.step_key === activeKey);
  const shownStatus = replayActive ? (player.view.workflowStatus ?? 'QUEUED') : r.status;
  const title = snap.job_title ?? (synthetic ? 'Synthetic development run' : 'Resume analysis run');

  return (
    <div className="min-w-0 space-y-5">
      <div aria-live="polite" className="sr-only" data-testid="text-announcement">{!replaying && state.announcement ? state.announcement.text : ''}</div>

      <PageHeader
        eyebrow={`Run ${r.id.slice(0, 8)} · ${r.workflow_type} v${r.workflow_version}`}
        title={title}
        description={
          <span className="flex flex-wrap items-center gap-2">
            {snap.company && <span data-testid="text-company">{snap.company}</span>}
            <Tag tone={synthetic ? 'planned' : snap.workflow_mode === 'openai' ? 'primary' : 'neutral'}>{modeLabel(snap.workflow_mode)}</Tag>
            <span className="font-mono text-[12px]">created {fmtTime(r.created_at, true)}</span>
          </span>
        }
        actions={
          <ConnectionBadge status={connection} lastSyncAt={live.lastSyncAt} onReconnect={live.reconnect} onPolling={live.forcePolling} disabled={replaying} />
        }
      />

      {connection === 'offline' && (
        <div role="status" className="rounded-md border border-[hsl(var(--warn)/0.4)] bg-[hsl(var(--warn)/0.07)] px-3 py-2 text-sm" data-testid="status-stale">
          Showing last-known state{live.lastSyncAt ? ` from ${new Date(live.lastSyncAt).toLocaleTimeString()}` : ''}. {connectionDetail('offline')}
        </div>
      )}
      {connection === 'polling' && (
        <p className="text-xs text-warn" data-testid="text-polling-note">{connectionDetail('polling')}</p>
      )}

      {replaying && (
        replayHistory.status === 'ready' ? (
          <ReplayBar index={player.index} total={player.total} playing={player.playing} speed={player.speed} compressedGaps={player.compressedGaps} limited={player.view.limited}
            onPlay={player.play} onPause={player.pause} onRestart={player.restart} onPrev={player.prev} onNext={player.next} onSeek={player.seek} onSpeed={player.setSpeed}
            onExit={() => setParams({}, { replace: true })} />
        ) : (
          <div className="rounded-lg border-2 border-dashed border-[hsl(var(--planned)/0.5)] p-3 text-sm" data-testid="panel-replay">
            <p className="font-semibold text-planned">Historical replay — not live execution</p>
            <p className="mt-1 text-muted-foreground">
              {replayHistory.status === 'loading' || replayHistory.status === 'idle' ? 'Loading stored events...' :
                replayHistory.status === 'too_large' ? 'Replay is disabled: this run has more than 2,000 events, beyond the bounded replay limit.' :
                replayHistory.status === 'incomplete' ? 'Replay is disabled: the stored history returned is not contiguous, so a faithful replay is not possible.' :
                replayHistory.status === 'empty' ? 'This run has no stored events to replay yet.' : 'Could not load history for replay.'}
            </p>
            <div className="mt-2 flex gap-2">
              {replayHistory.status === 'error' && <button type="button" onClick={replayHistory.reload} className="rounded-md border bg-card px-2.5 py-1 text-xs" data-testid="button-replay-reload">Try again</button>}
              <button type="button" onClick={() => setParams({}, { replace: true })} className="rounded-md border bg-card px-2.5 py-1 text-xs" data-testid="button-exit-replay">Back to live view</button>
            </div>
          </div>
        )
      )}

      {/* Summary */}
      <section className={cn('rise rounded-lg border bg-card p-4 shadow-xs', replayActive && 'opacity-90')} data-testid="panel-summary">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <Tag tone={statusTone(shownStatus)}><StatusGlyph status={shownStatus} still className="h-3 w-3" />{statusLabel(shownStatus)}{replayActive ? ' (replay)' : ''}</Tag>
            {!replayActive && (
              <span className="text-sm" data-testid="text-step-progress">
                <span className="font-mono">{snap.completed_steps}</span> of <span className="font-mono">{snap.total_steps}</span> steps completed
                {snap.retry_count > 0 && <> · <span className="font-mono">{snap.retry_count}</span> {snap.retry_count === 1 ? 'retry' : 'retries'}</>}
              </span>
            )}
            {currentKey && !terminal && !replayActive && <span className="text-xs text-muted-foreground" data-testid="text-current-step">Current: {snap.definition.find((d) => d.step_key === currentKey)?.title ?? humanizeKey(currentKey)}</span>}
          </div>
          <span className="font-mono text-[11px] text-muted-foreground">event #{replayActive ? player.view.current?.sequence_number ?? 0 : state.appliedSeq}</span>
        </div>
        {steps.length > 0 && (
          <div className="mt-3 flex gap-1" aria-hidden>
            {steps.map((s) => {
              const st = normStatus(s.status);
              return <span key={s.key} className={cn('h-1.5 flex-1 rounded-full', st === 'SUCCEEDED' ? 'bg-ok' : st === 'FAILED' ? 'bg-destructive' : st === 'RUNNING' ? 'bg-primary' : st === 'RETRYING' || st === 'WAITING_FOR_INPUT' ? 'bg-warn' : 'bg-muted')} />;
            })}
          </div>
        )}
        {!replayActive && snap.waiting_reason && <p className="mt-3 text-sm text-warn" data-testid="text-waiting-reason">{snap.waiting_reason}</p>}
        {!replayActive && r.error_message && status !== 'WAITING_FOR_INPUT' && (
          <p className="mt-3 rounded-md border border-destructive/30 bg-destructive/5 p-2.5 text-xs text-destructive" data-testid="text-run-error">
            {r.error_code && <span className="font-mono">{r.error_code}: </span>}{r.error_message}
          </p>
        )}
        {!replayActive && r.next_attempt_at && status === 'RETRYING' && <p className="mt-2 text-xs text-muted-foreground">Next attempt scheduled by the server for {fmtTime(r.next_attempt_at)}.</p>}
        {!snap.definition_supported && <p className="mt-2 text-xs text-muted-foreground">This workflow version has no published definition; steps are shown in recorded order.</p>}

        {/* Recovery controls */}
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t pt-3" data-testid="panel-controls">
          {snap.can_cancel && (confirmCancel ? (
            <span className="inline-flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-muted-foreground">Cancel this run? Completed checkpoints are kept.</span>
              <button type="button" onClick={() => { cancel.mutate({ runId }); setConfirmCancel(false); }} disabled={controlsDisabled || cancel.isPending} className={cn(btnBase, 'bg-destructive text-destructive-foreground')} data-testid="button-confirm-cancel">Confirm cancel</button>
              <button type="button" onClick={() => setConfirmCancel(false)} className={cn(btnBase, 'border bg-card')} data-testid="button-keep-running">Keep running</button>
            </span>
          ) : (
            <button type="button" onClick={() => setConfirmCancel(true)} disabled={controlsDisabled || cancel.isPending || r.cancellation_requested} className={cn(btnBase, 'border bg-card hover:bg-muted')} data-testid="button-cancel-run">
              <Ban className="h-3.5 w-3.5" /> {r.cancellation_requested ? 'Cancellation requested' : 'Cancel run'}
            </button>
          ))}
          {r.cancellation_requested && !snap.can_cancel && !terminal && <Tag tone="planned">cancellation requested</Tag>}
          {snap.can_retry && (
            <button type="button" onClick={() => retry.mutate({ runId })} disabled={controlsDisabled || retry.isPending} className={cn(btnBase, 'bg-primary text-primary-foreground')} data-testid="button-retry-run">
              <RotateCw className={cn('h-3.5 w-3.5', retry.isPending && 'animate-spin')} /> {retry.isPending ? 'Requesting retry...' : 'Retry from failed step'}
            </button>
          )}
          {snap.can_resume && (
            <button type="button" onClick={() => resume.mutate({ runId })} disabled={controlsDisabled || resume.isPending} className={cn(btnBase, 'bg-primary text-primary-foreground')} data-testid="button-resume-run">
              <Play className="h-3.5 w-3.5" /> {resume.isPending ? 'Requesting resume...' : 'Resume run'}
            </button>
          )}
          {snap.results_available && (
            <Link to={`/runs/${runId}/results`} className={cn(btnBase, 'bg-primary text-primary-foreground')} data-testid="link-results">View results <ArrowRight className="h-3.5 w-3.5" /></Link>
          )}
          {!replaying ? (
            <button type="button" onClick={() => setParams({ view: 'replay' }, { replace: true })} className={cn(btnBase, 'ml-auto border bg-card hover:bg-muted')} data-testid="button-open-replay">
              <History className="h-3.5 w-3.5" /> Historical replay
            </button>
          ) : null}
          {!snap.can_cancel && !snap.can_retry && !snap.can_resume && !snap.results_available && (
            <span className="text-xs text-muted-foreground">No recovery action is available in this state.</span>
          )}
        </div>
        {retry.isError && <div className="mt-3"><ErrorNotice error={retry.error} title="Retry was rejected" /></div>}
        {resume.isError && <div className="mt-3"><ErrorNotice error={resume.error} title="Resume was rejected" /></div>}
        {cancel.isError && <div className="mt-3"><ErrorNotice error={cancel.error} title="Cancel was rejected" /></div>}
      </section>

      {needsJob && !replaying && (
        <Panel title="Job description needed" meta="manual fallback">
          <p className="text-sm text-muted-foreground">The job page could not be read automatically. Paste the job description to continue. Completed steps and their checkpoints are preserved; only remaining steps run.</p>
          <Textarea value={jd} onChange={(e) => setJd(e.target.value)} rows={7} className="mt-3" placeholder="Paste the full job description." data-testid="input-provide-description" />
          <div className="mt-2 flex items-center justify-between gap-3">
            <span className="font-mono text-[11px] text-muted-foreground">{jdText.length.toLocaleString()} chars{jd && !jdValid ? ` · min ${MIN_TEXT}` : ''}</span>
            <button type="button" onClick={() => { if (jdValid) provide.mutate({ runId, data: { description: jdText, idempotency_key: continuationKey(runId, jdText) } }); }} disabled={!jdValid || provide.isPending || controlsDisabled} className={cn(btnBase, 'bg-primary text-primary-foreground')} data-testid="button-provide-input">
              {provide.isPending ? 'Submitting...' : 'Continue analysis'}
            </button>
          </div>
          {provide.isError && <div className="mt-3"><ErrorNotice error={provide.error} title="Input was rejected" /></div>}
        </Panel>
      )}

      <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0 space-y-5">
          <Panel
            title={replayActive ? 'Execution graph (replay)' : 'Execution graph'}
            meta={
              <div className="flex rounded-md border bg-background p-0.5" role="radiogroup" aria-label="Step view">
                {(['graph', 'list'] as const).map((v) => (
                  <button key={v} type="button" role="radio" aria-checked={effectiveView === v} onClick={() => setView(v)} data-testid={`button-view-${v}`}
                    className={cn('inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px]', effectiveView === v ? 'bg-accent text-accent-foreground' : 'text-muted-foreground')}>
                    {v === 'graph' ? <Network className="h-3 w-3" /> : <LayoutList className="h-3 w-3" />}{v === 'graph' ? 'Graph' : 'List'}
                  </button>
                ))}
              </div>
            }
            bodyClassName="p-0"
          >
            {steps.length === 0 ? (
              <p className="p-6 text-sm text-muted-foreground">No steps are defined for this run.</p>
            ) : effectiveView === 'graph' ? (
              <WorkflowGraph steps={steps} selectedKey={activeKey} currentKey={terminal && !replayActive ? null : currentKey} onSelect={setSelectedKey} label={`Workflow graph with ${steps.length} steps. Use the list view for a linear reading order.`} />
            ) : (
              <StepList steps={steps} selectedKey={activeKey} currentKey={terminal && !replayActive ? null : currentKey} onSelect={setSelectedKey} />
            )}
          </Panel>

          <Panel
            title={replayActive ? 'Replay timeline' : 'Event timeline'}
            meta={
              <span className="font-mono text-[11px]" data-testid="text-event-count">
                {replayActive ? `${player.index}/${player.total}` : `${state.events.length} events`}
                {!replayActive && live.history.loading ? ' · loading history' : ''}
                {!replayActive && !live.history.loading && !live.history.complete && state.events.length > 0 ? ' · partial history' : ''}
                {!replayActive && state.droppedEvents > 0 ? ` · ${state.droppedEvents} oldest trimmed` : ''}
              </span>
            }
            bodyClassName="p-0"
          >
            {!replayActive && live.history.error ? <div className="p-3"><ErrorNotice error={live.history.error} title="Could not load earlier events" onRetry={live.loadMoreHistory} /></div> : null}
            <EventTimeline
              events={replayActive ? replayEvents : state.events}
              cursorSeq={replayActive ? (player.view.current?.sequence_number ?? 0) : null}
              selectedSeq={selectedSeq}
              onSelectEvent={selectEvent}
              emptyText={live.history.loading ? 'Loading recorded events...' : 'No events have been recorded for this run yet.'}
              canLoadMore={!replayActive && !live.history.complete && !live.history.loading && !live.history.error}
              loadingMore={live.history.loading}
              onLoadMore={live.loadMoreHistory}
            />
          </Panel>
        </div>

        <aside className="min-w-0 space-y-5">
          <Panel title="Step inspector" meta={replayActive ? 'replay' : 'live snapshot'}>
            <StepInspector runId={runId} def={def} step={obsStep} policy={snap.policy} replaying={replayActive} replayStep={activeKey ? player.view.steps[activeKey] : undefined}
              relatedEvents={(replayActive ? replayEvents.slice(0, player.index) : state.events).filter((event) => event.step_key === activeKey)}
              onSelectEvent={selectEvent} />
          </Panel>
          <Panel title="Performance" meta="backend-measured">
            <PerformancePanel timing={snap.timing} steps={snap.steps} definition={snap.definition} wallEstimateMs={wallEstimate} terminal={terminal} />
            {replayActive && <p className="mt-3 text-[11px] text-muted-foreground">Timing reflects the current snapshot, not the replay position.</p>}
          </Panel>
          <Panel title="Run">
            <dl>
              <Kv k="Run ID" v={<span title={r.id}>{r.id.slice(0, 13)}</span>} />
              <Kv k="Workflow" v={`${r.workflow_type} v${r.workflow_version}`} />
              <Kv k="Mode" v={modeLabel(snap.workflow_mode)} mono={false} />
              <Kv k="Created" v={fmtTime(r.created_at)} />
              <Kv k="Started" v={fmtTime(r.started_at)} />
              <Kv k="Completed" v={fmtTime(r.completed_at)} />
              <Kv k="Max attempts" v={snap.policy.max_attempts ?? '-'} />
              <Kv k="Step timeout" v={snap.policy.step_timeout_seconds != null ? fmtMs(snap.policy.step_timeout_seconds * 1000) : '-'} />
              <Kv k="Cancellation" v={r.cancellation_requested ? 'requested' : 'no'} />
            </dl>
          </Panel>
          <div className="flex flex-col gap-1.5 text-sm">
            <Link to="/history" className="font-medium text-primary hover:underline" data-testid="link-history">All runs in history</Link>
            <Link to="/new-analysis" className="font-medium text-primary hover:underline" data-testid="link-new-analysis">Start another analysis</Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
