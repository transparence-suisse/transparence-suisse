import { describe, it, expect } from 'vitest';
import { FACTION } from './lib/badge_parse.mjs';

describe('badge register parser', () => {
  it('accepts a member line whose party group the register leaves blank', () => {
    // 14.12.2026 edition: "Buffat Michaël ... / VD" — dropping the member lost one of 200
    expect(FACTION.test('V / SG')).toBe(true);
    expect(FACTION.test('RL / ZH')).toBe(true);
    expect(FACTION.test('/ VD')).toBe(true);
    expect(FACTION.test('Invité/e:')).toBe(false);
    expect(FACTION.test('Persönliche/r Mitarbeiter/in')).toBe(false);
  });
});
