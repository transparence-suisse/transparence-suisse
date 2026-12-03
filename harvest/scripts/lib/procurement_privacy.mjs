// Supplier privacy filter for the federal procurement list (README: natural persons and
// sole traders are never published).
//
// STRICT POSITIVE policy (WP32). A supplier name is published only when it carries a strong
// marker (markers.mjs): a domestic or foreign legal form, a public body or armed force, a joint
// venture or consortium, an association, foundation, NGO, university or hospital. A name without
// such a marker is withheld, whatever the person test says; the person test no longer lifts a name.
//
// Further cuts on kept names: after the LAST legal-form token everything that follows is a
// contact or branch and is dropped (except a parenthetical acronym of at most 12 characters);
// "c/o", "z.H.", "p.A.", "attn" tails, a trailing " - <person>" segment and a salutation tail
// ("Herr Dr. X") are dropped; branch and agency-head segments are dropped. Sole-trader wording
// ("Einzelunternehmen", "Individual Entrepreneur", "Indiv.Entr.", ...) vetoes the name.
// A withheld row has supplier, zip and place nulled and `supplier_withheld: true`.
import { personLike, veto, TITLE_STRICT, ROLE, tokens, isFirst, NAME_TOKEN } from './person_names.mjs';
import { hasMarker, hasLegalForm, isJointVenture, isKnownOrg, cutAfterLegalForm, cutSalutation } from './markers.mjs';
import { supplierIdentity } from '../fetch_simap.mjs';
export { personLike };

// ---- segments
const LEGAL_ONLY = /^(?:AG|SA|S\.A\.|SARL|Sàrl|Sagl|GmbH|Srl|BV|NV|SAS|SE|Ltd\.?|Inc\.?|LLC|société coopérative|société anonyme|coopérative|Genossenschaft|Stiftung|Fondation|Verein|Association)$/iu;
const BRANCH = /\b(?:Generalagentur|Hauptagentur|Agentur|Agence(?:\s+générale)?|Agenzia(?:\s+generale)?|Filiale|Zweigniederlassung|Niederlassung|Succursale|Succursali?|Sede|Standort|Abteilung|Division)\b.*$/i;
const CARE_OF = /\s+(?:c\/o\.?|c\.\/o\.?|z\.\s?H(?:d|dn)?\.|z\.\s?Hd\.?|zu Händen|p\.\s?A\.|p\.\s?adr\.|attn\.?|attention|à l['’]attention)(?=\s|:|$).*$/iu;
const DASH_TAIL = /\s+[-–—]\s+(.+)$/u;

// "Philippe André Muster Transport et Terrassements": a name that opens with a given name and a
// further capitalised word, with no legal form or joint-venture marker, is a sole trader's trade
// name even when a body word ("Transport", "Bank") follows. Known institutions are exempt.
function leadingPerson(seg) {
  if (isKnownOrg(seg) || hasLegalForm(seg) || isJointVenture(seg)) return false;
  const t = tokens(seg);
  return t.length >= 2 && isFirst(t[0]) && NAME_TOKEN.test(t[0]) && NAME_TOKEN.test(t[1]);
}

// A segment is kept only with a strong marker (strict positive). Title / role wording and a
// leading given name still veto a marker that is only a loose body word.
function strong(seg) {
  if (veto(seg)) return false;
  if (leadingPerson(seg)) return false;
  if ((TITLE_STRICT.test(seg) || ROLE.test(seg)) && !(hasLegalForm(seg) || isJointVenture(seg))) return false;
  if (hasMarker(seg)) return true;
  return supplierIdentity(seg).name !== null;
}

// Cut a name at c/o etc. and at a trailing " - <person>" segment. `isPerson` decides the tail.
export function cutTails(name) {
  let s = String(name || '').replace(/\s+/g, ' ').trim();
  s = s.replace(CARE_OF, '').trim();
  for (let i = 0; i < 4; i++) {
    const m = DASH_TAIL.exec(s);
    if (!m) break;
    const tail = m[1];
    // "Stiftung Rollis - Dr. X Immobilien AG": the tail is a person, the head is the name
    if (personLike(tail.replace(CARE_OF, '')) || TITLE_STRICT.test(tail)) s = s.slice(0, m.index).trim();
    else break;
  }
  return s.replace(/[\s,;:–-]+$/, '').trim();
}

// Branch and agency parts are cut only behind a legal form ("Beispiel AG Zweigniederlassung Bern")
// or when they open the segment; "Energie-Agentur der Wirtschaft" keeps its name.
function dropBranch(seg) {
  const m = BRANCH.exec(seg);
  if (!m) return seg;
  const before = seg.slice(0, m.index).trim();
  return !before || hasLegalForm(before) ? before : seg;
}

// A person named after a body marker without a legal form ("Verein SSGI Lukas Fässler",
// "ETH Zürich Oesch Hanspeter", "Consortium represented by Julien Muster"): the trailing person
// is dropped; when nothing but the marker word is left the segment is withheld (returns '').
const REPRESENTED = /\s+(?:represented by|vertreten durch|repr[ée]sent[ée]e? par|Professor|Prof\.?|Dr\.?|Herr|Frau|Mr\.?|Mme\.?)\s.*$/iu;
const PROJECT_JV = /^(?:ARGE|Arge|INGE|InGe|Inge|IG|Ig|Groupement|GROUPEMENT)(?![\p{L}])/u;
function cutPersonTail(seg) {
  if (hasLegalForm(seg) || isKnownOrg(seg) || PROJECT_JV.test(seg)) return seg;   // ARGE/INGE/IG/Groupement names are project names ("ARGE Elektro Secondo")
  let s = seg.replace(REPRESENTED, '').trim();
  const t = s.split(' ');
  for (const k of [3, 2]) {
    if (t.length < k + 1) continue;
    const tail = t.slice(-k);
    if (tail.every((x) => NAME_TOKEN.test(x) && !/\d/.test(x)) && tail.some(isFirst)) { s = t.slice(0, -k).join(' '); break; }
  }
  return s !== seg.trim() && s.split(' ').length < 2 ? '' : s;
}

// Returns the publishable name, or null when the supplier must be withheld.
export function publishableSupplier(raw) {
  const full = String(raw || '').replace(/\s+/g, ' ').trim();
  if (!full || veto(full)) return null;
  const head = cutTails(full);
  if (!head) return null;
  const segs = [];
  for (const part of head.split(/\s*,\s*/)) {
    if (LEGAL_ONLY.test(part) && segs.length) segs[segs.length - 1] += ` ${part}`;
    else segs.push(part);
  }
  const kept = [];
  for (const seg of segs) {
    let company = cutTails(dropBranch(seg).replace(/[\s\-–:]+$/, '').trim());
    company = cutPersonTail(cutSalutation(cutAfterLegalForm(company))).replace(/[\s,;:–(-]+$/, '').trim();
    if (company && strong(company)) kept.push(company);
  }
  return kept.length ? kept.join(', ') : null;
}

export const PRIVACY_NOTE = 'A supplier name is kept when it names a legal person (domestic or foreign legal form), a public body or armed force, a consortium or joint venture, an association, foundation or university; names without such a marker are withheld when they match a natural-person pattern (given name plus surname, title, trade role, short personal name). Withheld rows have supplier, zip and place null and supplier_withheld true. Branch, c/o and agency-head segments are dropped.';

export function withholdNaturalPersons(contracts) {
  let withheld = 0;
  let withheldChf = 0;
  const out = contracts.map((c) => {
    if (c.supplier_withheld) { withheld++; withheldChf += c.value_chf || 0; return c; }
    const name = publishableSupplier(c.supplier);
    if (name) return { ...c, supplier: name };
    withheld++;
    withheldChf += c.value_chf || 0;
    return { ...c, supplier: null, zip: null, place: null, supplier_withheld: true };
  });
  return { contracts: out, withheld, withheld_chf: withheldChf };
}
