import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test, type Page } from '@playwright/test';

const workspace = resolve(fileURLToPath(new URL('../../../', import.meta.url)));
const evidenceDir = resolve(workspace, 'generated-artifacts/phase4-browser');
mkdirSync(evidenceDir, { recursive: true });

type Session = { page: Page; id: string; csrf: string };
type Run = { run_id: string; resume_id: string | null; queue: string };
const sessions: Session[] = [];
const workers = new Set<ChildProcess>();

async function openSession(page: Page): Promise<Session> {
  await page.goto('/');
  await expect(page.getByTestId('text-sidebar-workspace')).toContainText('Personal workspace');
  const session = await page.evaluate(async () => {
    const response = await fetch('/api/v1/session');
    if (!response.ok) throw new Error(`Session request failed: ${response.status}`);
    return response.json();
  });
  const result = { page, id: session.id as string, csrf: session.csrf_token as string };
  sessions.push(result);
  return result;
}

function seedRun(
  owner: string,
  kind = 'synthetic',
  options: { scenario?: string; step?: string; delay?: number; backoff?: number; queue?: string; job?: string } = {},
): Run {
  const queue = options.queue ?? `browser-${crypto.randomUUID().replaceAll('-', '')}`;
  const output = execFileSync('python', [
    '-m', 'backend.tests.browser_fixtures', 'create', owner, queue, kind,
    options.scenario ?? '', options.step ?? 'generate_materials',
    String(options.delay ?? 0.5), String(options.backoff ?? 0.01),
    options.job ?? '',
  ], {
    cwd: workspace,
    encoding: 'utf8',
    env: { ...process.env, APP_ENVIRONMENT: 'test', WORKFLOW_TEST_CONTROLS: 'true' },
  });
  return JSON.parse(output.trim()) as Run;
}

function startWorker(queue: string, manualInput = false): ChildProcess {
  const moduleName = manualInput ? 'backend.tests.browser_worker' : 'backend.app.workflows.worker';
  const child = spawn('python', ['-m', moduleName, '--queue', queue], {
    cwd: workspace,
    env: {
      ...process.env,
      APP_ENVIRONMENT: 'test',
      WORKFLOW_TEST_CONTROLS: 'true',
      WORKER_LEASE_SECONDS: '1',
      WORKER_HEARTBEAT_SECONDS: '0.1',
      WORKER_POLL_SECONDS: '0.02',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  workers.add(child);
  child.once('exit', () => workers.delete(child));
  return child;
}

async function stopWorker(child: ChildProcess, signal: NodeJS.Signals = 'SIGTERM') {
  if (child.exitCode !== null || child.signalCode !== null) return;
  child.kill(signal);
  await new Promise<void>((resolveExit) => {
    const timeout = setTimeout(() => {
      if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
      resolveExit();
    }, 4_000);
    child.once('exit', () => {
      clearTimeout(timeout);
      resolveExit();
    });
  });
}

async function snapshot(page: Page, runId: string) {
  return page.evaluate(async (id) => {
    const response = await fetch(`/api/v1/runs/${id}/snapshot`);
    if (!response.ok) throw new Error(`Snapshot request failed: ${response.status}`);
    return response.json();
  }, runId);
}

async function observations(page: Page, runId: string, through?: number) {
  const query = through == null ? 'cursor=0&limit=200' : `cursor=0&limit=200&through=${through}`;
  return page.evaluate(async ({ id, queryString }) => {
    const response = await fetch(`/api/v1/runs/${id}/observations?${queryString}`);
    if (!response.ok) throw new Error(`Observation request failed: ${response.status}`);
    return response.json();
  }, { id: runId, queryString: query });
}

async function waitForStatus(page: Page, runId: string, status: string, timeout = 40_000) {
  await expect.poll(async () => (await snapshot(page, runId)).run.status, { timeout, intervals: [100, 250, 500] }).toBe(status);
}

async function assertGraphMatchesSnapshot(page: Page, runId: string) {
  const data = await snapshot(page, runId);
  const labels: Record<string, string> = {
    SUCCEEDED: 'Succeeded', RUNNING: 'Running', RETRYING: 'Retrying',
    FAILED: 'Failed', SKIPPED: 'Skipped', WAITING_FOR_INPUT: 'Waiting for input',
  };
  for (const step of data.steps) {
    const node = page.getByTestId(`node-step-${step.step_key}`);
    await expect(node).toContainText(labels[step.status] ?? step.status);
    if (step.attempt_count > 0) await expect(node).toContainText(`${step.attempt_count} attempt`);
    if (step.checkpoint_available) await expect(node).toContainText('checkpoint');
  }
}

function formatDuration(value: number | null) {
  if (value == null || !Number.isFinite(value)) return 'unavailable';
  if (value < 1000) return `${Math.round(value)} ms`;
  if (value < 60_000) return `${(value / 1000).toFixed(2)} s`;
  const minutes = Math.floor(value / 60_000);
  const seconds = Math.round((value % 60_000) / 1000);
  if (minutes < 60) return `${minutes} min ${seconds} s`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

async function tabUntil(page: Page, testId: string, limit = 80) {
  for (let index = 0; index < limit; index++) {
    const active = await page.evaluate(() => (document.activeElement as HTMLElement | null)?.dataset.testid ?? null);
    if (active === testId) return true;
    await page.keyboard.press('Tab');
  }
  return false;
}

test.beforeEach(async ({ page }) => {
  sessions.length = 0;
  workers.clear();
  const session = await openSession(page);
  expect(session.id).toBeTruthy();
});

test.afterEach(async () => {
  await Promise.all([...workers].map((worker) => stopWorker(worker)));
  for (const session of sessions) {
    try {
      await session.page.evaluate(async (csrf) => fetch('/api/v1/session', {
        method: 'DELETE',
        headers: { 'X-CSRF-Token': csrf },
      }), session.csrf);
    } catch {
      // A scenario may intentionally delete its own session.
    }
  }
});

test('A: refresh restores the same run and completed checkpoints', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'synthetic', { scenario: 'delay', step: 'persist_results', delay: 4 });
  const worker = startWorker(run.queue);
  await page.goto(`/runs/${run.run_id}`);
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'live');
  await expect(page.getByTestId('text-step-progress')).toContainText('7 of 8 steps completed');

  const before = await snapshot(page, run.run_id);
  expect(before.steps.slice(0, 7).every((step: any) => step.status === 'SUCCEEDED' && step.checkpoint_available)).toBe(true);
  await page.reload();
  await expect(page).toHaveURL(new RegExp(run.run_id));
  await expect(page.getByTestId('text-step-progress')).toContainText('7 of 8 steps completed');
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'live');
  await waitForStatus(page, run.run_id, 'COMPLETED');
  await expect(page.getByTestId('text-step-progress')).toContainText('8 of 8 steps completed');

  const after = await snapshot(page, run.run_id);
  expect(after.last_event_sequence).toBeGreaterThan(before.last_event_sequence);
  expect(after.steps.every((step: any) => step.status === 'SUCCEEDED' && step.attempt_count === 1)).toBe(true);
  await assertGraphMatchesSnapshot(page, run.run_id);
  const history = await observations(page, run.run_id, after.last_event_sequence);
  const visible = await page.locator('[data-testid^="row-event-"]').evaluateAll((nodes) =>
    nodes.map((node) => Number((node as HTMLElement).dataset.testid?.replace('row-event-', ''))),
  );
  expect(visible).toEqual(history.items.map((event: any) => event.sequence_number));
  await page.screenshot({ path: resolve(evidenceDir, 'refresh-recovered-run.png'), fullPage: true });
  await stopWorker(worker);
});

test('B: SSE loss falls back to polling and restores without duplicate events', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'synthetic', { scenario: 'delay', step: 'persist_results', delay: 20 });
  const worker = startWorker(run.queue);
  await page.route('**/api/v1/runs/*/events*', (route) => route.abort());
  await page.goto(`/runs/${run.run_id}`);
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'polling', { timeout: 20_000 });
  await expect(page.getByTestId('text-polling-note')).toBeVisible();
  const whilePolling = await snapshot(page, run.run_id);
  expect(whilePolling.run.status).toBe('RUNNING');

  await page.unroute('**/api/v1/runs/*/events*');
  await page.getByTestId('button-reconnect').click();
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'live');
  await waitForStatus(page, run.run_id, 'COMPLETED', 35_000);
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'closed');
  const final = await snapshot(page, run.run_id);
  const history = await observations(page, run.run_id, final.last_event_sequence);
  const visible = await page.locator('[data-testid^="row-event-"]').evaluateAll((nodes) =>
    nodes.map((node) => Number((node as HTMLElement).dataset.testid?.replace('row-event-', ''))),
  );
  expect(visible).toEqual(history.items.map((event: any) => event.sequence_number));
  expect(new Set(visible).size).toBe(visible.length);
  await stopWorker(worker);
});

test('C: a rate-limit attempt and retry deadline are visible without losing prior checkpoints', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'synthetic', { scenario: 'rate_limit_once', step: 'generate_materials', backoff: 2 });
  const worker = startWorker(run.queue);
  await page.goto(`/runs/${run.run_id}`);
  await expect.poll(async () => (await snapshot(page, run.run_id)).run.status, { timeout: 20_000 }).toBe('RETRYING');
  const retrying = await snapshot(page, run.run_id);
  expect(retrying.run.next_attempt_at).toBeTruthy();
  expect(retrying.steps.slice(0, 5).every((step: any) => step.status === 'SUCCEEDED' && step.checkpoint_available)).toBe(true);
  await expect(page.getByText('Next attempt scheduled by the server')).toBeVisible();
  await expect(page.getByTestId('node-step-generate_materials')).toContainText('Retrying');
  await waitForStatus(page, run.run_id, 'COMPLETED', 30_000);
  const final = await snapshot(page, run.run_id);
  expect(final.steps.slice(0, 5).every((step: any) => step.status === 'SUCCEEDED' && step.attempt_count === 1)).toBe(true);
  expect(final.steps.find((step: any) => step.step_key === 'generate_materials')?.attempt_count).toBe(2);
  const history = await observations(page, run.run_id, final.last_event_sequence);
  expect(history.items.some((event: any) => event.event_type === 'step.retry_scheduled')).toBe(true);
  await assertGraphMatchesSnapshot(page, run.run_id);
  await stopWorker(worker);
});

test('D: an isolated worker crash recovers through the browser without repeating checkpoints', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'synthetic', { scenario: 'delay', step: 'persist_results', delay: 20 });
  const firstWorker = startWorker(run.queue);
  await page.goto(`/runs/${run.run_id}`);
  await expect(page.getByTestId('text-step-progress')).toContainText('7 of 8 steps completed', { timeout: 20_000 });
  const before = await snapshot(page, run.run_id);
  expect(before.steps.slice(0, 7).every((step: any) => step.checkpoint_available)).toBe(true);

  await stopWorker(firstWorker, 'SIGKILL');
  await new Promise((resolveDelay) => setTimeout(resolveDelay, 1_200));
  const recovery = execFileSync('python', ['-m', 'backend.tests.browser_fixtures', 'recover', run.queue], {
    cwd: workspace,
    encoding: 'utf8',
    env: { ...process.env, APP_ENVIRONMENT: 'test', WORKFLOW_TEST_CONTROLS: 'true' },
  });
  expect(JSON.parse(recovery).recovered).toBeGreaterThan(0);
  const replacement = startWorker(run.queue);
  await waitForStatus(page, run.run_id, 'COMPLETED', 35_000);
  const final = await snapshot(page, run.run_id);
  expect(final.steps.slice(0, 7).map((step: any) => [step.status, step.attempt_count, step.checkpoint_available]))
    .toEqual(before.steps.slice(0, 7).map((step: any) => ['SUCCEEDED', 1, true]));
  expect(final.steps[7].attempt_count).toBe(2);
  const history = await observations(page, run.run_id, final.last_event_sequence);
  const types = history.items.map((event: any) => event.event_type);
  expect(types).toContain('workflow.interrupted');
  expect(types).toContain('step.interrupted');
  expect(types).toContain('workflow.resumed');
  await assertGraphMatchesSnapshot(page, run.run_id);
  await stopWorker(replacement);
});

test('E: history opens results and immutable replay controls', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'analysis');
  const worker = startWorker(run.queue);
  await page.goto(`/runs/${run.run_id}`);
  await waitForStatus(page, run.run_id, 'COMPLETED', 35_000);
  const before = await snapshot(page, run.run_id);

  await page.goto('/history');
  await expect(page.getByTestId(`row-run-${run.run_id}`)).toBeVisible();
  await page.getByTestId(`link-run-${run.run_id}`).click();
  await expect(page.getByTestId('graph-workflow')).toBeVisible();
  await page.getByTestId('button-view-list').click();
  await page.getByTestId('row-step-parse_resume').click();
  await expect(page.getByTestId('panel-inspector')).toBeVisible();
  const inspectedStep = before.steps.find((step: any) => step.step_key === 'parse_resume');
  expect(inspectedStep).toBeTruthy();
  await expect(page.getByTestId('list-attempts')).toContainText(`Attempt ${inspectedStep.attempt_count}`);
  await expect(page.getByTestId('panel-inspector')).toContainText(formatDuration(inspectedStep.duration_ms));
  await expect(page.getByTestId('text-wall-clock')).toHaveText(formatDuration(before.timing.wall_clock_ms));
  await page.getByTestId('link-results').click();
  await expect(page.getByTestId('text-overall-score')).toBeVisible();
  await expect(page.getByTestId('input-material-0')).toBeVisible();
  await page.getByTestId('link-run-status').click();
  await expect(page.getByTestId('graph-workflow')).toBeVisible();

  const mutations: string[] = [];
  const externalRequests: string[] = [];
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/') && request.method() !== 'GET') mutations.push(request.method() + ' ' + url.pathname);
    if (!['127.0.0.1', 'localhost'].includes(url.hostname)) externalRequests.push(url.hostname);
  });
  await page.getByTestId('button-open-replay').click();
  await expect(page.getByTestId('text-replay-banner')).toBeVisible();
  await expect(page.getByTestId('button-replay-play')).toBeVisible();
  await page.getByTestId('button-replay-play').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('button-replay-pause')).toBeVisible();
  await page.getByTestId('button-replay-pause').focus();
  await page.keyboard.press('Enter');
  await page.getByTestId('button-replay-next').focus();
  await page.keyboard.press('Enter');
  await page.getByTestId('button-replay-prev').focus();
  await page.keyboard.press('Enter');
  const after = await snapshot(page, run.run_id);
  expect([after.last_event_sequence, after.completed_steps, after.steps.map((step: any) => step.checkpoint_available)])
    .toEqual([before.last_event_sequence, before.completed_steps, before.steps.map((step: any) => step.checkpoint_available)]);
  expect(mutations).toEqual([]);
  expect(externalRequests).toEqual([]);
  const stored = await observations(page, run.run_id, after.last_event_sequence);
  expect(stored.items.some((event: any) => event.event_type === 'provider.requested')).toBe(false);
  expect(stored.items.some((event: any) => event.event_type === 'workflow.completed')).toBe(true);
  await stopWorker(worker);
});

test('F: mobile layouts, accessible list, inspector, cancellation and themes', async ({ page }) => {
  const session = sessions[0];
  const run = seedRun(session.id, 'synthetic', { scenario: 'delay', step: 'persist_results', delay: 20 });
  const worker = startWorker(run.queue);
  const browserErrors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') browserErrors.push(message.text());
  });
  await page.goto(`/runs/${run.run_id}`);
  await expect(page.getByTestId('graph-workflow')).toBeVisible();
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'live');

  for (const width of [320, 375, 768]) {
    await page.setViewportSize({ width, height: 900 });
    const dimensions = await page.evaluate(() => {
      const width = window.innerWidth;
      const overflow = [...document.querySelectorAll<HTMLElement>('body *')]
        .map((element) => ({ tag: element.tagName, testid: element.dataset.testid, cls: element.className.toString().slice(0, 90), right: Math.round(element.getBoundingClientRect().right), scroll: element.scrollWidth }))
        .filter((item) => item.right > width + 1)
        .slice(0, 8);
      return { width, page: document.documentElement.scrollWidth, overflow };
    });
    expect(dimensions.page, JSON.stringify(dimensions)).toBeLessThanOrEqual(dimensions.width);
    await page.getByTestId('button-view-list').click();
    await expect(page.getByTestId('list-steps')).toBeVisible();
    await page.getByTestId('row-step-parse_resume').click();
    await expect(page.getByTestId('panel-inspector')).toBeVisible();
    const timelineWidth = await page.getByTestId('list-events').evaluate((node) => (node as HTMLElement).scrollWidth);
    expect(timelineWidth).toBeLessThanOrEqual(width);
  }

  await page.setViewportSize({ width: 320, height: 900 });
  await page.getByTestId('button-cancel-run').focus();
  await page.keyboard.press('Enter');
  await page.getByTestId('button-confirm-cancel').focus();
  await page.keyboard.press('Enter');
  await waitForStatus(page, run.run_id, 'CANCELED');

  await page.goto('/settings');
  expect(await page.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(false);
  await page.getByTestId('button-theme-dark').click();
  await page.getByTestId('button-save-preferences').click();
  await expect.poll(() => page.evaluate(() => document.documentElement.classList.contains('dark'))).toBe(true);
  await page.getByTestId('button-open-nav').click();
  await page.locator('[data-testid="link-nav-how-it-works"]:visible').click();
  const dark = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(dark).not.toBe('');
  await page.screenshot({ path: resolve(evidenceDir, 'mobile-dark-architecture.png'), fullPage: true });
  expect(browserErrors).toEqual([]);
  await stopWorker(worker);
});

test('G: keyboard navigation operates manual input, retry and dialogs', async ({ page }) => {
  const session = sessions[0];
  const inputRun = seedRun(session.id, 'analysis', { step: 'job_input' });
  const inputWorker = startWorker(inputRun.queue, true);
  await page.goto(`/runs/${inputRun.run_id}`);
  await waitForStatus(page, inputRun.run_id, 'WAITING_FOR_INPUT', 25_000);
  await page.setViewportSize({ width: 320, height: 900 });
  await expect(page.getByTestId('button-provide-input')).toBeVisible();
  const inputLayout = await page.evaluate(() => ({ viewport: innerWidth, page: document.documentElement.scrollWidth }));
  expect(inputLayout.page).toBeLessThanOrEqual(inputLayout.viewport);
  await page.getByTestId('input-provide-description').fill(
    'Required skills: Python and React. Experience: at least two years building accessible software. Responsibilities: deliver reliable applications.',
  );
  await page.getByTestId('button-provide-input').focus();
  await page.keyboard.press('Enter');
  await waitForStatus(page, inputRun.run_id, 'COMPLETED', 35_000);
  const inputFinal = await snapshot(page, inputRun.run_id);
  expect(inputFinal.steps.slice(0, 2).every((step: any) => step.checkpoint_available)).toBe(true);
  await stopWorker(inputWorker);

  await page.goto(`/runs/${inputRun.run_id}`);
  await page.keyboard.press('Tab');
  const firstFocus = await page.evaluate(() => {
    const element = document.activeElement as HTMLElement;
    const style = getComputedStyle(element);
    return {
      testId: element.dataset.testid,
      focusVisible: element.matches(':focus-visible'),
      outlined: style.outlineStyle !== 'none' && style.outlineWidth !== '0px',
      ring: style.boxShadow !== 'none',
    };
  });
  expect(firstFocus.testId).toBeTruthy();
  expect(firstFocus.focusVisible || firstFocus.outlined || firstFocus.ring).toBe(true);
  expect(await tabUntil(page, 'button-view-list')).toBe(true);
  await page.keyboard.press('Enter');
  expect(await tabUntil(page, 'row-step-parse_resume')).toBe(true);
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('row-step-parse_resume')).toHaveAttribute('aria-current', 'step');
  await expect(page.getByTestId('panel-inspector')).toContainText('Parse resume');

  const failedRun = seedRun(session.id, 'synthetic', { scenario: 'permanent', step: 'generate_materials' });
  const retryWorker = startWorker(failedRun.queue);
  await page.goto(`/runs/${failedRun.run_id}`);
  await waitForStatus(page, failedRun.run_id, 'FAILED', 25_000);
  const beforeRetry = await snapshot(page, failedRun.run_id);
  expect(await tabUntil(page, 'button-retry-run')).toBe(true);
  await page.keyboard.press('Enter');
  await expect.poll(async () => (await snapshot(page, failedRun.run_id)).last_event_sequence, { timeout: 8_000 })
    .toBeGreaterThan(beforeRetry.last_event_sequence);
  await waitForStatus(page, failedRun.run_id, 'FAILED', 20_000);
  const retried = await snapshot(page, failedRun.run_id);
  expect(retried.steps.slice(0, 5).every((step: any) => step.status === 'SUCCEEDED' && step.attempt_count === 1)).toBe(true);

  await page.goto('/settings');
  expect(await tabUntil(page, 'button-delete-session')).toBe(true);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('alertdialog')).toBeHidden();
  await expect(page.getByTestId('button-delete-session')).toBeFocused();
  await stopWorker(retryWorker);
});

test('H: foreign sessions cannot inspect, stream, or retain a deleted run', async ({ browser, page }) => {
  const owner = sessions[0];
  const privateMarker = 'BROWSER_PRIVATE_SOURCE_SENTINEL_7C91';
  const run = seedRun(owner.id, 'analysis', {
    job: `Required skills\nPython\nReact\nExperience\nAt least two years of professional software development.\nResponsibilities\nBuild accessible, reliable applications.\n${privateMarker}`,
  });
  const foreignContext = await browser.newContext();
  const foreignPage = await foreignContext.newPage();
  await openSession(foreignPage);
  const responses = await foreignPage.evaluate(async (id) => {
    const urls = [
      `/api/v1/runs/${id}/snapshot`,
      `/api/v1/runs/${id}/observations?cursor=0&limit=10`,
      `/api/v1/runs/${id}/attempts`,
      `/api/v1/runs/${id}/events?cursor=0&cursor_run_id=${id}`,
    ];
    const statuses = await Promise.all(urls.map(async (url) => (await fetch(url)).status));
    return statuses;
  }, run.run_id);
  expect(responses).toEqual([404, 404, 404, 404]);

  const browserLogs: string[] = [];
  page.on('console', (message) => browserLogs.push(message.text()));
  const worker = startWorker(run.queue);
  await page.goto(`/runs/${run.run_id}`);
  await expect(page.getByTestId('graph-workflow')).toBeVisible();
  await waitForStatus(page, run.run_id, 'COMPLETED', 35_000);
  const safeEvents = await observations(page, run.run_id);
  expect(JSON.stringify(safeEvents)).not.toContain(privateMarker);
  expect(browserLogs.join('\n')).not.toContain(privateMarker);
  await stopWorker(worker);

  const activeRun = seedRun(owner.id);
  await page.goto(`/runs/${activeRun.run_id}`);
  await expect(page.getByTestId('graph-workflow')).toBeVisible();
  await expect(page.getByTestId('status-connection')).toHaveAttribute('data-status', 'live');
  await page.evaluate((csrf) => fetch('/api/v1/session', {
    method: 'DELETE',
    headers: { 'X-CSRF-Token': csrf },
  }), owner.csrf);
  await expect(page.getByText('Access to this run ended')).toBeVisible({ timeout: 10_000 });
  await expect(page.getByTestId('graph-workflow')).toHaveCount(0);
  await foreignContext.close();
});
