import { describe, it, expect } from 'vitest';
import { publishableSupplier } from './lib/procurement_privacy.mjs';
import { readFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { supplierIdentity, NOTICE, NATURAL } from './fetch_simap.mjs';
import { normalizeArchive, authorityName, isoDate, swissNumber, procedureFromArchive, orderTypeFromArchive, inSample } from './fetch_simap_archive.mjs';

const row = (over = {}) => ({ projectid: 253817, publicationDate: '2023-03-24', type: 'OB02', contType: 'WORKS', proc: 'OTHER', authName: 'Service Immobilier et Patrimoine (SIP)\nRue X 5, 1950 Sion', cpv: '45000000, 45100000', id: 1321997, lot: [], ...over });
const detail = (name = 'Muster & Beispiel', reason = '') => ({
  OB02: {
    AUTHORITY: { 'AUTH.CONTACT': { 'AUTH.NAME': 'x', ADDRESS: { CO: 'M. Max Beispiel', EMAIL: 'a.c@example.org', PHONE: '021 316 73 00' } } },
    'OB02.SPEC': {
      'OB02.AWARD': { 'PRIM.CONTRACTOR.LIST': { 'PRIM.CONTRACTOR': { 'CONTRACTOR.NAME': name, 'CONTRACTOR.PRICE': { CURRENCY: 'CHF', 'CONTRACTOR.PRICE.FROM': "140'412.65" } } }, 'OB02.AWARD.REASON': reason },
      'OB02.INFORMATION': { 'OB02.INFO.AWARD.DATE': '24.02.2023' },
    },
  },
});
const ctx = { canton: 'VS', level: 'cantonal' };

describe('archive helpers', () => {
  it('maps procedure and order type', () => {
    expect(procedureFromArchive('OTHER')).toBe('direct');
    expect(procedureFromArchive('RESTRICTED')).toBe('selective');
    expect(procedureFromArchive('OPEN')).toBe('open');
    expect(orderTypeFromArchive('WORKS')).toBe('construction');
    expect(orderTypeFromArchive('CONTEST')).toBeNull();
  });
  it('reads Swiss dates and numbers', () => {
    expect(isoDate('24.02.2023')).toBe('2023-02-24');
    expect(isoDate('')).toBeNull();
    expect(swissNumber("140'412.65")).toBe(140412.65);
    expect(swissNumber('')).toBeNull();
  });
  it('cuts the authority at the first line and drops address segments', () => {
    expect(authorityName('Service Immobilier\nRue X 5, 1950 Sion')).toBe('Service Immobilier');
    expect(authorityName('Groupe Banquet, Avenue de Cour 135, 1007 Lausanne')).toBe('Groupe Banquet');
    expect(authorityName(null)).toBeNull();
  });
  it('never keeps contact data that sits in the name field', () => {
    expect(authorityName('amt.beispiel@example.org')).toBeNull();
    expect(authorityName('Gemeinde Beispiel, beschaffung@example.org')).toBe('Gemeinde Beispiel');
    expect(authorityName('Bauamt, 027 455 12 34')).toBe('Bauamt');
    expect(authorityName('Stadt Bern, www.bern.ch')).toBe('Stadt Bern');
  });
  it('the detail sample is a fixed hash rule on the notice id, about one in ten', () => {
    const hits = Array.from({ length: 5000 }, (_, i) => 1300000 + i).filter(inSample).length;
    expect(hits).toBeGreaterThan(400);
    expect(hits).toBeLessThan(600);
    expect(inSample(1321997)).toBe(inSample('1321997'));
  });
});

describe('normalizeArchive', () => {
  it('list-only record carries no value, supplier or ground', () => {
    const r = normalizeArchive(row({ proc: 'OPEN' }), ctx);
    expect(r).toMatchObject({ procedure: 'open', detail: false, value_chf: null, suppliers: [], ground_stated: null, cpv: '45000000', authority: 'Service Immobilier et Patrimoine (SIP)', canton: 'VS' });
  });
  it('detail adds value and award date; privacy leaks stay out', () => {
    const r = normalizeArchive(row(), ctx, detail('Amberg Engineering AG', 'Art. 21 Abs. 2 Bst. c IVöB'));
    expect(r).toMatchObject({ procedure: 'direct', detail: true, value_chf: 140413, award_date: '2023-02-24', ground_stated: true, legal_ground: 'Art. 21 Abs. 2 Bst. c IVöB' });
    const s = JSON.stringify(r);
    for (const leak of ['Max Beispiel', 'a.c@example.org', '021 316', 'Rue X']) expect(s).not.toContain(leak);
  });
  it('uses the same supplier rule as fetch_simap: no name without a legal form', () => {
    const [s] = normalizeArchive(row(), ctx, detail('Muster & Beispiel')).suppliers;
    expect(s).toMatchObject({ name: null, kind: NATURAL, value_chf: 140412.65 });
    expect(normalizeArchive(row(), ctx, detail('Meier Bau AG, Generalagentur Sion, Hans Meier')).suppliers[0].name).toBe(supplierIdentity('Meier Bau AG, Generalagentur Sion, Hans Meier').name);
  });
  it('direct award without any reason is flagged', () => {
    expect(normalizeArchive(row(), ctx, detail('A AG', '')).justification_stated).toBe(false);
  });
});

describe('published archive file', () => {
  const f = new URL('../public/data/simap_awards_archive.json.gz', import.meta.url);
  it.skipIf(!existsSync(f))('carries the notice, stays before the relaunch, names only legal persons', () => {
    const d = JSON.parse(gunzipSync(readFileSync(f)));
    expect(d.notice).toBe(NOTICE);
    expect(d.coverage.records).toBe(d.awards.length);
    expect(JSON.stringify(d)).not.toMatch(/[\w.-]+@[\w-]+\.[a-z]{2,}|contactPerson|"email"|"phone"/);
    for (const a of d.awards) {
      expect(a.published <= d.window.until).toBe(true);
      expect(a.detail || (a.value_chf === null && a.suppliers.length === 0)).toBe(true);
      for (const x of a.suppliers) {
        if (x.name === null) expect(x.kind).toBe(NATURAL);
        else expect(publishableSupplier(x.name)).toBe(x.name);
      }
    }
    expect(gunzipSync(readFileSync(f)).length).toBeGreaterThan(0);
  });
  it.skipIf(!existsSync(f))('is small', () => {
    expect(readFileSync(f).length).toBeLessThan(5_000_000);
  });
});
