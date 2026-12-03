// Speech-disclosure compliance under Art. 11 ParlG.
//
// The rule: a member who deliberates on a matter DIRECTLY affecting their
// personal interests must point to their interest ties when speaking. Unlike
// everything we tried on voting records, this is a RULE with a text, so the
// question has a determinate answer rather than a p-value: did the member say
// so, or not?
//
// Method: for every speech in the current term, if the speaker holds a declared
// PAID mandate in the policy sector of the business being debated, search the
// speech text for a disclosure — either the organisation's own name or one of
// the standard declaratory formulas Swiss members use.
//
// This is deliberately conservative. Disclosure that happens by other wording,
// in another language, or in an earlier speech on the same business will read
// as "no disclosure found", so the output is a set of CANDIDATES for review,
// never a finding of breach. Reported as such.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { classifyBillCached } from './lib/metrics.mjs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const FROM = process.argv.find((a) => a.startsWith('--from='))?.split('=')[1] ?? '2023-12-04';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Transcript.MeetingDate is a plain YYYYMMDD string, not the /Date(ms)/ form
// used elsewhere in this service. Comparing it directly against an ISO date
// silently compares mismatched formats.
const odataDate = (d) => {
  const s = String(d ?? '');
  if (/^\d{8}$/.test(s)) return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`;
  if (/\/Date\((-?\d+)/.test(s)) return new Date(+RegExp.$1).toISOString().slice(0, 10);
  return null;
};
const strip = (h) => (h || '').replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();

async function page(entity, filter, skip, top = 500) {
  const url = `${ODATA}/${entity}?$filter=${encodeURIComponent(filter)}&$top=${top}&$skip=${skip}&$format=json`;
  const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
  if (!r.ok) throw new Error(`${entity} HTTP ${r.status}`);
  const d = (await r.json()).d;
  return Array.isArray(d) ? d : d.results;
}

mkdirSync('db', { recursive: true });

// ---- 1. subject -> business title
const SB_CACHE = 'db/subject_business.json';
let subjects;
if (existsSync(SB_CACHE)) {
  subjects = JSON.parse(readFileSync(SB_CACHE, 'utf8'));
  console.log(`  subject→business: ${Object.keys(subjects).length} (cached)`);
} else {
  subjects = {};
  for (let skip = 0; ; skip += 500) {
    const rows = await page('SubjectBusiness', "Language eq 'DE'", skip);
    for (const r of rows) if (r.IdSubject) subjects[r.IdSubject] = r.TitleDE || r.Title || null;
    process.stdout.write(`\r  subject→business: ${Object.keys(subjects).length}`);
    if (rows.length < 500) break;
    await sleep(200);
  }
  console.log();
  writeFileSync(SB_CACHE, JSON.stringify(subjects));
}

// ---- 2. paid ties per member, by sector
const overrides = JSON.parse(readFileSync('scripts/data/sector_overrides.json', 'utf8')).sectors;
const register = JSON.parse(readFileSync('public/data/person_interest.json', 'utf8'));
const paidBySector = new Map();
for (const r of register) {
  if (!r.paid) continue;
  const sec = classifyBillCached(r.interest, overrides);
  if (!sec) continue;
  if (!paidBySector.has(r.person_number)) paidBySector.set(r.person_number, new Map());
  const m = paidBySector.get(r.person_number);
  if (!m.has(sec)) m.set(sec, []);
  m.get(sec).push(r);
}
console.log(`  members with a classifiable paid tie: ${paidBySector.size}`);

// ---- 3. stream speeches, keep only the ones the rule could bite on
const DECLARATORY = /(interessenbindung|interessenbindungen|in eigener sache|ich deklariere|ich lege offen|offenlegen|als (präsident|präsidentin|vizepräsident|mitglied|vorstandsmitglied|verwaltungsrat|verwaltungsrätin|geschäftsführer|geschäftsführerin|vertreter|vertreterin)\b|ich bin (präsident|präsidentin|mitglied|verwaltungsrat|verwaltungsrätin|geschäftsführer))/i;
// Generic policy vocabulary that appears in both organisation names and bill
// titles. Matching on these produced obvious false positives — an energy
// foundation "matched" an energy bill on the word Energie, an airport matched
// a telework tax bill on the word international.
const GENERIC = /^(schweiz|schweizer|verband|verein|vereinigung|stiftung|association|federation|suisse|suisses|svizzera|international|internationale|nationale|national|digital|digitale|energie|energien|umwelt|gesundheit|verkehr|wirtschaft|bildung|sicherheit|sozial|soziale|kanton|kantone|service|services|gruppe|groupe|holding|zentrum|centre|centro|dienst|dienste|foundation|institut|institute|organisation|kommission|conseil|comite|comitato|societe|societa|gesellschaft|genossenschaft)$/i;
const tokens = (s) => (s || '').split(/[^A-Za-zÀ-ÿ0-9]+/).filter(Boolean);
const distinctive = (s) => tokens(s).filter((w) => w.length >= 6 && !GENERIC.test(w));
// The organisation's identifying core: the tokens before the first comma,
// which is where Swiss register entries put the seat ("X AG, Bern").
function orgCore(name) {
  const head = (name || '').split(',')[0];
  const ts = tokens(head).filter((w) => w.length >= 3 && !/^(ag|sa|gmbh|sarl|der|die|das|und|des|de|du|la|le|les|fur|for|and)$/i.test(w));
  return ts;
}
// A business title is about THIS organisation only if it carries the
// organisation's multi-token core, or one long token that is not generic.
// Decisive test: Swiss organisation names are BUILT out of policy vocabulary
// ("Beratungsstelle Unfallverhütung Landwirtschaft", "Luzerner
// Mobilitäts-Konferenz", "Paraplegiker-Forschung"). A token that the sector
// classifier itself recognises as a domain keyword therefore identifies a
// TOPIC, not an organisation — matching on it says only that the member works
// somewhere in the policy area, which is precisely what Art. 11 does NOT make
// a conflict. Only tokens with no domain meaning of their own can identify a
// specific body.
const isTopicWord = (w) => !!classifyBillCached(w, overrides);
function namesOrganisation(title, orgName) {
  const t = (title || '').toLowerCase();
  const core = orgCore(orgName).map((w) => w.toLowerCase());
  if (!core.length) return false;
  const rare = core.filter((w) => w.length >= 8 && !GENERIC.test(w) && !isTopicWord(w));
  if (rare.some((w) => t.includes(w))) return true;
  for (let i = 0; i + 1 < core.length; i++) {
    const a = core[i], b = core[i + 1];
    if (GENERIC.test(a) || isTopicWord(a)) continue;
    if (t.includes(`${a} ${b}`)) return true;
  }
  return false;
}

// The Transcript entity accepts filters on PersonNumber but rejects them on
// MeetingDate and IdSession (both return HTTP 400), so rather than scanning all
// 346k speeches we query only the members who actually have a paid tie — the
// only people the rule can bite on — and filter the dates client-side.
const candidates = [];
let speeches = 0, relevant = 0, disclosed = 0;
const people = [...paidBySector.keys()];
for (let i = 0; i < people.length; i++) {
  const pn = people[i];
  const ties = paidBySector.get(pn);
  for (let skip = 0; ; skip += 500) {
    let rows;
    try {
      rows = await page('Transcript', `Language eq 'DE' and PersonNumber eq ${pn}`, skip);
    } catch (e) {
      console.warn(`\n  person ${pn}: ${e.message} — skipped`);
      break;
    }
    for (const t of rows) {
      speeches++;
      const date = odataDate(t.MeetingDate);
      if (!date || date < FROM) continue;                      // current term only
      const title = subjects[t.IdSubject];
      if (!title) continue;
      const sector = classifyBillCached(title, overrides);
      if (!sector) continue;
      const inSector = ties.get(sector);
      if (!inSector?.length) continue;
      relevant++;
      const text = strip(t.Text);
      if (text.length < 200) continue;                // procedural fragments
      const named = inSector.some((tie) => distinctive(tie.interest).some((w) => text.toLowerCase().includes(w.toLowerCase())));
      const formula = DECLARATORY.test(text);
      if (named || formula) { disclosed++; continue; }
      // Art. 11 requires the matter to affect the member's interests DIRECTLY.
      // Sharing a broad policy sector does not establish that: a tie filed
      // under "Aussenpolitik" does not make every foreign-policy report a
      // personal interest. Only where the BUSINESS ITSELF names the member's
      // organisation is the connection specific enough to put to a person.
      const orgSpecific = inSector.some((tie) => namesOrganisation(title, tie.interest));
      candidates.push({
        specificity: orgSpecific ? 'organisation' : 'sector_only',
        member: t.SpeakerFullName || `${t.SpeakerFirstName} ${t.SpeakerLastName}`.trim(),
        person_number: pn,
        date,
        council: t.CouncilName || null,
        business_title: title,
        sector,
        declared_paid_interests_in_sector: inSector.map((x) => ({ interest: x.interest, role: x.role })),
        speech_chars: text.length,
        speech_excerpt: text.slice(0, 300),
        sources: { transcript: `${ODATA}/Transcript`, interest_register: `${ODATA}/PersonInterest` },
      });
    }
    if (rows.length < 500) break;
    await sleep(150);
  }
  process.stdout.write(`\r  members ${i + 1}/${people.length} · speeches ${speeches} · rule-relevant ${relevant} · disclosed ${disclosed} · candidates ${candidates.length}`);
}
console.log();

const named = candidates.filter((c) => c.specificity === 'organisation');
const sectorOnly = candidates.length - named.length;
const byMember = new Map();
for (const c of named) byMember.set(c.member, (byMember.get(c.member) || 0) + 1);

const doc = {
  schema: 'evidence-layer/disclosure@1',
  generated_at: new Date().toISOString(),
  question: 'When a member spoke on a business in a sector where they hold a declared PAID mandate, did the speech disclose that tie?',
  result: 'NEGATIVE — this method cannot name anyone from the available data, and we publish zero named candidates. Art. 11 requires a matter that DIRECTLY affects a member\'s interests. Establishing "directly" needs the business to concern the member\'s specific organisation, but Swiss organisation names are built out of policy vocabulary ("Beratungsstelle Unfallverhütung Landwirtschaft", "Luzerner Mobilitäts-Konferenz", "Paraplegiker-Forschung"), so title matching cannot separate "this bill is about my organisation" from "this bill is in my policy area". Successive tightenings took the candidate list from 938 to 54 to 5, and manual review showed ALL FIVE were topic-word artefacts. Rejecting tokens that the sector classifier recognises as domain words leaves zero. The aggregate below is reported; the named list is deliberately empty.',
  legal_frame: 'Art. 11 ParlG — members who deliberate on a matter directly affecting their personal interests shall indicate their interest ties.',
  method: 'Speeches since ' + FROM + ' joined to the official interest register. A speech counts as disclosing if it names the organisation or uses a standard declaratory formula.',
  reproducibility: 'Recomputable from the parlament.ch OData Transcript, SubjectBusiness and PersonInterest entities.',
  coverage: {
    speeches_scanned: speeches,
    sector_level_overlap: relevant,
    disclosure_detected: disclosed,
    sector_only_not_published: sectorOnly,
    named_candidates_organisation_specific: named.length,
  },
  ethics: {
    not_an_accusation: true,
    framing: 'These are CANDIDATES FOR REVIEW, not findings of breach. Disclosure made in different wording, in French or Italian, or in an earlier speech on the same business will not be detected here. Whether a matter "directly affects" a member\'s interests is a judgement the rule leaves to the member.',
    right_of_reply: 'Any person named may request correction; corrections are published alongside the entry.',
  },
  caveats: [
    'Detection is keyword-based and conservative in the wrong direction: it under-detects disclosure, so candidates will include members who did disclose.',
    'German-language transcripts only; a member speaking French or Italian is absent from this pass entirely.',
    'The register is a present-day snapshot; a speech predating a mandate cannot breach a duty that did not yet exist.',
    'Sector matching is keyword-based on both the business title and the interest name.',
    'Speeches matching only at BROAD SECTOR level are counted but deliberately NOT published as named candidates: sharing a policy area does not make a matter "directly" affect a member, which is what Art. 11 requires. Only speeches where the business itself names the member\'s own organisation are published.',
  ],
  candidates: named,
};
writeFileSync('public/data/disclosure_findings.json', JSON.stringify(doc, null, 1));
console.log(`\nsector-level overlap: ${relevant} · disclosure detected: ${disclosed}`);
console.log(`sector-only (counted, NOT published as named): ${sectorOnly}`);
console.log(`organisation-specific named candidates: ${named.length}`);
