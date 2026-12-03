import { describe, it, expect } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { scrubContact, scrubAuthority, hasContact } from './scrub.mjs';

describe('scrubContact', () => {
  it('strips e-mail addresses from organisation names', () => {
    expect(scrubContact('Beispielverein Schweiz info@example.org')).toBe('Beispielverein Schweiz');
    expect(scrubContact('erika.beispiel@example.org')).toBeNull();
  });
  it('strips phone numbers', () => {
    expect(scrubContact('Puidoux, +41 21 625 90 30')).toBe('Puidoux');
    expect(scrubContact('Bern 031 123 45 67')).toBe('Bern');
  });
  it('leaves ordinary names alone', () => {
    expect(scrubContact('Schweizerischer Gewerbeverband')).toBe('Schweizerischer Gewerbeverband');
    expect(hasContact('Verein 2021 - 2024')).toBe(false);
  });
});

describe('scrubAuthority', () => {
  it('drops street, postcode, P.O. box, phone and e-mail from a procuring body label', () => {
    expect(scrubAuthority('Gemeinde Beispiel, Bauamt, Dorfstrasse 74, 8000 Beispiel, Schweiz, Telefon 055 251 32 10, E-Mail: bau@example.org'))
      .toBe('Gemeinde Beispiel, Bauamt');
    expect(scrubAuthority('Politische Gemeinde Beispiel Dorfstrasse 74 8000 Beispiel')).toBe('Politische Gemeinde Beispiel');
    expect(scrubAuthority('Etat de Exemple, Service X, Avenue du Midi 18, 1950 Sion')).toBe('Etat de Exemple, Service X');
    expect(scrubAuthority('Fachstelle Boden, Rütti 5, 3052 Zollikofen')).toBe('Fachstelle Boden');
    expect(scrubAuthority('Amt Beispiel, Postfach')).toBe('Amt Beispiel');
    expect(scrubAuthority('erika.beispiel@example.org')).toBeNull();
  });
  it('keeps ordinary labels, including numerals and French words that start like markers', () => {
    for (const s of ['Plateforme 10', 'Télé CN SA', 'Télématique', 'Vergabestelle Neubau Klinikum 2',
      'Compagnie du chemin de fer Nyon-St-Cergue-Morez SA']) expect(scrubAuthority(s)).toBe(s);
  });
});

describe('published harvest data carries no contact details', () => {
  const dir = new URL('../../public/data/', import.meta.url);
  for (const f of readdirSync(dir).filter((n) => n.endsWith('.json'))) {
    it(f, () => {
      const txt = readFileSync(new URL(f, dir), 'utf8');
      const em = txt.match(/[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/g) || [];
      expect(em.slice(0, 5)).toEqual([]);
      expect(txt.match(/\+41[\s\d]{9,}/g) || []).toEqual([]);
      // rule 1: no linking of members to register entries by surname alone
      expect(txt.includes('surname_hits')).toBe(false);
    });
  }
});

describe('scrubAuthority drops representatives and organisers', () => {
  it('cuts the label at a procedure organiser', () => {
    expect(scrubAuthority('Commune de Exemple; organisateur de la procédure : Maître Jean Exemple, Exemple & Associés'))
      .toBe('Commune de Exemple');
  });
  it('cuts at "vertreten durch"', () => {
    expect(scrubAuthority('Gemeinde Beispiel, vertreten durch Muster Partner')).toBe('Gemeinde Beispiel');
  });
  it('keeps ordinary authority labels', () => {
    // WP32: an unmarked segment after the first marked one (branch, postcode and town) is dropped
    expect(scrubAuthority('Bundesamt für Strassen ASTRA, Filiale Thun')).toBe('Bundesamt für Strassen ASTRA');
    expect(scrubAuthority('Einwohnergemeinde, 5707 Seengen')).toBe('Einwohnergemeinde');
  });
});

describe('scrubAuthority drops named contacts inside a segment', () => {
  it('cuts at zHd. and a salutation', () => {
    expect(scrubAuthority('Beispielbahn AG, Einkauf zHd. Frau Erika Muster')).toBe('Beispielbahn AG, Einkauf');
  });
  it('cuts at z.Hdn. von', () => {
    expect(scrubAuthority('Amt für Beispiele, z.Hdn. von Max Muster, Schweiz')).toBe('Amt für Beispiele');
  });
  it("cuts at à l'attention de", () => {
    expect(scrubAuthority("Service exemple (SEX), à l'attention de Madame Anne Exemple, Suisse")).toBe('Service exemple (SEX)');
  });
  it('drops a long trailing parenthetical but keeps an acronym', () => {
    expect(scrubAuthority('Commune de Exemple (Muster + Beispiel arch.)')).toBe('Commune de Exemple');
    expect(scrubAuthority('Stadt Zürich, Organisation und Informatik (OIZ)')).toBe('Stadt Zürich, Organisation und Informatik (OIZ)');
  });
  it('keeps hyphenated and longer acronyms and is idempotent', () => {
    const a = scrubAuthority('CHUV Direction des constructions (CIT-S)');
    expect(a).toBe('CHUV Direction des constructions (CIT-S)');
    expect(scrubAuthority('Syndicat scolaire (CESCOLE), c/o Muster AG')).toBe('Syndicat scolaire (CESCOLE)');
    expect(scrubAuthority(scrubAuthority('Gemeinde X (A + B arch.), z.Hdn. von Max Muster'))).toBe(scrubAuthority('Gemeinde X (A + B arch.), z.Hdn. von Max Muster'));
  });
  it('does not cut a firm name that merely contains Maître', () => {
    expect(scrubAuthority('Maître Carré Sàrl')).toBe('Maître Carré Sàrl');
  });
});
