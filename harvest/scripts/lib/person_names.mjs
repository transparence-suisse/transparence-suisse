// Natural-person pattern test shared by the procurement supplier filter, the simap authority
// scrub and the consultation respondent filter. A given name (first_names.txt: MP first names plus a
// curated list) next to a capitalised word or initial, a title or trade role, an initial + surname, or a
// short Title Case name without a business word is person-like. When in doubt: person-like.
import { readFileSync } from 'node:fs';

const FIRST = new Set(
  readFileSync(new URL('./first_names.txt', import.meta.url), 'utf8')
    .split('\n').map((l) => l.trim().toLowerCase()).filter((l) => l && !l.startsWith('#')),
);


// ---- vetoes: partnerships and sole traders
const VETO_SRC = /\b(?:Kollektivgesellschaft|Kommanditgesellschaft|KG|OHG|KlG|KmG|GbR|Einzelfirma|Einzelunternehmen|Inhaber(?:in)?|entreprise individuelle|ditta individuale|raison individuelle)\b|\bInh\.|e\.K\.|(?<![\p{L}])eK(?![\p{L}])/iu;
export const CO_KG = /\b(?:GmbH|AG|mbH|SE|B\.V\.|BV|Ltd|Inc|Corp|SA|SAS|Stiftung|Verein)\s*(?:&|\+|und|and|u\.)\s*Co\.?\s*(?:KG|KGaA|OHG|Kommanditgesellschaft(?: auf Aktien)?)\b/giu;
export const veto = (s) => VETO_SRC.test(s.replace(CO_KG, ' '));

// ---- person test
export const TITLE = /(?<![\p{L}\d])(?:Dr|Prof|PD|med|dent|vet|iur|oec|phil|lic|dipl|Dipl|Ing|Arch|ETH|HTL|FH|SIA|FAS|STS|BSA|MAS|EMBA|MBA|Mag|Lic|Msc|MSc|BSc|Eng|Mr|Mrs|Ms|Mme|Mlle|Herr|Frau|Monsieur|Madame|Signor|Signora|Sig|M)\.?(?![\p{L}\d])/gu;
export const TITLE_STRICT = /(?<![\p{L}\d])(?:Dr|Prof|med|dent|vet|iur|oec|phil|lic|dipl|Dipl|Ing|Mr|Mrs|Mme|Herr|Frau|Monsieur|Madame)\.(?![\p{L}\d])|(?<![\p{L}\d])(?:Dr|Prof)(?![\p{L}\d])/u;
export const ROLE = /(?<![\p{L}\d])(?:Architekt|Architektin|Architetto|Architecte|Ingenieur|Ingenieurin|Ingegnere|Ingénieur|Ingenieurbüro|Architekturbüro|Planungsbüro|Büro|Bureau|Atelier|Studio|Praxis|Cabinet|Rechtsanwalt|Rechtsanwältin|Anwalt|Anwältin|Advokat|Avocat|Avvocato|Fürsprecher|Fürsprecherin|Notar|Notariat|Berater|Beraterin|Treuhänder|Treuhänderin|Zahnarzt|Arzt|Ärztin|Tierarzt|Psychologe|Psychologin|Therapeut|Therapeutin|Übersetzer|Übersetzerin|Fotograf|Fotografin|Photograph|Coach|Schreiner|Schreinerei|Maler|Malerei|Gärtner|Gärtnerei|Metzger|Metzgerei|Bäcker|Bäckerei|Elektriker|Sanitär|Spengler|Zimmermann|Garage|Gartenbau|Schlosserei|Gipser|Gipserei|Sattler|Schneiderei|Coiffeur|Friseur)(?![\p{L}\d])/u;
const SERVICE_WORD = /^(?:Consulting|Consultants?|Beratung|Treuhand|Architektur|Design|Photography|Fotografie|Coaching|Training|Übersetzungen|Translations|Kommunikation|Communications?|Engineering|Services?|Solutions|Technologies|Technology|Systems|Research|Management|Media|Projects?|Concept|Concepts|Lab|Labs|Ingenieure|Planung|Immobilien|Software|Informatik|IT)$/;
const BIZ_WORDS = new Set(`consulting consultants consultant beratung treuhand architektur architekten ingenieure engineering services service solutions group groupe gruppe partners partner holding werke werk bau technik technologies technology tech systems system industries industrie industry international intl global world europe european swiss schweiz schweizer schweizerische schweizerisches suisse svizzera nationale national federal energie energy elektro electric electrical electronic electronics security switzerland information identity risk control animal detection mobility networks space intelligence communications communication aerospace environmental environment design media research management projects project concept lab labs software informatik it logistik logistics transport transports trading handel invest investment capital finance financial immobilien real estate pharma medical medizin medizinal health healthcare care bio gmbh telecom telekom digital data analytics cloud cleaning reinigung bewachung sicherheit gallery galerie cinema kino verlag editions edition press publishing druck print printing reisen travel tours hotel restaurant catering food foods agro agri water wasser gas power oil recycling entsorgung umwelt ecology ecologie sport sports fitness wellness institute defence defense dynamics aviation aero air marine maritime shipping rail railway road tunnel construction contracting contractors installations installation instruments instrument automation robotics motors motor automotive vehicles fahrzeuge maschinen machinen machines equipment tools industrial laboratories laboratoire labor materials material chemicals chemie chemistry medien kommunikation partnership operations business enterprise enterprises company corporation unlimited limited ventures venture`.split(/\s+/));

export const NAME_TOKEN = /^[\p{Lu}][\p{Ll}'’´.-]*(?:[-'’][\p{Lu}]?[\p{Ll}]+)*$/u;       // Title Case word
export const ALLCAPS = /^[\p{Lu}][\p{Lu}'’-]+$/u;
export const INITIAL = /^[\p{Lu}]\.(?:[\p{Lu}]\.)*$|^[\p{Lu}]\.?-[\p{Lu}]\.?$/u;

export function tokens(s) {
  return s.replace(/[(),;:/&+–—]/g, ' ').replace(/\s-\s/g, ' ').split(/\s+/).filter(Boolean);
}
export const isFirst = (t) => t.split(/[-’']/).some((p) => FIRST.has(p.toLowerCase().replace(/\.$/, '')));
export const isBiz = (t) => BIZ_WORDS.has(t.toLowerCase().replace(/\.$/, ''));
const alphaCap = (t) => NAME_TOKEN.test(t) || ALLCAPS.test(t);

// Natural-person pattern in a string without a strong marker.
export function personLike(str) {
  const s = String(str || '').trim();
  if (!s) return false;
  if (TITLE_STRICT.test(s) || ROLE.test(s) || veto(s)) return true;
  const toks = tokens(s.replace(TITLE, ' '));
  if (!toks.length) return true;
  const first = toks.filter(isFirst);
  const initials = toks.filter((t) => INITIAL.test(t));
  const capital = toks.filter((t) => alphaCap(t) && !INITIAL.test(t));
  // a given name next to another capitalised word, or a lone given name
  if (first.length && (capital.length > first.length || initials.length || toks.length > first.length || toks.length === 1)) return true;
  // initial + surname ("G. Dazio", "B. Köhl")
  if (initials.length && capital.length) return true;
  // "<Word> <Word> Consulting": two Title Case words and a personal-service word
  if (toks.length === 3 && SERVICE_WORD.test(toks[2]) && NAME_TOKEN.test(toks[0]) && NAME_TOKEN.test(toks[1]) && !isBiz(toks[0]) && !isBiz(toks[1])) return true;
  // short Title Case name, no business word: surname + given name in any order
  if (toks.length >= 2 && toks.length <= 3 && toks.every((t) => NAME_TOKEN.test(t) && !/\d/.test(t)) && !toks.some(isBiz)) return true;
  return false;
}

