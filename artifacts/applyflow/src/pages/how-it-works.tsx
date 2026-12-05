import { Link, useSearchParams } from 'react-router-dom';
import { getGetFoundationQueryKey, useGetFoundation } from '@workspace/api-client-react';
import { usePageMeta } from '@/hooks/use-page-meta';
import { ErrorNotice, Kv, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { cn } from '@/lib/utils';

const TRADEOFFS = [
  { t: 'Visible steps over a single AI call', d: 'Splitting work into named steps costs some latency, but every intermediate result can be inspected, retried and explained.' },
  { t: 'Anonymous sessions before accounts', d: 'No sign-up keeps the barrier low. The cost: data is tied to one browser and expires with the session.' },
  { t: 'Honest gaps over simulated features', d: 'Unbuilt features show what they will do instead of rendering sample data that could be mistaken for real output.' },
  { t: 'Metadata served by the backend', d: 'Architecture and roadmap come from the API, so this page cannot drift from what the server actually declares.' },
];

export default function HowItWorks() {
  usePageMeta('How it works', 'The ApplyFlow AI workflow architecture: each processing step, the services behind it, and how per-run execution is observed.');
  const foundation = useGetFoundation({ query: { queryKey: getGetFoundationQueryKey(), staleTime: 10 * 60_000 } });
  const [params, setParams] = useSearchParams();
  const steps = foundation.data?.workflow_steps ?? [];
  const selectedKey = params.get('step') ?? steps[0]?.key;
  const selectedIndex = Math.max(0, steps.findIndex((s) => s.key === selectedKey));
  const selected = steps[selectedIndex];

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Architecture"
        title="How ApplyFlow AI is built to work"
        description="This page is the static system architecture: step definitions and services declared by the backend. It never shows a particular run. Per-run execution (live status, attempts, retries, events and measured timing) is on each run page, reachable from History."
      />
      {foundation.isError && <ErrorNotice error={foundation.error} title="Could not load architecture" onRetry={() => foundation.refetch()} retrying={foundation.isFetching} />}

      <section className="rise grid gap-px overflow-hidden rounded-lg border bg-border md:grid-cols-2" data-testid="panel-scope" style={{ animationDelay: '30ms' }}>
        <div className="bg-card p-4">
          <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-muted-foreground">On this page</p>
          <h2 className="mt-1 text-sm font-semibold">Static system architecture</h2>
          <p className="mt-1 text-sm text-muted-foreground">Step definitions, services and limitations as declared by the backend. Nothing here changes while a run executes, and no status shown here belongs to a run.</p>
        </div>
        <div className="bg-card p-4">
          <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-primary">On each run page</p>
          <h2 className="mt-1 text-sm font-semibold">Per-run execution</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Persisted events streamed from PostgreSQL over SSE after a consistent snapshot, with polling fallback, attempt history, measured durations, retry and recovery controls, and read-only historical replay.
          </p>
          <Link to="/history" className="mt-2 inline-block text-sm font-medium text-primary hover:underline" data-testid="link-history">Open execution history</Link>
        </div>
      </section>

      <section className="rise space-y-3" style={{ animationDelay: '45ms' }}>
        <div>
          <h2 className="text-lg font-semibold tracking-tight">Static request and recovery path</h2>
          <p className="mt-1 text-sm text-muted-foreground">This diagram explains the system, not the current state of any run.</p>
        </div>
        <div className="rounded-lg border bg-card p-4 md:p-5" aria-label="System architecture diagram" data-testid="diagram-architecture">
          <ol className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
            {[
              ['Browser', 'Analysis request; live same-origin SSE observer'],
              ['FastAPI', 'Session ownership, CSRF-protected commands and snapshot API'],
              ['PostgreSQL', 'Durable queue, leases, fenced checkpoints, attempts and ordered events'],
              ['Standalone worker', 'Claims queued steps; renews lease; recovers expired work'],
              ['Versioned adapters', 'Resume extraction, provider adapter, deterministic scoring, validation and result persistence'],
            ].map(([title, description], i) => (
              <li key={title} className="relative rounded-md border bg-background p-3" data-testid={`architecture-stage-${i + 1}`}>
                <span className="font-mono text-[10px] uppercase tracking-wider text-primary">0{i + 1}</span>
                <h3 className="mt-1 text-sm font-semibold">{title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{description}</p>
                {i < 4 && <span aria-hidden className="absolute -right-2 top-1/2 z-10 hidden -translate-y-1/2 rounded-full border bg-card px-1 text-muted-foreground xl:block">›</span>}
              </li>
            ))}
          </ol>
          <p className="mt-3 border-t pt-3 text-xs leading-relaxed text-muted-foreground">
            Workers commit each validated checkpoint and event transactionally. Retry deadlines and lease fencing prevent stale workers from overwriting newer owners. External provider work is at-least-once if a process dies after the provider responds but before its checkpoint commits. The browser reconciles from the committed event log; deterministic compatibility scoring remains in application code.
          </p>
        </div>
      </section>

      <div className="rise grid gap-5 lg:grid-cols-[280px_1fr]" style={{ animationDelay: '60ms' }}>
        <div className="rounded-lg border bg-card p-1.5" role="listbox" aria-label="Workflow steps" data-testid="list-steps">
          {foundation.isLoading && Array.from({ length: 5 }).map((_, i) => <div key={i} className="m-1 h-12 animate-pulse rounded bg-muted" />)}
          {steps.map((s, i) => {
            const active = i === selectedIndex;
            return (
              <button
                key={s.key}
                type="button"
                role="option"
                aria-selected={active}
                onClick={() => setParams({ step: s.key }, { replace: true })}
                data-testid={`button-step-${s.key}`}
                className={cn('flex w-full items-start gap-3 rounded-md px-3 py-2.5 text-left transition-colors', active ? 'bg-accent text-accent-foreground' : 'hover:bg-muted')}
              >
                <span className={cn('mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border font-mono text-[10px]', active ? 'border-primary/40 bg-card text-primary' : 'text-muted-foreground')}>{i + 1}</span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">{s.title}</span>
                  <span className="block font-mono text-[11px] text-muted-foreground">{s.key}</span>
                </span>
              </button>
            );
          })}
          {foundation.isSuccess && steps.length === 0 && <p className="p-3 text-sm text-muted-foreground">No steps defined.</p>}
        </div>

        <Panel title={selected ? `Step ${selectedIndex + 1} of ${steps.length}` : 'Step'} meta={<Tag tone="planned">definition only</Tag>}>
          {selected ? (
            <div key={selected.key} className="rise" data-testid="panel-step-detail">
              <h2 className="text-xl font-semibold tracking-tight">{selected.title}</h2>
              <p className="mt-2 max-w-prose text-[15px] leading-relaxed text-muted-foreground">{selected.description}</p>
              <dl className="mt-6 max-w-md rounded-md border bg-background px-4">
                <Kv k="key" v={selected.key} />
                <Kv k="ships in" v={`Phase ${selected.phase}`} />
                <Kv k="executes today" v={foundation.data?.workflow_enabled ? 'yes' : 'no'} />
                <Kv k="AI provider" v={foundation.data?.provider_status ?? 'unknown'} />
              </dl>
            </div>
          ) : (
            <div className="h-32 animate-pulse rounded bg-muted" />
          )}
        </Panel>
      </div>

      <section className="rise space-y-3" style={{ animationDelay: '120ms' }}>
        <h2 className="text-lg font-semibold tracking-tight">Services</h2>
        <div className="overflow-hidden rounded-lg border bg-card">
          <table className="w-full text-sm" data-testid="table-services">
            <thead className="border-b bg-muted/50 text-left text-xs text-muted-foreground">
              <tr><th className="px-4 py-2 font-medium">Service</th><th className="px-4 py-2 font-medium">Technology</th><th className="hidden px-4 py-2 font-medium md:table-cell">Role</th></tr>
            </thead>
            <tbody className="divide-y">
              {foundation.isLoading && <tr><td colSpan={3} className="p-4"><div className="h-6 animate-pulse rounded bg-muted" /></td></tr>}
              {foundation.data?.services.map((s) => (
                <tr key={s.name} className="align-top transition-colors hover:bg-muted/40">
                  <td className="px-4 py-3 font-medium">{s.name}<p className="mt-1 text-xs font-normal text-muted-foreground md:hidden">{s.description}</p></td>
                  <td className="px-4 py-3 font-mono text-[13px] text-muted-foreground">{s.technology}</td>
                  <td className="hidden px-4 py-3 text-muted-foreground md:table-cell">{s.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rise grid gap-5 md:grid-cols-2" style={{ animationDelay: '160ms' }}>
        <Panel title="Design tradeoffs">
          <dl className="space-y-4">
            {TRADEOFFS.map((x) => (
              <div key={x.t}><dt className="text-sm font-medium">{x.t}</dt><dd className="mt-0.5 text-sm text-muted-foreground">{x.d}</dd></div>
            ))}
          </dl>
        </Panel>
        <Panel title="Current limitations" meta="declared by backend">
          <ul className="space-y-2.5 text-sm" data-testid="list-limitations">
            {foundation.data?.limitations.map((l) => (
              <li key={l} className="flex gap-2.5"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-warn" />{l}</li>
            ))}
            {foundation.isLoading && <li className="h-6 animate-pulse rounded bg-muted" />}
          </ul>
        </Panel>
      </section>
    </div>
  );
}
