import { Ban, Check, CircleDashed, Clock, Hourglass, Loader2, PauseCircle, RotateCw, X } from 'lucide-react';
import { normStatus, statusLabel } from '@/lib/analysis';
import { cn } from '@/lib/utils';

export function StatusGlyph({ status, className, still = false }: { status: string | null | undefined; className?: string; still?: boolean }) {
  const s = normStatus(status);
  const c = cn('h-3.5 w-3.5 shrink-0', className);
  if (s === 'SUCCEEDED' || s === 'COMPLETED') return <Check className={cn(c, 'text-ok')} aria-hidden />;
  if (s === 'FAILED') return <X className={cn(c, 'text-destructive')} aria-hidden />;
  if (s === 'CANCELED') return <Ban className={cn(c, 'text-muted-foreground')} aria-hidden />;
  if (s === 'RUNNING') return <Loader2 className={cn(c, 'text-primary', !still && 'animate-spin')} aria-hidden />;
  if (s === 'RETRYING') return <RotateCw className={cn(c, 'text-warn')} aria-hidden />;
  if (s === 'WAITING_FOR_INPUT') return <PauseCircle className={cn(c, 'text-warn')} aria-hidden />;
  if (s === 'QUEUED') return <Clock className={cn(c, 'text-muted-foreground')} aria-hidden />;
  if (s === 'INTERRUPTED') return <Hourglass className={cn(c, 'text-warn')} aria-hidden />;
  return <CircleDashed className={cn(c, 'text-muted-foreground/70')} aria-hidden />;
}

export function StatusText({ status, className }: { status: string | null | undefined; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1.5', className)}>
      <StatusGlyph status={status} still />
      <span>{statusLabel(status)}</span>
    </span>
  );
}

export function statusRing(status: string | null | undefined): string {
  const s = normStatus(status);
  if (s === 'SUCCEEDED' || s === 'COMPLETED') return 'border-[hsl(var(--ok)/0.45)]';
  if (s === 'FAILED') return 'border-destructive/60';
  if (s === 'RUNNING') return 'border-primary/70';
  if (s === 'RETRYING' || s === 'WAITING_FOR_INPUT' || s === 'INTERRUPTED') return 'border-[hsl(var(--warn)/0.6)]';
  return 'border-border';
}
