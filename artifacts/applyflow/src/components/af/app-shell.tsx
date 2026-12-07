import { useEffect, useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  Activity, BookOpenText, FlaskConical, History, LayoutGrid, Menu, PanelLeftClose, PanelLeftOpen,
  Plus, Settings, Briefcase,
} from 'lucide-react';
import { getGetReadinessQueryKey, useGetReadiness } from '@workspace/api-client-react';
import { Sheet, SheetContent, SheetTitle } from '@/components/ui/sheet';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';
import { NAV_ITEMS, availabilityLabel, isAvailable, type NavItem, type NavKey } from '@/lib/navigation';
import { classifyStatus } from '@/lib/errors';
import { useAppSession, useThemeSync } from '@/hooks/use-app-session';
import { Logo } from './logo';
import { StatusDot } from './primitives';

const ICONS: Record<NavKey, typeof Activity> = {
  overview: LayoutGrid,
  'new-analysis': Plus,
  applications: Briefcase,
  history: History,
  'reliability-lab': FlaskConical,
  'how-it-works': BookOpenText,
  system: Activity,
  settings: Settings,
};

function NavRow({ item, collapsed, onNavigate }: { item: NavItem; collapsed: boolean; onNavigate?: () => void }) {
  const Icon = ICONS[item.key];
  const available = isAvailable(item);
  const link = (
    <NavLink
      to={item.path}
      end={item.path === '/'}
      onClick={onNavigate}
      data-testid={`link-nav-${item.key}`}
      className={({ isActive }) =>
        cn(
          'group relative flex h-8 items-center gap-2.5 rounded-md px-2 text-[13px] transition-colors',
          isActive
            ? 'bg-sidebar-accent font-medium text-sidebar-accent-foreground'
            : 'text-sidebar-foreground/80 hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
          collapsed && 'justify-center px-0',
        )
      }
    >
      {({ isActive }) => (
        <>
          {isActive && <span className="absolute -left-2 top-1.5 bottom-1.5 w-[2px] rounded-full bg-sidebar-primary" aria-hidden />}
          <Icon className={cn('h-4 w-4 shrink-0 transition-transform group-hover:scale-[1.06]', isActive ? 'text-sidebar-primary' : 'opacity-70')} />
          {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
          {!collapsed && !available && (
            <span className="font-mono text-[10px] text-muted-foreground/80">P{item.availableInPhase}</span>
          )}
        </>
      )}
    </NavLink>
  );
  if (!collapsed) return link;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right" className="text-xs">
        {item.label} <span className="ml-1 text-muted-foreground">{availabilityLabel(item)}</span>
      </TooltipContent>
    </Tooltip>
  );
}

function SidebarBody({ collapsed, onNavigate, onToggle }: { collapsed: boolean; onNavigate?: () => void; onToggle?: () => void }) {
  const session = useAppSession();
  const ready = useGetReadiness({ query: { queryKey: getGetReadinessQueryKey(), staleTime: 30_000, retry: 1 } });
  const health = ready.isError ? 'down' : classifyStatus(ready.data?.status);
  const groups: { id: NavItem['group']; label: string }[] = [
    { id: 'workspace', label: 'Workspace' },
    { id: 'platform', label: 'Platform' },
  ];
  return (
    <div className="flex h-full flex-col">
      <div className={cn('flex h-14 items-center gap-2.5 border-b border-sidebar-border px-4', collapsed && 'justify-center px-0')}>
        <Logo className="h-6 w-6 shrink-0" />
        {!collapsed && (
          <div className="min-w-0 leading-tight">
            <p className="text-[14px] font-semibold tracking-tight">ApplyFlow AI</p>
            <p className="truncate font-mono text-[10px] text-muted-foreground">Phase 6 · Reliability Lab</p>
          </div>
        )}
      </div>
      <nav className={cn('flex-1 space-y-5 overflow-y-auto py-4', collapsed ? 'px-2' : 'px-3')} aria-label="Primary">
        {groups.map((g) => (
          <div key={g.id}>
            {!collapsed && <p className="mb-1.5 px-2 font-mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground/80">{g.label}</p>}
            <div className="space-y-0.5">
              {NAV_ITEMS.filter((i) => i.group === g.id).map((i) => (
                <NavRow key={i.key} item={i} collapsed={collapsed} onNavigate={onNavigate} />
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className={cn('border-t border-sidebar-border p-3', collapsed && 'px-2')}>
        <NavLink
          to="/system"
          onClick={onNavigate}
          data-testid="link-sidebar-status"
          className={cn('flex items-center gap-2 rounded-md px-2 py-1.5 text-xs text-muted-foreground transition-colors hover:bg-sidebar-accent/60', collapsed && 'justify-center px-0')}
          title="Backend readiness"
        >
          <StatusDot health={ready.isLoading ? 'unknown' : health} pulse />
          {!collapsed && (
            <span className="truncate" data-testid="text-sidebar-readiness">
              {ready.isLoading ? 'Checking backend' : ready.isError ? 'Backend unreachable' : health === 'ok' ? 'Backend ready' : `Backend ${ready.data?.status ?? 'unknown'}`}
            </span>
          )}
        </NavLink>
        {!collapsed && (
          <p className="truncate px-2 pt-1 text-xs" data-testid="text-sidebar-workspace">
            <span className="text-muted-foreground">Workspace </span>
            {session.data?.workspace_name ?? (session.isLoading ? '...' : 'No session')}
          </p>
        )}
        {onToggle && (
          <button
            type="button"
            onClick={onToggle}
            data-testid="button-toggle-sidebar"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className={cn('mt-2 flex h-8 w-full items-center gap-2 rounded-md px-2 text-xs text-muted-foreground transition-colors hover:bg-sidebar-accent/60 hover:text-foreground', collapsed && 'justify-center px-0')}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <><PanelLeftClose className="h-4 w-4" /> Collapse</>}
          </button>
        )}
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('af.sidebar') === 'collapsed');
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const session = useAppSession();
  useThemeSync(session.data?.theme);

  useEffect(() => {
    localStorage.setItem('af.sidebar', collapsed ? 'collapsed' : 'expanded');
  }, [collapsed]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  return (
    <div className="flex min-h-[100dvh] bg-background">
      <aside
        className={cn(
          'sticky top-0 hidden h-[100dvh] shrink-0 border-r border-sidebar-border bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-out md:block',
          collapsed ? 'w-[60px]' : 'w-[232px]',
        )}
      >
        <SidebarBody collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b bg-background/95 px-4 backdrop-blur-sm md:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
            data-testid="button-open-nav"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border bg-card"
          >
            <Menu className="h-4 w-4" />
          </button>
          <Logo className="h-5 w-5" />
          <span className="text-sm font-semibold">ApplyFlow AI</span>
        </div>
        <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
          <SheetContent side="left" className="w-[260px] bg-sidebar p-0">
            <SheetTitle className="sr-only">Navigation</SheetTitle>
            <SidebarBody collapsed={false} onNavigate={() => setMobileOpen(false)} />
          </SheetContent>
        </Sheet>
        <main className="mx-auto w-full max-w-[1120px] flex-1 px-4 py-8 md:px-10 md:py-10">{children}</main>
      </div>
    </div>
  );
}
