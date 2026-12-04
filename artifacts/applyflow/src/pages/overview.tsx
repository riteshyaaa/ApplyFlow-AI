import { Link } from 'react-router-dom';
import { ArrowRight, ArrowUpRight, FileSearch, Plus } from 'lucide-react';
import {
  getGetFoundationQueryKey, getGetHealthQueryKey, getGetReadinessQueryKey,
  useGetFoundation, useGetHealth, useGetReadiness,
} from '@workspace/api-client-react';
import { usePageMeta } from '@/hooks/use-page-meta';
import { useAppSession } from '@/hooks/use-app-session';
import { classifyStatus, type Health } from '@/lib/errors';
import { ErrorNotice, Panel, StatusDot, Tag } from '@/components/af/primitives';
import { cn } from '@/lib/utils';

function Conn({ label, value, health, loading }: { label: string; value?: string; health: Health; loading: boolean }) {
  return (
    <div className="flex items-center gap-2.5 px-4 py-3" data-testid={`status-conn-${label.toLowerCase()}`}>
      <StatusDot health={loading ? 'unknown' : health} />
      <div className="min-w-0">
        <p className="text-xs text-muted-foreground">{label}</p>
        {loading ? <div className="mt-1 h-3.5 w-16 animate-pulse rounded bg-muted" /> : <p className="truncate font-mono text-[13px]">{value ?? 'unreachable'}</p>}
      </div>
    </div>
  );
}

export default function Overview() {
  usePageMeta('Overview', 'ApplyFlow AI Phase 2: durable synthetic development workflows, backend connection status, architecture and roadmap. No AI or resume processing yet.');
  const foundation = useGetFoundation({ query: { queryKey: getGetFoundationQueryKey(), staleTime: 10 * 60_000 } });
  const health = useGetHealth({ query: { queryKey: getGetHealthQueryKey(), retry: 1 } });
  const ready = useGetReadiness({ query: { queryKey: getGetReadinessQueryKey(), staleTime: 30_000, retry: 1 } });
  const session = useAppSession();
  const f = foundation.data;

  return (
    <div className="space-y-10">
      <section className="rise grid gap-8 border-b pb-10 lg:grid-cols-[1fr_300px] lg:items-end">
        <div>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Tag tone="primary">Phase {f?.phase ?? 2} · {f?.phase_name ?? 'Durable engine'}</Tag>
            <Tag>engine API {f ? (f.workflow_enabled ? 'enabled · synthetic only' : 'not enabled') : '...'}</Tag>
          </div>
          <h1 className="max-w-xl text-[28px] font-semibold leading-[1.15] tracking-tight md:text-[34px]" data-testid="text-tagline">
            {f?.tagline ?? 'Smarter applications. Transparent automation.'}
          </h1>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-muted-foreground">
            ApplyFlow AI is being built to help tailor job applications and show how its backend works. This release adds a durable development engine through the REST API: synthetic steps, checkpoints, retries and recovery. Resume analysis and live visualization are not enabled yet.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Link to="/new-analysis" data-testid="link-new-analysis" className="group inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90">
              <Plus className="h-4 w-4" /> New analysis
              <span className="ml-1 rounded bg-primary-foreground/15 px-1 font-mono text-[10px]">P3</span>
            </Link>
            <Link to="/how-it-works" data-testid="link-how-it-works" className="group inline-flex h-9 items-center gap-1.5 rounded-md border bg-card px-3.5 text-sm font-medium transition-colors hover:bg-muted">
              How it works <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
            </Link>
          </div>
        </div>
        <div className="rounded-lg border bg-card shadow-xs">
          <div className="flex items-center justify-between border-b px-4 py-2.5">
            <span className="text-[13px] font-medium">Connections</span>
            <Link to="/system" data-testid="link-system-details" className="inline-flex items-center gap-0.5 text-xs text-muted-foreground hover:text-foreground">Details <ArrowUpRight className="h-3 w-3" /></Link>
          </div>
          <div className="grid grid-cols-2 divide-x [&>*:nth-child(n+3)]:border-t">
            <Conn label="API" value={health.data?.status} health={health.isError ? 'down' : classifyStatus(health.data?.status)} loading={health.isLoading} />
            <Conn label="Database" value={ready.data?.database} health={ready.isError ? 'down' : classifyStatus(ready.data?.database)} loading={ready.isLoading} />
            <Conn label="Schema" value={ready.data?.schema} health={ready.isError ? 'down' : classifyStatus(ready.data?.schema)} loading={ready.isLoading} />
            <Conn label="Session" value={session.data ? 'active' : undefined} health={session.isError ? 'down' : session.data ? 'ok' : 'unknown'} loading={session.isLoading} />
          </div>
        </div>
      </section>

      {foundation.isError && <ErrorNotice error={foundation.error} title="Could not load foundation metadata" onRetry={() => foundation.refetch()} retrying={foundation.isFetching} />}

      <section className="rise space-y-4" style={{ animationDelay: '80ms' }}>
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">Planned workflow architecture</h2>
            <p className="text-sm text-muted-foreground">Static definition from the backend. These steps describe design, not execution.</p>
          </div>
          <Tag tone="planned">static · not executing</Tag>
        </div>
        <div className="overflow-x-auto rounded-lg border bg-card dot-grid">
          <ol className="flex min-w-max items-stretch gap-0 p-5" data-testid="list-workflow-steps">
            {foundation.isLoading
              ? Array.from({ length: 5 }).map((_, i) => <li key={i} className="mr-6 h-24 w-44 animate-pulse rounded-md bg-muted" />)
              : f?.workflow_steps.map((s, i) => (
                  <li key={s.key} className="flex items-center">
                    <Link to={`/how-it-works?step=${encodeURIComponent(s.key)}`} data-testid={`link-step-${s.key}`} className="group block w-48 rounded-md border border-dashed bg-background p-3 transition-[border-color,transform] hover:-translate-y-0.5 hover:border-primary/50">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[11px] text-muted-foreground">{String(i + 1).padStart(2, '0')}</span>
                        <span className="font-mono text-[10px] text-planned">P{s.phase}</span>
                      </div>
                      <p className="mt-2 text-sm font-medium">{s.title}</p>
                      <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">{s.description}</p>
                    </Link>
                    {i < (f?.workflow_steps.length ?? 0) - 1 && <span className="mx-2 h-px w-6 border-t border-dashed border-muted-foreground/40" aria-hidden />}
                  </li>
                ))}
            {f && f.workflow_steps.length === 0 && <li className="text-sm text-muted-foreground">No workflow steps are defined yet.</li>}
          </ol>
        </div>
      </section>

      <div className="rise grid gap-5 lg:grid-cols-[1fr_1.2fr]" style={{ animationDelay: '140ms' }}>
        <Panel title="Your analyses" meta="Not enabled">
          <div className="flex flex-col items-start py-4" data-testid="empty-analyses">
            <div className="flex h-10 w-10 items-center justify-center rounded-md border bg-muted/60"><FileSearch className="h-4 w-4 text-muted-foreground" /></div>
            <p className="mt-3 text-sm font-medium">No resume analyses are available yet.</p>
            <p className="mt-1 max-w-sm text-sm text-muted-foreground">Resume analysis arrives in Phase 3. Synthetic development runs are available through the REST API now; their live execution and history interface arrives in Phase 4.</p>
            <Link to="/new-analysis" data-testid="link-empty-new-analysis" className="mt-4 text-sm font-medium text-primary hover:underline">What New Analysis will do</Link>
          </div>
        </Panel>
        <Panel title="Roadmap" meta="milestones">
          {foundation.isLoading ? (
            <div className="space-y-3">{Array.from({ length: 4 }).map((_, i) => <div key={i} className="h-8 animate-pulse rounded bg-muted" />)}</div>
          ) : (
            <ol className="relative space-y-4 pl-5 before:absolute before:left-[5px] before:top-1 before:bottom-1 before:w-px before:bg-border" data-testid="list-milestones">
              {f?.milestones.map((m) => (
                <li key={m.phase} className="relative">
                  <span className={cn('absolute -left-5 top-1 h-[11px] w-[11px] rounded-full border-2 bg-card', m.status === 'available' ? 'border-[hsl(var(--ok))] bg-ok' : m.status === 'documented' ? 'border-primary' : 'border-muted-foreground/40')} />
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-muted-foreground">P{m.phase}</span>
                    <span className="text-sm font-medium">{m.title}</span>
                    <Tag tone={m.status === 'available' ? 'ok' : m.status === 'planned' ? 'planned' : 'primary'}>{m.status}</Tag>
                  </div>
                  <p className="mt-1 text-sm text-muted-foreground">{m.description}</p>
                </li>
              ))}
            </ol>
          )}
        </Panel>
      </div>
    </div>
  );
}
