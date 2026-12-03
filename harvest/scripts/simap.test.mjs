import { describe, it, expect } from 'vitest';
import { publishableSupplier } from './lib/procurement_privacy.mjs';
import { readFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { supplierIdentity, legalGround, procedureOf, normalizeAward, NATURAL, NOTICE } from './fetch_simap.mjs';

const detail = (over = {}) => ({
  id: 'pub1',
  type: 'direct_award',
  procurement: { processType: 'direct', orderType: 'service', cpvCode: { code: '71240000', label: { de: 'Architektur' } } },
  base: { projectId: 'proj1', publicationNumber: '48527-01', publicationDate: '2026-12-02', processType: 'direct' },
  'project-info': { procOfficeAddress: { name: { de: 'Gemeinde Köniz' }, cantonId: 'BE', contactPerson: { de: 'Hera Hofer' }, email: 'h@x.ch', phone: '+41' } },
  decision: {
    awardDecisionDate: '2026-11-30',
    awardDecisionJustification: { de: 'Die Vergabe erfolgt gestützt auf Art. 21 Abs. 2 Bst. i IVöB.' },
    vendors: [{ vendorName: 'Dr. Deuring + Oehninger AG', vendorAddress: { cantonId: 'ZH', countryId: 'CH', street: 'Römerstrasse 21' }, price: { currency: 'chf', price: 1918558.8, vatType: 'full' } }],
  },
  ...over,
});
const ctx = { canton: 'BE', level: 'communal', projectId: 'proj1' };

describe('supplier names: kept only for legal persons', () => {
  it('withholds the reported leaks', () => {
    for (const n of [
      'S.M. Catering Sami Muster',
      'Muster Max, Garage + Transporte',
      'Allianz Suisse Generalagentur Max Muster',
      'Hans Muster Einzelfirma',
      'SOTIMECO',
      'BRAINWAVE',
      'Müller & Co.',
      'Herren Frères et Cie',
      'Meier KG',
      'Anna Meier e.K.',
    ])
      expect(supplierIdentity(n), n).toEqual({ name: null, kind: NATURAL });
  });
  it('keeps the company part and drops agency heads and branches', () => {
    expect(supplierIdentity('Schweizerische Mobiliar Versicherungsgesellschaft, Generalagentur Schwyz, Erika Beispiel').name).toBe('Schweizerische Mobiliar Versicherungsgesellschaft');
    expect(supplierIdentity("Mobilière Suisse Société d'assurances, Agence générale de Genève, Hans Beispiel").name).toBe("Mobilière Suisse Société d'assurances");
    expect(supplierIdentity('Allianz Suisse Versicherungs-Gesellschaft AG Generalagentur Max Muster').name).toBe('Allianz Suisse Versicherungs-Gesellschaft AG');
    expect(supplierIdentity('Max Muster SA, succursale de Delémont').name).toBe('Max Muster SA');
    expect(supplierIdentity('Hüppi AG Zweigniederlassung Bülach').name).toBe('Hüppi AG');
  });
  it('positive controls: legal forms stay, even with a personal name inside', () => {
    for (const n of ['Max Muster S.A.', 'Gähler und Partner AG', 'norm holz bau ag', 'Decken Sàrl', 'Rossi Sagl', 'Studio Neri S.r.l.', 'Van Dijk B.V.', 'STACKHPC LTD', 'HaCon Ingenieurgesellschaft mbH', 'Baugenossenschaft Rössli', 'Stiftung Pro Senectute', 'Verein Spitex Bern', 'Meier Bau, AG', 'DEMARCHE, société coopérative'])
      expect(supplierIdentity(n).name, n).toBeTruthy();
    expect(supplierIdentity('Max Muster S.A.')).toEqual({ name: 'Max Muster S.A.', kind: 'legal person' });
    expect(supplierIdentity('Meier Bau, AG').name).toBe('Meier Bau AG');
    expect(supplierIdentity('Gemeinde Köniz')).toEqual({ name: 'Gemeinde Köniz', kind: 'public body' });
    expect(supplierIdentity('Kanton Zürich, Hochbauamt').name).toBe('Kanton Zürich');
  });
  it('keeps "ag" inside a word from counting', () => {
    expect(supplierIdentity('Sagmuster Hans').name).toBeNull();
    expect(supplierIdentity('Agathe Muster').name).toBeNull();
  });
});

describe('legal ground', () => {
  it('extracts an article citation', () => {
    expect(legalGround('Die Vergabe erfolgt gestützt auf Art. 21 Abs. 2 Bst. i IVöB, unter Berücksichtigung')).toBe('Art. 21 Abs. 2 Bst. i IVöB');
    expect(legalGround('Art. 21 Abs. 2 lit. a. IVöB\nKeine Angebote im ordentlichen Verfahren')).toMatch(/^Art\. 21 Abs\. 2 lit\. a\.? IVöB/);
  });
  it('is null when no article is cited', () => {
    expect(legalGround('Beste Erfüllung der Zuschlagskriterien.')).toBeNull();
    expect(legalGround('')).toBeNull();
    expect(legalGround(null)).toBeNull();
  });
});

describe('normalizeAward', () => {
  it('keeps what the notice states and nothing personal', () => {
    const r = normalizeAward(detail(), ctx);
    expect(r).toMatchObject({ procedure: 'direct', canton: 'BE', level: 'communal', cpv: '71240000', value_chf: 1918559, ground_stated: true, legal_ground: 'Art. 21 Abs. 2 Bst. i IVöB', authority: 'Gemeinde Köniz', project_id: 'proj1' });
    const s = JSON.stringify(r);
    for (const leak of ['Hera Hofer', 'h@x.ch', '+41', 'Römerstrasse']) expect(s).not.toContain(leak);
  });
  it('does not name a supplier that is not a legal person, nor its place', () => {
    const d = detail();
    d.decision.vendors = [{ vendorName: 'Hans Muster', vendorAddress: { cantonId: 'BE', city: 'Bern' }, price: { currency: 'chf', price: 50000 } }];
    const [s] = normalizeAward(d, ctx).suppliers;
    expect(s).toMatchObject({ name: null, kind: NATURAL, canton: null, value_chf: 50000 });
  });
  it('competitive procedures carry no ground fields', () => {
    const d = detail({ type: 'award' });
    d.procurement.processType = 'open';
    d.base.processType = 'open';
    const r = normalizeAward(d, ctx);
    expect(r.procedure).toBe('open');
    expect(r.ground_stated).toBeNull();
    expect(r.legal_ground).toBeNull();
  });
  it('procedureOf maps direct awards whatever the process type says', () => {
    expect(procedureOf('open', 'direct_award')).toBe('direct');
    expect(procedureOf('invitation', 'award')).toBe('invitation');
    expect(procedureOf(undefined, 'award')).toBe('other');
  });
});

describe('published file', () => {
  const f = new URL('../public/data/simap_awards.json.gz', import.meta.url);
  it.skipIf(!existsSync(f))('carries the notice, no personal data and only legal-person names', () => {
    const d = JSON.parse(gunzipSync(readFileSync(f)));
    expect(d.notice).toBe(NOTICE);
    expect(d.coverage.records).toBe(d.awards.length);
    expect(JSON.stringify(d)).not.toMatch(/contactPerson|"email"|"phone"/);
    for (const a of d.awards)
      for (const x of a.suppliers) {
        if (x.name === null) expect(x.kind).toBe(NATURAL);
        else expect(publishableSupplier(x.name)).toBe(x.name);
      }
  });
});
