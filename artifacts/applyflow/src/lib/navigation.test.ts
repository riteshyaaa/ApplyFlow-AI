import { describe, expect, it } from 'vitest';
import { NAV_ITEMS, availabilityLabel, findNavItem, getAvailabilityCopy, isActivePath, isAvailable } from './navigation';

describe('navigation helpers', () => {
  it('marks only phase 1 routes as available', () => {
    const avail = NAV_ITEMS.filter((i) => isAvailable(i)).map((i) => i.path);
    expect(avail).toEqual(['/', '/how-it-works', '/system', '/settings']);
  });
  it('labels future routes with their phase', () => {
    expect(availabilityLabel({ availableInPhase: 3 })).toBe('Phase 3');
    expect(availabilityLabel({ availableInPhase: 1 })).toBe('Available');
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
