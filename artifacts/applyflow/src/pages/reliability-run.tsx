import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, ArrowUpRight, Ban, CircleHelp, Play, RotateCw } from 'lucide-react';
import {
  getGetReliabilityCatalogQueryKey,
  getGetReliabilityRunQueryKey,
  getListReliabilityRunsQueryKey,
  useCancelRun,
  useGetReliabilityCatalog,
  useGetReliabilityRun,
  useResumeRun,
  useRetryRun,
} from '@workspace/api-client-react';
import { ErrorNotice, Kv, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';

function dateLabel(value: string | null | undefined) {
  if (!value) return 'Not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Not recorded' : date.toLocaleString();
}

function statusTone(status: string): 'neutral' | 'ok' | 'down' | 'planned' {
  const value = status.toUpperCase();
  if (['SUCCEEDED', 'SUCCESS', 'COMPLETED'].includes(value)) return 'ok';
  if (['FAILED', 'ERROR'].includes(value)) return 'down';
  if (['INTERRUPTED', 'WAITING_FOR_INPUT', 'RETRYING'].includes(value)) return 'planned';
  return 'neutral';
}

function isTerminal(status: string) {
  return ['SUCCEEDED', 'SUCCESS', 'COMPLETED', 'FAILED', 'ERROR', 'CANCELLED', 'CANCELED'].includes(status.toUpperCase());
}

const actionClass = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-3.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50';

export default function ReliabilityRunPage() {
  const { runId = '' } = useParams();
  const queryClient = useQueryClient();
  const session = useAppSession();
  const headers = session.data?.csrf_token ? { 'X-CSRF-Token': session.data.csrf_token } : undefined;
  const queryKey = getGetReliabilityRunQueryKey(runId);
  const detail = useGetReliabilityRun(runId, {
    query: {
      queryKey,
      enabled: !!runId && !!session.data,
      refetchInterval: (query) => {
        const status = query.state.data?.run.status;
        return status && !isTerminal(status) ? 4000 : false;
      },
      retry: 1,
    },
  });
  const catalog = useGetReliabilityCatalog({
    query: { queryKey: getGetReliabilityCatalogQueryKey(), staleTime: 60_000, retry: 1 },
  });
  const [confirmCancel, setConfirmCancel] = useState(false);
  const invalidateRunData = async () => Promise.all([
    queryClient.invalidateQueries({ queryKey }),
    queryClient.invalidateQueries({ queryKey: getListReliabilityRunsQueryKey() }),
  ]);
  const retry = useRetryRun({ request: { headers }, mutation: { onSettled: invalidateRunData } });
  const resume = useResumeRun({ request: { headers }, mutation: { onSettled: invalidateRunData } });
  const cancel = useCancelRun({ request: { headers }, mutation: { onSettled: invalidateRunData } });

  usePageMeta('Reliability experiment', 'Inspect persisted state and recover a real reliability experiment.');

  if (!runId) return <ErrorNotice error="No run ID was supplied." title="Missing experiment" />;
  if (detail.isLoading || session.isLoading) {
    return <div className="space-y-4" aria-busy="true" data-testid="state-run-loading"><div className="h-24 animate-pulse rounded-lg bg-muted" /><div className="h-56 animate-pulse rounded-lg bg-muted" /><div className="h-32 animate-pulse rounded-lg bg-muted" /></div>;
  }
  if (session.isError) {
    return (
      <div className="space-y-5" data-testid="state-session-error">
        <PageHeader eyebrow="Reliability Lab" title="Session unavailable" description="This experiment requires the current browser session." />
        <ErrorNotice error={session.error} title="Could not load browser session" />
        <Link to="/reliability-lab" className="inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"><ArrowLeft className="h-4 w-4" /> Back to Reliability Lab</Link>
      </div>
    );
  }
  if (detail.isError || !detail.data) {
    return (
      <div className="space-y-5" data-testid="state-run-error">
        <PageHeader eyebrow="Reliability Lab" title="Experiment unavailable" description="The persisted run could not be read for this session." />
        <ErrorNotice error={detail.error} title="Could not load experiment" onRetry={() => void detail.refetch()} retrying={detail.isFetching} />
        <Link to="/reliability-lab" className="inline-flex items-center gap-2 text-sm font-medium text-primary hover:underline"><ArrowLeft className="h-4 w-4" /> Back to Reliability Lab</Link>
      </div>
    );
  }

  const { run, scenario_id: scenarioId, sample_id: sampleId, sample_title: sampleTitle, scenario_title: scenarioTitle } = detail.data;
  const status = run.status.toUpperCase();
  const retryAvailable = status === 'FAILED';
  const resumeAvailable = status === 'INTERRUPTED' || status === 'WAITING_FOR_INPUT';
  const cancelAvailable = ['QUEUED', 'RUNNING', 'RETRYING', 'WAITING_FOR_INPUT'].includes(status) && !run.cancellation_requested;
  const scenario = catalog.data?.scenarios.find((item) => item.id === scenarioId);
  const sample = catalog.data?.samples.find((item) => item.id === sampleId);
  const actionsAvailable = retryAvailable || resumeAvailable || cancelAvailable;
  const waitingForWorker = status === 'QUEUED';

  return (
    <div className="space-y-6">
      <Link to="/reliability-lab" data-testid="link-back-reliability-lab" className="inline-flex min-h-8 items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground">
        <ArrowLeft className="h-3.5 w-3.5" /> Reliability Lab
      </Link>
      <PageHeader
        eyebrow={`Persisted experiment · ${run.id.slice(0, 12)}`}
        title={scenarioTitle}
        description={<span>{sampleTitle} · {sample?.role_title ?? 'Fictional sample'}{sample?.company ? ` at ${sample.company}` : ''}</span>}
        actions={<Link to={`/runs/${encodeURIComponent(run.id)}`} data-testid="link-live-execution" className={cn(actionClass, 'border bg-card transition-colors hover:bg-muted')}>Open live execution <ArrowUpRight className="h-4 w-4" /></Link>}
      />

      <section className="rounded-lg border bg-card p-4 shadow-xs sm:p-5" aria-live="polite" data-testid="status-reliability-run">
        <div className="flex flex-wrap items-center gap-3">
          <Tag tone={statusTone(run.status)}><span className={cn('h-1.5 w-1.5 rounded-full', statusTone(run.status) === 'ok' ? 'bg-ok' : statusTone(run.status) === 'down' ? 'bg-destructive' : statusTone(run.status) === 'planned' ? 'bg-warn' : 'bg-muted-foreground')} />{run.status}</Tag>
          <span className="font-mono text-xs text-muted-foreground">{run.workflow_type}</span>
          {waitingForWorker && <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground"><CircleHelp className="h-3.5 w-3.5" />Queued until a worker claims this run</span>}
        </div>
        {run.error_message && <p className="mt-4 rounded-md border border-destructive/25 bg-destructive/5 p-3 text-sm text-destructive">{run.error_code && <span className="font-mono">{run.error_code}: </span>}{run.error_message}</p>}
        {run.cancellation_requested && <p className="mt-3 rounded-md border border-[hsl(var(--warn)/0.3)] bg-[hsl(var(--warn)/0.06)] p-3 text-sm text-warn">Cancellation was requested. The worker will observe it within the bounded scenario window.</p>}
      </section>

      {scenario && (
        <Panel title="Scenario conditions" meta={<Tag tone="planned">fixed injection</Tag>}>
          <p className="text-sm leading-relaxed">{scenario.summary}</p>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <div className="rounded-md border border-[hsl(var(--warn)/0.25)] bg-[hsl(var(--warn)/0.05)] p-3">
              <p className="font-mono text-[10px] uppercase tracking-wider text-warn">Simulated failure</p>
              <p className="mt-1.5 text-sm leading-relaxed">{scenario.simulated_failure}</p>
            </div>
            <div className="rounded-md border bg-muted/35 p-3">
              <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Expected path</p>
              <p className="mt-1.5 text-sm leading-relaxed">{scenario.expected_path}</p>
            </div>
          </div>
          {scenarioId === 'cancel_running_step' && <p className="mt-3 text-xs leading-relaxed text-muted-foreground">The cancellation scenario has a short bounded window. It requests cancellation of this run only and never shuts down the worker.</p>}
        </Panel>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.2fr)_minmax(260px,0.8fr)]">
        <Panel title="Recovery" meta="Actions enabled only for the current server state">
          {actionsAvailable ? (
            <div className="flex flex-col items-start gap-3">
              {retryAvailable && <button type="button" data-testid="button-lab-retry" disabled={!headers || retry.isPending} onClick={() => retry.mutate({ runId })} className={cn(actionClass, 'bg-primary text-primary-foreground')}>{retry.isPending ? 'Requesting retry…' : <><RotateCw className="h-4 w-4" /> Retry failed run</>}</button>}
              {resumeAvailable && <button type="button" data-testid="button-lab-resume" disabled={!headers || resume.isPending} onClick={() => resume.mutate({ runId })} className={cn(actionClass, 'bg-primary text-primary-foreground')}>{resume.isPending ? 'Requesting resume…' : <><Play className="h-4 w-4" /> Resume run</>}</button>}
              {cancelAvailable && !confirmCancel && <button type="button" data-testid="button-lab-cancel" disabled={!headers || cancel.isPending} onClick={() => setConfirmCancel(true)} className={cn(actionClass, 'border bg-card text-destructive hover:bg-destructive/5')}><Ban className="h-4 w-4" /> Cancel this run</button>}
              {cancelAvailable && confirmCancel && <div className="w-full rounded-md border border-destructive/25 bg-destructive/5 p-3">
                <p className="text-sm font-medium">Request cancellation for this run?</p>
                <p className="mt-1 text-xs text-muted-foreground">This is a bounded run-level request. It will not stop the worker.</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button type="button" data-testid="button-confirm-lab-cancel" disabled={!headers || cancel.isPending} onClick={() => { cancel.mutate({ runId }); setConfirmCancel(false); }} className={cn(actionClass, 'bg-destructive text-destructive-foreground')}>{cancel.isPending ? 'Requesting…' : 'Confirm cancellation'}</button>
                  <button type="button" data-testid="button-dismiss-lab-cancel" onClick={() => setConfirmCancel(false)} className={cn(actionClass, 'border bg-background')}>Keep running</button>
                </div>
              </div>}
              {!headers && <p className="text-xs text-warn">Recovery is unavailable until the session token is ready.</p>}
            </div>
          ) : (
            <div className="rounded-md border border-dashed p-4" data-testid="state-recovery-unavailable">
              <p className="text-sm font-medium">No recovery action is available</p>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">The persisted state does not currently permit retry, resume, or cancellation. This panel will update from the server while the run is active.</p>
            </div>
          )}
          {retry.isError && <div className="mt-3"><ErrorNotice error={retry.error} title="Retry request was rejected" /></div>}
          {resume.isError && <div className="mt-3"><ErrorNotice error={resume.error} title="Resume request was rejected" /></div>}
          {cancel.isError && <div className="mt-3"><ErrorNotice error={cancel.error} title="Cancellation request was rejected" /></div>}
        </Panel>

        <Panel title="Persisted run record" meta="Server response">
          <dl>
            <Kv k="Run ID" v={<span title={run.id} className="break-all">{run.id}</span>} />
            <Kv k="Created" v={dateLabel(run.created_at)} mono={false} />
            <Kv k="Started" v={dateLabel(run.started_at)} mono={false} />
            <Kv k="Completed" v={dateLabel(run.completed_at)} mono={false} />
            <Kv k="Error code" v={run.error_code ?? 'None'} />
          </dl>
          <p className="mt-3 border-t pt-3 text-xs leading-relaxed text-muted-foreground">Attempts and step timings are not present in this summary response. Open the live execution view for the actual persisted graph and observability details.</p>
        </Panel>
      </div>

      <div className="rounded-md border bg-muted/35 p-4 text-xs leading-relaxed text-muted-foreground">
        <p className="font-medium text-foreground">Sample-data boundary</p>
        <p className="mt-1">{catalog.data?.data_notice ?? sample?.disclaimer ?? 'This fictional sample is illustrative only. It is not sent to the adapter, parsed, scored, submitted, or sent to OpenAI.'}</p>
      </div>
    </div>
  );
}
