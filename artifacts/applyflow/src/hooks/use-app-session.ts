import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  getGetSessionQueryKey,
  useDeleteSession,
  useGetSession,
  useUpdateSession,
  type Session,
} from '@workspace/api-client-react';

/** One shared, cached session query. Every consumer reuses the same cache entry, so bootstrap runs once. */
export function useAppSession() {
  return useGetSession({
    query: {
      queryKey: getGetSessionQueryKey(),
      staleTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  });
}

export function useSavePreferences(session: Session | undefined) {
  const qc = useQueryClient();
  return useUpdateSession({
    request: { headers: session ? { 'X-CSRF-Token': session.csrf_token } : {} },
    mutation: {
      onSuccess: (updated) => {
        qc.setQueryData(getGetSessionQueryKey(), updated);
      },
    },
  });
}

export function useEndSession(session: Session | undefined) {
  const qc = useQueryClient();
  return useDeleteSession({
    request: { headers: session ? { 'X-CSRF-Token': session.csrf_token } : {} },
    mutation: {
      onSuccess: async () => {
        // Clear every user-scoped entry, then re-establish a fresh anonymous session.
        await qc.cancelQueries();
        qc.removeQueries({ predicate: (q) => q.queryKey[0] !== getGetSessionQueryKey()[0] && String(q.queryKey[0]).includes('/session') });
        await qc.resetQueries({ queryKey: getGetSessionQueryKey() });
      },
    },
  });
}

export type ThemePref = 'light' | 'dark' | 'system';

export function applyTheme(theme: ThemePref) {
  const dark =
    theme === 'dark' ||
    (theme === 'system' && typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark', dark);
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
}

/** Applies the saved theme globally and follows OS changes when set to system. */
export function useThemeSync(theme: ThemePref | undefined) {
  useEffect(() => {
    const t = theme ?? 'system';
    applyTheme(t);
    if (t !== 'system') return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const fn = () => applyTheme('system');
    mq.addEventListener('change', fn);
    return () => mq.removeEventListener('change', fn);
  }, [theme]);
}
