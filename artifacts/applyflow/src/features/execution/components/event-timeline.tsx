import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { ObservedEvent } from '@workspace/api-client-react';
import { ArrowDown } from 'lucide-react';
import { humanizeKey, statusLabel } from '@/lib/analysis';
import { cn } from '@/lib/utils';
import { EVENT_FILTERS, eventCategories, fmtMs, matchesFilter, type EventFilter } from '../format';

const WINDOW = 200;

export function EventTimeline({ events, onSelectEvent, selectedSeq, cursorSeq, emptyText, canLoadMore, loadingMore, onLoadMore }: {
  events: ObservedEvent[]; onSelectEvent: (ev: ObservedEvent) => void; selectedSeq: number | null; cursorSeq?: number | null; emptyText: string;
  canLoadMore?: boolean; loadingMore?: boolean; onLoadMore?: () => void;
}) {
  const [filter, setFilter] = useState<EventFilter>('all');
  const [shown, setShown] = useState(WINDOW);
  const boxRef = useRef<HTMLDivElement>(null);
  const nearBottom = useRef(true);
  const [atBottom, setAtBottom] = useState(true);

  const filtered = useMemo(() => events.filter((e) => matchesFilter(e, filter)), [events, filter]);
  const visible = filtered.slice(Math.max(0, filtered.length - shown));
  const hidden = filtered.length - visible.length;
  const counts = useMemo(() => {
    const c: Record<EventFilter, number> = { all: 0, steps: 0, errors: 0, retries: 0, recovery: 0 };
    for (const e of events) eventCategories(e).forEach((k) => { c[k]++; });
    return c;
  }, [events]);

  useLayoutEffect(() => {
    const el = boxRef.current;
    if (el && nearBottom.current) el.scrollTop = el.scrollHeight;
  }, [visible.length, filter]);

  useEffect(() => {
    if (cursorSeq == null) return;
    const el = boxRef.current?.querySelector<HTMLElement>(`[data-seq="${cursorSeq}"]`);
    el?.scrollIntoView({ block: 'nearest' });
  }, [cursorSeq]);

  const onScroll = () => {
    const el = boxRef.current;
    if (!el) return;
    const nb = el.scrollHeight - el.scrollTop - el.clientHeight < 48;
    nearBottom.current = nb;
    if (nb !== atBottom) setAtBottom(nb);
  };
  const jump = () => { const el = boxRef.current; if (el) { el.scrollTop = el.scrollHeight; nearBottom.current = true; setAtBottom(true); } };

  return (
    <div>
      <div className="flex flex-wrap gap-1 border-b px-3 py-2" role="tablist" aria-label="Filter events">
        {EVENT_FILTERS.map((f) => (
          <button key={f.key} type="button" role="tab" aria-selected={filter === f.key} onClick={() => setFilter(f.key)} data-testid={`filter-events-${f.key}`}
            className={cn('rounded-md px-2 py-1 text-xs transition-colors', filter === f.key ? 'bg-accent font-medium text-accent-foreground' : 'text-muted-foreground hover:bg-muted')}>
            {f.label} <span className="font-mono text-[10px] opacity-70">{counts[f.key]}</span>
          </button>
        ))}
      </div>
      <div className="relative">
        <div ref={boxRef} onScroll={onScroll} className="max-h-[420px] overflow-y-auto" data-testid="list-events">
          {canLoadMore && (
            <button type="button" disabled={loadingMore} onClick={onLoadMore} className="w-full border-b py-2 text-xs text-primary hover:bg-muted disabled:opacity-50" data-testid="button-load-event-page">
              {loadingMore ? 'Loading stored events…' : 'Load more stored events'}
            </button>
          )}
          {hidden > 0 && (
            <button type="button" onClick={() => setShown((s) => s + WINDOW)} className="w-full border-b py-2 text-xs text-primary hover:bg-muted" data-testid="button-earlier-events">
              Show {Math.min(WINDOW, hidden)} earlier of {hidden} hidden
            </button>
          )}
          {visible.length === 0 ? (
            <p className="p-6 text-center text-sm text-muted-foreground">{filter === 'all' ? emptyText : 'No events match this filter.'}</p>
          ) : (
            <ol className="relative">
              {visible.map((e) => {
                const cats = eventCategories(e);
                const isErr = cats.has('errors');
                const sel = selectedSeq === e.sequence_number;
                const future = cursorSeq != null && e.sequence_number > cursorSeq;
                return (
                  <li key={e.sequence_number} data-seq={e.sequence_number}>
                    <button type="button" onClick={() => onSelectEvent(e)} aria-pressed={sel} data-testid={`row-event-${e.sequence_number}`}
                      className={cn('flex w-full gap-3 px-3 py-2 text-left transition-colors hover:bg-muted/60', sel && 'bg-accent/50', future && 'opacity-35')}>
                      <span className="w-10 shrink-0 pt-0.5 text-right font-mono text-[10px] text-muted-foreground">#{e.sequence_number}</span>
                      <span className={cn('mt-1.5 h-2 w-2 shrink-0 rounded-full', isErr ? 'bg-destructive' : cats.has('retries') ? 'bg-warn' : cats.has('recovery') ? 'bg-[hsl(var(--chart-4))]' : 'bg-primary/60')} aria-hidden />
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-baseline gap-x-2">
                          <span className="font-mono text-[11px]">{e.event_type}</span>
                          {e.step_key && <span className="text-[11px] text-muted-foreground">{humanizeKey(e.step_key)}{e.attempt_number != null ? ` · attempt ${e.attempt_number}` : ''}</span>}
                        </span>
                        <span className="block text-xs text-muted-foreground">{e.description}</span>
                        <span className="mt-0.5 flex flex-wrap gap-x-2 font-mono text-[10px] text-muted-foreground/80">
                          <span>{new Date(e.created_at).toLocaleTimeString()}</span>
                          <span>{statusLabel(e.workflow_status)}</span>
                          {e.duration_ms != null && <span>{fmtMs(e.duration_ms)}</span>}
                          {e.metadata?.error_code && <span className="text-destructive">{e.metadata.error_code}</span>}
                          {e.metadata?.delay_seconds != null && <span>retry in {e.metadata.delay_seconds}s</span>}
                          {e.schema_version === 1 && <span>schema v1</span>}
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          )}
        </div>
        {!atBottom && visible.length > 0 && (
          <button type="button" onClick={jump} className="absolute bottom-3 right-3 inline-flex items-center gap-1 rounded-full border bg-card px-2.5 py-1 text-xs shadow-md" data-testid="button-jump-latest">
            <ArrowDown className="h-3 w-3" /> Jump to latest
          </button>
        )}
      </div>
    </div>
  );
}
