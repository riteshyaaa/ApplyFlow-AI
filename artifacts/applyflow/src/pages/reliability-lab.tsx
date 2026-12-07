import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowRight, FlaskConical, ShieldCheck, TriangleAlert } from 'lucide-react';
import {
  getGetReliabilityCatalogQueryKey,
  getGetReliabilityRunQueryKey,
  getListReliabilityRunsQueryKey,
  useCreateReliabilityRun,
  useGetReliabilityCatalog,
  useListReliabilityRuns,
  type ReliabilitySample,
  type ReliabilityScenario,
} from '@workspace/api-client-react';
import { ErrorNotice, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';

const listParams = { limit: 20, offset: 0 };

function dateLabel(value: string | null | undefined) {
  if (!value) return 'Not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Not recorded' : date.toLocaleString();
}

function ScenarioOption({
  scenario,
  selected,
  onSelect,
}: {
  scenario: ReliabilityScenario;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      data-testid={`scenario-option-${scenario.id}`}
      className={cn(
        'group w-full rounded-lg border p-4 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        selected ? 'border-primary bg-accent/70 shadow-xs' : 'bg-card hover:border-primary/40 hover:bg-muted/50',
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <span className="font-medium leading-snug">{scenario.title}</span>
        <span className={cn('mt-1 h-3 w-3 shrink-0 rounded-full border', selected ? 'border-primary bg-primary ring-2 ring-primary/20' : 'border-muted-foreground/45')} />
      </div>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{scenario.summary}</p>
      <div className="mt-3 rounded-md border border-[hsl(var(--warn)/0.25)] bg-[hsl(var(--warn)/0.06)] p-2.5">
        <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-warn">Injected condition</p>
        <p className="mt-1 text-xs leading-relaxed">{scenario.simulated_failure}</p>
      </div>
      <p className="mt-3 text-xs text-muted-foreground"><span className="font-medium text-foreground">Expected path:</span> {scenario.expected_path}</p>
    </button>
  );
}

function SampleOption({
  sample,
  selected,
  onSelect,
}: {
  sample: ReliabilitySample;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      data-testid={`sample-option-${sample.id}`}
      className={cn(
        'w-full rounded-md border px-3.5 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        selected ? 'border-primary bg-accent/70' : 'bg-background hover:border-primary/40',
      )}
    >
      <span className="flex items-center justify-between gap-3">
        <span className="font-medium">{sample.title}</span>
        <span className="font-mono text-[10px] text-muted-foreground">{selected ? 'SELECTED' : 'SAMPLE'}</span>
      </span>
      <span className="mt-1 block text-sm text-muted-foreground">{sample.role_title} · {sample.company}</span>
    </button>
  );
}

export default function ReliabilityLabPage() {
  usePageMeta('Reliability Lab', 'Run controlled failure scenarios using fictional sample data and the persistent workflow worker.');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const session = useAppSession();
  const catalog = useGetReliabilityCatalog({
    query: { queryKey: getGetReliabilityCatalogQueryKey(), staleTime: 60_000, retry: 1 },
  });
  const runs = useListReliabilityRuns(listParams, {
    query: {
      queryKey: getListReliabilityRunsQueryKey(listParams),
      staleTime: 5_000,
      retry: 1,
      enabled: !!session.data,
    },
  });
  const [sampleId, setSampleId] = useState<string>('');
  const [scenarioId, setScenarioId] = useState<string>('');
  const headers = session.data?.csrf_token ? { 'X-CSRF-Token': session.data.csrf_token } : undefined;
  const createRun = useCreateReliabilityRun({
    request: { headers },
    mutation: {
      onSuccess: async (result) => {
        await Promise.all([
          queryClient.invalidateQueries({ queryKey: getListReliabilityRunsQueryKey() }),
          queryClient.invalidateQueries({ queryKey: getGetReliabilityRunQueryKey(result.run.id) }),
        ]);
        navigate(`/reliability-lab/runs/${encodeURIComponent(result.run.id)}`);
      },
    },
  });

  const samples = catalog.data?.samples ?? [];
  const scenarios = catalog.data?.scenarios ?? [];
  const selectedSample = samples.find((item) => item.id === sampleId);
  const selectedScenario = scenarios.find((item) => item.id === scenarioId);
  const canCreate = !!selectedSample && !!selectedScenario && !!headers && !createRun.isPending;

  function startExperiment() {
    if (!selectedSample || !selectedScenario || !headers || createRun.isPending) return;
    const key = globalThis.crypto?.randomUUID?.() ?? `lab-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    createRun.mutate({
      data: { idempotency_key: key, sample_id: selectedSample.id, scenario_id: selectedScenario.id },
    });
  }

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Phase 6 · Persistent execution"
        title="Reliability Lab"
        description="A controlled workspace for observing what the durable worker actually does when a workflow step fails."
        actions={<Tag tone="primary"><FlaskConical className="h-3 w-3" /> REAL WORKER</Tag>}
      />

      <section className="grid gap-3 sm:grid-cols-2" aria-label="Reliability safeguards">
        <div className="flex items-start gap-3 rounded-lg border border-[hsl(var(--ok)/0.24)] bg-[hsl(var(--ok)/0.045)] p-4">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-ok" />
          <div><p className="text-sm font-medium">Fictional data stays in the lab</p><p className="mt-1 text-xs leading-relaxed text-muted-foreground">{catalog.data?.data_notice ?? 'Samples are illustrative only; they are not sent to an adapter, parsed, scored, submitted, or sent to OpenAI.'}</p></div>
        </div>
        <div className="flex items-start gap-3 rounded-lg border border-[hsl(var(--warn)/0.25)] bg-[hsl(var(--warn)/0.05)] p-4">
          <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0 text-warn" />
          <div><p className="text-sm font-medium">Execution is real, not a progress demo</p><p className="mt-1 text-xs leading-relaxed text-muted-foreground">{catalog.data?.execution_notice ?? 'Runs are persisted and handled by the durable worker. A queued run remains queued if the worker is offline.'}</p></div>
        </div>
      </section>

      {catalog.isLoading ? (
        <div className="space-y-4" aria-busy="true" data-testid="state-catalog-loading">
          <div className="h-24 animate-pulse rounded-lg bg-muted" />
          <div className="h-56 animate-pulse rounded-lg bg-muted" />
        </div>
      ) : catalog.isError ? (
        <div data-testid="state-catalog-error"><ErrorNotice error={catalog.error} title="Could not load fixed lab scenarios" onRetry={() => void catalog.refetch()} retrying={catalog.isFetching} /></div>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_310px]">
          <div className="space-y-5">
            <Panel title="Choose a fixed scenario" meta={`${scenarios.length} server-defined scenarios`}>
              {scenarios.length ? (
                <div className="grid gap-3 md:grid-cols-2">
                  {scenarios.map((scenario) => (
                    <ScenarioOption key={scenario.id} scenario={scenario} selected={scenario.id === scenarioId} onSelect={() => setScenarioId(scenario.id)} />
                  ))}
                </div>
              ) : (
                <p className="rounded-md border border-dashed p-5 text-sm text-muted-foreground" data-testid="state-scenarios-empty">No fixed scenarios are currently available.</p>
              )}
            </Panel>
            <Panel title="Choose a fictional sample" meta="Illustrative only">
              {samples.length ? (
                <div className="grid gap-2 md:grid-cols-2">
                  {samples.map((sample) => (
                    <SampleOption key={sample.id} sample={sample} selected={sample.id === sampleId} onSelect={() => setSampleId(sample.id)} />
                  ))}
                </div>
              ) : (
                <p className="rounded-md border border-dashed p-5 text-sm text-muted-foreground" data-testid="state-samples-empty">No fictional samples are currently available.</p>
              )}
              {selectedSample && (
                <div className="mt-4 grid gap-3 border-t pt-4 md:grid-cols-2">
                  <div><p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Resume excerpt · not processed</p><p className="mt-1.5 text-sm leading-relaxed">{selectedSample.resume_excerpt}</p></div>
                  <div><p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Fictional role brief</p><p className="mt-1.5 text-sm leading-relaxed">{selectedSample.job_brief}</p></div>
                </div>
              )}
              {selectedSample?.disclaimer && <p className="mt-3 text-xs text-muted-foreground">{selectedSample.disclaimer}</p>}
            </Panel>
            {createRun.isError && <ErrorNotice error={createRun.error} title="Experiment could not be created" />}
            {!headers && !session.isLoading && <p className="rounded-md border border-[hsl(var(--warn)/0.3)] bg-[hsl(var(--warn)/0.06)] p-3 text-sm text-warn">A session token is not available yet. Refresh the session before creating a run.</p>}
            <button
              type="button"
              onClick={startExperiment}
              disabled={!canCreate}
              data-testid="button-create-reliability-run"
              className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45 sm:w-auto"
            >
              {createRun.isPending ? 'Creating persisted run…' : 'Start real experiment'} <ArrowRight className="h-4 w-4" />
            </button>
          </div>

          <aside className="space-y-5">
            <Panel title="Run this session" meta={runs.data ? `${runs.data.total} total` : undefined}>
              {session.isLoading || runs.isLoading ? (
                <div className="space-y-3" aria-busy="true"><div className="h-12 animate-pulse rounded bg-muted" /><div className="h-12 animate-pulse rounded bg-muted" /></div>
              ) : session.isError ? (
                <div data-testid="state-session-error"><ErrorNotice error={session.error} title="Could not load this browser session" /></div>
              ) : runs.isError ? (
                <div data-testid="state-runs-error"><ErrorNotice error={runs.error} title="Could not load persisted runs" onRetry={() => void runs.refetch()} retrying={runs.isFetching} /></div>
              ) : runs.data?.items.length ? (
                <ul className="divide-y">
                  {runs.data.items.map(({ run, sample_title: title, scenario_title: scenario }) => (
                    <li key={run.id} className="py-3 first:pt-0 last:pb-0">
                      <Link to={`/reliability-lab/runs/${encodeURIComponent(run.id)}`} data-testid={`link-lab-run-${run.id}`} className="group block rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                        <span className="flex items-center justify-between gap-2">
                          <span className="truncate text-sm font-medium group-hover:text-primary">{scenario}</span>
                          <Tag tone={run.status.toLowerCase().includes('fail') ? 'down' : run.status.toLowerCase().includes('success') || run.status.toLowerCase().includes('complete') ? 'ok' : 'neutral'}>{run.status}</Tag>
                        </span>
                        <span className="mt-1 block truncate text-xs text-muted-foreground">{title}</span>
                        <span className="mt-1 block font-mono text-[10px] text-muted-foreground">{dateLabel(run.created_at)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="py-5 text-center" data-testid="state-runs-empty">
                  <div className="mx-auto flex h-9 w-9 items-center justify-center rounded-full bg-accent text-primary"><FlaskConical className="h-4 w-4" /></div>
                  <p className="mt-3 text-sm font-medium">No persisted experiments yet</p>
                  <p className="mt-1 text-xs leading-relaxed text-muted-foreground">Choose a sample and a fixed scenario to create the first real run.</p>
                </div>
              )}
              {runs.data && runs.data.total > runs.data.items.length && <p className="mt-3 border-t pt-3 text-xs text-muted-foreground">Showing the newest {runs.data.items.length} runs.</p>}
            </Panel>
            {selectedScenario && (
              <div className="rounded-lg border bg-muted/40 p-4">
                <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">Control label</p>
                <p className="mt-1 text-sm font-medium">{selectedScenario.control_label}</p>
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">Failure injection is limited to this server-published scenario. The cancel case uses a short bounded cancellation window; it does not shut down the worker.</p>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
