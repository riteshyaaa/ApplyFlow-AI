import { statusLabel } from '@/lib/analysis';
import { cn } from '@/lib/utils';
import { fmtMs } from '../format';
import type { GraphStep } from './workflow-graph';
import { StatusGlyph } from './status-glyph';

/** Accessible equivalent of the graph: an ordered list of selectable steps. */
export function StepList({ steps, selectedKey, currentKey, onSelect }: {
  steps: GraphStep[]; selectedKey: string | null; currentKey: string | null; onSelect: (k: string) => void;
}) {
  return (
    <ol className="divide-y" aria-label="Workflow steps" data-testid="list-steps">
      {steps.map((s, i) => {
        const sel = s.key === selectedKey;
        return (
          <li key={s.key}>
            <button
              type="button"
              onClick={() => onSelect(s.key)}
              aria-current={sel ? 'step' : undefined}
              data-testid={`row-step-${s.key}`}
              className={cn('flex w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/60', sel && 'bg-accent/50')}
            >
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border bg-card"><StatusGlyph status={s.status} /></span>
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-center gap-x-2">
                  <span className="font-mono text-[11px] text-muted-foreground">{String(i + 1).padStart(2, '0')}</span>
                  <span className="text-sm font-medium">{s.title}</span>
                  {s.key === currentKey && <span className="font-mono text-[10px] uppercase tracking-wider text-primary">current</span>}
                </span>
                <span className="mt-0.5 block text-xs text-muted-foreground">
                  {statusLabel(s.status)}
                  {s.attempts > 0 && ` · ${s.attempts} attempt${s.attempts === 1 ? '' : 's'}`}
                  {s.durationMs != null && ` · ${fmtMs(s.durationMs)}`}
                  {s.dependencies.length > 0 && ` · after ${s.dependencies.length} step${s.dependencies.length === 1 ? '' : 's'}`}
                </span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
