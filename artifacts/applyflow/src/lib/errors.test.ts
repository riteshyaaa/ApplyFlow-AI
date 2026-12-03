import { describe, expect, it } from 'vitest';
import { classifyStatus, describeError } from './errors';

describe('describeError', () => {
  it('reads structured safe errors', () => {
    const d = describeError({ status: 403, data: { error: { code: 'csrf', message: 'Bad token', request_id: 'r1' } } });
    expect(d).toMatchObject({ status: 403, code: 'csrf', message: 'Bad token', requestId: 'r1' });
  });
  it('handles network failures', () => {
    expect(describeError(new TypeError('Failed to fetch')).title).toBe('Network unreachable');
  });
  it('handles 5xx without body', () => {
    expect(describeError({ status: 503, data: null }).message).toContain('503');
  });
  it('handles non-objects', () => {
    expect(describeError(undefined).message).toBe('An unexpected error occurred.');
  });
});

describe('classifyStatus', () => {
  it('maps values', () => {
    expect(classifyStatus('ok')).toBe('ok');
    expect(classifyStatus('ERROR')).toBe('down');
    expect(classifyStatus(undefined)).toBe('unknown');
  });
});
