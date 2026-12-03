// Person tests for authority labels (simap) and respondent names, built on person_names.mjs.
// No dependency on fetch_simap.mjs (scrub.mjs imports this file; fetch_simap imports scrub).
import { tokens, isFirst, isBiz, NAME_TOKEN, ALLCAPS, INITIAL, TITLE, personLike } from './person_names.mjs';
import { hasMarker, cutAfterLegalForm } from './markers.mjs';

const PARTICLE = /^(?:de|di|da|del|della|von|van|der|den|du|le|la|dal|zu|vom)$/i;
const ORG_WORD = /(?<![\p{L}\d])(?:AG|SA|SARL|Sàrl|GmbH|Sagl|SpA|Srl|Ltd|Stiftung|Fondation|Fondazione|Verein|Genossenschaft|Spital|Klinik|Bibliothek|Schule|Zentrum|Museum|Theater|Gemeinde|Stadt|Ville|Commune|Kanton|Amt|Verband|Bahn|Werke|Institut|Universität|Hochschule|Institution|Association|Coopérative|Foyer|ARGE|INGE|Groupement|Consorzio|Consortium|Gruppe|Groupe|Fachstelle|Dienst)(?![\p{L}\d])/iu;

// A label that is nothing but a person's name ("Anton Schuler", "R.D.", "Marc Dupont").
// An organisation label never looks like this: it carries an organisation word. A bare
// acronym ("DAB", "AG") is not a name; initials must carry their dots.
export function bareNameOnly(str) {
  const s = String(str || '').replace(TITLE, ' ').trim();
  const toks = tokens(s);
  if (!toks.length || toks.length > 4 || /\d/.test(s)) return false;
  const isInitial = (t) => INITIAL.test(t);
  if (!toks.every((t) => isInitial(t) || PARTICLE.test(t) || NAME_TOKEN.test(t) || ALLCAPS.test(t))) return false;
  if (toks.some((t) => /^(?:St|Ste|Sta)\.?$/i.test(t))) return false;      // Saint: place or institution names
  if (toks.some(isBiz) || ORG_WORD.test(s)) return false;
  // only initials ("R.D.", "T. G.") or a real given name next to a surname
  if (toks.every(isInitial)) return true;
  return toks.length >= 2 && toks.some((t) => !isInitial(t) && !ALLCAPS.test(t) && isFirst(t));
}

// "..., M. R. G." / "..., Mme Anne Dupont": a trailing salutation segment with a name.
export const SALUTATION_TAIL = /(?:^|[\s,;-]+)(?:M\.|Mme\.?|Mr\.?|Mrs\.?|Mlle\.?|Mmes?\.?)\s+[\p{Lu}][\p{L}.'’ -]*(?:\s+et)?$/u;
const LEGAL_THEN_NAME = /^(.*\b(?:AG|SA|GmbH|Sàrl))\s+(\p{Lu}[\p{Ll}-]+\s+\p{Lu}[\p{Ll}-]+)$/u;

// Public-sector vocabulary of procuring bodies, on top of the strong markers of markers.mjs.
const AUTH_BODY = /(?<![\p{L}\d])(?:[\p{L}-]*(?:gemeinde|gemeinden|schule|schulen|schulgemeinde|amt|ämter|werke?|betriebe|spital|bahn|bahnen|verband|zentrum|dienste?|kreis|bezirk|korporation|bürgerschaft|verwaltung)|Administration|Istituto|Casa|Foyer|Tunnel|Opera|Corporazione|Servizi|APH|Abteilung|Division|Direction|Direktion|Dienststelle|Fachstelle|Service|Servizio|Sezione|Divisione|Ufficio|Departement|Département|Dipartimento|Generalsekretariat|Secrétariat|Segreteria|Municipio|Primarschule|Sekundarschule|Schule|Centrale|Centre|Centro|Betriebe|Entsorgung|Tiefbau|Hochbau|Liegenschaften|Immobilien|Informatik|Einkauf|Beschaffung|Hospice|Aéroport|Flughafen|Aeroporto|Polizei|Pflegezentrum|Psychiatri[\p{L}]*|Syndicat|Cercle|Station|Réseau|Institution|Pouvoir|Travaux|Oberingenieurkreis|Verkehr|Energie|Wasser|Kirche|Paroisse|Parrocchia|Bourgeoisie|Patriziato|Regio|Region|Tribunal|Gericht|Kommission|Fondation|Stiftung|Hôpital|Ospedale|Spitex|Kantonsspital|Raumplanung|Strassen|Strassenbau|Verkehrsbetriebe|Transports?|Entsorgungs[\p{L}]*|Abwasser[\p{L}]*|ARA|KVA|SBB|BLS|Skyguide|Swisscom|Post)(?![\p{L}\d])/iu;
const authorityMarked = (seg) => hasMarker(seg) || AUTH_BODY.test(seg);

const SAINT = /(?<![\p{L}\d])(?:St|Ste|Sta)\.|(?<![\p{L}\d])(?:Saint|Sainte|Sankt|San|Santa|Sant|Santo)(?![\p{L}\d])|(?<![\p{L}])St-/u;

// A segment that is a person: only initials, a name pair, or a given name / initials next to a capitalised word.
function personSegment(seg) {
  if (SAINT.test(seg)) return false;
  if (bareNameOnly(seg)) return true;
  const toks = tokens(seg.replace(TITLE, ' '));
  if (!toks.length) return true;
  if (authorityMarked(seg)) return false;
  if (toks.every((t) => INITIAL.test(t))) return true;
  return personLike(seg) && toks.some((t) => isFirst(t) || INITIAL.test(t));
}

// "<A> et <B>", "A und B": two persons joined by a conjunction, no organisation word.
function jointPersons(label) {
  const parts = label.split(/\s+(?:et|und|e|and|&)\s+/i);
  if (parts.length < 2 || authorityMarked(label)) return false;
  return parts.every((x) => personSegment(x.replace(/,.*$/, '')));
}

// Returns the authority label without natural persons, or null when only a person is left.
export function scrubAuthorityPerson(label) {
  if (typeof label !== 'string') return label;
  let s = label.replace(SALUTATION_TAIL, '').replace(/[\s,;:-]+$/, '').trim();
  const m = LEGAL_THEN_NAME.exec(s);
  if (m && bareNameOnly(m[2])) s = m[1];
  if (jointPersons(s)) return null;
  const kept = [];
  let marked = false;
  for (const [i, raw] of s.split(/\s*,\s*/).entries()) {
    const p = cutAfterLegalForm(raw);
    const m = authorityMarked(p);
    if (i === 0) { if (!m && personSegment(p)) return null; kept.push(p); }
    else if (marked ? (m && !bareNameOnly(p)) || /^\p{Ll}/u.test(p) : !personSegment(p)) kept.push(p);
    marked = marked || m;
  }
  s = kept.join(', ').replace(/[\s,;:-]+$/, '');
  if (!s || bareNameOnly(s)) return null;
  // STRICT: a label with no marker at all that carries a given name or initials is withheld
  if (!marked && personSegment(s.split(/\s*,\s*/)[0])) return null;
  // "Jan Kinsbergen Architekt", "René Gasser Architekturbüro": a person's trade name
  const toks = tokens(s);
  const personal = toks.some((t, i) => (isFirst(t) || (INITIAL.test(t) && !/^St\.?$/i.test(t))) && toks[i + 1] && NAME_TOKEN.test(toks[i + 1]));
  if (toks.length >= 2 && personal && !ORG_WORD.test(s) && /Architekt|Büro|Ingenieur|Atelier|Studio|Praxis|Anwalt|Notar|dipl\./i.test(s)) return null;
  return s;
}
