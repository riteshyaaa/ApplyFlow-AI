import type { CompatibilityResult, Evidence, RunView, StepView } from '@workspace/api-client-react';

export const MATERIAL_TYPES = [
  'professional_summary',
  'cover_letter',
  'screening_answers',
  'resume_recommendations',
  'interview_questions',
] as const;
export type MaterialType = (typeof MATERIAL_TYPES)[number];

export const MATERIAL_LABELS: Record<MaterialType, string> = {
  professional_summary: 'Professional summary',
  cover_letter: 'Cover letter',
  screening_answers: 'Screening answers',
  resume_recommendations: 'Resume recommendations',
  interview_questions: 'Interview questions',
};

export const MIN_TEXT = 40;
export const DEFAULT_MAX_UPLOAD = 5 * 1024 * 1024;
export const MAX_QUESTIONS = 10;
export const MAX_QUESTION_CHARS = 1000;

export type RunStatus =
  | 'QUEUED' | 'RUNNING' | 'RETRYING' | 'WAITING_FOR_INPUT' | 'COMPLETED' | 'FAILED' | 'CANCELED' | 'INTERRUPTED';

export const TERMINAL_STATUSES = new Set(['COMPLETED', 'FAILED', 'CANCELED']);

export function normStatus(s: string | null | undefined): string {
  return (s ?? '').toUpperCase();
}
export function isTerminal(s: string | null | undefined): boolean {
  return TERMINAL_STATUSES.has(normStatus(s));
}
export function canRetry(run: Pick<RunView, 'status'> | undefined): boolean {
  return !!run && normStatus(run.status) === 'FAILED';
}
export function canCancel(run: Pick<RunView, 'status'> | undefined): boolean {
  return !!run && !isTerminal(run.status);
}
export function needsJobInput(run: Pick<RunView, 'status' | 'error_code'> | undefined): boolean {
  return !!run && normStatus(run.status) === 'WAITING_FOR_INPUT' && run.error_code === 'JOB_INPUT_REQUIRED';
}

export const STATUS_LABEL: Record<string, string> = {
  QUEUED: 'Queued', RUNNING: 'Running', RETRYING: 'Retrying', WAITING_FOR_INPUT: 'Waiting for input',
  COMPLETED: 'Completed', FAILED: 'Failed', CANCELED: 'Canceled', INTERRUPTED: 'Interrupted',
  PENDING: 'Pending', SUCCEEDED: 'Succeeded', SKIPPED: 'Skipped',
};
export function statusLabel(s: string | null | undefined): string {
  const n = normStatus(s);
  return STATUS_LABEL[n] ?? (n ? n.toLowerCase().replace(/_/g, ' ') : 'Unknown');
}
export type StatusTone = 'neutral' | 'primary' | 'planned' | 'ok' | 'down';
export function statusTone(s: string | null | undefined): StatusTone {
  const n = normStatus(s);
  if (n === 'COMPLETED' || n === 'SUCCEEDED') return 'ok';
  if (n === 'FAILED' || n === 'CANCELED') return 'down';
  if (n === 'WAITING_FOR_INPUT' || n === 'RETRYING' || n === 'INTERRUPTED') return 'planned';
  if (n === 'RUNNING') return 'primary';
  return 'neutral';
}

export function summarizeSteps(steps: StepView[] | undefined) {
  const sorted = [...(steps ?? [])].sort((a, b) => a.step_order - b.step_order);
  const completed = sorted.filter((s) => normStatus(s.status) === 'SUCCEEDED').length;
  const current =
    sorted.find((s) => ['RUNNING', 'RETRYING'].includes(normStatus(s.status))) ??
    sorted.find((s) => normStatus(s.status) === 'FAILED') ??
    sorted.find((s) => normStatus(s.status) === 'PENDING');
  return { sorted, completed, total: sorted.length, current };
}

export function humanizeKey(k: string): string {
  const t = k.replace(/[_-]+/g, ' ').trim();
  return t ? t[0].toUpperCase() + t.slice(1) : k;
}

/* ---------- input validation (client-side guidance; server is authoritative) ---------- */

export function isSupportedJobUrl(raw: string, hosts: string[]): boolean {
  let u: URL;
  try { u = new URL(raw.trim()); } catch { return false; }
  if (u.protocol !== 'https:' || u.username || u.password || (u.port && u.port !== '443') || raw.includes('\\')) return false;
  const h = u.hostname.toLowerCase();
  return hosts.some((x) => h === x.toLowerCase());
}

export interface FileCheck { ok: boolean; error?: string }
export function checkResumeFile(file: { name: string; size: number; type: string }, maxBytes = DEFAULT_MAX_UPLOAD): FileCheck {
  const name = file.name.toLowerCase();
  const isPdf = name.endsWith('.pdf');
  const isTxt = name.endsWith('.txt');
  if (!isPdf && !isTxt) return { ok: false, error: 'Only PDF or TXT files are accepted.' };
  if (file.size === 0) return { ok: false, error: 'The file is empty.' };
  if (file.size > maxBytes) return { ok: false, error: `File exceeds ${(maxBytes / 1024 / 1024).toFixed(0)} MB.` };
  return { ok: true };
}

export interface AnalysisFormInput {
  resumeMode: 'file' | 'paste';
  hasFile: boolean;
  fileError?: string;
  resumeText: string;
  maxResumeChars: number;
  jobDescription: string;
  jobUrl: string;
  maxJobChars: number;
  supportedHosts: string[];
  questions: string[];
  materials: string[];
  provider: 'openai' | 'deterministic_test';
  liveAvailable: boolean;
  consent: boolean;
}

export function validateAnalysisForm(f: AnalysisFormInput): Record<string, string> {
  const e: Record<string, string> = {};
  if (f.resumeMode === 'file') {
    if (!f.hasFile) e.resume = 'Choose a PDF or TXT resume.';
    else if (f.fileError) e.resume = f.fileError;
  } else {
    const t = f.resumeText.trim();
    if (t.length < MIN_TEXT) e.resume = `Pasted resume must be at least ${MIN_TEXT} characters.`;
    else if (t.length > f.maxResumeChars) e.resume = `Pasted resume exceeds ${f.maxResumeChars.toLocaleString()} characters.`;
  }
  const jd = f.jobDescription.trim();
  const url = f.jobUrl.trim();
  if (jd.length > f.maxJobChars) e.job = `Job description exceeds ${f.maxJobChars.toLocaleString()} characters.`;
  else if (jd.length < MIN_TEXT) {
    if (!url) e.job = `Paste a job description of at least ${MIN_TEXT} characters, or a supported job URL.`;
    else if (!isSupportedJobUrl(url, f.supportedHosts)) e.job = 'That URL host is not supported. Paste the description instead.';
    if (jd.length > 0 && url && isSupportedJobUrl(url, f.supportedHosts)) {
      e.job = `Description is under ${MIN_TEXT} characters. Clear it to rely on the URL, or add more text.`;
    }
  }
  if (url && !e.job && !isSupportedJobUrl(url, f.supportedHosts) && jd.length >= MIN_TEXT) {
    e.jobUrl = 'URL host is not supported; remove it or use the pasted description only.';
  }
  const qs = f.questions.filter((q) => q.trim());
  if (qs.length > MAX_QUESTIONS) e.questions = `At most ${MAX_QUESTIONS} screening questions.`;
  else if (qs.some((q) => q.length > MAX_QUESTION_CHARS)) e.questions = `Each question must be ${MAX_QUESTION_CHARS} characters or fewer.`;
  if (f.materials.some((m) => !(MATERIAL_TYPES as readonly string[]).includes(m))) e.materials = 'Unknown material type selected.';
  if (f.provider === 'openai') {
    if (!f.liveAvailable) e.provider = 'Live AI is not available on this server. Choose local test mode explicitly.';
    else if (!f.consent) e.consent = 'Live AI requires your explicit consent.';
  }
  return e;
}

/* ---------- results helpers ---------- */

export function isInsufficient(c: Pick<CompatibilityResult, 'state' | 'overall_score'>): boolean {
  return c.state === 'insufficient_information' || c.overall_score === null;
}

export function indexEvidence(...lists: (Evidence[] | undefined)[]): Map<string, Evidence> {
  const m = new Map<string, Evidence>();
  for (const l of lists) for (const e of l ?? []) if (!m.has(e.id)) m.set(e.id, e);
  return m;
}

export function providerLabel(mode: string): string {
  const m = mode.toLowerCase();
  if (m.includes('deterministic') || m.includes('test')) return 'Local deterministic test mode (no live AI)';
  if (m.includes('openai')) return 'Live AI (OpenAI)';
  return mode;
}
