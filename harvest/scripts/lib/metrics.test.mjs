import { describe, it, expect } from 'vitest';
import { classifyBill, classifyBillCached, paidTiesBySector, matchParty, cohesion, committeeDomain, partyMajority, findingStrength, hypergeomTail } from './metrics.mjs';

describe('hypergeomTail', () => {
  it('matches a hand-computed exact value', () => {
    // N=10, K=4, n=5, P(X>=3) = (C(4,3)C(6,2)+C(4,4)C(6,1))/C(10,5) = 66/252
    expect(hypergeomTail(3, 10, 4, 5)).toBeCloseTo(66 / 252, 10);
  });
  it('handles edges: k<=0 is certain, k>min(K,n) is impossible', () => {
    expect(hypergeomTail(0, 10, 4, 5)).toBe(1);
    expect(hypergeomTail(5, 10, 4, 5)).toBe(0);
  });
});

describe('findingStrength', () => {
  it('grades by sample size and never over-claims', () => {
    expect(findingStrength(9, 25)).toBe('moderate');
    expect(findingStrength(6, 12)).toBe('tentative');
    expect(findingStrength(3, 4)).toBe('weak');
    expect(findingStrength(100, 1)).toBe('weak'); // many MPs but too few bills
  });
});

describe('classifyBillCached', () => {
  const overrides = {
    'Dienstpflicht der Zukunft': 'Sicherheit',
    'Ordnungsantrag': null,
  };
  it('prefers a reviewed override over the heuristic', () => {
    expect(classifyBill('Dienstpflicht der Zukunft')).toBe(null); // heuristic gap
    expect(classifyBillCached('Dienstpflicht der Zukunft', overrides)).toBe('Sicherheit');
  });
  it('honors a reviewed null (outside taxonomy) instead of treating it as missing', () => {
    expect(classifyBillCached('Ordnungsantrag', overrides)).toBe(null);
  });
  it('trims the title before lookup', () => {
    expect(classifyBillCached('  Dienstpflicht der Zukunft ', overrides)).toBe('Sicherheit');
  });
  it('falls back to the heuristic for uncached titles, and works without a cache', () => {
    expect(classifyBillCached('Schwerverkehrsabgabe LSVA. Weiterentwicklung', overrides)).toBe('Verkehr');
    expect(classifyBillCached('Schwerverkehrsabgabe LSVA. Weiterentwicklung', null)).toBe('Verkehr');
  });
});

describe('classifyBill', () => {
  it('routes the LSVA transport levy to Verkehr, not Wirtschaft', () => {
    // The regression that prompted the precedence fix: "abgabe" must not win.
    expect(classifyBill('Schwerverkehrsabgabe LSVA. Weiterentwicklung')).toBe('Verkehr');
  });
  it('classifies obvious sector bills', () => {
    expect(classifyBill('Krankenversicherungsgesetz. Änderung')).toBe('Gesundheit');
    expect(classifyBill('Bundesgesetz über den Nachrichtendienst')).toBe('Sicherheit');
    expect(classifyBill('Verrechnungssteuer. Reform')).toBe('Wirtschaft');
  });
  it('returns null for unclassifiable titles', () => {
    expect(classifyBill('Voranschlag 2026')).toBeNull();
    expect(classifyBill('')).toBeNull();
  });
});

describe('matchParty', () => {
  it('does NOT match the 2-letter code as a substring (the EVP/SVP bug)', () => {
    expect(matchParty('Evangelische Volkspartei der Schweiz, Bern')).toBe('EVP');
    expect(matchParty('Schweizerische Volkspartei (SVP), Bern')).toBe('SVP');
    expect(matchParty('Sozialdemokratische Partei der Schweiz')).toBe('SP');
  });
  it('distinguishes GLP from GPS by keyword order', () => {
    expect(matchParty('Grünliberale Partei Schweiz')).toBe('GLP');
    expect(matchParty('GRÜNE Schweiz')).toBe('GPS');
  });
  it('returns null for parties outside the enum', () => {
    expect(matchParty('Union Populaire, Genève')).toBeNull();
  });
});

describe('cohesion', () => {
  it('is the majority fraction of YES/NO', () => {
    expect(cohesion(8, 2)).toBe(0.8);
    expect(cohesion(2, 8)).toBe(0.8);
    expect(cohesion(5, 5)).toBe(0.5);
    expect(cohesion(0, 0)).toBe(0);
  });
});

describe('committeeDomain', () => {
  it('joins a Lobbywatch committee name to the parliament committee regardless of chamber', () => {
    const a = committeeDomain('Kommission für Wirtschaft und Abgaben Nationalrat');
    const b = committeeDomain('Kommission für Wirtschaft und Abgaben Ständerat');
    expect(a).toBe(b);                         // chamber-agnostic
    expect(a).toBe('kommissionfurwirtschaftundabgaben');
  });
  it('handles empty/odd input', () => {
    expect(committeeDomain('')).toBe('');
    expect(committeeDomain(null)).toBe('');
  });
});

describe('partyMajority', () => {
  it('returns the larger side; ties resolve to YES (matches the generator)', () => {
    expect(partyMajority(7, 3)).toBe('YES');
    expect(partyMajority(2, 9)).toBe('NO');
    expect(partyMajority(5, 5)).toBe('YES');
  });
});

describe('paidTiesBySector', () => {
  const overrides = { 'Krankenkasse X': 'health', 'Verein Y': 'agriculture' };
  it('groups paid ties by member and sector, skipping unpaid and unclassified ones', () => {
    const reg = [
      { person_number: 1, interest: 'Krankenkasse X', paid: true },
      { person_number: 1, interest: 'Verein Y', paid: false },
      { person_number: 2, interest: 'Verein Y', paid: true },
      { person_number: 2, interest: 'zzzz qqqq', paid: true },
    ];
    const out = paidTiesBySector(reg, overrides);
    expect([...out.keys()]).toEqual([1, 2]);
    expect([...out.get(1).keys()]).toEqual(['health']);
    expect(out.get(1).get('health')).toEqual([reg[0]]);
    expect([...out.get(2).keys()]).toEqual(['agriculture']);
  });
  it('keeps several ties of one member in the same sector together', () => {
    const reg = [
      { person_number: 3, interest: 'Krankenkasse X', paid: true },
      { person_number: 3, interest: 'Krankenkasse X', paid: true },
    ];
    expect(paidTiesBySector(reg, overrides).get(3).get('health')).toHaveLength(2);
  });
});
