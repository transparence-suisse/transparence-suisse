// Contact-detail scrubbing. E-mail addresses and phone numbers belong to
// secretariats and staff, not to the organisations we name; they must never
// reach public/data. Used by the producers; guarded by scrub.test.mjs and
// the st_rules rule `no_contact_details`.
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/g;
const PHONE_INTL = /(?:\+|\b00)\s?\d{2}[\s().\/-]*\d(?:[\s().\/-]*\d){7,10}/g;
const PHONE_CH = /\b0\d{2}[\s./-]?\d{3}[\s./-]?\d{2}[\s./-]?\d{2}\b/g;

export function hasContact(s) {
  if (typeof s !== 'string') return false;
  for (const re of [EMAIL, PHONE_INTL, PHONE_CH]) { re.lastIndex = 0; if (re.test(s)) return true; }
  return false;
}

// Remove e-mail addresses and phone numbers; tidy the remains. Returns null if nothing is left.
export function scrubContact(s) {
  if (typeof s !== 'string') return s;
  const r = s.replace(EMAIL, ' ').replace(PHONE_INTL, ' ').replace(PHONE_CH, ' ');
  if (r === s) return s;                      // nothing removed: leave the text untouched
  const t = r
    .replace(/\s+/g, ' ').replace(/^[\s,;:/-]+|[\s,;:/-]+$/g, '').trim();
  return t || null;
}

// ---- authority labels (simap): the procuring body's name, never its postal or contact details.
// The notices put "Name, Street 5, 8000 City, Telefon ..., E-Mail: ..." in one field. Keep the
// name; drop e-mail, phone, P.O. box, the street segment and the postcode/city and country
// segments that only continue a dropped street.
const STREET_DE = /(?<![\p{L}])[\p{L}.'´’-]*(?:strasse|straße|str\.|gasse|weg|platz|allee|quai|rain|halde|stutz|ring)\s*\d+[a-z]?(?:\s*[+/-]\s*\d+[a-z]?)?/iu;
const STREET_RO = /(?<![\p{L}])(?:Via|Rue|Avenue|Av\.|Chemin|Ch\.|Route|Rte|Strada|Viale|Piazza|Place|Quai|Boulevard|Bd|Ruelle|Allée|Corso)\s+[\p{L}.'´’ -]{1,40}?\s\d+[a-z]?(?:[+/-]\d+)?/u;
const STREET_ONLY = /^[\p{Lu}][\p{L}.'´’ -]{2,40}\s\d+[a-z]?$/u;      // "Rütti 5"
const NOT_STREET = /^(?:Arrondissement|Abteilung|Division|Region|Kreis|Bezirk|Los|Lot|Teil|Phase|Etappe|Gebiet|Zone|Sektor|Loge|Appalto)\b/i;
const MARKER = /^(?:Tel(?:efon)?|Tél(?:éphone)?|Fax|E-?Mail|Mail|Mobile|Natel|Postfach|Case postale|CP|Casella postale|PF)(?![\p{L}])/iu;
const ZIP_CITY = /^\d{4}\s+[\p{L}][\p{L}. '-]*(?:\s*-\s*\p{L}+)?$/u;
const COUNTRY = /^(?:Schweiz|Suisse|Svizzera|Switzerland)$/i;

// A segment that introduces a representative or procedure organiser (often a named lawyer or
// consultant) ends the authority label: everything from there on is dropped.
const REPRESENTATIVE = /^(organisat(?:eur|rice|or)\b|organisateur de la proc|verfahrensorganisat|verfahrensleitung|vertreten durch|repr[ée]sent[ée]e? par|rappresentat[oa] da|c\/o\b|z\.\s?H\.|(ma[iî]tre|me|dr|herr|frau|monsieur|madame)\s+[A-ZÄÖÜÉÈ])/i;

// Inside a segment: an "attention of" phrase or a salutation followed by a name ends the label.
const ATTENTION = /[\s,;:-]+(?:z\.?\s?H(?:dn?)?\.?\s|[Zz]u ?[Hh]anden\s|[àaÀA] l['’]attention d[eu]\s|all['’]attenzione di\s|attn\.?\s|(?:Herr|Frau|Monsieur|Madame|Ma[iî]tre|Me|Signora?)\s+[A-ZÄÖÜÉÈ][a-zäöüéèàç]).*$/;
// A trailing parenthetical that is not a short acronym (e.g. "(OIZ)", "(BE)") names a mandated
// office or person and is dropped.
const TRAILING_PAREN = /\s*\((?![\wÄÖÜäöüÉé.&/-]{1,12}\)$)[^()]*\)\s*$/;

import { scrubAuthorityPerson } from './person_authority.mjs';

function scrubAuthorityOnce(raw) {
  if (typeof raw !== 'string') return raw;
  const s = scrubContact(raw);
  if (s === null) return null;
  const parts = s.split(/(\s*[,;]\s*)/);          // segment, delimiter, segment, ...
  let out = '';
  let afterStreet = false;
  for (let i = 0; i < parts.length; i += 2) {
    let seg = parts[i].trim();
    const delim = i > 0 ? parts[i - 1] : '';
    if (!seg) continue;
    if (i > 0 && REPRESENTATIVE.test(seg)) break;
    if (MARKER.test(seg)) { afterStreet = true; continue; }
    if (afterStreet && (ZIP_CITY.test(seg) || COUNTRY.test(seg))) continue;
    if (i > 0 && STREET_ONLY.test(seg) && !NOT_STREET.test(seg)) { afterStreet = true; continue; }
    const m = STREET_DE.exec(seg) || STREET_RO.exec(seg);
    if (m) {
      afterStreet = true;
      seg = seg.slice(0, m.index).replace(/[\s,;:/-]+$/, '').trim();
      if (!seg) continue;
    } else if (!ZIP_CITY.test(seg)) afterStreet = false;
    out += (out ? (delim.includes(';') ? '; ' : ', ') : '') + seg;
  }
  for (let prev = null; prev !== out;) { prev = out; out = out.replace(ATTENTION, '').replace(TRAILING_PAREN, '').replace(/[\s,;:-]+$/, ''); }
  out = out.replace(/\s+/g, ' ').trim();
  return out ? scrubAuthorityPerson(out) : null;
}

// The chain is run to a fixed point: dropping a person segment can expose a trailing parenthetical or
// street segment that an earlier step had to leave, so a second run never changes the result.
export function scrubAuthority(raw) {
  let cur = scrubAuthorityOnce(raw);
  for (let i = 0; i < 5 && typeof cur === 'string'; i++) {
    const next = scrubAuthorityOnce(cur);
    if (next === cur) break;
    cur = next;
  }
  return cur;
}
