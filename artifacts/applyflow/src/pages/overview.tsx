import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowRight, BriefcaseBusiness, CalendarClock, CheckCircle2, Download, FileSearch, Printer, RefreshCw, Sparkles } from 'lucide-react';
import { getGetProductivityDashboardQueryKey, useGetProductivityDashboard, type DashboardSummary } from '@workspace/api-client-react';
import { useQueryClient } from '@tanstack/react-query';
import { usePageMeta } from '@/hooks/use-page-meta';
import { useAppSession } from '@/hooks/use-app-session';
import { ErrorNotice, Panel, Tag } from '@/components/af/primitives';

function localToday() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
function downloadCsv(filename: string, rows: Array<Record<string, string | number>>) {
  const keys = rows.length ? Object.keys(rows[0]) : [];
  const csv = [keys.join(','), ...rows.map((row) => keys.map((key) => `"${String(row[key] ?? '').replace(/"/g, '""')}"`).join(','))].join('\r\n');
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url);
}
const STATUS_LABELS: Record<string, string> = { SAVED: 'Saved', PREPARING: 'Preparing', APPLIED: 'Applied', INTERVIEWING: 'Interviewing', OFFER: 'Offer', REJECTED: 'Rejected', WITHDRAWN: 'Withdrawn' };

function ChartActions({ filename, rows }: { filename: string; rows: Array<Record<string, string | number>> }) {
  return <button type="button" onClick={() => downloadCsv(filename, rows)} disabled={!rows.length} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-background px-2.5 text-xs hover:bg-muted disabled:opacity-45" aria-label={`Download ${filename} chart data as CSV`} data-testid={`download-${filename}`}><Download className="h-3.5 w-3.5" /> CSV</button>;
}
function Kpi({ label, value, detail, index }: { label: string; value: string; detail: string; index: number }) {
  return <div className="rounded-lg border bg-card px-4 py-4 shadow-xs" data-testid={`metric-${index}`}><p className="font-mono text-[10px] uppercase tracking-[0.13em] text-muted-foreground">{label}</p><p className="mt-3 font-mono text-[30px] leading-none tracking-tight">{value}</p><p className="mt-2 text-xs text-muted-foreground">{detail}</p></div>;
}
function DashboardBody({ data }: { data: DashboardSummary }) {
  const maxMonthly = Math.max(...data.monthly_opportunities.map((m) => m.count), 1);
  const statusRows = data.status_breakdown.map((s) => ({ status: STATUS_LABELS[s.status] ?? s.status, opportunities: s.count }));
  const monthRows = data.monthly_opportunities.map((m) => ({ month: m.month, opportunities: m.count }));
  return <>
    <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Productivity summary">
      <Kpi label="Opportunities analyzed" value={String(data.opportunities_analyzed)} detail={`${data.completed_analyses} completed · ${data.failed_analyses} need another look`} index={1} />
      <Kpi label="Saved opportunities" value={String(data.saved_opportunities)} detail="Tracked in this browser session" index={2} />
      <Kpi label="In interview" value={String(data.active_interviews)} detail={`${data.submitted_applications} marked applied`} index={3} />
      <Kpi label="Upcoming follow-ups" value={String(data.upcoming_follow_ups)} detail={`Average evidence coverage: ${data.average_compatibility_score == null ? 'unavailable' : `${data.average_compatibility_score.toFixed(1)} / 100`}`} index={4} />
    </section>
    <section className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
      <Panel title="Opportunity pace" meta={<ChartActions filename="monthly-opportunities.csv" rows={monthRows} />}>
        {data.monthly_opportunities.length ? <div className="space-y-3 py-1" data-testid="chart-monthly-opportunities">
          {data.monthly_opportunities.map((m) => <div key={m.month} className="grid grid-cols-[76px_1fr_34px] items-center gap-3 text-sm"><span className="font-mono text-xs text-muted-foreground">{m.month}</span><div className="h-2.5 overflow-hidden rounded-sm bg-muted"><div className="h-full rounded-sm bg-primary transition-[width]" style={{ width: `${Math.max(m.count / maxMonthly * 100, m.count ? 3 : 0)}%` }} /></div><span className="text-right font-mono text-xs">{m.count}</span></div>)}
          <p className="pt-2 text-xs text-muted-foreground">Analyses and saved opportunities by month.</p>
        </div> : <p className="py-8 text-center text-sm text-muted-foreground">Monthly activity will appear once an opportunity is analyzed.</p>}
      </Panel>
      <Panel title="Where things stand" meta={<ChartActions filename="opportunity-status.csv" rows={statusRows} />}>
        {statusRows.length ? <div className="space-y-3 py-1" data-testid="chart-status-breakdown">{statusRows.map((row) => {
          const count = row.opportunities; const total = Math.max(data.status_breakdown.reduce((sum, x) => sum + x.count, 0), 1);
          return <div key={row.status} className="grid grid-cols-[96px_1fr_26px] items-center gap-3 text-sm"><span className="truncate text-muted-foreground">{row.status}</span><div className="h-2.5 overflow-hidden rounded-sm bg-muted"><div className="h-full rounded-sm bg-[hsl(var(--chart-2))]" style={{ width: `${Math.max(count / total * 100, count ? 3 : 0)}%` }} /></div><span className="text-right font-mono text-xs">{count}</span></div>;
        })}</div> : <p className="py-8 text-center text-sm text-muted-foreground">No tracked opportunities yet.</p>}
      </Panel>
    </section>
    <section className="grid gap-4 lg:grid-cols-[1fr_1fr]">
      <Panel title="Next follow-ups" meta={`${data.follow_ups.length} scheduled`}>
        {data.follow_ups.length ? <ul className="divide-y" data-testid="list-dashboard-followups">{data.follow_ups.map((f) => <li key={f.application_id} className="flex items-start justify-between gap-4 py-3 first:pt-0 last:pb-0"><div className="min-w-0"><p className="truncate text-sm font-medium">{f.role_title}{f.company ? <span className="font-normal text-muted-foreground"> · {f.company}</span> : null}</p><p className="mt-1 text-xs text-muted-foreground">{f.follow_up_note || 'No note added'} · {STATUS_LABELS[f.status] ?? f.status}</p></div><time className="shrink-0 font-mono text-xs">{f.follow_up_date}</time></li>)}</ul> : <p className="py-5 text-sm text-muted-foreground">No follow-ups scheduled. Add a date to an opportunity to keep the next step visible.</p>}
        <Link to="/applications" className="mt-4 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline" data-testid="link-dashboard-applications">Open opportunity tracker <ArrowRight className="h-3.5 w-3.5" /></Link>
      </Panel>
      <Panel title="Recent activity" meta="This session">
        {data.activity.length ? <ol className="space-y-3" data-testid="list-dashboard-activity">{data.activity.map((a) => <li key={a.id} className="flex gap-3"><span className="mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border bg-muted/70"><Activity className="h-3 w-3 text-primary" /></span><div className="min-w-0"><p className="text-sm font-medium">{a.title}</p><p className="text-xs leading-relaxed text-muted-foreground">{a.detail}</p><time className="mt-1 block font-mono text-[10px] text-muted-foreground">{new Date(a.created_at).toLocaleString()}</time></div></li>)}</ol> : <div className="rounded-md border border-dashed p-5 text-sm text-muted-foreground">Your analysis and tracker milestones will be collected here as you work.</div>}
      </Panel>
    </section>
  </>;
}

export default function Overview() {
  usePageMeta('Overview', 'A private, evidence-backed workspace for your job search.');
  const session = useAppSession();
  const today = useMemo(localToday, []);
  const queryClient = useQueryClient();
  const dashboard = useGetProductivityDashboard(
    { local_today: today },
    { query: { enabled: !!session.data } },
  );
  const [autoRefresh, setAutoRefresh] = useState(() => localStorage.getItem('af.dashboard-auto') === 'true');
  useEffect(() => { localStorage.setItem('af.dashboard-auto', String(autoRefresh)); }, [autoRefresh]);
  useEffect(() => {
    if (!autoRefresh) return;
    const timer = window.setInterval(() => { queryClient.invalidateQueries({ queryKey: getGetProductivityDashboardQueryKey({ local_today: today }) }); }, 5 * 60_000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, queryClient, today]);
  const d = dashboard.data;
  return <div className="space-y-6">
    <header className="rise relative overflow-hidden rounded-xl border bg-card p-5 md:p-7">
      <div className="pointer-events-none absolute -right-8 -top-16 h-64 w-64 rounded-full border-[34px] border-primary/5" />
      <div className="relative flex flex-col justify-between gap-5 md:flex-row md:items-end">
        <div className="max-w-2xl">
          <div className="mb-4 flex flex-wrap items-center gap-2"><Tag tone="primary">Phase 5 · Opportunity tracking</Tag><Tag>{session.data?.workspace_name ?? 'Private session'}</Tag></div>
          <h1 className="max-w-2xl text-[30px] font-semibold leading-[1.12] tracking-tight md:text-[39px]" data-testid="text-dashboard-title">A steadier way to move your search forward.</h1>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-muted-foreground">Keep the evidence behind each decision close, and every next step somewhere you can find it. ApplyFlow never submits an application for you.</p>
          <div className="mt-5 flex flex-wrap gap-2"><Link to="/new-analysis" className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground hover:opacity-90" data-testid="link-dashboard-new-analysis"><Sparkles className="h-4 w-4" /> Analyze a role</Link><Link to="/applications" className="inline-flex h-9 items-center gap-2 rounded-md border bg-background px-3.5 text-sm hover:bg-muted" data-testid="link-dashboard-tracker"><BriefcaseBusiness className="h-4 w-4" /> Open tracker</Link></div>
        </div>
        <div className="flex flex-wrap items-center gap-2 print:hidden">
          <label className="flex h-9 items-center gap-2 rounded-md border bg-background px-2.5 text-xs"><input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} aria-label="Enable dashboard auto-refresh every five minutes" data-testid="toggle-dashboard-auto-refresh" /> Auto-refresh · 5 min</label>
          <button type="button" onClick={() => dashboard.refetch()} disabled={dashboard.isFetching} className="inline-flex h-9 items-center gap-2 rounded-md border bg-background px-3 text-sm hover:bg-muted disabled:opacity-50" data-testid="button-dashboard-refresh"><RefreshCw className={`h-3.5 w-3.5 ${dashboard.isFetching ? 'animate-spin' : ''}`} /> Refresh</button>
          <button type="button" onClick={() => window.print()} className="inline-flex h-9 items-center gap-2 rounded-md border bg-background px-3 text-sm hover:bg-muted" data-testid="button-dashboard-print"><Printer className="h-3.5 w-3.5" /> Print</button>
        </div>
      </div>
      <div className="relative mt-5 flex flex-wrap items-center gap-3 border-t pt-4 text-xs text-muted-foreground"><span className="inline-flex items-center gap-1.5"><CalendarClock className="h-3.5 w-3.5" /> Local date {today}</span><span aria-hidden>·</span><span>Real session data only</span><Link to="/how-it-works" className="ml-auto inline-flex items-center gap-1 text-primary hover:underline" data-testid="link-dashboard-privacy">Privacy & scoring <ArrowRight className="h-3 w-3" /></Link></div>
    </header>
    {dashboard.isError && <ErrorNotice error={dashboard.error} title="Could not load your productivity summary" onRetry={() => dashboard.refetch()} retrying={dashboard.isFetching} />}
    {(dashboard.isLoading || dashboard.isFetching) && !d ? <div className="space-y-4" aria-busy="true" data-testid="skeleton-dashboard"><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0,1,2,3].map((x) => <div key={x} className="h-28 animate-pulse rounded-lg border bg-muted/60" />)}</div><div className="grid gap-4 lg:grid-cols-2"><div className="h-64 animate-pulse rounded-lg border bg-muted/60" /><div className="h-64 animate-pulse rounded-lg border bg-muted/60" /></div></div> : d ? <DashboardBody data={d} /> : !dashboard.isError ? <Panel><div className="py-8 text-center"><CheckCircle2 className="mx-auto h-8 w-8 text-primary" /><h2 className="mt-3 font-medium">Your workspace is ready</h2><p className="mt-1 text-sm text-muted-foreground">Start with a role analysis; your real activity will appear here.</p></div></Panel> : null}
    <p className="border-t pt-4 text-xs leading-relaxed text-muted-foreground" data-testid="text-dashboard-metrics-note">Productivity metrics exclude local-test and synthetic runs. Compatibility is an evidence-coverage heuristic—not an ATS score or a prediction of hiring outcomes. <span className="inline-flex items-center gap-1"><FileSearch className="h-3 w-3" /> You stay in control of every application.</span></p>
  </div>;
}
