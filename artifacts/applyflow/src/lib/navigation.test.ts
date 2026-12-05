import { describe, expect, it } from 'vitest';
import { NAV_ITEMS, availabilityLabel, findNavItem, getAvailabilityCopy, isActivePath, isAvailable } from './navigation';

describe('navigation helpers', () => {
  it('marks phase 1-4 routes as available', () => {
    const avail = NAV_ITEMS.filter((i) => isAvailable(i)).map((i) => i.path);
    expect(avail).toEqual(['/', '/new-analysis', '/history', '/how-it-works', '/system', '/settings']);
  });
  it('labels future routes with their phase', () => {
    expect(availabilityLabel({ availableInPhase: 5 })).toBe('Phase 5');
    expect(availabilityLabel({ availableInPhase: 4 })).toBe('Available');
    expect(availabilityLabel({ availableInPhase: 1 })).toBe('Available');
  });
  it('keeps run routes under no top-level nav item', () => {
    expect(findNavItem('/runs/abc')).toBeUndefined();
    expect(isAvailable({ availableInPhase: 3 })).toBe(true);
  });
  it('finds nav items ignoring trailing slash', () => {
    expect(findNavItem('/history/')?.key).toBe('history');
    expect(findNavItem('/nope')).toBeUndefined();
  });
  it('only matches overview exactly', () => {
    expect(isActivePath('/', '/system')).toBe(false);
    expect(isActivePath('/system', '/system')).toBe(true);
  });
  it('has availability copy for every unavailable route', () => {
    for (const i of NAV_ITEMS.filter((n) => !isAvailable(n))) {
      expect(getAvailabilityCopy(i.key)?.whyNotYet).toBeTruthy();
    }
  });
});
