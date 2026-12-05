import { ChevronLeft, ChevronRight, History, Pause, Play, RotateCcw, X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { REPLAY_SPEEDS } from '../use-replay';
import { IDLE_CAP_MS } from '../replay';

export function ReplayBar({ index, total, playing, speed, compressedGaps, limited, onPlay, onPause, onRestart, onPrev, onNext, onSeek, onSpeed, onExit }: {
  index: number; total: number; playing: boolean; speed: number; compressedGaps: number; limited: boolean;
  onPlay: () => void; onPause: () => void; onRestart: () => void; onPrev: () => void; onNext: () => void; onSeek: (i: number) => void; onSpeed: (s: number) => void; onExit: () => void;
}) {
  const btn = 'inline-flex h-8 w-8 items-center justify-center rounded-md border bg-card hover:bg-muted disabled:opacity-40';
  return (
    <div className="rise rounded-lg border-2 border-dashed border-[hsl(var(--planned)/0.5)] bg-[hsl(var(--planned)/0.06)] p-3" data-testid="panel-replay">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="inline-flex items-center gap-2 text-sm font-semibold text-planned" data-testid="text-replay-banner">
          <History className="h-4 w-4" /> Historical replay — not live execution
        </p>
        <button type="button" onClick={onExit} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-2.5 text-xs" data-testid="button-exit-replay"><X className="h-3.5 w-3.5" /> Exit replay</button>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" className={btn} onClick={onRestart} aria-label="Restart replay" data-testid="button-replay-restart"><RotateCcw className="h-3.5 w-3.5" /></button>
        <button type="button" className={btn} onClick={onPrev} disabled={index === 0} aria-label="Previous event" data-testid="button-replay-prev"><ChevronLeft className="h-4 w-4" /></button>
        {playing
          ? <button type="button" className={cn(btn, 'w-auto px-3 gap-1.5 text-xs')} onClick={onPause} data-testid="button-replay-pause"><Pause className="h-3.5 w-3.5" /> Pause</button>
          : <button type="button" className={cn(btn, 'w-auto gap-1.5 bg-primary px-3 text-xs text-primary-foreground hover:bg-primary/90')} onClick={onPlay} disabled={total === 0} data-testid="button-replay-play"><Play className="h-3.5 w-3.5" /> {index >= total && total > 0 ? 'Play again' : 'Play'}</button>}
        <button type="button" className={btn} onClick={onNext} disabled={index >= total} aria-label="Next event" data-testid="button-replay-next"><ChevronRight className="h-4 w-4" /></button>
        <div className="flex rounded-md border bg-card p-0.5" role="radiogroup" aria-label="Replay speed">
          {REPLAY_SPEEDS.map((s) => (
            <button key={s} type="button" role="radio" aria-checked={speed === s} onClick={() => onSpeed(s)} data-testid={`button-speed-${s}`}
              className={cn('rounded px-2 py-1 font-mono text-[11px]', speed === s ? 'bg-accent text-accent-foreground' : 'text-muted-foreground')}>{s}x</button>
          ))}
        </div>
        <span className="font-mono text-xs" data-testid="text-replay-progress">event {index} of {total}</span>
      </div>
      <input type="range" min={0} max={total} value={index} onChange={(e) => onSeek(Number(e.target.value))} aria-label="Replay position" className="mt-3 w-full accent-[hsl(var(--primary))]" data-testid="input-replay-seek" />
      <p className="mt-1 text-[11px] text-muted-foreground">
        Idle gaps longer than {IDLE_CAP_MS / 1000} s are compressed{compressedGaps ? ` (${compressedGaps} compressed so far)` : ''}. Replay reads stored events only; nothing is executed. Live controls are disabled.
        {limited && <span className="text-warn"> Limited replay: some events use schema v1 and omit step or attempt detail.</span>}
      </p>
    </div>
  );
}
