import type { ReactNode } from 'react';
import { AlertTriangle, RotateCw } from 'lucide-react';
import { cn } from '@/lib/utils';
import { describeError, type Health } from '@/lib/errors';

export function PageHeader({ eyebrow, title, description, actions }: { eyebrow?: string; title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="rise flex flex-col gap-4 border-b pb-6 lg:flex-row lg:items-end lg:justify-between">
      <div className="max-w-2xl">
        {eyebrow && <p className="mb-2 font-mono text-[11px] uppercase tracking-[0.14em] text-muted-foreground">{eyebrow}</p>}
        <h1 className="text-2xl font-semibold tracking-tight md:text-[28px]" data-testid="text-page-title">{title}</h1>
        {description && <p className="mt-2 text-[15px] leading-relaxed text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 gap-2">{actions}</div>}
    </header>
  );
}

const dotColor: Record<Health, string> = {
  ok: 'bg-ok',
  degraded: 'bg-warn',
  down: 'bg-destructive',
  unknown: 'bg-muted-foreground/50',
};

export function StatusDot({ health, pulse = false, className }: { health: Health; pulse?: boolean; className?: string }) {
  return (
    <span className={cn('relative inline-flex h-2 w-2 shrink-0', className)} aria-hidden>
      {pulse && health === 'ok' && <span className={cn('ping-soft absolute inset-0 rounded-full', dotColor[health])} />}
      <span className={cn('relative inline-flex h-2 w-2 rounded-full', dotColor[health])} />
    </span>
  );
}

export function Tag({ children, tone = 'neutral', className }: { children: ReactNode; tone?: 'neutral' | 'primary' | 'planned' | 'ok' | 'down'; className?: string }) {
  const tones = {
    neutral: 'border-border bg-muted text-muted-foreground',
    primary: 'border-primary/25 bg-accent text-accent-foreground',
    planned: 'border-[hsl(var(--planned)/0.3)] bg-[hsl(var(--planned)/0.08)] text-planned',
    ok: 'border-[hsl(var(--ok)/0.3)] bg-[hsl(var(--ok)/0.08)] text-ok',
    down: 'border-destructive/30 bg-destructive/10 text-destructive',
  };
  return (
    <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap rounded-[5px] border px-1.5 py-0.5 font-mono text-[11px] leading-none', tones[tone], className)}>
      {children}
    </span>
  );
}

export function Panel({ title, meta, children, className, bodyClassName }: { title?: ReactNode; meta?: ReactNode; children: ReactNode; className?: string; bodyClassName?: string }) {
  return (
    <section className={cn('rounded-lg border bg-card shadow-xs', className)}>
      {(title || meta) && (
        <div className="flex items-center justify-between gap-3 border-b px-4 py-2.5">
          <h2 className="text-[13px] font-medium">{title}</h2>
          {meta && <div className="text-xs text-muted-foreground">{meta}</div>}
        </div>
      )}
      <div className={cn('p-4', bodyClassName)}>{children}</div>
    </section>
  );
}

export function ErrorNotice({ error, title, onRetry, retrying }: { error: unknown; title?: string; onRetry?: () => void; retrying?: boolean }) {
  const d = describeError(error, title);
  return (
    <div role="alert" className="flex gap-3 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm" data-testid="status-error">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-destructive">{d.title}</p>
        <p className="mt-0.5 text-muted-foreground">{d.message}</p>
        {(d.code || d.requestId || d.status) && (
          <p className="mt-1.5 break-all font-mono text-[11px] text-muted-foreground">
            {d.status ? `HTTP ${d.status}` : ''}{d.code ? ` · ${d.code}` : ''}{d.requestId ? ` · request ${d.requestId}` : ''}
          </p>
        )}
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          disabled={retrying}
          data-testid="button-retry"
          className="inline-flex h-7 items-center gap-1.5 self-start rounded-md border bg-card px-2 text-xs font-medium transition-colors hover:bg-muted disabled:opacity-60"
        >
          <RotateCw className={cn('h-3 w-3', retrying && 'animate-spin')} /> Retry
        </button>
      )}
    </div>
  );
}

export function Kv({ k, v, mono = true }: { k: string; v: ReactNode; mono?: boolean }) {
  return (
    <div className="flex min-w-0 items-baseline justify-between gap-4 py-2 text-sm [&+&]:border-t">
      <dt className="min-w-0 break-words text-muted-foreground">{k}</dt>
      <dd className={cn('max-w-full min-w-0 flex-1 whitespace-normal break-words text-right', mono && 'font-mono text-[13px]')}>{v}</dd>
    </div>
  );
}
