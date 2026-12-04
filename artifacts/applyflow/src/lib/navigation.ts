export type NavKey =
  | 'overview' | 'new-analysis' | 'applications' | 'history'
  | 'reliability-lab' | 'how-it-works' | 'system' | 'settings';

export interface NavItem {
  key: NavKey;
  path: string;
  label: string;
  group: 'workspace' | 'platform';
  /** Phase in which the destination becomes functional. */
  availableInPhase: number;
}

export const CURRENT_PHASE = 2;

export const NAV_ITEMS: NavItem[] = [
  { key: 'overview', path: '/', label: 'Overview', group: 'workspace', availableInPhase: 1 },
  { key: 'new-analysis', path: '/new-analysis', label: 'New Analysis', group: 'workspace', availableInPhase: 3 },
  { key: 'applications', path: '/applications', label: 'Applications', group: 'workspace', availableInPhase: 5 },
  { key: 'history', path: '/history', label: 'History', group: 'workspace', availableInPhase: 4 },
  { key: 'reliability-lab', path: '/reliability-lab', label: 'Reliability Lab', group: 'workspace', availableInPhase: 6 },
  { key: 'how-it-works', path: '/how-it-works', label: 'How it works', group: 'platform', availableInPhase: 1 },
  { key: 'system', path: '/system', label: 'System status', group: 'platform', availableInPhase: 1 },
  { key: 'settings', path: '/settings', label: 'Settings', group: 'platform', availableInPhase: 1 },
];

export function isAvailable(item: Pick<NavItem, 'availableInPhase'>, phase = CURRENT_PHASE): boolean {
  return item.availableInPhase <= phase;
}

export function findNavItem(pathname: string): NavItem | undefined {
  const clean = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  return NAV_ITEMS.find((i) => i.path === clean);
}

export function isActivePath(itemPath: string, pathname: string): boolean {
  if (itemPath === '/') return pathname === '/';
  return pathname === itemPath || pathname.startsWith(itemPath + '/');
}

export function availabilityLabel(item: Pick<NavItem, 'availableInPhase'>, phase = CURRENT_PHASE): string {
  return isAvailable(item, phase) ? 'Available' : `Phase ${item.availableInPhase}`;
}

export interface AvailabilityCopy {
  title: string;
  summary: string;
  whatWillExist: string[];
  whyNotYet: string;
}

export const AVAILABILITY_COPY: Partial<Record<NavKey, AvailabilityCopy>> = {
  'new-analysis': {
    title: 'New Analysis',
    summary: 'Paste a job description and your resume, then watch each processing step run in the open.',
    whatWillExist: [
      'Resume and job description intake with validation',
      'A step-by-step run view showing each stage as it actually executes',
      'Inputs, outputs and timing recorded per step, never hidden behind a spinner',
    ],
    whyNotYet: 'Phase 2 provides a real durable engine through the development API using synthetic markers only. Resume processing and AI are not connected; this form becomes available in Phase 3.',
  },
  applications: {
    title: 'Applications',
    summary: 'A tracker for every role you apply to, linked to the analysis that shaped each application.',
    whatWillExist: ['Application records with status changes', 'Links back to the analysis run that produced them', 'Notes and follow-up dates'],
    whyNotYet: 'Application storage depends on real resume/job analysis. No application data is collected or shown in Phase 2.',
  },
  history: {
    title: 'History',
    summary: 'A durable log of past workflow runs, including what each step received and returned.',
    whatWillExist: ['Run-by-run audit trail', 'Per-step inputs, outputs and errors', 'Re-open a past run to see exactly what happened'],
    whyNotYet: 'Development run history is persisted and available through the REST API in Phase 2. This user-facing history interface arrives with the live execution experience in Phase 4.',
  },
  'reliability-lab': {
    title: 'Reliability Lab',
    summary: 'Controlled experiments that show how the system behaves when steps fail, retry or time out.',
    whatWillExist: ['Inject failures into individual workflow steps', 'Observe retries and fallbacks as they occur', 'Compare outcomes across configurations'],
    whyNotYet: 'Failure handling needs a real engine first. Phase 6 will use clearly labeled, isolated failure injection with real execution, persistence and recovery—not a simulated workflow.',
  },
};

export function getAvailabilityCopy(key: NavKey): AvailabilityCopy | undefined {
  return AVAILABILITY_COPY[key];
}
