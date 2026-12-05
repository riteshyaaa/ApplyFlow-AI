import type { ExecutionTiming, ObservedStep, StepDefinitionView } from '@workspace/api-client-react';
import { humanizeKey } from '@/lib/analysis';
import { fmtMs } from '../format';

export function PerformancePanel({ timing, steps, definition, wallEstimateMs, terminal }: {
  timing: ExecutionTiming; steps: ObservedStep[]; definition: StepDefinitionView[]; wallEstimateMs: number | null; terminal: boolean;
}) {
  const max = Math.max(1, ...steps.map((s) => s.duration_ms ?? 0));
  const title = (k: string) => definition.find((d) => d.step_key === k)?.title ?? humanizeKey(k);
  const rows: [string, number | null, string][] = [
    ['Recorded attempt time', timing.active_attempt_ms, 'Sum of measured attempt durations excluding interrupted wall time'],
    ['Initial queue', timing.initial_queue_ms, 'Created until first pickup'],
    ['Retry wait', timing.retry_wait_ms, 'Scheduled backoff between attempts'],
    ['Waiting for your input', timing.user_input_wait_ms, 'Paused for manual job description'],
    ['Interrupted elapsed time', timing.interrupted_elapsed_ms > 0 ? timing.interrupted_elapsed_ms : null, 'Wall time before worker recovery; may include downtime and is not active processing'],
  ];
  return (
    <div className="space-y-4" data-testid="panel-performance">
      <div>
        <p className="text-xs text-muted-foreground">{terminal ? 'Wall clock (actual)' : 'Wall clock'}</p>
        <p className="font-mono text-2xl font-medium tracking-tight" data-testid="text-wall-clock">
          {terminal ? fmtMs(timing.wall_clock_ms) : fmtMs(wallEstimateMs ?? timing.wall_clock_ms)}
        </p>
        {!terminal && <p className="text-[11px] text-warn">Estimate: server time at snapshot plus local elapsed time. Backend values below are measured.</p>}
      </div>
      <dl className="space-y-1.5">
        {rows.map(([k, v, hint]) => (
          <div key={k} className="flex items-baseline justify-between gap-3 text-sm" title={hint}>
            <dt className="text-muted-foreground">{k}</dt><dd className="font-mono text-[13px]">{fmtMs(v)}</dd>
          </div>
        ))}
        <div className="flex items-baseline justify-between gap-3 border-t pt-1.5 text-sm">
          <dt className="text-muted-foreground">Slowest step</dt><dd className="truncate text-[13px]">{timing.slowest_step_key ? title(timing.slowest_step_key) : 'unavailable'}</dd>
        </div>
      </dl>
      {timing.unmeasured_attempt_count > 0 && (
        <p className="text-xs text-muted-foreground" data-testid="text-unmeasured-attempts">
          {timing.unmeasured_attempt_count} attempt{timing.unmeasured_attempt_count === 1 ? '' : 's'} have no recorded duration yet.
        </p>
      )}
      {steps.length > 0 && (
        <div>
          <p className="mb-1.5 text-xs text-muted-foreground">Measured step durations</p>
          <ul className="space-y-1.5">
            {[...steps].sort((a, b) => a.step_order - b.step_order).map((s) => (
              <li key={s.id} className="text-xs">
                <div className="flex justify-between gap-2"><span className="truncate">{title(s.step_key)}</span><span className="font-mono text-muted-foreground">{fmtMs(s.duration_ms)}</span></div>
                <div className="mt-0.5 h-1 rounded-full bg-muted">
                  {s.duration_ms != null && <div className="h-1 origin-left rounded-full bg-primary/70" style={{ transform: `scaleX(${s.duration_ms / max})` }} />}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
