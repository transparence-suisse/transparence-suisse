import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { withholdNaturalPersons, publishableSupplier as pub } from './lib/procurement_privacy.mjs';
import { supplierIdentityStrict } from './fetch_simap.mjs';

// All personal names in this file are synthetic (Max Muster, Erika Beispiel ...).
describe('procurement supplier privacy (strict positive)', () => {
  const rows = [
    { supplier: 'Muster Hans', zip: '3000', place: 'Bern', value_chf: 1 },
    { supplier: 'Beispiel Consulting AG, Zweigniederlassung Bern', zip: '3000', place: 'Bern', value_chf: 2 },
    { supplier: 'Universität Bern', value_chf: 3 },
    { supplier: 'Erika Beispiel Inhaberin', value_chf: 4 },
  ];
  it('keeps marked names, withholds the rest, counts CHF', () => {
    const r = withholdNaturalPersons(rows);
    expect(r.withheld).toBe(2);
    expect(r.withheld_chf).toBe(5);
    expect(r.contracts[0]).toMatchObject({ supplier: null, zip: null, place: null, supplier_withheld: true });
    expect(r.contracts[1].supplier).toBe('Beispiel Consulting AG');
    expect(r.contracts[2].supplier).toBe('Universität Bern');
    expect(r.contracts[3].supplier).toBeNull();
  });

  const KEEP = [
    'US Air Force FMS', 'US Army FMS', 'ARGE secondo tubo', 'Arge Beispiel Brienzersee', 'Consorzio Cunicolo Beispiel (CCB)',
    'Consortium Vennes-Chexbres TP4', 'Ingenieurgemeinschaft 6S Bauleitung', 'HELVETAS Swiss Intercooperation',
    'Krauss-Maffei Wegmann GmbH & Co. KG', 'Uhlmann Pac-Systeme GmbH + Co. KG', 'Saab Dynamics AB', 'NIRAS A/S', 'PEMConsult A/S',
    'Vaisala Oyj', 'UNIFEQ Europe Sp. z o.o.', 'BLOOMBERG FINANCE L.P.', 'Concur Holdings (Netherlands) B. V.',
    'Hans Muster AG', 'Erika Beispiel GmbH', 'Groupement ESCIENT', 'CONSORZIO TORRETTA', 'INGE AuSi BSA', 'IG Beispielhof',
    'Planergemeinschaft Rheintal', 'Bietergemeinschaft Muster', 'Joint Venture Alpha Beta', 'Caritas Schweiz', 'Elektrizitätswerk Obwalden',
    'Departement of Defence of Australia Australian Military Sales Office', 'Kinderspital Zürich', 'Paul Scherrer Institut', 'Lovarte Lda',
    'Cegelec Mobility', 'Raytheon Missiles & Defense',
  ];
  for (const n of KEEP) it(`keeps ${n}`, () => expect(pub(n)).toBeTruthy());

  const WITHHOLD = [
    'Hans Muster Schreinerei', 'Muster Hans', 'Dr. med. Erika Beispiel', 'Max Beispiel Technologies', 'Erika Beispiel Inhaberin',
    'Beispielfirma, Max Muster', 'Max Muster, Umwelt & Entwicklung', 'Max Muster Fürsprecher', 'Ingenieurbüro Max A. Muster dipl. Ing. ETH',
    "STUDIO D'INGEGNERIA M. MUSTER &", 'Beispiel Erika', 'MUSTER HANS', 'Erika A. Beispiel', 'Atelier Muster Hans', 'Büro Hans Muster',
    'Prof. Dr. Muster', 'Max Muster Architetto', 'Studio Beispiel KlG', 'Muster Kollektivgesellschaft', 'daspool c/o Erika Beispiel',
    'Erika Beispiel Bauherrenberatung', 'Max Beispiel Consulting',
    // unmarked: initials, trade names, acronyms (strict positive: no marker, no publication)
    'C.M.', 'K.S.', 'M.M.', 'M. M.', 'Beispielfirma', 'SOCAE', 'Cotra Infraconsult/wgr', 'YUCA N99',
    // sole traders
    'Individual Entrepreneur', 'Individual Entepreneur Muster', 'Indiv.Entr. Muster', 'Indiv. Entr. Beispiel', 'Einzelunternehmen Muster',
    'Einzelfirma Beispiel', 'entreprise individuelle Muster', 'ditta individuale Beispiel', 'Beispiel AG Einzelunternehmen',
    // person after a body word without a legal form, nothing else left
    'Consortium Max Muster',
    // lawyer with address tail
    'Muster D./p.Adr. Beispiel Rechtsanwalt',
  ];
  for (const n of WITHHOLD) it(`withholds ${n}`, () => expect(pub(n)).toBeNull());

  it('drops every contact tail after the last legal form', () => {
    expect(pub('3G architetti SA M.M.')).toBe('3G architetti SA');
    expect(pub('Beispiel architetti SA E.B.')).toBe('Beispiel architetti SA');
    expect(pub('Securitas AG Max Muster')).toBe('Securitas AG');
    expect(pub('Muster Zimmerei AG Erika Beispiel')).toBe('Muster Zimmerei AG');
    expect(pub('CB Multilingual GmbH Max Muster')).toBe('CB Multilingual GmbH');
    expect(pub('zehnplus GmbH Herr Max Muster')).toBe('zehnplus GmbH');
    expect(pub('EMProtec AG Herr Dr. Max Muster')).toBe('EMProtec AG');
    expect(pub('Kongsberg Defence and Aerospace AS Business area Kongsberg Protech Systems')).toBe('Kongsberg Defence and Aerospace AS');
    expect(pub('Leonardo S.P.A Headquarter')).toBe('Leonardo S.P.A');
    expect(pub('Beispiel Corp.')).toBe('Beispiel Corp.');
  });
  it('keeps a parenthetical acronym of at most 12 characters behind the legal form', () => {
    expect(pub('Beispiel AG (BAG) Herr Muster')).toBe('Beispiel AG (BAG)');
    expect(pub('Beispiel AG (ein sehr langer Zusatz) Herr Muster')).toBe('Beispiel AG');
  });
  it('a legal form at the start of the name belongs to the name', () => {
    expect(pub('AG für Abwasserreinigung Beispiel')).toBe('AG für Abwasserreinigung Beispiel');
  });
  it('drops a person behind a body word without a legal form', () => {
    expect(pub('Verein SSGI Max Muster')).toBe('Verein SSGI');
    expect(pub('Universität Beispiel Professor Erika Beispiel')).toBe('Universität Beispiel');
  });
  it('named institutions without a legal-form word stay (explicit list)', () => {
    for (const n of ['Energie Wasser Bern', 'Swiss TPH', 'HEKS', 'Save The Children']) expect(pub(n)).toBe(n);
  });

  it('cuts c/o, z.H. and person dash tails; keeps the legal person', () => {
    expect(pub('Swiss GRC AG c/o Hans Muster')).toBe('Swiss GRC AG');
    expect(pub('Max Muster Consulting GmbH c/o Erika Beispiel')).toBe('Max Muster Consulting GmbH');
    expect(pub('beispielschule.ch GmbH c/o Bürowehr - Max Muster')).toBe('beispielschule.ch GmbH');
    expect(pub('Stiftung Beispiel - Hans Muster c/o Dr. Hans Muster Immobilien AG')).toBe('Stiftung Beispiel');
    expect(pub('Beispiel AG z.H. Frau Erika Muster')).toBe('Beispiel AG');
    expect(pub('Beispiel AG p.A. Max Muster')).toBe('Beispiel AG');
    expect(pub('Beispiel AG - Hans Muster')).toBe('Beispiel AG');
  });
  it('is idempotent on kept names', () => {
    for (const n of KEEP) { const k = pub(n); expect(pub(k)).toBe(k); }
  });
  it('simap supplier names follow the same strict rule', () => {
    expect(supplierIdentityStrict('Beispiel Bau AG Max Muster').name).toBe('Beispiel Bau AG');
    expect(supplierIdentityStrict('Gemeinde Beispiel').name).toBe('Gemeinde Beispiel');
  });
  it('the committed file is filtered, idempotent and records the withheld counts', () => {
    const d = JSON.parse(readFileSync(new URL('../public/data/procurement.json', import.meta.url), 'utf8'));
    const again = withholdNaturalPersons(d.contracts);
    expect(again.contracts.every((c, i) => c.supplier === d.contracts[i].supplier)).toBe(true);
    const w = d.contracts.filter((c) => c.supplier_withheld);
    expect(d.coverage.suppliers_withheld_contracts).toBe(w.length);
    expect(d.coverage.suppliers_withheld_chf).toBe(w.reduce((s, c) => s + c.value_chf, 0));
    expect(d.contracts.every((c) => (c.supplier_withheld ? c.supplier === null : !!c.supplier))).toBe(true);
    expect(d.contracts.some((c) => c.supplier === 'US Air Force FMS')).toBe(true);
    // every published name carries a strong marker
    expect(d.contracts.filter((c) => c.supplier).every((c) => pub(c.supplier) === c.supplier)).toBe(true);
  });
});

describe('leading given name and c/o. variants', () => {
  it('withholds a sole trader whose trade name opens with a given name', () => {
    expect(pub('Philippe André Exemple Transport et Terrassements')).toBeNull();
  });
  it('keeps known institutions and registered firms named after people', () => {
    expect(pub('Paul Scherrer Institut')).toBe('Paul Scherrer Institut');
    expect(pub('Hans Muster AG')).toBe('Hans Muster AG');
  });
  it('cuts at "c/o." with a trailing dot', () => {
    expect(pub('Beispiel S.à r.l. c/o. Max Beispiel')).toBe('Beispiel S.à r.l.');
  });
});
