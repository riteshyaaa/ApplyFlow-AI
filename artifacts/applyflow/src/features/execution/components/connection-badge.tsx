import { CloudOff, Lock, Radio, RefreshCw, Repeat, Square, WifiOff } from 'lucide-react';
import type { ConnectionStatus } from '../use-run-observability';
import { cn } from '@/lib/utils';

const META: Record<ConnectionStatus, { label: string; tone: string; detail: string }> = {
  connecting: { label: 'Connecting', tone: 'text-muted-foreground', detail: 'Loading the snapshot and opening the event stream.' },
  live: { label: 'Live', tone: 'text-ok', detail: 'Receiving persisted events over the stream.' },
  reconnecting: { label: 'Reconnecting', tone: 'text-warn', detail: 'Stream dropped. Missed events are recovered from the server on reconnect.' },
  polling: { label: 'Polling fallback', tone: 'text-warn', detail: 'Stream unavailable. Refreshing snapshot and missed events every 5 s; stream restoration is retried periodically.' },
  offline: { label: 'Offline', tone: 'text-destructive', detail: 'Your browser is offline. Showing last-known state; the workflow keeps running on the server.' },
  closed: { label: 'Stream closed', tone: 'text-muted-foreground', detail: 'Run reached a final state. All persisted events were delivered.' },
  revoked: { label: 'Access ended', tone: 'text-destructive', detail: 'This session no longer has access to the run. Private state was cleared.' },
  error: { label: 'Unavailable', tone: 'text-destructive', detail: 'Could not load the run snapshot.' },
};

function Icon({ s }: { s: ConnectionStatus }) {
  const c = 'h-3.5 w-3.5';
  if (s === 'live') return <span className="relative inline-flex h-2 w-2" aria-hidden><span className="ping-soft absolute inset-0 rounded-full bg-ok" /><span className="relative h-2 w-2 rounded-full bg-ok" /></span>;
  if (s === 'polling') return <Repeat className={c} aria-hidden />;
  if (s === 'offline') return <WifiOff className={c} aria-hidden />;
  if (s === 'closed') return <Square className={c} aria-hidden />;
  if (s === 'revoked') return <Lock className={c} aria-hidden />;
  if (s === 'error') return <CloudOff className={c} aria-hidden />;
  if (s === 'reconnecting' || s === 'connecting') return <RefreshCw className={cn(c, 'animate-spin')} aria-hidden />;
  return <Radio className={c} aria-hidden />;
}

export function ConnectionBadge({ status, lastSyncAt, onReconnect, onPolling, disabled }: {
  status: ConnectionStatus; lastSyncAt: number | null; onReconnect: () => void; onPolling: () => void; disabled?: boolean;
}) {
  const m = META[status];
  const canReconnect = status !== 'live' && status !== 'closed' && status !== 'revoked' && status !== 'connecting';
  const canPoll = status === 'live' || status === 'reconnecting';
  return (
    <div className="flex flex-wrap items-center gap-2" data-testid="connection-control">
      <span title={m.detail} className={cn('inline-flex h-8 items-center gap-2 rounded-md border bg-card px-2.5 font-mono text-[11px]', m.tone)} data-testid="status-connection" data-status={status}>
        <Icon s={status} /> {m.label}
      </span>
      {lastSyncAt != null && <span className="hidden font-mono text-[10px] text-muted-foreground sm:inline">synced {new Date(lastSyncAt).toLocaleTimeString()}</span>}
      {canReconnect && (
        <button type="button" onClick={onReconnect} disabled={disabled} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-2.5 text-xs font-medium hover:bg-muted disabled:opacity-50" data-testid="button-reconnect">
          <RefreshCw className="h-3.5 w-3.5" /> {status === 'polling' ? 'Restore live stream' : 'Reconnect now'}
        </button>
      )}
      {canPoll && (
        <button type="button" onClick={onPolling} disabled={disabled} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-2.5 text-xs text-muted-foreground hover:bg-muted disabled:opacity-50" data-testid="button-use-polling">
          <Repeat className="h-3.5 w-3.5" /> Use polling
        </button>
      )}
    </div>
  );
}

export function connectionDetail(s: ConnectionStatus): string { return META[s].detail; }
