import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Monitor, Moon, Sun, Trash2 } from 'lucide-react';
import type { SessionTheme } from '@workspace/api-client-react';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { useToast } from '@/hooks/use-toast';
import { usePageMeta } from '@/hooks/use-page-meta';
import { applyTheme, useAppSession, useEndSession, useSavePreferences } from '@/hooks/use-app-session';
import { ErrorNotice, Kv, PageHeader, Panel } from '@/components/af/primitives';
import { cn } from '@/lib/utils';

const THEMES: { v: SessionTheme; label: string; Icon: typeof Sun }[] = [
  { v: 'light', label: 'Light', Icon: Sun },
  { v: 'dark', label: 'Dark', Icon: Moon },
  { v: 'system', label: 'System', Icon: Monitor },
];

function fmt(d: string) {
  const t = new Date(d);
  return isNaN(t.getTime()) ? d : t.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export default function SettingsPage() {
  usePageMeta('Settings', 'Manage your anonymous ApplyFlow AI workspace: name, theme, and session deletion.');
  const session = useAppSession();
  const s = session.data;
  const save = useSavePreferences(s);
  const end = useEndSession(s);
  const { toast } = useToast();
  const [name, setName] = useState('');
  const [theme, setTheme] = useState<SessionTheme>('system');
  const [initFor, setInitFor] = useState<string | null>(null);

  useEffect(() => {
    if (s && initFor !== s.id) {
      setInitFor(s.id);
      setName(s.workspace_name);
      setTheme(s.theme);
    }
  }, [s, initFor]);

  const savedThemeRef = useRef<SessionTheme | undefined>(s?.theme);
  savedThemeRef.current = s?.theme;
  useEffect(() => () => { if (savedThemeRef.current) applyTheme(savedThemeRef.current); }, []);

  const trimmed = name.trim();
  const nameError = trimmed.length === 0 ? 'Workspace name is required.' : trimmed.length > 80 ? 'Use 80 characters or fewer.' : null;
  const dirty = !!s && (trimmed !== s.workspace_name || theme !== s.theme);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!s || nameError || !dirty) return;
    save.mutate(
      { data: { workspace_name: trimmed, theme } },
      { onSuccess: () => toast({ title: 'Preferences saved', description: 'Stored on the server for this session.' }) },
    );
  };

  const pickTheme = (t: SessionTheme) => {
    setTheme(t);
    applyTheme(t); // preview immediately; persisted on save
  };

  const revert = () => {
    if (!s) return;
    setName(s.workspace_name);
    setTheme(s.theme);
    applyTheme(s.theme);
  };

  const onDelete = () => {
    end.mutate(undefined, {
      onSuccess: () => { setInitFor(null); toast({ title: 'Session deleted', description: 'A fresh anonymous session has been started.' }); },
    });
  };

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Platform" title="Settings" description="Preferences are stored server-side for your anonymous session. Only the workspace name and theme are saved." />

      {session.isError && <ErrorNotice error={session.error} title="Could not load your session" onRetry={() => session.refetch()} retrying={session.isFetching} />}

      <div className="rise grid gap-5 lg:grid-cols-[1.3fr_1fr]" style={{ animationDelay: '60ms' }}>
        <Panel title="Workspace">
          {session.isLoading ? (
            <div className="space-y-4"><div className="h-9 animate-pulse rounded bg-muted" /><div className="h-16 animate-pulse rounded bg-muted" /></div>
          ) : (
            <form onSubmit={onSubmit} className="space-y-6" noValidate>
              <div>
                <label htmlFor="workspace-name" className="text-sm font-medium">Workspace name</label>
                <input
                  id="workspace-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  maxLength={100}
                  disabled={!s}
                  aria-invalid={!!nameError}
                  aria-describedby="workspace-name-hint"
                  data-testid="input-workspace-name"
                  className={cn('mt-1.5 h-9 w-full rounded-md border bg-background px-3 text-sm outline-none transition-[border-color,box-shadow] focus:border-ring focus:ring-2 focus:ring-ring/20', nameError && 'border-destructive')}
                />
                <p id="workspace-name-hint" className={cn('mt-1.5 text-xs', nameError ? 'text-destructive' : 'text-muted-foreground')}>
                  {nameError ?? `${trimmed.length}/80 characters`}
                </p>
              </div>
              <fieldset>
                <legend className="text-sm font-medium">Theme</legend>
                <div className="mt-1.5 inline-flex rounded-md border bg-muted/50 p-0.5" role="radiogroup">
                  {THEMES.map(({ v, label, Icon }) => (
                    <button
                      key={v}
                      type="button"
                      role="radio"
                      aria-checked={theme === v}
                      onClick={() => pickTheme(v)}
                      data-testid={`button-theme-${v}`}
                      className={cn('inline-flex h-8 items-center gap-1.5 rounded-[5px] px-3 text-sm transition-colors', theme === v ? 'bg-card font-medium text-foreground shadow-xs' : 'text-muted-foreground hover:text-foreground')}
                    >
                      <Icon className="h-3.5 w-3.5" /> {label}
                    </button>
                  ))}
                </div>
              </fieldset>
              {save.isError && <ErrorNotice error={save.error} title="Could not save preferences" />}
              <div className="flex items-center gap-2 border-t pt-4">
                <button type="submit" disabled={!dirty || !!nameError || save.isPending} data-testid="button-save-preferences" className="inline-flex h-9 items-center rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50">
                  {save.isPending ? 'Saving' : 'Save changes'}
                </button>
                {dirty && <button type="button" onClick={revert} data-testid="button-revert" className="h-9 rounded-md px-3 text-sm text-muted-foreground hover:text-foreground">Revert</button>}
              </div>
            </form>
          )}
        </Panel>

        <div className="space-y-5">
          <Panel title="Session">
            {s ? (
              <dl data-testid="panel-session">
                <Kv k="ID" v={<span title={s.id}>{s.id.slice(0, 8)}...</span>} />
                <Kv k="Created" v={fmt(s.created_at)} mono={false} />
                <Kv k="Expires" v={fmt(s.expires_at)} mono={false} />
              </dl>
            ) : <div className="h-24 animate-pulse rounded bg-muted" />}
            {s?.limitations && (
              <p className="mt-3 rounded-md border border-[hsl(var(--warn)/0.3)] bg-[hsl(var(--warn)/0.06)] p-3 text-xs leading-relaxed text-foreground/80" data-testid="text-session-limitations">
                {s.limitations}
              </p>
            )}
          </Panel>

          <Panel title="Delete session" className="border-destructive/25">
            <p className="text-sm text-muted-foreground">Permanently removes this session, its preferences, workflow runs, checkpoints and execution history. Active workers lose access and stop cooperatively. A new anonymous session starts immediately. This cannot be undone.</p>
            {end.isError && <div className="mt-3"><ErrorNotice error={end.error} title="Could not delete session" /></div>}
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <button type="button" disabled={!s || end.isPending} data-testid="button-delete-session" className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-md border border-destructive/40 px-3 text-sm font-medium text-destructive transition-colors hover:bg-destructive/10 disabled:opacity-50">
                  <Trash2 className="h-3.5 w-3.5" /> {end.isPending ? 'Deleting' : 'Delete session'}
                </button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete this session?</AlertDialogTitle>
                  <AlertDialogDescription>
                    Workspace "{s?.workspace_name}", its preferences and all workflow runs, checkpoints and history will be permanently removed. Active executions will lose ownership. You will continue with a fresh anonymous session.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel data-testid="button-cancel-delete">Cancel</AlertDialogCancel>
                  <AlertDialogAction onClick={onDelete} data-testid="button-confirm-delete" className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Delete session</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </Panel>
        </div>
      </div>
    </div>
  );
}
