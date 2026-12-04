import { RotateCw } from 'lucide-react';
import { useIsFetching } from '@tanstack/react-query';
import {
  getGetFoundationQueryKey, getGetHealthQueryKey, getGetReadinessQueryKey, getHealthCheckQueryKey,
  useGetFoundation, useGetHealth, useGetReadiness, useHealthCheck,
} from '@workspace/api-client-react';
import { usePageMeta } from '@/hooks/use-page-meta';
import { useAppSession } from '@/hooks/use-app-session';
import { classifyStatus, type Health } from '@/lib/errors';
import { ErrorNotice, PageHeader, StatusDot, Tag } from '@/components/af/primitives';
import { cn } from '@/lib/utils';

function fmtTime(ts: number) {
  return ts ? new Date(ts).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '-';
}

function Row({ name, endpoint, value, health, loading, error, checkedAt, onRetry, retrying }: {
  name: string; endpoint: string; value?: string; health: Health; loading: boolean; error?: unknown; checkedAt: number; onRetry: () => void; retrying: boolean;
}) {
  return (
    <div className="px-4 py-3.5" data-testid={`row-check-${name.toLowerCase().replace(/\s+/g, '-')}`}>
      <div className="flex items-center gap-3">
        <StatusDot health={loading ? 'unknown' : error ? 'down' : health} />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{name}</p>
          <p className="truncate font-mono text-[11px] text-muted-foreground">{endpoint}</p>
        </div>
        {loading ? <div className="h-5 w-16 animate-pulse rounded bg-muted" /> : (
          <Tag tone={error ? 'down' : health === 'ok' ? 'ok' : health === 'down' ? 'down' : 'neutral'}>{error ? 'error' : value}</Tag>
        )}
        <span className="hidden w-20 text-right font-mono text-[11px] text-muted-foreground sm:block">{fmtTime(checkedAt)}</span>
      </div>
      {!!error && !loading && <div className="mt-3"><ErrorNotice error={error} title={`${name} check failed`} onRetry={onRetry} retrying={retrying} /></div>}
    </div>
  );
}

export default function SystemStatus() {
  usePageMeta('System status', 'Live ApplyFlow AI backend checks: API liveness, database readiness, schema state, session and provider configuration.');
  const live = useHealthCheck({ query: { queryKey: getHealthCheckQueryKey(), retry: 0 } });
  const health = useGetHealth({ query: { queryKey: getGetHealthQueryKey(), retry: 0 } });
  const ready = useGetReadiness({ query: { queryKey: getGetReadinessQueryKey(), retry: 0 } });
  const foundation = useGetFoundation({ query: { queryKey: getGetFoundationQueryKey(), staleTime: 10 * 60_000 } });
  const session = useAppSession();
  const fetching = useIsFetching() > 0;

  const refreshAll = () => {
    live.refetch(); health.refetch(); ready.refetch(); foundation.refetch();
  };
  const all = [live, health, ready];
  const anyDown = all.some((q) => q.isError) || classifyStatus(ready.data?.status) === 'down';
  const anyLoading = all.some((q) => q.isLoading);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Platform"
        title="System status"
        description="Every value here is fetched from the running backend when you open the page or refresh. Nothing is cached from a previous visit or estimated."
        actions={
          <button type="button" onClick={refreshAll} disabled={fetching} data-testid="button-refresh-status" className="inline-flex h-9 items-center gap-1.5 rounded-md border bg-card px-3 text-sm font-medium transition-colors hover:bg-muted disabled:opacity-70">
            <RotateCw className={cn('h-3.5 w-3.5', fetching && 'animate-spin')} /> {fetching ? 'Checking' : 'Re-run checks'}
          </button>
        }
      />

      <div className={cn('rise flex items-center gap-3 rounded-lg border px-4 py-3', anyDown ? 'border-destructive/30 bg-destructive/5' : 'bg-card')} data-testid="status-overall">
        <StatusDot health={anyLoading ? 'unknown' : anyDown ? 'down' : 'ok'} pulse />
        <p className="text-sm font-medium">{anyLoading ? 'Running checks' : anyDown ? 'One or more checks failed' : 'All backend checks passed'}</p>
      </div>

      <section className="rise space-y-3" style={{ animationDelay: '60ms' }}>
        <h2 className="text-sm font-medium text-muted-foreground">Checks</h2>
        <div className="divide-y rounded-lg border bg-card">
          <Row name="Liveness" endpoint="GET /api/healthz" value={live.data?.status} health={classifyStatus(live.data?.status)} loading={live.isLoading} error={live.error} checkedAt={live.dataUpdatedAt || live.errorUpdatedAt} onRetry={() => live.refetch()} retrying={live.isFetching} />
          <Row name="API v1 health" endpoint="GET /api/v1/health" value={health.data?.status} health={classifyStatus(health.data?.status)} loading={health.isLoading} error={health.error} checkedAt={health.dataUpdatedAt || health.errorUpdatedAt} onRetry={() => health.refetch()} retrying={health.isFetching} />
          <Row name="Readiness" endpoint="GET /api/v1/ready" value={ready.data?.status} health={classifyStatus(ready.data?.status)} loading={ready.isLoading} error={ready.error} checkedAt={ready.dataUpdatedAt || ready.errorUpdatedAt} onRetry={() => ready.refetch()} retrying={ready.isFetching} />
          <Row name="Database" endpoint="readiness.database" value={ready.data?.database} health={classifyStatus(ready.data?.database)} loading={ready.isLoading} error={ready.error} checkedAt={ready.dataUpdatedAt || ready.errorUpdatedAt} onRetry={() => ready.refetch()} retrying={ready.isFetching} />
          <Row name="Schema" endpoint="readiness.schema" value={ready.data?.schema} health={classifyStatus(ready.data?.schema)} loading={ready.isLoading} error={ready.error} checkedAt={ready.dataUpdatedAt || ready.errorUpdatedAt} onRetry={() => ready.refetch()} retrying={ready.isFetching} />
          <Row name="Session" endpoint="GET /api/v1/session" value={session.data ? 'active' : undefined} health={session.data ? 'ok' : 'unknown'} loading={session.isLoading} error={session.error} checkedAt={session.dataUpdatedAt || session.errorUpdatedAt} onRetry={() => session.refetch()} retrying={session.isFetching} />
        </div>
      </section>

      <section className="rise space-y-3" style={{ animationDelay: '120ms' }}>
        <h2 className="text-sm font-medium text-muted-foreground">Capabilities</h2>
        {foundation.isError ? <ErrorNotice error={foundation.error} title="Could not load capabilities" onRetry={() => foundation.refetch()} retrying={foundation.isFetching} /> : (
          <div className="grid gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-3">
            {[
              { k: 'Release', v: foundation.data ? `Phase ${foundation.data.phase} · ${foundation.data.phase_name}` : undefined },
              { k: 'Workflow engine', v: foundation.data ? (foundation.data.workflow_enabled ? 'resume analysis + development' : 'not enabled') : undefined },
              { k: 'AI provider', v: foundation.data?.provider_status },
            ].map((c) => (
              <div key={c.k} className="bg-card p-4" data-testid={`text-capability-${c.k.toLowerCase().replace(/\s+/g, '-')}`}>
                <p className="text-xs text-muted-foreground">{c.k}</p>
                {c.v ? <p className="mt-1 font-mono text-sm">{c.v}</p> : <div className="mt-1.5 h-4 w-24 animate-pulse rounded bg-muted" />}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
