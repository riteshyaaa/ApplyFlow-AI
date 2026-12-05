import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, History as HistoryIcon } from 'lucide-react';
import { getListRunSummariesQueryKey, useListRunSummaries, type RunSummary } from '@workspace/api-client-react';
import { ErrorNotice, PageHeader, Tag } from '@/components/af/primitives';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';
import { humanizeKey, statusLabel, statusTone } from '@/lib/analysis';
import { fmtMs, fmtTime, isSyntheticMode, modeLabel } from '@/features/execution/format';
import { StatusGlyph } from '@/features/execution/components/status-glyph';

const LIMIT = 20;
const STATUSES = ['', 'QUEUED', 'RUNNING', 'RETRYING', 'WAITING_FOR_INPUT', 'INTERRUPTED', 'COMPLETED', 'FAILED', 'CANCELED'];

function RunRow({ s }: { s: RunSummary }) {
  const synthetic = isSyntheticMode(s.workflow_mode);
  const title = s.job_title ?? (synthetic ? 'Synthetic development run' : humanizeKey(s.workflow_type));
  const pct = s.total_steps ? (s.completed_steps / s.total_steps) * 100 : 0;
  return (
    <li className="grid gap-3 px-4 py-3.5 transition-colors hover:bg-muted/40 md:grid-cols-[minmax(0,1fr)_150px_130px_auto] md:items-center" data-testid={`row-run-${s.run_id}`}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <Link to={`/runs/${s.run_id}`} className="truncate text-sm font-medium hover:underline" data-testid={`link-run-${s.run_id}`}>{title}</Link>
          <Tag tone={synthetic ? 'planned' : s.workflow_mode === 'openai' ? 'primary' : 'neutral'}>{modeLabel(s.workflow_mode)}</Tag>
        </div>
        <p className="mt-0.5 truncate text-xs text-muted-foreground">
          {s.company ? `${s.company} · ` : ''}<span className="font-mono">{s.run_id.slice(0, 8)}</span> · {s.workflow_type} v{s.workflow_version} · {fmtTime(s.created_at, true)}
        </p>
      </div>
      <div>
        <Tag tone={statusTone(s.status)}><StatusGlyph status={s.status} still className="h-3 w-3" />{statusLabel(s.status)}</Tag>
        <div className="mt-1.5 flex items-center gap-2">
          <span className="h-1 w-16 overflow-hidden rounded-full bg-muted"><span className="block h-1 origin-left rounded-full bg-primary/70" style={{ transform: `scaleX(${pct / 100})` }} /></span>
          <span className="font-mono text-[11px] text-muted-foreground">{s.completed_steps}/{s.total_steps}</span>
        </div>
      </div>
      <div className="font-mono text-[12px] text-muted-foreground">
        <div>{s.duration_ms != null ? fmtMs(s.duration_ms) : s.completed_at ? 'unavailable' : 'in progress'}</div>
        <div>{s.retry_count} {s.retry_count === 1 ? 'retry' : 'retries'}</div>
      </div>
      <div className="flex gap-2">
        <Link to={`/runs/${s.run_id}?view=replay`} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-2.5 text-xs hover:bg-muted" data-testid={`link-replay-${s.run_id}`}>
          <HistoryIcon className="h-3.5 w-3.5" /> Replay
        </Link>
        <Link to={`/runs/${s.run_id}`} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-2.5 text-xs font-medium text-primary-foreground" data-testid={`link-inspect-${s.run_id}`}>
          Inspect <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </li>
  );
}

export default function HistoryPage() {
  usePageMeta('History', 'Every workflow run in this session, real and synthetic, with persisted status, steps, retries and measured duration.');
  const session = useAppSession();
  const [params, setParams] = useSearchParams();
  const status = params.get('status') ?? '';
  const offset = Math.max(0, Number(params.get('offset')) || 0);
  const query = { limit: LIMIT, offset, ...(status ? { status } : {}) };
  const runs = useListRunSummaries(query, { query: { queryKey: getListRunSummariesQueryKey(query), enabled: !!session.data } });

  const go = (next: { status?: string; offset?: number }) => {
    const p: Record<string, string> = {};
    const st = next.status ?? status;
    const off = next.offset ?? offset;
    if (st) p.status = st;
    if (off) p.offset = String(off);
    setParams(p, { replace: true });
  };

  const d = runs.data;
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="History"
        title="Execution history"
        description="Every run recorded for this session, read from the server. Open any run to inspect its steps, attempts and events, or replay its stored history. Replay never re-executes anything."
        actions={<Link to="/new-analysis" className="inline-flex h-8 items-center rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground" data-testid="link-new-analysis">New analysis</Link>}
      />

      <div className="flex flex-wrap gap-1" role="tablist" aria-label="Filter by status">
        {STATUSES.map((st) => (
          <button key={st || 'all'} type="button" role="tab" aria-selected={status === st} onClick={() => go({ status: st, offset: 0 })} data-testid={`filter-status-${st || 'all'}`}
            className={cn('rounded-md border px-2.5 py-1 text-xs transition-colors', status === st ? 'border-primary/30 bg-accent font-medium text-accent-foreground' : 'bg-card text-muted-foreground hover:bg-muted')}>
            {st ? statusLabel(st) : 'All'}
          </button>
        ))}
      </div>

      {runs.isError ? (
        <ErrorNotice error={runs.error} title="Could not load history" onRetry={() => runs.refetch()} retrying={runs.isFetching} />
      ) : runs.isLoading || session.isLoading ? (
        <div className="space-y-2" aria-busy="true">{Array.from({ length: 6 }).map((_, i) => <div key={i} className="h-16 animate-pulse rounded-lg bg-muted" />)}</div>
      ) : !d || d.items.length === 0 ? (
        <div className="rounded-lg border border-dashed bg-card px-6 py-14 text-center" data-testid="status-empty">
          <HistoryIcon className="mx-auto h-6 w-6 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium">{status ? `No ${statusLabel(status).toLowerCase()} runs` : 'No runs yet'}</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-muted-foreground">{status ? 'Try another filter.' : 'Start an analysis and its full execution record will appear here.'}</p>
          {status ? (
            <button type="button" onClick={() => go({ status: '', offset: 0 })} className="mt-4 text-sm font-medium text-primary hover:underline" data-testid="button-clear-filter">Show all runs</button>
          ) : (
            <Link to="/new-analysis" className="mt-4 inline-block text-sm font-medium text-primary hover:underline" data-testid="link-empty-new">Start an analysis</Link>
          )}
        </div>
      ) : (
        <>
          <ul className={cn('divide-y overflow-hidden rounded-lg border bg-card shadow-xs', runs.isFetching && 'opacity-80')} data-testid="list-runs">
            {d.items.map((s) => <RunRow key={s.run_id} s={s} />)}
          </ul>
          <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <span className="font-mono text-xs text-muted-foreground" data-testid="text-page-range">{d.offset + 1}-{d.offset + d.items.length} of {d.total}</span>
            <div className="flex gap-2">
              <button type="button" disabled={offset === 0} onClick={() => go({ offset: Math.max(0, offset - LIMIT) })} className="h-8 rounded-md border bg-card px-3 text-xs disabled:opacity-40" data-testid="button-page-prev">Previous</button>
              <button type="button" disabled={d.offset + d.items.length >= d.total} onClick={() => go({ offset: offset + LIMIT })} className="h-8 rounded-md border bg-card px-3 text-xs disabled:opacity-40" data-testid="button-page-next">Next</button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
