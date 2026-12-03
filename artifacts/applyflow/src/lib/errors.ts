export interface DescribedError {
  title: string;
  message: string;
  status?: number;
  code?: string;
  requestId?: string;
}

function isObj(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null;
}

export function describeError(err: unknown, fallbackTitle = 'Request failed'): DescribedError {
  if (!isObj(err)) {
    return { title: fallbackTitle, message: typeof err === 'string' && err ? err : 'An unexpected error occurred.' };
  }
  const status = typeof err.status === 'number' ? err.status : undefined;
  const data = err.data;
  if (isObj(data) && isObj(data.error)) {
    const e = data.error;
    return {
      title: fallbackTitle,
      message: typeof e.message === 'string' ? e.message : 'The server returned an error.',
      status,
      code: typeof e.code === 'string' ? e.code : undefined,
      requestId: typeof e.request_id === 'string' ? e.request_id : undefined,
    };
  }
  if (status === undefined && err instanceof TypeError) {
    return { title: 'Network unreachable', message: 'Could not reach the API. Check your connection or try again shortly.' };
  }
  if (status !== undefined && status >= 500) {
    return { title: fallbackTitle, message: `The server responded with HTTP ${status}.`, status };
  }
  const message = typeof err.message === 'string' && err.message ? err.message : 'An unexpected error occurred.';
  return { title: fallbackTitle, message, status };
}

export type Health = 'ok' | 'degraded' | 'down' | 'unknown';

export function classifyStatus(value: string | undefined | null): Health {
  if (!value) return 'unknown';
  const v = value.toLowerCase();
  if (['ok', 'ready', 'healthy', 'up', 'connected', 'current', 'available'].includes(v)) return 'ok';
  if (['degraded', 'pending', 'migrating', 'stale', 'outdated'].includes(v)) return 'degraded';
  if (['error', 'down', 'unavailable', 'not_ready', 'disconnected', 'failed', 'missing'].includes(v)) return 'down';
  return 'unknown';
}
