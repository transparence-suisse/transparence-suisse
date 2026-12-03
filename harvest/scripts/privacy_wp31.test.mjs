import { describe, it, expect } from 'vitest';
import { readFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { scrubAuthority } from './lib/scrub.mjs';
import { isPrivatePerson, applyRespondentPrivacy } from './lib/respondent_privacy.mjs';
import { layerOf } from './lib/layers.mjs';
// Lead and retired files stay on the producing machine (not tracked in git). Tests that read them run
// only where they exist, so a clean checkout (CI) still runs every record-layer test.
const HAS_LOCAL_LEADS = existsSync(new URL('../public/data/leads.json', import.meta.url));

const data = (f) => new URL(`../public/data/${f}`, import.meta.url);

describe('WP31 authority labels carry no natural person', () => {
  it('a label that is only a person is null; salutation and attention tails are cut', () => {
    expect(scrubAuthority('Max Muster')).toBeNull();
    expect(scrubAuthority('R.D.')).toBeNull();
    expect(scrubAuthority('Ville de Bulle, Département Administratif, M. Max Muster')).toBe('Ville de Bulle, Département Administratif');
    expect(scrubAuthority('Ville de Bulle, Mme Erika Beispiel')).toBe('Ville de Bulle');
    expect(scrubAuthority('Kessler & Co SA, Erika Beispiel')).toBe('Kessler & Co SA');
  });
  it('WP32: person-like and unmarked segments after the first marked one are dropped; pairs of persons are withheld', () => {
    expect(scrubAuthority('Beispiel AG Zentraler Einkauf, E.B.')).toBe('Beispiel AG');
    expect(scrubAuthority('Gemeinde Beispiel, Zentraler Einkauf, M.M.')).toBe('Gemeinde Beispiel, Zentraler Einkauf');
    expect(scrubAuthority('Beispiel+Partner SA, E.B.')).toBe('Beispiel+Partner SA');
    expect(scrubAuthority('Max Muster et Erika Beispiel')).toBeNull();
    expect(scrubAuthority('Max Muster, architecte SIA, et Erika Beispiel, avocat')).toBeNull();
    expect(scrubAuthority('Beispiel AG Max Muster')).toBe('Beispiel AG');
    expect(scrubAuthority('Beispiel GmbH / Max Muster')).toBe('Beispiel GmbH');
    expect(scrubAuthority('Foyer Saint-Jacques à St-Maurice')).toBe('Foyer Saint-Jacques à St-Maurice');
  });
  it('organisations survive', () => {
    for (const a of ['Gemeinde Altdorf', 'Ville de Pully', 'Association du Foyer St-Joseph', 'Bauamt St. Moritz', 'VILLE DE LANCY', 'Stiftung Einfach Wohnen (SEW)', 'Felix Platter-Spital', 'DAB'])
      expect(scrubAuthority(a)).toBe(a);
  });
  it('is idempotent on the committed award files', () => {
    for (const f of ['simap_awards.json.gz', 'simap_awards_archive.json.gz']) {
      const d = JSON.parse(gunzipSync(readFileSync(data(f))));
      for (const r of d.awards) {
        if (r.authority) expect(scrubAuthority(r.authority)).toBe(r.authority);
        else if (r.authority_withheld) expect(r.authority).toBeNull();
      }
      expect(d.coverage.authority_withheld).toBe(d.awards.filter((r) => r.authority_withheld).length);
    }
  });
});

describe('WP31 no person leaderboard or pairwise person score is published', () => {
  it.runIf(HAS_LOCAL_LEADS)('group_findings has no members_in_the_most_groups', () => {
    const d = JSON.parse(readFileSync(data('group_findings.json'), 'utf8'));
    expect(d.findings).not.toHaveProperty('members_in_the_most_groups');
  });
  it.runIf(HAS_LOCAL_LEADS)('disclosure_findings has no member leaderboard', () => {
    const d = JSON.parse(readFileSync(data('disclosure_findings.json'), 'utf8'));
    expect(d).not.toHaveProperty('top_members_by_candidate_count');
  });
  it.runIf(HAS_LOCAL_LEADS)('text_reuse.json is retired and no longer published', () => {
    expect(layerOf('text_reuse.json')).toBe('retired');
    expect(existsSync(data('text_reuse.json'))).toBe(false);
  });
});

describe('WP31 consultation respondents', () => {
  it('recognises private persons, keeps organisations', () => {
    for (const n of ['Max Muster', 'Beispiel Erika', 'Muster Hans, Bern', 'Monika & Thomas Beispiel', 'Hans Muster, Musterstrasse 1, 3000 Bern', 'Beispiel Murat'])
      expect(isPrivatePerson(n)).toBe(true);
    for (const n of ['Schweizerischer Gewerkschaftsbund', 'Pro Natura', 'Public Eye', 'Kanton Zürich', 'Marie Meierhofer Institut für das Kind MMI', 'Zürcher Handelskammer', 'Basel Landschaft', 'Greenpeace Schweiz'])
      expect(isPrivatePerson(n)).toBe(false);
  });
  it('the committed file lists no private person and counts the withheld ones', () => {
    const d = JSON.parse(readFileSync(data('respondents.json'), 'utf8'));
    for (const c of d.per_consultation) for (const x of c.names) expect(isPrivatePerson(x.name)).toBe(false);
    expect(d.coverage.private_persons_withheld).toBeGreaterThanOrEqual(36);
    const again = applyRespondentPrivacy(structuredClone(d));
    expect(again.coverage.distinct_respondents).toBe(d.coverage.distinct_respondents);
  });
});

describe('WP32 procurement findings name no member of parliament', () => {
  it.runIf(HAS_LOCAL_LEADS)('person channels are counts per organisation; the link is a name match', () => {
    const d = JSON.parse(readFileSync(data('procurement_findings.json'), 'utf8'));
    for (const c of d.findings.suppliers_that_also_appear_in_an_influence_register.cases) {
      for (const k of ['paid_mandate', 'building_pass']) {
        for (const x of c.channels[k] || []) expect(x).toMatch(/^\d+ (?:paid mandates?|building pass(?:es)?)$/);
      }
    }
    expect(d.caveats.some((x) => /No member of parliament is named/.test(x))).toBe(true);
  });
});
