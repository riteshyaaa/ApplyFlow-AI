import { useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, Check, Copy, Info, RotateCcw } from 'lucide-react';
import {
  getGetAnalysisResultsQueryKey, getGetRunQueryKey, useGetAnalysisResults, useGetRun,
  type AnalysisResults, type Evidence, type Match, type Material, type Requirement,
} from '@workspace/api-client-react';
import { ErrorNotice, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { Textarea } from '@/components/ui/textarea';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { useToast } from '@/hooks/use-toast';
import { cn } from '@/lib/utils';
import { MATERIAL_LABELS, humanizeKey, indexEvidence, isInsufficient, normStatus, providerLabel, statusLabel, type MaterialType } from '@/lib/analysis';

const CLASS_META: Record<string, { label: string; tone: 'ok' | 'primary' | 'planned' | 'down'; note: string }> = {
  supported: { label: 'Supported', tone: 'ok', note: 'Resume quotes directly support this requirement.' },
  partially_supported: { label: 'Partially supported', tone: 'primary', note: 'Some supporting evidence; part of the requirement is not shown.' },
  unverified: { label: 'Unverified', tone: 'planned', note: 'No resume evidence found. This is not a deficiency; it may be true but is not stated.' },
  not_satisfied: { label: 'Not satisfied', tone: 'down', note: 'Resume evidence indicates this requirement is not met.' },
};

function Quote({ ev, kind }: { ev: Evidence; kind: 'resume' | 'job' }) {
  return (
    <blockquote className={cn('border-l-2 py-0.5 pl-3 text-[13px] leading-relaxed', kind === 'resume' ? 'border-primary/60' : 'border-muted-foreground/30 text-muted-foreground')} data-testid={`quote-${kind}-${ev.id}`}>
      <span className="whitespace-pre-wrap">{ev.quote}</span>
      <span className="mt-0.5 block font-mono text-[10px] text-muted-foreground">
        {ev.id}{ev.source_section ? ` · ${ev.source_section}` : ''} · chars {ev.start}-{ev.end}
      </span>
    </blockquote>
  );
}

function MatchCard({ m, req, evidence }: { m: Match; req?: Requirement; evidence: Map<string, Evidence> }) {
  const meta = CLASS_META[m.classification] ?? CLASS_META.unverified;
  const cand = m.candidate_evidence_ids.map((id) => evidence.get(id)).filter((e): e is Evidence => !!e);
  const missing = m.candidate_evidence_ids.filter((id) => !evidence.has(id));
  const jobEv = (req?.evidence_ids ?? []).map((id) => evidence.get(id)).filter((e): e is Evidence => !!e);
  return (
    <li className="rounded-md border bg-background p-4" data-testid={`card-match-${m.requirement_id}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="min-w-0 flex-1 text-sm font-medium">{req?.text ?? <span className="font-mono text-muted-foreground">{m.requirement_id}</span>}</p>
        <div className="flex gap-1.5">
          {req && <Tag>{humanizeKey(req.category)}</Tag>}
          <Tag tone={meta.tone}>{meta.label}</Tag>
          {m.review_required && <Tag tone="planned">review</Tag>}
        </div>
      </div>
      <p className="mt-1.5 text-xs text-muted-foreground">{m.explanation}</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <div>
          <p className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Job says</p>
          <div className="space-y-2">{jobEv.length ? jobEv.map((e) => <Quote key={e.id} ev={e} kind="job" />) : <p className="text-xs text-muted-foreground">No job quote recorded.</p>}</div>
        </div>
        <div>
          <p className="mb-1.5 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Your resume says</p>
          <div className="space-y-2">
            {cand.length ? cand.map((e) => <Quote key={e.id} ev={e} kind="resume" />) : <p className="text-xs italic text-muted-foreground">{meta.note}</p>}
            {missing.length > 0 && <p className="font-mono text-[10px] text-warn">Referenced evidence not found: {missing.join(', ')}</p>}
          </div>
        </div>
      </div>
    </li>
  );
}

function MaterialView({ m, evidence, index }: { m: Material; evidence: Map<string, Evidence>; index: number }) {
  const { toast } = useToast();
  const [draft, setDraft] = useState(m.content);
  const [copied, setCopied] = useState(false);
  const edited = draft !== m.content;
  const evs = (m.evidence_ids ?? []).map((id) => evidence.get(id)).filter((e): e is Evidence => !!e);
  async function copy() {
    try {
      await navigator.clipboard.writeText(draft);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      toast({ title: 'Copy failed', description: 'Your browser blocked clipboard access. Select the text and copy manually.', variant: 'destructive' });
    }
  }
  return (
    <div className="space-y-4" data-testid={`material-${m.material_type}-${index}`}>
      {(m.requires_user_input || (m.user_review_warnings?.length ?? 0) > 0) && (
        <div className="rounded-md border border-[hsl(var(--warn)/0.35)] bg-[hsl(var(--warn)/0.06)] p-3 text-xs">
          <p className="flex items-center gap-1.5 font-medium text-warn"><AlertTriangle className="h-3.5 w-3.5" /> Review before using</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-foreground/80">
            {m.requires_user_input && <li>This draft contains places that need your own input.</li>}
            {m.user_review_warnings?.map((w, i) => <li key={i}>{w}</li>)}
          </ul>
        </div>
      )}
      <Textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={12} className="text-[13.5px] leading-relaxed" data-testid={`input-material-${index}`} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[11px] text-muted-foreground">{edited ? 'Edited locally in this browser tab only. Edits are not saved to the server.' : 'Original generated draft.'}</p>
        <div className="flex gap-2">
          {edited && (
            <button type="button" onClick={() => setDraft(m.content)} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs hover:bg-muted" data-testid={`button-reset-material-${index}`}>
              <RotateCcw className="h-3.5 w-3.5" /> Reset
            </button>
          )}
          <button type="button" onClick={copy} className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground" data-testid={`button-copy-material-${index}`}>
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />} {copied ? 'Copied' : 'Copy'}
          </button>
        </div>
      </div>
      {evs.length > 0 && (
        <details className="rounded-md border bg-background">
          <summary className="cursor-pointer px-3 py-2 text-xs font-medium">Grounded in {evs.length} resume quote{evs.length === 1 ? '' : 's'}</summary>
          <div className="space-y-2 border-t p-3">{evs.map((e) => <Quote key={e.id} ev={e} kind="resume" />)}</div>
        </details>
      )}
    </div>
  );
}

function Results({ data }: { data: AnalysisResults }) {
  const c = data.compatibility;
  const evidence = useMemo(() => indexEvidence(c.evidence_references, data.profile.evidence, data.job.evidence), [c, data.profile, data.job]);
  const reqs = useMemo(() => new Map(data.job.requirements.map((r) => [r.id, r])), [data.job.requirements]);
  const allMatches = useMemo(() => {
    const seen = new Set<string>();
    const out: Match[] = [];
    for (const m of [...c.matched_requirements, ...c.partially_matched_requirements, ...c.unverified_requirements]) {
      const k = m.requirement_id + m.classification;
      if (!seen.has(k)) { seen.add(k); out.push(m); }
    }
    return out;
  }, [c]);
  const groups = (['supported', 'partially_supported', 'unverified', 'not_satisfied'] as const)
    .map((k) => ({ k, items: allMatches.filter((m) => m.classification === k) }));
  const [filter, setFilter] = useState<string>('all');
  const [tab, setTab] = useState(0);
  const insufficient = isInsufficient(c);
  const shown = filter === 'all' ? allMatches : allMatches.filter((m) => m.classification === filter);
  const isTest = providerLabel(data.provider_mode).includes('no live AI');

  return (
    <div className="space-y-6">
      <div className="rise flex flex-wrap items-center gap-2 text-xs">
        <Tag tone={isTest ? 'planned' : 'primary'} >{providerLabel(data.provider_mode)}</Tag>
        {data.job.title && <Tag>{data.job.title}{data.job.company ? ` · ${data.job.company}` : ''}</Tag>}
        {data.job.location && <Tag>{data.job.location}</Tag>}
      </div>
      {data.review_notice && (
        <p className="flex gap-2 rounded-md border bg-accent/40 p-3 text-sm" data-testid="text-review-notice"><Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" />{data.review_notice}</p>
      )}

      <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
        <Panel title="Evidence coverage">
          {insufficient ? (
            <div data-testid="status-insufficient">
              <p className="font-mono text-3xl font-semibold text-muted-foreground">n/a</p>
              <p className="mt-2 text-sm font-medium">Insufficient information</p>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">There was not enough resume or job evidence to compute a score. No score is shown rather than a misleading one.</p>
            </div>
          ) : (
            <div>
              <p className="font-mono text-4xl font-semibold tracking-tight" data-testid="text-overall-score">{c.overall_score!.toFixed(1)}<span className="text-base text-muted-foreground"> / 100</span></p>
              <div className="mt-3 h-1.5 rounded-full bg-muted"><div className="h-full rounded-full bg-primary" style={{ width: `${Math.min(100, Math.max(0, c.overall_score!))}%` }} /></div>
            </div>
          )}
          <p className="mt-4 border-t pt-3 text-[11px] leading-relaxed text-muted-foreground">A resume-evidence coverage heuristic. Not an ATS score and not a hiring probability.</p>
          {c.formula && <p className="mt-2 break-words font-mono text-[10px] text-muted-foreground" data-testid="text-formula">{c.formula}</p>}
        </Panel>

        <Panel title="Category breakdown" meta={c.scoring_policy_version}>
          {c.category_scores.length === 0 ? (
            <p className="text-sm text-muted-foreground">No categories could be scored.</p>
          ) : (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-[11px] text-muted-foreground"><th className="pb-2 font-medium">Category</th><th className="pb-2 font-medium">Score</th><th className="pb-2 text-right font-medium">Weight</th><th className="pb-2 text-right font-medium">Contribution</th></tr></thead>
              <tbody className="divide-y">
                {c.category_scores.map((s) => (
                  <tr key={s.category} data-testid={`row-category-${s.category}`}>
                    <td className="py-2">{humanizeKey(s.category)}</td>
                    <td className="py-2">
                      <div className="flex items-center gap-2"><span className="w-10 font-mono text-xs">{s.score.toFixed(0)}</span><span className="hidden h-1 w-24 rounded-full bg-muted sm:block"><span className="block h-full rounded-full bg-primary/70" style={{ width: `${s.score}%` }} /></span></div>
                    </td>
                    <td className="py-2 text-right font-mono text-xs">{(s.effective_weight * 100).toFixed(0)}%</td>
                    <td className="py-2 text-right font-mono text-xs">{s.contribution.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
      </div>

      {c.eligibility_flags.length > 0 && (
        <Panel title="Eligibility flags" meta="verify yourself">
          <ul className="space-y-3">{c.eligibility_flags.map((m, i) => <MatchCard key={`${m.requirement_id}-${i}`} m={m} req={reqs.get(m.requirement_id)} evidence={evidence} />)}</ul>
        </Panel>
      )}

      <Panel title="Requirements and evidence" meta={`${allMatches.length} assessed of ${data.job.requirements.length}`}>
        <div className="mb-4 flex flex-wrap gap-1.5">
          <button type="button" onClick={() => setFilter('all')} className={cn('rounded-md border px-2.5 py-1 text-xs', filter === 'all' ? 'border-primary/40 bg-accent' : 'hover:bg-muted')} data-testid="filter-all">All {allMatches.length}</button>
          {groups.map((g) => (
            <button key={g.k} type="button" onClick={() => setFilter(g.k)} disabled={g.items.length === 0} className={cn('rounded-md border px-2.5 py-1 text-xs disabled:opacity-40', filter === g.k ? 'border-primary/40 bg-accent' : 'hover:bg-muted')} data-testid={`filter-${g.k}`}>
              {CLASS_META[g.k].label} {g.items.length}
            </button>
          ))}
        </div>
        {filter !== 'all' && <p className="mb-3 text-xs text-muted-foreground">{CLASS_META[filter]?.note}</p>}
        {shown.length === 0 ? <p className="text-sm text-muted-foreground">No requirements in this group.</p> : (
          <ul className="space-y-3" data-testid="list-matches">{shown.map((m, i) => <MatchCard key={`${m.requirement_id}-${i}`} m={m} req={reqs.get(m.requirement_id)} evidence={evidence} />)}</ul>
        )}
      </Panel>

      <div className="grid gap-5 md:grid-cols-2">
        <Panel title="Recommendations">
          {c.recommendations.length ? <ul className="list-disc space-y-1.5 pl-5 text-sm">{c.recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul> : <p className="text-sm text-muted-foreground">None.</p>}
        </Panel>
        <Panel title="Limitations">
          {c.limitations.length ? <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted-foreground">{c.limitations.map((r, i) => <li key={i}>{r}</li>)}</ul> : <p className="text-sm text-muted-foreground">None reported.</p>}
          {[...(data.profile.extraction_warnings ?? []), ...(data.job.extraction_warnings ?? [])].length > 0 && (
            <ul className="mt-3 space-y-1 border-t pt-3 text-xs text-warn">
              {[...(data.profile.extraction_warnings ?? []), ...(data.job.extraction_warnings ?? [])].map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          )}
        </Panel>
      </div>

      <Panel title="Generated materials" meta={providerLabel(data.provider_mode)}>
        {data.materials.length === 0 ? (
          <p className="text-sm text-muted-foreground" data-testid="empty-materials">No materials were requested or generated for this run.</p>
        ) : (
          <>
            <div className="mb-4 flex flex-wrap gap-1 border-b">
              {data.materials.map((m, i) => (
                <button key={i} type="button" onClick={() => setTab(i)} className={cn('-mb-px border-b-2 px-3 py-2 text-sm', tab === i ? 'border-primary font-medium' : 'border-transparent text-muted-foreground hover:text-foreground')} data-testid={`tab-material-${i}`}>
                  {MATERIAL_LABELS[m.material_type as MaterialType] ?? humanizeKey(m.material_type)}
                </button>
              ))}
            </div>
            {data.materials[tab] && <MaterialView key={tab} m={data.materials[tab]} evidence={evidence} index={tab} />}
          </>
        )}
      </Panel>
    </div>
  );
}

export default function RunResultsPage() {
  const { runId = '' } = useParams();
  usePageMeta('Analysis results', 'Evidence-backed analysis results and generated materials.');
  const session = useAppSession();
  const enabled = !!session.data && !!runId;
  const run = useGetRun(runId, { query: { queryKey: getGetRunQueryKey(runId), enabled } });
  const completed = normStatus(run.data?.status) === 'COMPLETED';
  const results = useGetAnalysisResults(runId, { query: { queryKey: getGetAnalysisResultsQueryKey(runId), enabled: enabled && completed, retry: 1 } });
  const notFound = (run.error as { status?: number } | null)?.status === 404 || (results.error as { status?: number } | null)?.status === 404;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={runId ? `Run ${runId.slice(0, 8)}` : 'Results'}
        title="Analysis results"
        description="Every match below shows the exact resume text that supports it. Check each claim before using it."
        actions={<Link to={`/runs/${runId}`} className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs hover:bg-muted" data-testid="link-run-status"><ArrowLeft className="h-3.5 w-3.5" /> Run status</Link>}
      />
      {run.isLoading || session.isLoading || (completed && results.isLoading) ? (
        <div className="space-y-4"><div className="h-40 animate-pulse rounded-lg bg-muted" /><div className="h-72 animate-pulse rounded-lg bg-muted" /></div>
      ) : notFound ? (
        <Panel><p className="text-sm">Results not found. This run does not exist, belongs to a different session, or has no stored results.</p></Panel>
      ) : run.isError ? (
        <ErrorNotice error={run.error} title="Could not load run" onRetry={() => run.refetch()} retrying={run.isFetching} />
      ) : !completed ? (
        <Panel>
          <p className="text-sm">Results are available once the run completes. Current status: <span className="font-medium">{statusLabel(run.data?.status)}</span>.</p>
          <Link to={`/runs/${runId}`} className="mt-3 inline-block text-sm font-medium text-primary hover:underline" data-testid="link-back-status">Go to run status</Link>
        </Panel>
      ) : results.isError ? (
        <ErrorNotice error={results.error} title="Could not load results" onRetry={() => results.refetch()} retrying={results.isFetching} />
      ) : results.data ? (
        <Results data={results.data} />
      ) : null}
    </div>
  );
}
