// Consultation respondents: organisations are published, private individuals are not
// (README: natural persons are never named). A respondent is a private person when its name,
// without a trailing ", <town or address>", is a given name next to a surname (in either order,
// also pairs "Monika & Thomas Beispiel") and carries no organisation word. When in doubt: person.
import { tokens, isFirst, isBiz, NAME_TOKEN, INITIAL, ALLCAPS, TITLE } from './person_names.mjs';

const ORG_WORD = /(?<![\p{L}\d])(?:[\p{L}-]*(?:verband|bund|verein|vereinigung|gesellschaft|kammer|institut|stiftung|konferenz|kommission|zentrum|kollegium|organisation|gewerkschaft|anstalt|kirche|schaft)|(?:institute|union|partei|parti|partito|gruppe|groupe|gruppo|organisme|organizzazione|pfadi|mouvement|movimento|association|associazione|fédération|federazione|société|società|conseil|consiglio|bureau|büro|stelle|haus|amt|rat|kanton|canton|gemeinde|stadt|ville|schweiz[\p{L}]*|suisse|svizzer[\p{L}]*|swiss|universität|université|hochschule|spital|verlag|werke|bank|banque|ag|sa|gmbh|sàrl|sagl|eidgenöss[\p{L}]*|wirtschaft|arbeitgeber[\p{L}]*|tierschutz|église|chiesa|club|liga|ligue|lega|forum|netzwerk|plattform|initiative|bewegung|komitee|comité|comitato|centre|centro|zürcher|berner|basler|aargauer|luzerner|walliser|thurgauer))(?![\p{L}\d])/iu;
const EXTRA_GIVEN = new Set(['aaron', 'ron', 'fin', 'flurim', 'marcin', 'adam', 'loris', 'juliana', 'matthieu', 'timo', 'armin', 'murat']);

export function isPrivatePerson(name) {
  const full = String(name || '').trim();
  if (!full) return false;
  const head = full.split(',')[0].replace(TITLE, ' ').trim();
  if (/\d/.test(full.split(',').slice(1).join(',')) && tokens(head).length >= 2 && tokens(head).some((t) => isFirst(t) || EXTRA_GIVEN.has(t.toLowerCase()))) return true;   // "Name, Street 5, 3013 Bern"
  if (ORG_WORD.test(head)) return false;
  const toks = tokens(head).filter((t) => !/^(?:und|et|e|and|&)$/i.test(t));
  if (toks.length < 2 || toks.length > 5 || toks.some((t) => /\d/.test(t))) return false;
  if (toks.some(isBiz)) return false;
  const given = (t) => !ALLCAPS.test(t) && (isFirst(t) || EXTRA_GIVEN.has(t.toLowerCase()) || INITIAL.test(t));
  const cap = (t) => NAME_TOKEN.test(t) || INITIAL.test(t);
  return toks.every(cap) && toks.some(given);
}

// In place: drop private persons from every list, keep counts.
export function applyRespondentPrivacy(doc) {
  const persons = new Map();
  let entries = 0;
  const catTotals = {};
  for (const c of doc.per_consultation) {
    const keep = [];
    let n = 0;
    for (const x of c.names) {
      if (isPrivatePerson(x.name)) { n++; persons.set(x.name, 1); continue; }
      keep.push(x);
    }
    entries += n;
    c.names = keep;
    c.respondents = keep.length;
    c.private_persons_withheld = (c.private_persons_withheld || 0) + n;
    c.by_category = keep.reduce((a, x) => { const k = x.category || 'unclassified'; a[k] = (a[k] || 0) + 1; return a; }, {});
    for (const [k, v] of Object.entries(c.by_category)) catTotals[k] = (catTotals[k] || 0) + v;
  }
  doc.most_frequent_respondents = doc.most_frequent_respondents.filter((o) => !isPrivatePerson(o.organisation));
  doc.respondents_by_category = catTotals;
  const distinct = new Set(doc.per_consultation.flatMap((c) => c.names.map((x) => x.name)));
  doc.coverage.distinct_respondents = distinct.size;
  doc.coverage.private_persons_withheld = (doc.coverage.private_persons_withheld || 0) + persons.size;
  doc.coverage.private_person_entries_withheld = (doc.coverage.private_person_entries_withheld || 0) + entries;
  const note = 'Private individuals who answered a consultation are not listed: their names are withheld and only counted (coverage.private_persons_withheld, per consultation private_persons_withheld).';
  if (!doc.caveats.includes(note)) doc.caveats.push(note);
  return doc;
}
