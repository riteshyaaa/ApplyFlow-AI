import { useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Ban, Check, CircleDashed, Loader2, RotateCw, X } from 'lucide-react';
import {
  getGetRunQueryKey, getGetRunStepsQueryKey, getListRunsQueryKey, useCancelRun, useGetRun, useGetRunSteps,
  useProvideRunInput, useRetryRun, type StepView,
} from '@workspace/api-client-react';
import { ErrorNotice, Kv, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { Textarea } from '@/components/ui/textarea';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';
import {
  MIN_TEXT, canCancel, canRetry, humanizeKey, isTerminal, needsJobInput, normStatus, statusLabel, statusTone, summarizeSteps,
} from '@/lib/analysis';

function StepIcon({ status }: { status: string }) {
  const s = normStatus(status);
  if (s === 'SUCCEEDED') return <Check className="h-3.5 w-3.5 text-ok" />;
  if (s === 'FAILED') return <X className="h-3.5 w-3.5 text-destructive" />;
  if (s === 'CANCELED') return <Ban className="h-3.5 w-3.5 text-muted-foreground" />;
  if (s === 'RUNNING' || s === 'RETRYING') return <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />;
  return <CircleDashed className="h-3.5 w-3.5 text-muted-foreground/60" />;
}

function StepRow({ step, index, isCurrent }: { step: StepView; index: number; isCurrent: boolean }) {
  return (
    <li className={cn('flex gap-3 px-4 py-3', isCurrent && 'bg-accent/40')} data-testid={`row-step-${step.step_key}`}>
      <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border bg-card"><StepIcon status={step.status} /></span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] text-muted-foreground">{String(index + 1).padStart(2, '0')}</span>
          <span className="text-sm font-medium">{humanizeKey(step.step_key)}</span>
          <Tag tone={statusTone(step.status)}>{statusLabel(step.status)}</Tag>
          {step.attempt_count > 1 && <Tag>attempt {step.attempt_count}</Tag>}
          {step.duration_ms != null && <span className="font-mono text-[11px] text-muted-foreground">{(step.duration_ms / 1000).toFixed(2)}s</span>}
        </div>
        {step.output_summary && <p className="mt-1 text-xs text-muted-foreground">{step.output_summary}</p>}
        {step.error_message && (
          <p className="mt-1 text-xs text-destructive" data-testid={`text-step-error-${step.step_key}`}>
            {step.error_code ? <span className="font-mono">{step.error_code}: </span> : null}{step.error_message}
          </p>
        )}
      </div>
    </li>
  );
}

export default function RunStatusPage() {
  const { runId = '' } = useParams();
  usePageMeta('Analysis run', 'Live status of a resume analysis run.');
  const qc = useQueryClient();
  const session = useAppSession();
  const csrf = session.data?.csrf_token;
  const headers = csrf ? { 'X-CSRF-Token': csrf } : undefined;
  const enabled = !!session.data && !!runId;

  const run = useGetRun(runId, {
    query: {
      queryKey: getGetRunQueryKey(runId), enabled,
      refetchInterval: (q) => (q.state.data && isTerminal(q.state.data.status) ? false : q.state.error ? false : 1000),
    },
  });
  const terminal = run.data ? isTerminal(run.data.status) : false;
  const steps = useGetRunSteps(runId, {
    query: {
      queryKey: getGetRunStepsQueryKey(runId), enabled,
      refetchInterval: terminal || run.isError ? false : 1000,
    },
  });

  const refresh = async () => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: getGetRunQueryKey(runId) }),
      qc.invalidateQueries({ queryKey: getGetRunStepsQueryKey(runId) }),
      qc.invalidateQueries({ queryKey: getListRunsQueryKey() }),
    ]);
  };
  const retry = useRetryRun({ request: { headers }, mutation: { onSettled: refresh } });
  const cancel = useCancelRun({ request: { headers }, mutation: { onSettled: refresh } });
  const provide = useProvideRunInput({ request: { headers }, mutation: { onSettled: refresh } });

  const [jd, setJd] = useState('');
  const provideKey = useRef<{ text: string; key: string } | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const r = run.data;
  const sum = summarizeSteps(steps.data);

  if (!runId) return <ErrorNotice error="No run ID was given." title="Missing run" />;

  if (run.isLoading || session.isLoading) {
    return (
      <div className="space-y-4">
        <div className="h-20 animate-pulse rounded-lg bg-muted" />
        <div className="h-64 animate-pulse rounded-lg bg-muted" />
      </div>
    );
  }
  if (run.isError || !r) {
    const status = (run.error as { status?: number } | null)?.status;
    return (
      <div className="space-y-5">
        <PageHeader eyebrow="Analysis run" title={status === 404 ? 'Run not found' : 'Could not load run'} description={status === 404 ? 'This run does not exist or belongs to a different session.' : undefined} />
        {status !== 404 && <ErrorNotice error={run.error} title="Could not load run" onRetry={() => run.refetch()} retrying={run.isFetching} />}
        <Link to="/new-analysis" className="text-sm font-medium text-primary hover:underline" data-testid="link-back-new">Start a new analysis</Link>
      </div>
    );
  }

  const status = normStatus(r.status);
  const jdValid = jd.trim().length >= MIN_TEXT && jd.trim().length <= 40000;

  function submitJd() {
    if (!jdValid || !csrf) return;
    const text = jd.trim();
    if (!provideKey.current || provideKey.current.text !== text) provideKey.current = { text, key: `ui-${crypto.randomUUID()}` };
    provide.mutate({ runId, data: { description: text, idempotency_key: provideKey.current.key } });
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={`Run ${r.id.slice(0, 8)}`}
        title="Analysis run"
        description="Live snapshot polled from the server every second while the run is active."
        actions={
          <>
            {canCancel(r) && (
              confirmCancel ? (
                <span className="inline-flex items-center gap-1.5">
                  <button type="button" onClick={() => { cancel.mutate({ runId }); setConfirmCancel(false); }} disabled={cancel.isPending || !csrf} className="inline-flex h-8 items-center rounded-md bg-destructive px-3 text-xs font-medium text-destructive-foreground disabled:opacity-60" data-testid="button-confirm-cancel">Confirm cancel</button>
                  <button type="button" onClick={() => setConfirmCancel(false)} className="inline-flex h-8 items-center rounded-md border bg-card px-3 text-xs" data-testid="button-keep-running">Keep running</button>
                </span>
              ) : (
                <button type="button" onClick={() => setConfirmCancel(true)} disabled={cancel.isPending} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-muted" data-testid="button-cancel-run"><Ban className="h-3.5 w-3.5" /> Cancel</button>
              )
            )}
            {canRetry(r) && (
              <button type="button" onClick={() => retry.mutate({ runId })} disabled={retry.isPending || !csrf} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground disabled:opacity-60" data-testid="button-retry-run">
                <RotateCw className={cn('h-3.5 w-3.5', retry.isPending && 'animate-spin')} /> Retry failed step
              </button>
            )}
            {status === 'COMPLETED' && (
              <Link to={`/runs/${runId}/results`} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground" data-testid="link-results">
                View results <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            )}
          </>
        }
      />

      {retry.isError && <ErrorNotice error={retry.error} title="Retry was rejected" />}
      {cancel.isError && <ErrorNotice error={cancel.error} title="Cancel was rejected" />}

      <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
        <div className="space-y-5">
          <div className="rise rounded-lg border bg-card p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Tag tone={statusTone(r.status)}>{statusLabel(r.status)}</Tag>
                <span className="text-sm" data-testid="text-step-progress">
                  {steps.data ? <><span className="font-mono">{sum.completed}</span> of <span className="font-mono">{sum.total}</span> steps completed</> : 'Loading steps...'}
                </span>
              </div>
              {sum.current && !terminal && <span className="text-xs text-muted-foreground" data-testid="text-current-step">Current: {humanizeKey(sum.current.step_key)}</span>}
            </div>
            {sum.total > 0 && (
              <div className="mt-3 flex gap-1" aria-hidden>
                {sum.sorted.map((s) => {
                  const st = normStatus(s.status);
                  return <span key={s.id} className={cn('h-1.5 flex-1 rounded-full', st === 'SUCCEEDED' ? 'bg-ok' : st === 'FAILED' ? 'bg-destructive' : st === 'RUNNING' || st === 'RETRYING' ? 'bg-primary animate-pulse' : 'bg-muted')} />;
                })}
              </div>
            )}
            {r.error_message && status !== 'WAITING_FOR_INPUT' && (
              <p className="mt-3 rounded-md border border-destructive/30 bg-destructive/5 p-2.5 text-xs text-destructive" data-testid="text-run-error">
                {r.error_code && <span className="font-mono">{r.error_code}: </span>}{r.error_message}
              </p>
            )}
            {r.next_attempt_at && status === 'RETRYING' && (
              <p className="mt-2 text-xs text-muted-foreground">Next attempt scheduled {new Date(r.next_attempt_at).toLocaleTimeString()}.</p>
            )}
          </div>

          {needsJobInput(r) && (
            <Panel title="Job description needed" meta="manual fallback">
              <p className="text-sm text-muted-foreground">The job page could not be read automatically. Paste the job description to continue. Your parsed resume is kept.</p>
              <Textarea value={jd} onChange={(e) => setJd(e.target.value)} rows={8} className="mt-3" placeholder="Paste the full job description." data-testid="input-provide-description" />
              <div className="mt-2 flex items-center justify-between gap-3">
                <span className="font-mono text-[11px] text-muted-foreground">{jd.trim().length.toLocaleString()} chars{jd && !jdValid ? ` · min ${MIN_TEXT}` : ''}</span>
                <button type="button" onClick={submitJd} disabled={!jdValid || provide.isPending || !csrf} className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground disabled:opacity-60" data-testid="button-provide-input">
                  {provide.isPending ? 'Submitting...' : 'Continue analysis'}
                </button>
              </div>
              {provide.isError && <div className="mt-3"><ErrorNotice error={provide.error} title="Input was rejected" /></div>}
            </Panel>
          )}
          {status === 'WAITING_FOR_INPUT' && !needsJobInput(r) && (
            <Panel title="Waiting for input"><p className="text-sm text-muted-foreground">{r.error_message ?? 'The run is paused awaiting input.'}</p></Panel>
          )}

          <Panel title="Steps" meta={steps.isFetching && !terminal ? 'polling' : terminal ? 'final' : undefined} bodyClassName="p-0">
            {steps.isLoading ? (
              <div className="space-y-2 p-4">{Array.from({ length: 5 }).map((_, i) => <div key={i} className="h-10 animate-pulse rounded bg-muted" />)}</div>
            ) : steps.isError ? (
              <div className="p-4"><ErrorNotice error={steps.error} title="Could not load steps" onRetry={() => steps.refetch()} retrying={steps.isFetching} /></div>
            ) : sum.total === 0 ? (
              <p className="p-4 text-sm text-muted-foreground">No steps have been recorded yet.</p>
            ) : (
              <ol className="divide-y" data-testid="list-steps">
                {sum.sorted.map((s, i) => <StepRow key={s.id} step={s} index={i} isCurrent={!terminal && sum.current?.id === s.id} />)}
              </ol>
            )}
          </Panel>
        </div>

        <aside className="space-y-5">
          <Panel title="Run">
            <dl>
              <Kv k="Run ID" v={<span title={r.id}>{r.id.slice(0, 13)}</span>} />
              <Kv k="Workflow" v={r.workflow_type} />
              <Kv k="Created" v={new Date(r.created_at).toLocaleTimeString()} />
              <Kv k="Completed" v={r.completed_at ? new Date(r.completed_at).toLocaleTimeString() : '-'} />
              <Kv k="Cancellation" v={r.cancellation_requested ? 'requested' : 'no'} />
            </dl>
          </Panel>
          <Link to="/new-analysis" className="block text-sm font-medium text-primary hover:underline" data-testid="link-new-analysis">Start another analysis</Link>
        </aside>
      </div>
    </div>
  );
}
