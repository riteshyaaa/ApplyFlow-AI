import { expect, test, type Page } from '@playwright/test';
import { spawn, type ChildProcess } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const workspace = resolve(fileURLToPath(new URL('../../../', import.meta.url)));
const evidenceDir = resolve(workspace, 'generated-artifacts/phase6-browser');
mkdirSync(evidenceDir, { recursive: true });

type Session = { page: Page; id: string; csrf: string };
const sessions: Session[] = [];
const workers = new Set<ChildProcess>();

async function openSession(page: Page): Promise<Session> {
  await page.goto('/reliability-lab');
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

function startWorker(): ChildProcess {
  const child = spawn('python', ['-m', 'backend.app.workflows.worker', '--queue', 'default'], {
    cwd: workspace,
    env: {
      ...process.env,
      APP_ENVIRONMENT: 'test',
      WORKFLOW_TEST_CONTROLS: 'true',
      WORKER_LEASE_SECONDS: '1',
      WORKER_HEARTBEAT_SECONDS: '0.1',
      WORKER_POLL_SECONDS: '0.02',
    },
    stdio: 'ignore',
  });
  workers.add(child);
  child.once('exit', () => workers.delete(child));
  return child;
}

async function stopWorker(child: ChildProcess) {
  if (child.exitCode !== null || child.signalCode !== null) return;
  child.kill('SIGTERM');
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

async function getRunRecord(page: Page, runId: string) {
  return page.evaluate(async (id) => {
    const response = await fetch(`/api/v1/runs/${id}`);
    if (!response.ok) throw new Error(`Run request failed: ${response.status}`);
    return response.json();
  }, runId);
}

async function getRunSteps(page: Page, runId: string) {
  return page.evaluate(async (id) => {
    const response = await fetch(`/api/v1/runs/${id}/steps`);
    if (!response.ok) throw new Error(`Steps request failed: ${response.status}`);
    return response.json();
  }, runId);
}

async function getRunHistory(page: Page, runId: string) {
  return page.evaluate(async (id) => {
    const response = await fetch(`/api/v1/runs/${id}/history?cursor=0&limit=200`);
    if (!response.ok) throw new Error(`History request failed: ${response.status}`);
    return response.json();
  }, runId);
}

async function selectExperiment(page: Page, scenarioId: string) {
  await page.goto('/reliability-lab');
  await expect(page.getByTestId('scenario-option-rate_limit_retry')).toBeVisible();
  await page.getByTestId('sample-option-analyst-sample-v1').click();
  await page.getByTestId(`scenario-option-${scenarioId}`).click();
  await page.getByTestId('button-create-reliability-run').click();
  await expect(page).toHaveURL(/\/reliability-lab\/runs\/[0-9a-f-]+$/);
  return page.url().split('/').at(-1)!;
}

test.beforeEach(async ({ page }) => {
  sessions.length = 0;
  workers.clear();
  const session = await openSession(page);
  expect(session.id).toBeTruthy();
  startWorker();
});

test.afterEach(async () => {
  await Promise.all([...workers].map(stopWorker));
  for (const session of sessions) {
    try {
      await session.page.evaluate(async (csrf) => fetch('/api/v1/session', {
        method: 'DELETE',
        headers: { 'X-CSRF-Token': csrf },
      }), session.csrf);
    } catch {
      // Session cleanup is best-effort when a test intentionally navigates away.
    }
  }
});

test('Phase 6: durable execution, recovery, privacy and responsive layout', async ({ page }) => {
  const providerRequests: string[] = [];
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.hostname.includes('openai') || /\/v1\/(chat|responses|embeddings)/.test(url.pathname)) {
      providerRequests.push(`${request.method()} ${url.hostname}${url.pathname}`);
    }
  });

  await page.goto('/reliability-lab');
  await expect(page.getByTestId('sample-option-analyst-sample-v1')).toBeVisible();
  for (const width of [320, 375, 768, 1440]) {
    await page.setViewportSize({ width, height: 950 });
    const dimensions = await page.evaluate(() => {
      const offenders = [...document.querySelectorAll<HTMLElement>('body *')]
        .map((element) => {
          const rect = element.getBoundingClientRect();
          return {
            tag: element.tagName,
            testId: element.dataset.testid,
            className: element.className.toString().slice(0, 100),
            right: Math.round(rect.right),
            width: Math.round(rect.width),
          };
        })
        .filter((element) => element.right > innerWidth + 1)
        .slice(0, 8);
      return { viewport: innerWidth, page: document.documentElement.scrollWidth, offenders };
    });
    expect(dimensions.page, JSON.stringify(dimensions)).toBeLessThanOrEqual(dimensions.viewport);
  }
  await page.setViewportSize({ width: 1440, height: 1000 });

  const rateLimitRunId = await selectExperiment(page, 'rate_limit_retry');
  await expect(page.getByTestId('status-reliability-run')).toContainText('COMPLETED', { timeout: 45_000 });
  const run = await getRunRecord(page, rateLimitRunId);
  const rateLimitSteps = await getRunSteps(page, rateLimitRunId);
  expect(run.workflow_type).toBe('deterministic_development');
  expect(run.status).toBe('COMPLETED');
  expect(rateLimitSteps[5].attempt_count).toBe(2);
  expect(rateLimitSteps.slice(0, 5).every((step: any) => step.status === 'SUCCEEDED' && step.attempt_count === 1)).toBe(true);
  const history = await getRunHistory(page, rateLimitRunId);
  expect(history.items.some((event: any) => event.event_type.startsWith('provider.'))).toBe(false);
  expect(providerRequests).toEqual([]);

  await page.screenshot({ path: resolve(evidenceDir, 'completed-rate-limit-run.png'), fullPage: true });
  for (const width of [320, 375, 768]) {
    await page.setViewportSize({ width, height: 900 });
    const dimensions = await page.evaluate(() => {
      const offenders = [...document.querySelectorAll<HTMLElement>('body *')]
        .map((element) => {
          const rect = element.getBoundingClientRect();
          return {
            tag: element.tagName,
            testId: element.dataset.testid,
            className: element.className.toString().slice(0, 100),
            right: Math.round(rect.right),
            width: Math.round(rect.width),
          };
        })
        .filter((element) => element.right > innerWidth + 1)
        .slice(0, 8);
      return { viewport: innerWidth, page: document.documentElement.scrollWidth, offenders };
    });
    expect(dimensions.page, JSON.stringify(dimensions)).toBeLessThanOrEqual(dimensions.viewport);
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.getByTestId('link-live-execution').click();
  await expect(page.getByTestId('graph-workflow')).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/runs/${rateLimitRunId}$`));

  let runId = await selectExperiment(page, 'manual_retry');
  await expect(page.getByTestId('status-reliability-run')).toContainText('FAILED', { timeout: 30_000 });
  await expect(page.getByTestId('button-lab-retry')).toBeVisible();
  await page.getByTestId('button-lab-retry').click();
  await expect(page.getByTestId('status-reliability-run')).toContainText('COMPLETED', { timeout: 30_000 });
  let steps = await getRunSteps(page, runId);
  expect(steps[5].attempt_count).toBe(2);
  expect(steps.slice(0, 5).every((step: any) => step.attempt_count === 1)).toBe(true);

  runId = await selectExperiment(page, 'pause_resume');
  await expect(page.getByTestId('status-reliability-run')).toContainText('WAITING_FOR_INPUT', { timeout: 30_000 });
  await expect(page.getByTestId('button-lab-resume')).toBeVisible();
  await page.getByTestId('button-lab-resume').click();
  await expect(page.getByTestId('status-reliability-run')).toContainText('COMPLETED', { timeout: 30_000 });
  steps = await getRunSteps(page, runId);
  expect(steps[5].attempt_count).toBe(2);
  expect(steps.slice(0, 5).every((step: any) => step.attempt_count === 1)).toBe(true);

  runId = await selectExperiment(page, 'cancel_running_step');
  await expect(page.getByTestId('status-reliability-run')).toContainText('RUNNING', { timeout: 30_000 });
  await expect(page.getByTestId('button-lab-cancel')).toBeVisible();
  await page.getByTestId('button-lab-cancel').click();
  await page.getByTestId('button-confirm-lab-cancel').click();
  await expect(page.getByTestId('status-reliability-run')).toContainText('CANCELED', { timeout: 30_000 });
  steps = await getRunSteps(page, runId);
  expect(steps.slice(0, 5).every((step: any) => step.status === 'SUCCEEDED')).toBe(true);
  expect(steps[5].status).toBe('CANCELED');
});
