import { describe, expect, it } from 'vitest';
import {
  canCancel, canRetry, checkResumeFile, isInsufficient, isSupportedJobUrl, isTerminal, needsJobInput,
  statusLabel, summarizeSteps, validateAnalysisForm, type AnalysisFormInput,
} from './analysis';
import type { StepView } from '@workspace/api-client-react';

const base: AnalysisFormInput = {
  resumeMode: 'paste', hasFile: false, resumeText: 'x'.repeat(60), maxResumeChars: 50000,
  jobDescription: 'y'.repeat(60), jobUrl: '', maxJobChars: 40000, supportedHosts: ['boards.greenhouse.io'],
  questions: [], materials: ['cover_letter'], provider: 'deterministic_test', liveAvailable: true, consent: false,
};

describe('analysis form validation', () => {
  it('accepts a valid deterministic submission', () => {
    expect(validateAnalysisForm(base)).toEqual({});
  });
  it('rejects short pasted resume and short job without URL', () => {
    const e = validateAnalysisForm({ ...base, resumeText: 'short', jobDescription: 'short' });
    expect(e.resume).toBeTruthy();
    expect(e.job).toBeTruthy();
  });
  it('accepts a supported job URL instead of description', () => {
    expect(validateAnalysisForm({ ...base, jobDescription: '', jobUrl: 'https://boards.greenhouse.io/x/jobs/1' })).toEqual({});
    expect(validateAnalysisForm({ ...base, jobDescription: '', jobUrl: 'https://example.com/j' }).job).toBeTruthy();
  });
  it('requires explicit consent for live AI and never falls back', () => {
    expect(validateAnalysisForm({ ...base, provider: 'openai' }).consent).toBeTruthy();
    expect(validateAnalysisForm({ ...base, provider: 'openai', consent: true })).toEqual({});
    expect(validateAnalysisForm({ ...base, provider: 'openai', consent: true, liveAvailable: false }).provider).toBeTruthy();
  });
  it('bounds screening questions', () => {
    expect(validateAnalysisForm({ ...base, questions: Array(11).fill('q') }).questions).toBeTruthy();
    expect(validateAnalysisForm({ ...base, questions: ['z'.repeat(1001)] }).questions).toBeTruthy();
  });
  it('checks files', () => {
    expect(checkResumeFile({ name: 'a.pdf', size: 10, type: 'application/pdf' }).ok).toBe(true);
    expect(checkResumeFile({ name: 'a.docx', size: 10, type: '' }).ok).toBe(false);
    expect(checkResumeFile({ name: 'a.txt', size: 6 * 1024 * 1024, type: 'text/plain' }).ok).toBe(false);
  });
  it('accepts only exact allowlisted HTTPS hosts without credentials or custom ports', () => {
    expect(isSupportedJobUrl('https://jobs.lever.co/a', ['jobs.lever.co'])).toBe(true);
    for (const url of ['http://jobs.lever.co/a', 'https://child.jobs.lever.co/a', 'https://user:password@jobs.lever.co/a', 'https://jobs.lever.co:8443/a', 'https://jobs.lever.co.evil.test/a']) {
      expect(isSupportedJobUrl(url, ['jobs.lever.co'])).toBe(false);
    }
  });
});

describe('run status helpers', () => {
  it('classifies terminal and controls', () => {
    expect(isTerminal('COMPLETED')).toBe(true);
    expect(isTerminal('WAITING_FOR_INPUT')).toBe(false);
    expect(canRetry({ status: 'FAILED' })).toBe(true);
    expect(canRetry({ status: 'RUNNING' })).toBe(false);
    expect(canCancel({ status: 'RUNNING' })).toBe(true);
    expect(canCancel({ status: 'CANCELED' })).toBe(false);
    expect(needsJobInput({ status: 'WAITING_FOR_INPUT', error_code: 'JOB_INPUT_REQUIRED' })).toBe(true);
    expect(statusLabel('WAITING_FOR_INPUT')).toBe('Waiting for input');
  });
  it('summarizes steps from actual statuses', () => {
    const mk = (k: string, o: number, s: string) => ({ step_key: k, step_order: o, status: s } as StepView);
    const r = summarizeSteps([mk('b', 2, 'RUNNING'), mk('a', 1, 'SUCCEEDED'), mk('c', 3, 'SKIPPED')]);
    expect(r.completed).toBe(1);
    expect(r.total).toBe(3);
    expect(r.current?.step_key).toBe('b');
  });
});

describe('insufficient compatibility state', () => {
  it('treats null score or insufficient state as insufficient', () => {
    expect(isInsufficient({ state: 'insufficient_information', overall_score: null })).toBe(true);
    expect(isInsufficient({ state: 'scored', overall_score: null })).toBe(true);
    expect(isInsufficient({ state: 'scored', overall_score: 61.4 })).toBe(false);
  });
});
