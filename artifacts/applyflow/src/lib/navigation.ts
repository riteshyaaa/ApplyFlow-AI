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
  /** Explicit release state for phases delivered out of sequence. */
  available?: boolean;
}

// Phase 6 is authorized independently; Phase 5 remains incomplete and unavailable.
export const CURRENT_PHASE = 6;

export const NAV_ITEMS: NavItem[] = [
  { key: 'overview', path: '/', label: 'Overview', group: 'workspace', availableInPhase: 1 },
  { key: 'new-analysis', path: '/new-analysis', label: 'New Analysis', group: 'workspace', availableInPhase: 3 },
  { key: 'applications', path: '/applications', label: 'Applications', group: 'workspace', availableInPhase: 5, available: false },
  { key: 'history', path: '/history', label: 'History', group: 'workspace', availableInPhase: 4 },
  { key: 'reliability-lab', path: '/reliability-lab', label: 'Reliability Lab', group: 'workspace', availableInPhase: 6, available: true },
  { key: 'how-it-works', path: '/how-it-works', label: 'How it works', group: 'platform', availableInPhase: 1 },
  { key: 'system', path: '/system', label: 'System status', group: 'platform', availableInPhase: 1 },
  { key: 'settings', path: '/settings', label: 'Settings', group: 'platform', availableInPhase: 1 },
];

export function isAvailable(item: Pick<NavItem, 'availableInPhase' | 'available'>, phase = CURRENT_PHASE): boolean {
  if (item.available !== undefined) return item.available;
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

export function availabilityLabel(item: Pick<NavItem, 'availableInPhase' | 'available'>, phase = CURRENT_PHASE): string {
  return isAvailable(item, phase) ? 'Available' : `Phase ${item.availableInPhase}`;
}

export interface AvailabilityCopy {
  title: string;
  summary: string;
  whatWillExist: string[];
  whyNotYet: string;
}

export const AVAILABILITY_COPY: Partial<Record<NavKey, AvailabilityCopy>> = {
  applications: {
    title: 'Applications',
    summary: 'A tracker for every role you apply to, linked to the analysis that shaped each application.',
    whatWillExist: ['Application records with status changes', 'Links back to the analysis run that produced them', 'Notes and follow-up dates'],
    whyNotYet: 'Phase 5 work is only partial and has not passed its acceptance checks. The tracker experience is not available yet.',
  },
  history: {
    title: 'History',
    summary: 'Owner-scoped history of real and synthetic workflow runs with status, timing, attempts and stored events.',
    whatWillExist: ['Run-by-run history with pagination and status filters', 'Safe per-step counts, attempts and errors', 'Inspect the stored execution or play a read-only historical replay'],
    whyNotYet: 'History is available in Phase 4. It does not include application-tracker records.',
  },
};

export function getAvailabilityCopy(key: NavKey): AvailabilityCopy | undefined {
  return AVAILABILITY_COPY[key];
}
