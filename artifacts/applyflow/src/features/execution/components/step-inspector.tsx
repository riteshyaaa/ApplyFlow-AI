import { useState } from 'react';
import { getListRunAttemptsQueryKey, useListRunAttempts, type ObservedEvent, type ObservedStep, type RetryPolicy, type StepDefinitionView } from '@workspace/api-client-react';
import { ErrorNotice, Kv, Tag } from '@/components/af/primitives';
import { humanizeKey, statusLabel, statusTone } from '@/lib/analysis';
import { fmtMs, fmtTime } from '../format';
import type { ReplayStep } from '../replay';
import { StatusGlyph } from './status-glyph';

const PAGE = 50;

function SafeTable({ title, data }: { title: string; data: Record<string, string | number | boolean | null> | undefined }) {
  const entries = Object.entries(data ?? {});
  return (
    <div className="min-w-0">
      <h4 className="mb-1 text-xs font-medium text-muted-foreground">{title}</h4>
      {entries.length === 0 ? (
        <p className="rounded-md border border-dashed px-3 py-2 text-xs text-muted-foreground">None recorded.</p>
      ) : (
        <dl className="rounded-md border bg-background px-3">
          {entries.map(([k, v]) => <Kv key={k} k={humanizeKey(k)} v={v === null ? '-' : String(v)} />)}
        </dl>
      )}
    </div>
  );
}

function AllAttempts({ runId, stepKey }: { runId: string; stepKey: string }) {
  const [offset, setOffset] = useState(0);
  const params = { step_key: stepKey, limit: PAGE, offset };
  const q = useListRunAttempts(runId, params, { query: { queryKey: getListRunAttemptsQueryKey(runId, params) } });
  if (q.isLoading) return <div className="h-16 animate-pulse rounded bg-muted" />;
  if (q.isError) return <ErrorNotice error={q.error} title="Could not load attempts" onRetry={() => q.refetch()} retrying={q.isFetching} />;
  const d = q.data;
  if (!d) return null;
  return (
    <div className="space-y-2" data-testid="list-all-attempts">
      <AttemptRows rows={d.items} />
      <div className="flex items-center justify-between text-[11px] text-muted-foreground">
        <span className="font-mono">{d.total === 0 ? 0 : d.offset + 1}-{Math.min(d.offset + d.limit, d.total)} of {d.total}</span>
        <span className="flex gap-1.5">
          <button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))} className="rounded border px-2 py-0.5 disabled:opacity-40" data-testid="button-attempts-prev">Previous</button>
          <button type="button" disabled={offset + PAGE >= d.total} onClick={() => setOffset(offset + PAGE)} className="rounded border px-2 py-0.5 disabled:opacity-40" data-testid="button-attempts-next">Next</button>
        </span>
      </div>
    </div>
  );
}

function AttemptRows({ rows }: { rows: { attempt_number: number; status: string; started_at?: string; duration_ms: number | null; error_code: string | null; error_message?: string | null }[] }) {
  if (rows.length === 0) return <p className="text-xs text-muted-foreground">No attempts recorded yet.</p>;
  return (
    <ol className="divide-y rounded-md border bg-background" data-testid="list-attempts">
      {rows.map((a) => (
        <li key={a.attempt_number} className="px-3 py-2 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-medium"><StatusGlyph status={a.status} still />Attempt {a.attempt_number}</span>
            <span className="font-mono text-muted-foreground">{fmtMs(a.duration_ms)}</span>
          </div>
          <div className="mt-0.5 flex flex-wrap gap-x-2 text-muted-foreground">
            <span>{statusLabel(a.status)}</span>
            {a.started_at && <span className="font-mono">{fmtTime(a.started_at)}</span>}
          </div>
          {(a.error_code || a.error_message) && <p className="mt-1 break-words text-destructive">{a.error_code && <span className="font-mono">{a.error_code}</span>}{a.error_message ? ` ${a.error_message}` : ''}</p>}
        </li>
      ))}
    </ol>
  );
}

export function StepInspector({ runId, def, step, policy, replayStep, replaying, relatedEvents = [], onSelectEvent }: {
  runId: string; def: StepDefinitionView | undefined; step: ObservedStep | undefined; policy: RetryPolicy | undefined;
  replayStep?: ReplayStep; replaying: boolean; relatedEvents?: ObservedEvent[]; onSelectEvent?: (event: ObservedEvent) => void;
}) {
  const [showAll, setShowAll] = useState(false);
  if (!def && !step) return <p className="text-sm text-muted-foreground">Select a step in the graph or list to inspect it.</p>;
  const key = def?.step_key ?? step!.step_key;
  const title = def?.title ?? humanizeKey(key);

  if (replaying) {
    const r = replayStep;
    return (
      <div className="min-w-0 space-y-4" data-testid="panel-inspector">
        <div>
          <h3 className="text-base font-semibold tracking-tight">{title}</h3>
          <p className="font-mono text-[11px] text-muted-foreground">{key}</p>
        </div>
        <Tag tone={statusTone(r?.status ?? 'PENDING')}>{statusLabel(r?.status ?? 'PENDING')} at this point in replay</Tag>
        {def?.purpose && <p className="text-sm text-muted-foreground">{def.purpose}</p>}
        <dl className="min-w-0 rounded-md border bg-background px-3">
          <Kv k="Last reported duration" v={fmtMs(r?.durationMs)} />
          <Kv k="Last error code" v={r?.errorCode ?? '-'} />
        </dl>
        <div>
          <h4 className="mb-1 text-xs font-medium text-muted-foreground">Attempts reconstructed from events</h4>
          <AttemptRows rows={r?.attempts ?? []} />
        </div>
      </div>
    );
  }

  const max = policy?.max_attempts;
  return (
    <div className="min-w-0 space-y-4" data-testid="panel-inspector">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-base font-semibold tracking-tight">{title}</h3>
          {step && <Tag tone={statusTone(step.status)}><StatusGlyph status={step.status} still className="h-3 w-3" />{statusLabel(step.status)}</Tag>}
        </div>
        <p className="font-mono text-[11px] text-muted-foreground">{key}</p>
      </div>
      {def?.purpose && <p className="text-sm leading-relaxed text-muted-foreground" data-testid="text-step-purpose">{def.purpose}</p>}
      {def && (
        <p className="text-xs text-muted-foreground">
          {def.dependencies.length ? <>Depends on {def.dependencies.map((d, i) => <span key={d} className="font-mono text-foreground">{i ? ', ' : ''}{d}</span>)}</> : 'No dependencies, runs first.'}
        </p>
      )}
      {step ? (
        <>
          <dl className="min-w-0 rounded-md border bg-background px-3">
            <Kv k="Started" v={fmtTime(step.started_at)} />
            <Kv k="Completed" v={fmtTime(step.completed_at)} />
            <Kv k="Measured duration" v={fmtMs(step.duration_ms)} />
            <Kv k="Attempts (total)" v={step.attempt_count} />
            <Kv k="Retry budget this cycle" v={max != null ? `${step.cycle_attempt_count} of ${max} used` : `${step.cycle_attempt_count} used`} />
            <Kv k="Checkpoint" v={step.checkpoint_available ? 'preserved' : 'none'} />
          </dl>
          {(step.error_code || step.error_message) && (
            <p className="rounded-md border border-destructive/30 bg-destructive/5 p-2.5 text-xs text-destructive" data-testid="text-step-error">
              {step.error_code && <span className="font-mono">{step.error_code}: </span>}{step.error_message}
            </p>
          )}
          <div className="grid min-w-0 gap-3 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            <SafeTable title="Safe inputs (counts only)" data={step.safe_inputs} />
            <SafeTable title="Safe outputs (counts only)" data={step.safe_outputs} />
          </div>
          <div>
            <div className="mb-1 flex items-center justify-between">
              <h4 className="text-xs font-medium text-muted-foreground">Attempt history{step.attempts_truncated && !showAll ? ' (latest 50)' : ''}</h4>
              {(step.attempts_truncated || step.attempt_count > step.attempts.length) && (
                <button type="button" onClick={() => setShowAll((v) => !v)} className="text-[11px] font-medium text-primary hover:underline" data-testid="button-toggle-all-attempts">
                  {showAll ? 'Show latest' : 'Load all attempts'}
                </button>
              )}
            </div>
            {showAll ? <AllAttempts runId={runId} stepKey={key} /> : <AttemptRows rows={[...step.attempts].sort((a, b) => b.attempt_number - a.attempt_number)} />}
          </div>
        </>
      ) : (
        <p className="text-xs text-muted-foreground">This step has not been created yet.</p>
      )}
      <div>
        <h4 className="mb-1 text-xs font-medium text-muted-foreground">Related persisted events</h4>
        {relatedEvents.length === 0 ? (
          <p className="text-xs text-muted-foreground">No related events in the loaded timeline.</p>
        ) : (
          <ol className="divide-y rounded-md border bg-background" data-testid="list-related-events">
            {relatedEvents.slice(-8).reverse().map((event) => (
              <li key={event.sequence_number}>
                <button type="button" onClick={() => onSelectEvent?.(event)} className="w-full px-3 py-2 text-left hover:bg-muted/50" data-testid={`button-related-event-${event.sequence_number}`}>
                  <span className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="font-mono">{event.event_type}</span>
                    <span className="font-mono text-muted-foreground">#{event.sequence_number}</span>
                  </span>
                  <span className="block text-xs text-muted-foreground">{event.description}</span>
                </button>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
