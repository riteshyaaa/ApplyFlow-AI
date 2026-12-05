import { useMemo, useRef, useState, type ChangeEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowRight, FileText, FileUp, Plus, ShieldCheck, Trash2, X } from 'lucide-react';
import {
  getGetCapabilitiesQueryKey, getListRunsQueryKey, useCreateResumeText, useCreateRun, useGetCapabilities,
  useListRuns, useUploadResume, type ResumeView,
} from '@workspace/api-client-react';
import { ErrorNotice, PageHeader, Panel, Tag } from '@/components/af/primitives';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { useAppSession } from '@/hooks/use-app-session';
import { usePageMeta } from '@/hooks/use-page-meta';
import { cn } from '@/lib/utils';
import {
  DEFAULT_MAX_UPLOAD, MATERIAL_LABELS, MATERIAL_TYPES, MAX_QUESTIONS, MAX_QUESTION_CHARS, checkResumeFile,
  statusLabel, statusTone, validateAnalysisForm, type MaterialType,
} from '@/lib/analysis';

type Provider = 'openai' | 'deterministic_test';

function newKey() {
  return `ui-${crypto.randomUUID()}`;
}

function FieldError({ msg, id }: { msg?: string; id: string }) {
  if (!msg) return null;
  return <p className="mt-1.5 text-xs text-destructive" data-testid={`error-${id}`}>{msg}</p>;
}

function Section({ n, title, hint, children }: { n: string; title: string; hint?: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-4 border-b py-6 last:border-b-0 md:grid-cols-[180px_1fr]">
      <div>
        <p className="font-mono text-[11px] text-muted-foreground">{n}</p>
        <h2 className="mt-1 text-sm font-semibold">{title}</h2>
        {hint && <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{hint}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}

function RecentAnalyses({ enabled }: { enabled: boolean }) {
  const params = { limit: 25 };
  const runs = useListRuns(params, { query: { queryKey: getListRunsQueryKey(params), enabled, staleTime: 10_000 } });
  const items = (runs.data?.items ?? []).filter((r) => r.workflow_type === 'resume_analysis').slice(0, 8);
  return (
    <Panel title="Recent analyses" meta="this session" bodyClassName="p-0">
      {runs.isLoading || !enabled ? (
        <div className="space-y-2 p-4">{Array.from({ length: 3 }).map((_, i) => <div key={i} className="h-9 animate-pulse rounded bg-muted" />)}</div>
      ) : runs.isError ? (
        <div className="p-4"><ErrorNotice error={runs.error} title="Could not load runs" onRetry={() => runs.refetch()} retrying={runs.isFetching} /></div>
      ) : items.length === 0 ? (
        <div className="p-4 text-sm text-muted-foreground" data-testid="empty-recent-analyses">
          No resume analyses in this session yet. Your first run will appear here.
        </div>
      ) : (
        <ul className="divide-y" data-testid="list-recent-analyses">
          {items.map((r) => (
            <li key={r.id}>
              <Link to={`/runs/${r.id}`} data-testid={`link-run-${r.id}`} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm transition-colors hover:bg-muted/60">
                <span className="min-w-0">
                  <span className="block truncate font-mono text-xs">{r.id.slice(0, 8)}</span>
                  <span className="text-xs text-muted-foreground">{new Date(r.created_at).toLocaleString()}</span>
                </span>
                <Tag tone={statusTone(r.status)}>{statusLabel(r.status)}</Tag>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <p className="border-t px-4 py-2 text-[11px] text-muted-foreground">Full execution history is on the History page.</p>
    </Panel>
  );
}

export default function NewAnalysis() {
  usePageMeta('New analysis', 'Submit a resume and a job description for an evidence-backed analysis.');
  const navigate = useNavigate();
  const qc = useQueryClient();
  const session = useAppSession();
  const csrf = session.data?.csrf_token;
  const headers = csrf ? { 'X-CSRF-Token': csrf } : undefined;
  const caps = useGetCapabilities({ query: { queryKey: getGetCapabilitiesQueryKey(), staleTime: 5 * 60_000, enabled: !!session.data } });
  const c = caps.data;

  const createText = useCreateResumeText({ request: { headers } });
  const upload = useUploadResume({ request: { headers } });
  const createRun = useCreateRun({ request: { headers } });

  const [resumeMode, setResumeMode] = useState<'file' | 'paste'>('file');
  const [file, setFile] = useState<File | null>(null);
  const [resumeText, setResumeText] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const [jobUrl, setJobUrl] = useState('');
  const [title, setTitle] = useState('');
  const [company, setCompany] = useState('');
  const [location, setLocation] = useState('');
  const [questions, setQuestions] = useState<string[]>([]);
  const [materials, setMaterials] = useState<MaterialType[]>(['professional_summary', 'cover_letter', 'resume_recommendations']);
  const [providerChoice, setProviderChoice] = useState<Provider | null>(null);
  const [consent, setConsent] = useState(false);
  const [showErrors, setShowErrors] = useState(false);
  const [resume, setResume] = useState<ResumeView | null>(null);
  const [submitError, setSubmitError] = useState<{ err: unknown; stage: string } | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  // Stable references across network retries.
  const resumeRef = useRef<{ fp: string; view: ResumeView } | null>(null);
  const runKeyRef = useRef<{ fp: string; key: string } | null>(null);

  const liveAvailable = !!c?.live_ai_available && (c?.providers ?? []).includes('openai');
  const provider: Provider = providerChoice ?? 'openai';
  const maxUpload = c?.max_upload_bytes ?? DEFAULT_MAX_UPLOAD;
  const fileCheck = file ? checkResumeFile(file, maxUpload) : undefined;
  const maxQuestions = c?.max_screening_questions ?? MAX_QUESTIONS;

  const errors = validateAnalysisForm({
    resumeMode, hasFile: !!file, fileError: fileCheck?.error, resumeText,
    maxResumeChars: c?.max_resume_characters ?? 50000, jobDescription, jobUrl,
    maxJobChars: c?.max_job_characters ?? 40000, supportedHosts: c?.supported_job_hosts ?? [],
    questions, materials, provider, liveAvailable, consent,
  });
  const shownErrors = showErrors ? errors : {};
  const busy = createText.isPending || upload.isPending || createRun.isPending;

  const resumeFp = useMemo(
    () => (resumeMode === 'file' ? (file ? `f:${file.name}:${file.size}:${file.lastModified}` : '') : `t:${resumeText.trim()}`),
    [resumeMode, file, resumeText],
  );
  const currentResume = resumeRef.current && resumeRef.current.fp === resumeFp ? resume : null;

  function onFile(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    e.target.value = '';
  }

  async function submit() {
    setShowErrors(true);
    setSubmitError(null);
    if (Object.keys(errors).length || !csrf) return;
    let view: ResumeView;
    try {
      if (resumeRef.current && resumeRef.current.fp === resumeFp) {
        view = resumeRef.current.view;
      } else {
        view = resumeMode === 'file'
          ? await upload.mutateAsync({ data: { file: file as Blob } })
          : await createText.mutateAsync({ data: { text: resumeText.trim() } });
        resumeRef.current = { fp: resumeFp, view };
        setResume(view);
      }
    } catch (err) {
      setSubmitError({ err, stage: 'Resume could not be processed' });
      return;
    }
    const qs = questions.map((q) => q.trim()).filter(Boolean);
    const job = {
      description: jobDescription.trim(),
      ...(jobUrl.trim() ? { url: jobUrl.trim() } : {}),
      ...(title.trim() ? { title: title.trim() } : {}),
      ...(company.trim() ? { company: company.trim() } : {}),
      ...(location.trim() ? { location: location.trim() } : {}),
    };
    const input_data = {
      resume_id: view.id, job, provider, ai_consent: provider === 'openai' ? consent : false,
      materials,
      screening_questions: qs,
    };
    const fp = JSON.stringify(input_data);
    if (!runKeyRef.current || runKeyRef.current.fp !== fp) runKeyRef.current = { fp, key: newKey() };
    try {
      const run = await createRun.mutateAsync({
        data: { workflow_type: 'resume_analysis', workflow_version: 1, idempotency_key: runKeyRef.current.key, input_data },
      });
      await qc.invalidateQueries({ queryKey: getListRunsQueryKey() });
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setSubmitError({ err, stage: 'Analysis could not be started' });
    }
  }

  const toggleMaterial = (m: MaterialType) =>
    setMaterials((cur) => (cur.includes(m) ? cur.filter((x) => x !== m) : [...cur, m]));

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Resume analysis"
        title="New analysis"
        description="Submit a resume and one job. Each requirement is matched against quotes from your resume, so you can check every claim before you use it."
      />

      {session.isError && <ErrorNotice error={session.error} title="Session unavailable" onRetry={() => session.refetch()} />}
      {caps.isError && <ErrorNotice error={caps.error} title="Could not load server capabilities" onRetry={() => caps.refetch()} retrying={caps.isFetching} />}

      <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
        <form
          className="rise rounded-lg border bg-card px-5 shadow-xs"
          onSubmit={(e) => { e.preventDefault(); void submit(); }}
          noValidate
          data-testid="form-new-analysis"
        >
          <Section n="01" title="Resume" hint={`PDF or TXT up to ${(maxUpload / 1024 / 1024).toFixed(0)} MB, or paste text.`}>
            <div className="mb-3 inline-flex rounded-md border bg-muted p-0.5 text-xs">
              {(['file', 'paste'] as const).map((m) => (
                <button
                  key={m} type="button" onClick={() => setResumeMode(m)} data-testid={`button-resume-mode-${m}`}
                  className={cn('rounded px-3 py-1 font-medium transition-colors', resumeMode === m ? 'bg-card shadow-xs' : 'text-muted-foreground hover:text-foreground')}
                >
                  {m === 'file' ? 'Upload file' : 'Paste text'}
                </button>
              ))}
            </div>
            {resumeMode === 'file' ? (
              <div>
                <input ref={fileInput} type="file" accept=".pdf,.txt,application/pdf,text/plain" className="hidden" onChange={onFile} data-testid="input-resume-file" />
                {file ? (
                  <div className="flex items-center gap-3 rounded-md border bg-background p-3">
                    <FileText className="h-4 w-4 text-primary" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium" data-testid="text-file-name">{file.name}</p>
                      <p className="font-mono text-[11px] text-muted-foreground">{(file.size / 1024).toFixed(1)} KB</p>
                    </div>
                    <button type="button" onClick={() => setFile(null)} className="rounded p-1 text-muted-foreground hover:bg-muted" aria-label="Remove file" data-testid="button-remove-file"><X className="h-4 w-4" /></button>
                  </div>
                ) : (
                  <button
                    type="button" onClick={() => fileInput.current?.click()} data-testid="button-choose-file"
                    className="flex w-full flex-col items-center gap-2 rounded-md border border-dashed bg-background py-8 text-sm text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
                  >
                    <FileUp className="h-5 w-5" /> Choose a PDF or TXT file
                  </button>
                )}
                {fileCheck?.error && !showErrors && <FieldError id="file" msg={fileCheck.error} />}
              </div>
            ) : (
              <div>
                <Textarea value={resumeText} onChange={(e) => setResumeText(e.target.value)} rows={9} placeholder="Paste the plain text of your resume." className="font-mono text-[13px]" data-testid="input-resume-text" />
                <p className="mt-1 text-right font-mono text-[11px] text-muted-foreground">{resumeText.trim().length.toLocaleString()} chars</p>
              </div>
            )}
            <FieldError id="resume" msg={shownErrors.resume} />

            {currentResume && (
              <div className="mt-4 rounded-md border bg-background" data-testid="panel-resume-preview">
                <div className="flex items-center justify-between border-b px-3 py-2">
                  <span className="text-xs font-medium">Extracted text stored for this session</span>
                  <Tag>{currentResume.source_type} · {currentResume.character_count.toLocaleString()} chars</Tag>
                </div>
                <pre className="max-h-48 overflow-auto whitespace-pre-wrap p-3 font-mono text-[12px] leading-relaxed text-muted-foreground">{currentResume.extracted_text.slice(0, 2000)}{currentResume.extracted_text.length > 2000 ? '\n...' : ''}</pre>
                {currentResume.extraction_warnings.length > 0 && (
                  <ul className="space-y-1 border-t px-3 py-2 text-xs text-warn" data-testid="list-extraction-warnings">
                    {currentResume.extraction_warnings.map((w, i) => <li key={i}>{w}</li>)}
                  </ul>
                )}
              </div>
            )}
          </Section>

          <Section n="02" title="Job" hint={`Paste at least 40 characters, or a URL from a supported host.`}>
            <Textarea value={jobDescription} onChange={(e) => setJobDescription(e.target.value)} rows={8} placeholder="Paste the full job description." data-testid="input-job-description" />
            <p className="mt-1 text-right font-mono text-[11px] text-muted-foreground">{jobDescription.trim().length.toLocaleString()} chars</p>
            <FieldError id="job" msg={shownErrors.job} />
            <div className="mt-3">
              <label className="text-xs font-medium" htmlFor="job-url">Job URL <span className="font-normal text-muted-foreground">optional</span></label>
              <Input id="job-url" value={jobUrl} onChange={(e) => setJobUrl(e.target.value)} placeholder="https://" className="mt-1" data-testid="input-job-url" />
              {c && c.supported_job_hosts.length > 0 && (
                <p className="mt-1 text-[11px] text-muted-foreground">Supported hosts: <span className="font-mono">{c.supported_job_hosts.join(', ')}</span></p>
              )}
              <FieldError id="job-url" msg={shownErrors.jobUrl} />
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              {[
                { id: 'title', label: 'Title', v: title, set: setTitle },
                { id: 'company', label: 'Company', v: company, set: setCompany },
                { id: 'location', label: 'Location', v: location, set: setLocation },
              ].map((f) => (
                <div key={f.id}>
                  <label className="text-xs font-medium" htmlFor={`job-${f.id}`}>{f.label} <span className="font-normal text-muted-foreground">optional</span></label>
                  <Input id={`job-${f.id}`} value={f.v} onChange={(e) => f.set(e.target.value)} className="mt-1" data-testid={`input-job-${f.id}`} />
                </div>
              ))}
            </div>
          </Section>

          <Section n="03" title="Materials" hint="Drafts are grounded in resume evidence and flagged where your input is needed.">
            <div className="grid gap-2 sm:grid-cols-2">
              {MATERIAL_TYPES.map((m) => (
                <label key={m} className={cn('flex cursor-pointer items-center gap-2.5 rounded-md border px-3 py-2 text-sm transition-colors', materials.includes(m) ? 'border-primary/40 bg-accent/50' : 'hover:bg-muted/60')}>
                  <Checkbox checked={materials.includes(m)} onCheckedChange={() => toggleMaterial(m)} data-testid={`checkbox-material-${m}`} />
                  {MATERIAL_LABELS[m]}
                </label>
              ))}
            </div>
            <FieldError id="materials" msg={shownErrors.materials} />
            <div className="mt-5">
              <div className="flex items-center justify-between">
                <p className="text-xs font-medium">Screening questions <span className="font-normal text-muted-foreground">optional, up to {maxQuestions}</span></p>
                <button
                  type="button" disabled={questions.length >= maxQuestions} onClick={() => setQuestions((q) => [...q, ''])}
                  className="inline-flex items-center gap-1 text-xs font-medium text-primary disabled:opacity-40" data-testid="button-add-question"
                >
                  <Plus className="h-3.5 w-3.5" /> Add question
                </button>
              </div>
              <div className="mt-2 space-y-2">
                {questions.map((q, i) => (
                  <div key={i} className="flex gap-2">
                    <span className="mt-2 w-5 font-mono text-[11px] text-muted-foreground">{i + 1}.</span>
                    <Textarea
                      value={q} rows={2} maxLength={MAX_QUESTION_CHARS + 200}
                      onChange={(e) => setQuestions((all) => all.map((x, j) => (j === i ? e.target.value : x)))}
                      data-testid={`input-question-${i}`}
                    />
                    <button type="button" aria-label="Remove question" onClick={() => setQuestions((all) => all.filter((_, j) => j !== i))} className="self-start rounded p-1.5 text-muted-foreground hover:bg-muted" data-testid={`button-remove-question-${i}`}>
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
                {questions.length > 0 && !materials.includes('screening_answers') && (
                  <p className="text-[11px] text-muted-foreground">Select "Screening answers" to draft answers for these questions.</p>
                )}
              </div>
              <FieldError id="questions" msg={shownErrors.questions} />
            </div>
          </Section>

          <Section n="04" title="Processing mode" hint="Nothing switches modes on its own. If live AI fails, the run fails visibly.">
            <div className="grid gap-2">
              <label className={cn('flex gap-3 rounded-md border p-3', !liveAvailable ? 'opacity-60' : 'cursor-pointer', provider === 'openai' && 'border-primary/40 bg-accent/50')}>
                <input type="radio" name="provider" className="mt-1 accent-[hsl(var(--primary))]" disabled={!liveAvailable} checked={provider === 'openai'} onChange={() => setProviderChoice('openai')} data-testid="radio-provider-openai" />
                <span>
                  <span className="flex items-center gap-2 text-sm font-medium">Live AI <Tag tone={liveAvailable ? 'ok' : 'neutral'}>{caps.isLoading ? 'checking' : liveAvailable ? 'available' : 'not configured'}</Tag></span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">Sends the necessary resume and job evidence to the configured provider.</span>
                </span>
              </label>
              <label className={cn('flex cursor-pointer gap-3 rounded-md border p-3', provider === 'deterministic_test' && 'border-primary/40 bg-accent/50')}>
                <input type="radio" name="provider" className="mt-1 accent-[hsl(var(--primary))]" checked={provider === 'deterministic_test'} onChange={() => setProviderChoice('deterministic_test')} data-testid="radio-provider-test" />
                <span>
                  <span className="flex items-center gap-2 text-sm font-medium">Local deterministic test mode <Tag tone="planned">no live AI</Tag></span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">Rule-based local processing for testing. Output is not AI-written and is far less nuanced.</span>
                </span>
              </label>
            </div>
            <FieldError id="provider" msg={shownErrors.provider} />
            {provider === 'openai' && (
              <label className="mt-3 flex cursor-pointer items-start gap-2.5 rounded-md border border-dashed p-3 text-sm">
                <Checkbox checked={consent} onCheckedChange={(v) => setConsent(v === true)} className="mt-0.5" data-testid="checkbox-ai-consent" />
                <span>I consent to sending the necessary resume and job evidence to the configured AI provider for this analysis.</span>
              </label>
            )}
            <FieldError id="consent" msg={shownErrors.consent} />
          </Section>

          <div className="space-y-3 border-t py-5">
            {submitError && <ErrorNotice error={submitError.err} title={submitError.stage} />}
            {showErrors && Object.keys(errors).length > 0 && (
              <p className="text-xs text-destructive" data-testid="text-form-invalid">Fix the highlighted fields before submitting.</p>
            )}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-muted-foreground">The server re-validates every field and is authoritative.</p>
              <button
                type="submit" disabled={busy || !csrf} data-testid="button-submit-analysis"
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-60"
              >
                {createText.isPending || upload.isPending ? 'Processing resume...' : createRun.isPending ? 'Starting run...' : submitError ? 'Try again' : 'Start analysis'}
                {!busy && <ArrowRight className="h-4 w-4" />}
              </button>
            </div>
          </div>
        </form>

        <aside className="rise space-y-5" style={{ animationDelay: '80ms' }}>
          <Panel title={<span className="inline-flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5 text-primary" /> Data handling</span>}>
            <ul className="space-y-2 text-xs leading-relaxed text-muted-foreground" data-testid="list-privacy">
              <li>Extracted resume text, job text and results are stored for this session.</li>
              <li>Original uploaded files are not retained.</li>
              <li>Contact details are redacted on a best-effort basis; review before sharing.</li>
              <li>In live AI mode, the necessary evidence is sent to the configured provider.</li>
              <li>Delete local data anytime from <Link to="/settings" className="text-primary hover:underline" data-testid="link-settings">Settings</Link>. Sessions are cookie-based and cannot be recovered once lost.</li>
            </ul>
            {c?.privacy_notice && <p className="mt-3 border-t pt-3 text-xs leading-relaxed" data-testid="text-privacy-notice">{c.privacy_notice}</p>}
          </Panel>
          <RecentAnalyses enabled={!!session.data} />
        </aside>
      </div>
    </div>
  );
}
