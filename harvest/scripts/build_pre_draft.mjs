// Reconstructing the register that does not exist.
//
// Transparency International Switzerland's 2019 report is unusually blunt about
// the Vorentwurf — the stage where the administration drafts, before anything is
// public. External actors take part in "internal working groups"; there are no
// rules on who is admitted, no disclosure obligation, and "nowhere within the
// federal administration is there an overview of how many such groups exist".
//
// The same report records where the participation IS disclosed, when it is at
// all: in the Federal Council's message to parliament. Its own example is three
// sentences inside a 65-page message on the Lawyers Act, naming a professional
// association's seat on the internal drafting commission.
//
// So the missing register can be partially rebuilt by reading the messages. This
// extracts every sentence in which a message says an outside body took part in
// preparing the draft, and names the bodies it names.
//
// WHAT THIS IS NOT. Bringing outside expertise into a draft is normal, often
// necessary, and frequently a canton or a university rather than an interest
// group. The finding is that the state keeps no list of it and that one can be
// assembled from its own publications.
import { readFileSync, writeFileSync, readdirSync, existsSync } from 'node:fs';

const OUT = 'public/data';
const DIR = 'db/botschaften';
if (!existsSync(DIR)) { console.error('no messages — run: node scripts/fetch_botschaften.mjs'); process.exit(1); }
const index = JSON.parse(readFileSync(`${DIR}/index.json`, 'utf8'));
const byId = new Map(index.map((m) => [m.file.split('/').pop().replace(/\.html?$/i, ''), m]));

// TWO conditions, not one. The first version triggered on any collaboration
// vocabulary, including "in Zusammenarbeit mit", and reported that 54% of
// messages disclose external participation in the pre-draft. Reading the
// passages showed most of them were the administration coordinating with
// itself — one federal office working with another, a crisis task force, an
// implementation step. That is not what this file is about.
//
// So a passage now needs BOTH a structure that connotes OUTSIDE participation
// and drafting vocabulary in the same sentence. "In Zusammenarbeit mit" and a
// bare "Arbeitsgruppe" are gone: they are how a government describes its own
// internal machinery.
const TRIGGER = /(expertenkommission|expertengruppe|begleitgruppe|studiengruppe|runder tisch|externe[nr]?\s+(?:expert\w*|fachperson\w*|berat\w*|stelle\w*)|unter (?:einbezug|beizug|mitwirkung) von|beigezogen|(?:vertreterinnen und vertreter|vertreter\w*)\s+(?:der|des|aus)\s+(?:wirtschaft|branche|verb(ä|a)nde|interessengruppen|zivilgesellschaft|privatwirtschaft))/i;

// The sentence must also be about MAKING the text, not about running a policy.
const DRAFTING = /(vorentwurf|gesetzesentwurf|entwurf|vorlage|erarbeit\w*|ausgearbeitet|ausarbeit\w*|redaktion|revision|(ä|a)nderung des|konzipier\w*|formulier\w*)/i;

// A body is only counted when the sentence names one, and only when the name
// ENDS in an organisational form. An earlier version also accepted any
// three-to-eight-letter acronym, which returned the federal administration
// itself as the leading outside participant in Swiss law-making: BAFU, BAZG,
// FINMA, SBFI, ASTRA. Those are the state. So is a tax (LSVA) and a project
// code (KAMIR). The acronym branch is gone.
const ORG = /\b((?:[A-ZÄÖÜ][\wäöüéèàç.-]+(?:\s+(?:für|der|des|und|von|zur|zum|im|in|de|du|la|le)\s+|\s+)){1,4}(?:AG|SA|GmbH|Verband|Verbandes|Verein|Vereinigung|Stiftung|Gesellschaft|Genossenschaft|Konferenz|Institut|Universität|Hochschule|Fachhochschule|Union|Föderation|Kammer|Dachverband|Branchenverband|Berufsverband|Bauernverband|Gewerbeverband|Arbeitgeberverband|Gewerkschaftsbund|suisse|Suisse))\b/g;

// Federal bodies and their acronyms. Their presence in a drafting group is the
// administration organising itself, which is not what this file is looking for.
const STATE = /^(bundes\w*|eidgen\w*|departement\w*|verwaltung\w*|kanton\w*|gemeinde\w*|parlament\w*|nationalrat\w*|st(ä|a)nderat\w*|regierungsrat\w*|staatssekretariat\w*|generalsekretariat\w*)$/i;
const STATE_ABBR = new Set(['bafu', 'bazg', 'finma', 'sbfi', 'astra', 'deza', 'weko', 'babs', 'bag', 'bfs', 'blw',
  'seco', 'bsv', 'bak', 'bav', 'bazl', 'bakom', 'efk', 'estv', 'fedpol', 'sem', 'are', 'bwl', 'blv', 'isb',
  'ncsc', 'swisstopo', 'bfe', 'bit', 'bbl', 'armasuisse', 'bkb', 'eda', 'edi', 'efd', 'ejpd', 'vbs', 'wbf',
  'uvek', 'bk', 'esbk', 'eskas', 'bvger', 'bger', 'ekas', 'suva', 'snb', 'ahv', 'iv', 'ev']);

// Sentence furniture that the span rule can otherwise swallow whole.
const FRAGMENT = /^(vertr(ä|a)ge|vertrag|mitwirkung|zusammenarbeit|vertreter\w*|anwendung|umsetzung|einf(ü|u)hrung|erarbeitung|ausarbeitung|schaffung|revision|(ä|a)nderung|genehmigung|finanzierung|f(ö|o)rderung|regelung|grundlage\w*|bestimmung\w*|ma(ss|ß)nahme\w*|arbeiten|ergebnis\w*|erfahrung\w*|bericht\w*|studie\w*|projekt\w*|gruppe|kommission|arbeitsgruppe|expertengruppe|begleitgruppe)\b/i;

// German statute names end in -G and look exactly like an organisation to a
// suffix rule: FINMAG, BankG, GwG. So does the EU, whose institutions are not
// participants in a Swiss pre-draft in the sense this file is about.
const LAW_OR_TREATY = /(gesetz|G$|verordnung|abkommen|vertrag|konvention|europ(ä|a)isch)/i;
const rejectOrg = (name) => {
  const words = name.split(/\s+/);
  const first = words[0].replace(/[.,;:]$/, '');
  if (words.length < 2 || words.length > 8) return true;      // a bare suffix is not a name
  if (LAW_OR_TREATY.test(name)) return true;
  if (name.length < 8) return true;
  if (STATE.test(first) || STATE_ABBR.has(first.toLowerCase())) return true;
  if (FRAGMENT.test(name)) return true;
  return false;
};

const files = readdirSync(DIR).filter((f) => f.endsWith('.txt'));
const findings = [];
const orgCount = new Map();
let scanned = 0, withParticipation = 0;

for (const f of files) {
  const id = f.replace(/\.txt$/, '');
  const meta = byId.get(id);
  const text = readFileSync(`${DIR}/${f}`, 'utf8');
  scanned++;
  // Sentences, roughly. German legal prose abbreviates heavily, so a split on
  // ". " alone shreds "Art. 5 Abs. 2"; require a following capital and no
  // known abbreviation before the stop.
  const sentences = text.split(/(?<!\b(?:Art|Abs|Ziff|lit|Bst|Nr|vgl|bzw|zit|S|f|ff|Bd)\.)(?<=[.!?])\s+(?=[A-ZÄÖÜ«"])/);
  const hits = [];
  for (const s of sentences) {
    if (s.length < 60 || s.length > 700) continue;
    if (!TRIGGER.test(s) || !DRAFTING.test(s)) continue;
    const orgs = new Set();
    for (const m of s.matchAll(ORG)) {
      const name = (m[1] || '').trim().replace(/\s+/g, ' ').replace(/^[^A-ZÄÖÜ]+/, '');
      if (!name || rejectOrg(name)) continue;
      orgs.add(name);
    }
    // The PASSAGE is the finding. Organisation names extracted from running
    // German prose are unreliable in both directions — too loose and the state
    // itself dominates the list, too tight and a bare suffix word does — so the
    // sentence ships with every extraction and the count of disclosing
    // messages does not depend on the extractor working.
    hits.push({ sentence: s.replace(/\s+/g, ' ').trim().slice(0, 420), organisations: [...orgs].slice(0, 8) });
    for (const o of orgs) orgCount.set(o, (orgCount.get(o) || 0) + 1);
  }
  if (!hits.length) continue;
  withParticipation++;
  findings.push({
    message: meta?.title?.slice(0, 150) ?? id,
    date: meta?.date ?? null,
    act: meta?.act ?? null,
    file: meta?.file ?? null,
    mentions: hits.length,
    organisations_named: [...new Set(hits.flatMap((h) => h.organisations))].slice(0, 12),
    passages: hits.slice(0, 4),
  });
}
findings.sort((a, b) => b.mentions - a.mentions || String(b.date).localeCompare(String(a.date)));
const topOrgs = [...orgCount.entries()].map(([organisation, mentions]) => ({ organisation, mentions }))
  .sort((a, b) => b.mentions - a.mentions).slice(0, 50);

const doc = {
  schema: 'evidence-layer/pre-draft@1',
  generated_at: new Date().toISOString(),
  question: 'Which outside bodies took part in preparing a federal draft, according to the government\'s own messages to parliament?',
  why_it_matters: 'The pre-draft is where Swiss lobbying is most effective and least visible. There is no register of who takes part, no rule on who is admitted, and — per Transparency International Switzerland — no overview anywhere in the federal administration of how many such groups exist. What does exist is the disclosure buried in the messages, and it can be read.',
  method: 'Every sentence of a Federal Council message that contains BOTH a structure connoting outside participation (Expertenkommission, Expertengruppe, Begleitgruppe, externe Expertinnen, beigezogen, unter Einbezug von, Vertreter der Wirtschaft, …) AND drafting vocabulary (Vorentwurf, Vorlage, erarbeitet, ausgearbeitet, …). Requiring only the first reported 54% of messages; reading the passages showed most were the administration coordinating with itself, so "in Zusammenarbeit mit" and a bare "Arbeitsgruppe" were removed AND names at least one organisation. A name counts only when it ENDS in an organisational form (Verband, Stiftung, AG, Universität, …); an earlier version also accepted bare acronyms and returned the federal administration itself — BAFU, BAZG, FINMA — as the leading outside participant in Swiss law-making. State bodies and sentence furniture are excluded by explicit stop-lists.',
  coverage: {
    messages_in_index: index.length,
    messages_read: scanned,
    messages_disclosing_external_participation: withParticipation,
    share: scanned ? +(withParticipation / scanned).toFixed(3) : null,
    span: [findings.at(-1)?.date ?? null, findings[0]?.date ?? null],
  },
  findings: {
    passages_are_the_finding: 'Each message below discloses, in its own words, that outside actors took part in preparing the draft. The passages are quoted so a reader can judge them directly; the organisation names beside them are extracted by pattern from running prose and are the least reliable part of this file.',
    messages: findings.slice(0, 80),
    bodies_named_in_those_passages: topOrgs,
  },
  caveats: [
    'Bringing outside expertise into a draft is normal and often necessary, and many of the bodies named are cantons, universities or federal agencies rather than interest groups. Nothing here is an accusation; the finding is that the state keeps no list of this and that one can be assembled from its own publications.',
    'A passage must mention an outside structure AND the drafting of the text in the same sentence. That is a blunt proxy: a working group described in one sentence and its purpose in the next is missed, and the count is therefore a floor.',
    'This measures DISCLOSURE, not participation. A working group the message does not mention leaves nothing to find, and the whole reason the pre-draft is a blind spot is that disclosure is voluntary and inconsistent.',
    'Organisation names are extracted by pattern from running German prose and this is the weakest part of the file. Loosen the rule and the federal administration itself tops the list; tighten it and bare suffix words do. Every extraction therefore ships with the sentence it came from, and the headline count of disclosing messages does not depend on the extractor at all.',
    'German-language messages only, and only those Fedlex publishes as HTML — which is the recent portion of the archive, not its whole.',
    'A mention count is not an influence measure. A body named once in a decisive drafting group matters more than one named ten times in passing, and this cannot tell them apart.',
  ],
  sources: { messages: 'https://fedlex.data.admin.ch (Botschaften des Bundesrates)', gap_documented_by: 'Transparency International Schweiz, Lobbying in der Schweiz (2019)' },
};
writeFileSync(`${OUT}/pre_draft.json`, JSON.stringify(doc, null, 1));
console.log(`pre-draft: ${scanned} messages read · ${withParticipation} disclose external participation (${(100 * withParticipation / scanned).toFixed(0)}%)`);
console.log('most frequently named bodies:');
for (const o of topOrgs.slice(0, 18)) console.log(`  ${String(o.mentions).padStart(4)}  ${o.organisation.slice(0, 62)}`);
