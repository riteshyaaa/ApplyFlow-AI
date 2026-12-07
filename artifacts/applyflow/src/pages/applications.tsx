import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { Archive, ArrowDown, ArrowRight, ArrowUp, BriefcaseBusiness, CalendarDays, Check, ChevronLeft, ChevronRight, Clock3, Download, ExternalLink, FilePlus2, History, Pencil, RotateCcw, Search, Trash2, X } from 'lucide-react';
import {
  getGetApplicationQueryKey, getGetApplicationStatusHistoryQueryKey, getGetProductivityDashboardQueryKey, getListApplicationsQueryKey,
  getExportApplicationsCsvQueryKey, useArchiveApplication, useCreateApplication, useDeleteApplication, useExportApplicationsCsv,
  useGetApplicationStatusHistory, useListApplications, useRestoreApplication, useUpdateApplication, useUpdateApplicationFollowUp,
  useUpdateApplicationStatus, type ApplicationView, type ListApplicationsParams,
} from '@workspace/api-client-react';
import { ErrorNotice, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { usePageMeta } from '@/hooks/use-page-meta';

const STATUS = ['SAVED', 'PREPARING', 'APPLIED', 'INTERVIEWING', 'OFFER', 'REJECTED', 'WITHDRAWN'] as const;
const LABEL: Record<string, string> = { SAVED: 'Saved', PREPARING: 'Preparing', APPLIED: 'Applied', INTERVIEWING: 'Interviewing', OFFER: 'Offer', REJECTED: 'Rejected', WITHDRAWN: 'Withdrawn' };
const btn = 'inline-flex h-8 items-center justify-center gap-1.5 rounded-md border bg-card px-2.5 text-xs font-medium hover:bg-muted disabled:cursor-not-allowed disabled:opacity-50';
function todayLocal() { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`; }
function name(a: ApplicationView) { return a.company ? `${a.role_title} · ${a.company}` : a.role_title; }
function StatusPill({ status }: { status: string }) { return <Tag tone={status === 'OFFER' ? 'ok' : status === 'REJECTED' || status === 'WITHDRAWN' ? 'neutral' : status === 'INTERVIEWING' ? 'primary' : 'neutral'}>{LABEL[status] ?? status}</Tag>; }
type DialogMode = 'new' | 'edit' | 'followup' | 'status' | 'delete' | null;

export default function ApplicationsPage() {
  usePageMeta('Opportunity tracker', 'Privately organize opportunities, follow-ups and decisions.');
  const qc = useQueryClient();
  const today = useMemo(todayLocal, []);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [archived, setArchived] = useState(false);
  const [followUp, setFollowUp] = useState('');
  const [employment, setEmployment] = useState('');
  const [sort, setSort] = useState<ListApplicationsParams['sort']>('updated_desc');
  const [offset, setOffset] = useState(0);
  const limit = 10;
  const params: ListApplicationsParams = useMemo(() => ({ search: search || undefined, status: status ? status as ListApplicationsParams['status'] : undefined, archived, follow_up: followUp ? followUp as ListApplicationsParams['follow_up'] : undefined, employment_type: employment || undefined, sort, local_today: today, limit, offset }), [search, status, archived, followUp, employment, sort, today, offset]);
  const list = useListApplications(params);
  const create = useCreateApplication();
  const update = useUpdateApplication();
  const updateStatus = useUpdateApplicationStatus();
  const updateFollow = useUpdateApplicationFollowUp();
  const archiveMutation = useArchiveApplication();
  const restoreMutation = useRestoreApplication();
  const deleteMutation = useDeleteApplication();
  const exporting = useExportApplicationsCsv({ search: search || undefined, status: status ? status as never : undefined, archived, employment_type: employment || undefined, follow_up: followUp ? followUp as never : undefined, local_today: today, sort, include_notes: true }, { query: { queryKey: getExportApplicationsCsvQueryKey({ search: search || undefined, status: status ? status as never : undefined, archived, employment_type: employment || undefined, follow_up: followUp ? followUp as never : undefined, local_today: today, sort, include_notes: true }), enabled: false } });
  const [mode, setMode] = useState<DialogMode>(null);
  const [selected, setSelected] = useState<ApplicationView | null>(null);
  const [historyFor, setHistoryFor] = useState<string | null>(null);
  const history = useGetApplicationStatusHistory(historyFor ?? '', { query: { queryKey: getGetApplicationStatusHistoryQueryKey(historyFor ?? ''), enabled: !!historyFor } });
  const [form, setForm] = useState({ role_title: '', company: '', location: '', employment_type: '', job_url: '', notes: '', follow_up_date: '', follow_up_note: '' });
  const [appliedDate, setAppliedDate] = useState(today);
  const [nextStatus, setNextStatus] = useState('PREPARING');
  const [errorMessage, setErrorMessage] = useState('');

  function invalidate(id?: string) {
    void qc.invalidateQueries({ queryKey: getListApplicationsQueryKey() });
    void qc.invalidateQueries({ queryKey: getGetProductivityDashboardQueryKey({ local_today: today }) });
    if (id) { void qc.invalidateQueries({ queryKey: getGetApplicationQueryKey(id) }); void qc.invalidateQueries({ queryKey: getGetApplicationStatusHistoryQueryKey(id) }); }
  }
  function openNew() { setSelected(null); setForm({ role_title: '', company: '', location: '', employment_type: '', job_url: '', notes: '', follow_up_date: '', follow_up_note: '' }); setMode('new'); setErrorMessage(''); }
  function openEdit(a: ApplicationView) { setSelected(a); setForm({ role_title: a.role_title, company: a.company ?? '', location: a.location ?? '', employment_type: a.employment_type ?? '', job_url: a.job_url ?? '', notes: a.notes ?? '', follow_up_date: a.follow_up_date ?? '', follow_up_note: a.follow_up_note ?? '' }); setMode('edit'); setErrorMessage(''); }
  function openFollow(a: ApplicationView) { setSelected(a); setForm((f) => ({ ...f, follow_up_date: a.follow_up_date ?? '', follow_up_note: a.follow_up_note ?? '' })); setMode('followup'); }
  function close() { setMode(null); setSelected(null); setErrorMessage(''); }
  const busy = create.isPending || update.isPending || updateStatus.isPending || updateFollow.isPending || archiveMutation.isPending || restoreMutation.isPending || deleteMutation.isPending;
  async function submitForm(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault(); setErrorMessage('');
    try {
      if (mode === 'new') {
        await create.mutateAsync({ data: { idempotency_key: crypto.randomUUID().replaceAll('-', ''), role_title: form.role_title.trim(), company: form.company || null, location: form.location || null, employment_type: form.employment_type || null, job_url: form.job_url || null, notes: form.notes, follow_up_date: form.follow_up_date || null, follow_up_note: form.follow_up_note } });
      } else if (mode === 'edit' && selected) {
        await update.mutateAsync({ applicationId: selected.id, data: { expected_revision: selected.revision, role_title: form.role_title.trim(), company: form.company || null, location: form.location || null, employment_type: form.employment_type || null, job_url: form.job_url || null, notes: form.notes, follow_up_date: form.follow_up_date || null, follow_up_note: form.follow_up_note } });
        invalidate(selected.id);
      } else if (mode === 'followup' && selected) {
        await updateFollow.mutateAsync({ applicationId: selected.id, data: { expected_revision: selected.revision, follow_up_date: form.follow_up_date || null, follow_up_note: form.follow_up_note } });
        invalidate(selected.id);
      }
      invalidate(); close();
    } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Could not save this opportunity. Please try again.'); }
  }
  async function changeStatus(a: ApplicationView) {
    if (nextStatus === 'APPLIED') { setSelected(a); setAppliedDate(a.applied_date || today); setMode('status'); return; }
    try { await updateStatus.mutateAsync({ applicationId: a.id, data: { expected_revision: a.revision, status: nextStatus as never } }); invalidate(a.id); invalidate(); } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Could not update status.'); }
  }
  async function confirmApplied() {
    if (!selected || !appliedDate) return;
    try { await updateStatus.mutateAsync({ applicationId: selected.id, data: { expected_revision: selected.revision, status: 'APPLIED', confirm_applied: true, applied_date: appliedDate } }); invalidate(selected.id); invalidate(); close(); } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Could not update status.'); }
  }
  async function doArchive(a: ApplicationView, restore = false) {
    try { if (restore) await restoreMutation.mutateAsync({ applicationId: a.id, data: { expected_revision: a.revision } }); else await archiveMutation.mutateAsync({ applicationId: a.id, data: { expected_revision: a.revision } }); invalidate(a.id); invalidate(); } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Could not update this opportunity.'); }
  }
  async function confirmDelete() {
    if (!selected) return;
    try { await deleteMutation.mutateAsync({ applicationId: selected.id }); invalidate(selected.id); invalidate(); close(); } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Could not delete this opportunity.'); }
  }
  async function downloadExport() {
    try {
      const result = await exporting.refetch();
      const file = result.data;
      if (!file) throw new Error('The export did not return a file.');
      const url = URL.createObjectURL(new Blob([file.content], { type: file.content_type }));
      const a = document.createElement('a'); a.href = url; a.download = file.filename; a.click(); URL.revokeObjectURL(url);
    } catch (err) { setErrorMessage(err instanceof Error ? err.message : 'Export unavailable.'); }
  }
  const page = list.data;
  const items = page?.items ?? [];
  const first = page?.total ? offset + 1 : 0;
  const last = Math.min(offset + limit, page?.total ?? 0);
  const hasFilters = !!(search || status || followUp || employment);

  return <div className="space-y-6">
    <PageHeader eyebrow="Your private workbench · Phase 5" title="Opportunity tracker" description="A calm place to keep the roles you are considering, the evidence behind them and the next step you choose." actions={<><button type="button" onClick={downloadExport} disabled={exporting.isFetching} className={btn} data-testid="button-export-applications"><Download className="h-3.5 w-3.5" /> Export filtered list</button><button type="button" onClick={openNew} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:opacity-90" data-testid="button-create-application"><FilePlus2 className="h-3.5 w-3.5" /> Add opportunity</button></>} />
    {errorMessage && !mode && <div role="alert" className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">{errorMessage}<button type="button" onClick={() => setErrorMessage('')} className="ml-3 underline">Dismiss</button></div>}
    <Panel>
      <div className="grid gap-3 md:grid-cols-[minmax(180px,1.4fr)_repeat(4,minmax(125px,1fr))_auto]">
        <label className="relative block"><Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" /><input aria-label="Search opportunities" data-testid="input-search-applications" value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0); }} placeholder="Search roles, companies, notes" className="h-9 w-full rounded-md border bg-background pl-9 pr-3 text-sm" /></label>
        <select aria-label="Filter by status" data-testid="select-filter-status" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }} className="h-9 rounded-md border bg-background px-2 text-sm"><option value="">All statuses</option>{STATUS.map((s) => <option key={s} value={s}>{LABEL[s]}</option>)}</select>
        <select aria-label="Filter by follow-up" data-testid="select-filter-followup" value={followUp} onChange={(e) => { setFollowUp(e.target.value); setOffset(0); }} className="h-9 rounded-md border bg-background px-2 text-sm"><option value="">Any follow-up</option><option value="overdue">Overdue</option><option value="today">Due today</option><option value="upcoming">Upcoming</option><option value="none">No date set</option></select>
        <input aria-label="Filter by employment type" data-testid="input-filter-employment" value={employment} onChange={(e) => { setEmployment(e.target.value); setOffset(0); }} placeholder="Employment type" className="h-9 rounded-md border bg-background px-3 text-sm" />
        <select aria-label="Sort opportunities" data-testid="select-sort-applications" value={sort} onChange={(e) => setSort(e.target.value as ListApplicationsParams['sort'])} className="h-9 rounded-md border bg-background px-2 text-sm"><option value="updated_desc">Recently updated</option><option value="created_desc">Newest added</option><option value="created_asc">Oldest added</option><option value="score_desc">Compatibility score</option><option value="follow_up_asc">Follow-up date</option><option value="applied_desc">Recently applied</option></select>
        <label className="flex h-9 items-center gap-2 rounded-md border bg-background px-2.5 text-sm"><input type="checkbox" checked={archived} onChange={(e) => { setArchived(e.target.checked); setOffset(0); }} data-testid="toggle-show-archived" /> Archived</label>
      </div>
      {hasFilters && <button type="button" onClick={() => { setSearch(''); setStatus(''); setFollowUp(''); setEmployment(''); setOffset(0); }} className="mt-3 text-xs text-primary hover:underline" data-testid="button-clear-filters">Clear filters</button>}
    </Panel>
    {list.isError && <ErrorNotice error={list.error} title="Could not load opportunities" onRetry={() => list.refetch()} retrying={list.isFetching} />}
    {list.isLoading && <div className="space-y-2" aria-busy="true" data-testid="skeleton-applications">{[1,2,3].map((i) => <div key={i} className="h-24 animate-pulse rounded-lg border bg-muted/50" />)}</div>}
    {!list.isLoading && !list.isError && items.length === 0 && <Panel><div className="flex flex-col items-start py-8" data-testid="empty-applications"><span className="flex h-11 w-11 items-center justify-center rounded-md border bg-accent"><BriefcaseBusiness className="h-5 w-5 text-primary" /></span><h2 className="mt-4 text-base font-semibold">{hasFilters ? 'No opportunities match these filters' : archived ? 'No archived opportunities' : 'A place for the roles worth considering'}</h2><p className="mt-1 max-w-lg text-sm leading-relaxed text-muted-foreground">{hasFilters ? 'Try widening your search or clearing one of the filters.' : 'Save a completed analysis or add a role manually. Your tracker records your choices; it never submits an application.'}</p>{hasFilters ? <button type="button" onClick={() => { setSearch(''); setStatus(''); setFollowUp(''); setEmployment(''); }} className="mt-4 text-sm font-medium text-primary hover:underline" data-testid="button-empty-clear">Clear filters</button> : <button type="button" onClick={openNew} className="mt-4 inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground" data-testid="button-empty-add-opportunity">Add an opportunity</button>}</div></Panel>}
    {items.length > 0 && <div className="space-y-3" data-testid="list-applications">{items.map((a) => <article key={a.id} className="rounded-lg border bg-card p-4 shadow-xs transition-colors hover:border-primary/25" data-testid={`card-application-${a.id}`}>
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start"><div className="min-w-0"><div className="flex flex-wrap items-center gap-2"><h2 className="text-base font-semibold tracking-tight">{name(a)}</h2><StatusPill status={a.status} />{a.archived_at && <Tag>Archived</Tag>}</div><p className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-sm text-muted-foreground">{a.location && <span>{a.location}</span>}{a.employment_type && <span>{a.employment_type}</span>}{a.source_run_id && <Link to={`/runs/${a.source_run_id}/results`} className="inline-flex items-center gap-1 text-primary hover:underline" data-testid={`link-source-run-${a.id}`}>Analysis <ExternalLink className="h-3 w-3" /></Link>}</p></div><div className="text-left sm:text-right"><p className="font-mono text-lg">{a.compatibility_score == null ? 'Unavailable' : `${a.compatibility_score.toFixed(1)} / 100`}</p><p className="text-[11px] text-muted-foreground">evidence coverage</p></div></div>
      {a.notes && <p className="mt-3 line-clamp-2 whitespace-pre-wrap text-sm leading-relaxed text-foreground/80">{a.notes}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 border-t pt-3 text-xs text-muted-foreground">
        {a.applied_date && <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-3.5 w-3.5" /> Applied {a.applied_date}</span>}
        <button type="button" onClick={() => openFollow(a)} className="inline-flex items-center gap-1.5 hover:text-foreground" data-testid={`button-followup-${a.id}`}><Clock3 className="h-3.5 w-3.5" />{a.follow_up_date ? `${a.follow_up_date}${a.follow_up_note ? ` · ${a.follow_up_note}` : ''}` : 'Set follow-up'}</button>
        <button type="button" onClick={() => setHistoryFor(historyFor === a.id ? null : a.id)} className="inline-flex items-center gap-1.5 hover:text-foreground" aria-expanded={historyFor === a.id} data-testid={`button-history-${a.id}`}><History className="h-3.5 w-3.5" /> Status history</button>
        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {!a.archived_at && <><select aria-label={`Change status for ${name(a)}`} value={a.status} onChange={(e) => { setNextStatus(e.target.value); void changeStatus(a); }} className="h-8 max-w-[132px] rounded-md border bg-background px-2 text-xs" data-testid={`select-status-${a.id}`}>{STATUS.map((s) => <option key={s} value={s}>{LABEL[s]}</option>)}</select><button type="button" onClick={() => openEdit(a)} className={btn} aria-label={`Edit ${name(a)}`} data-testid={`button-edit-${a.id}`}><Pencil className="h-3.5 w-3.5" /> Edit</button></>}
          {a.archived_at ? <button type="button" onClick={() => void doArchive(a, true)} disabled={busy} className={btn} data-testid={`button-restore-${a.id}`}><RotateCcw className="h-3.5 w-3.5" /> Restore</button> : <button type="button" onClick={() => void doArchive(a)} disabled={busy} className={btn} aria-label={`Archive ${name(a)}`} data-testid={`button-archive-${a.id}`}><Archive className="h-3.5 w-3.5" /> Archive</button>}
          <button type="button" onClick={() => { setSelected(a); setMode('delete'); }} className={`${btn} text-destructive`} aria-label={`Delete ${name(a)}`} data-testid={`button-delete-${a.id}`}><Trash2 className="h-3.5 w-3.5" /></button>
        </div>
      </div>
      {historyFor === a.id && <div className="mt-3 rounded-md bg-muted/40 p-3" data-testid={`panel-status-history-${a.id}`}><h3 className="text-xs font-semibold">Status history</h3>{history.isLoading ? <div className="mt-2 h-7 animate-pulse rounded bg-muted" /> : history.isError ? <ErrorNotice error={history.error} title="Could not load status history" onRetry={() => history.refetch()} retrying={history.isFetching} /> : history.data?.length ? <ol className="mt-2 space-y-2">{history.data.map((entry) => <li key={entry.id} className="flex flex-wrap items-center gap-2 text-xs"><span>{entry.previous_status ? LABEL[entry.previous_status] : 'Created'}</span><ArrowRight className="h-3 w-3 text-muted-foreground" /><span className="font-medium">{LABEL[entry.new_status]}</span><time className="ml-auto font-mono text-muted-foreground">{new Date(entry.changed_at).toLocaleString()}</time></li>)}</ol> : <p className="mt-2 text-xs text-muted-foreground">No status changes recorded.</p>}</div>}
    </article>)}</div>}
    {page && <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-sm"><p className="text-muted-foreground">Showing {first}–{last} of {page.total}</p><div className="flex items-center gap-2"><button type="button" className={btn} disabled={offset === 0 || list.isFetching} onClick={() => setOffset(Math.max(0, offset-limit))} data-testid="button-page-previous"><ChevronLeft className="h-4 w-4" /> Previous</button><button type="button" className={btn} disabled={!page.has_more || list.isFetching} onClick={() => setOffset(offset+limit)} data-testid="button-page-next">Next <ChevronRight className="h-4 w-4" /></button></div></div>}

    {mode && <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-foreground/30 p-4" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget && !busy) close(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="application-dialog-title" className="my-auto w-full max-w-xl rounded-xl border bg-card p-5 shadow-xl" data-testid="dialog-application">
        <div className="flex items-start justify-between gap-3"><div><p className="font-mono text-[10px] uppercase tracking-wider text-primary">Opportunity record</p><h2 id="application-dialog-title" className="mt-1 text-lg font-semibold">{mode === 'new' ? 'Add an opportunity' : mode === 'edit' ? 'Edit opportunity' : mode === 'followup' ? 'Plan a follow-up' : mode === 'status' ? 'Confirm you applied' : 'Delete opportunity?'}</h2></div><button type="button" onClick={close} className={btn} aria-label="Close dialog" data-testid="button-close-dialog"><X className="h-4 w-4" /></button></div>
        {mode === 'delete' ? <><p className="mt-4 text-sm text-muted-foreground">This permanently removes <strong className="text-foreground">{selected ? name(selected) : 'this opportunity'}</strong> from this session. This cannot be undone.</p>{errorMessage && <p role="alert" className="mt-3 text-sm text-destructive">{errorMessage}</p>}<div className="mt-5 flex justify-end gap-2"><button type="button" onClick={close} className={btn} data-testid="button-cancel-delete">Keep record</button><button type="button" onClick={() => void confirmDelete()} disabled={busy} className="inline-flex h-8 items-center gap-2 rounded-md bg-destructive px-3 text-xs font-medium text-destructive-foreground" data-testid="button-confirm-delete"><Trash2 className="h-3.5 w-3.5" /> Delete permanently</button></div></>
        : mode === 'status' ? <><p className="mt-4 rounded-md border border-primary/20 bg-accent/40 p-3 text-sm leading-relaxed">ApplyFlow will only mark this opportunity as <strong>Applied</strong>. It will not send, submit or contact anyone on your behalf.</p><label className="mt-4 block text-sm font-medium">Date you applied<input type="date" value={appliedDate} max={today} onChange={(e) => setAppliedDate(e.target.value)} className="mt-1.5 h-9 w-full rounded-md border bg-background px-3" data-testid="input-applied-date" required /></label>{errorMessage && <p role="alert" className="mt-3 text-sm text-destructive">{errorMessage}</p>}<div className="mt-5 flex justify-end gap-2"><button type="button" onClick={close} className={btn} data-testid="button-cancel-applied">Cancel</button><button type="button" onClick={() => void confirmApplied()} disabled={!appliedDate || busy} className="inline-flex h-8 items-center gap-2 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground" data-testid="button-confirm-applied"><Check className="h-3.5 w-3.5" /> Confirm applied date</button></div></>
        : <form onSubmit={submitForm} className="mt-4 space-y-3">
          {(mode === 'new' || mode === 'edit') && <><label className="block text-sm font-medium">Role title <span className="text-destructive">*</span><input required maxLength={160} value={form.role_title} onChange={(e) => setForm({ ...form, role_title: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-role-title" /></label><div className="grid gap-3 sm:grid-cols-2"><label className="block text-sm font-medium">Company<input value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-company" /></label><label className="block text-sm font-medium">Location<input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-location" /></label></div><div className="grid gap-3 sm:grid-cols-2"><label className="block text-sm font-medium">Employment type<input value={form.employment_type} onChange={(e) => setForm({ ...form, employment_type: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-employment-type" /></label><label className="block text-sm font-medium">Posting URL<input type="url" value={form.job_url} onChange={(e) => setForm({ ...form, job_url: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-job-url" /></label></div><label className="block text-sm font-medium">Your notes<textarea rows={3} maxLength={5000} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} className="mt-1 w-full rounded-md border bg-background p-3 text-sm" data-testid="input-application-notes" /></label></>}
          <div className="grid gap-3 sm:grid-cols-2"><label className="block text-sm font-medium">Follow-up date<input type="date" value={form.follow_up_date} onChange={(e) => setForm({ ...form, follow_up_date: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-followup-date" /></label><label className="block text-sm font-medium">Follow-up note<input maxLength={3000} value={form.follow_up_note} onChange={(e) => setForm({ ...form, follow_up_note: e.target.value })} className="mt-1 h-9 w-full rounded-md border bg-background px-3" data-testid="input-followup-note" /></label></div>
          <p className="text-xs text-muted-foreground">Only include details you are comfortable storing in this private session.</p>{errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}<div className="flex justify-end gap-2 pt-2"><button type="button" onClick={close} className={btn} data-testid="button-cancel-form">Cancel</button><button type="submit" disabled={busy} className="inline-flex h-8 items-center gap-2 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground" data-testid="button-save-application">{busy ? 'Saving…' : mode === 'new' ? 'Add opportunity' : mode === 'followup' ? 'Save follow-up' : 'Save changes'}</button></div>
        </form>}
      </section>
    </div>}
    <div className="flex items-start gap-2 border-t pt-4 text-xs leading-relaxed text-muted-foreground"><ArrowUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" /><p>Compatibility scores are evidence coverage, not a hiring prediction. Unavailable means no score was recorded. Your tracker is yours to manage; no application is submitted from here.</p></div>
  </div>;
}
