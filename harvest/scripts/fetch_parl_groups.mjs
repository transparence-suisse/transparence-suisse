// The register of parliamentary groups (Art. 63 ParlG).
//
// WHY THIS IS THE MOST DIRECT LOBBY RECORD SWITZERLAND PUBLISHES: an
// intergroup is a standing cross-party body of parliamentarians organised
// around one subject. Its members are printed. And so is its SECRETARIAT —
// which, in practice, is very often staffed and paid by the interest
// organisation whose subject the group exists to advance. The group "Aktive
// Mobilität" is run from Fussverkehr Schweiz; "Altersfragen" from Pro
// Senectute. Nothing is hidden about this. It is simply published as a 289-page
// PDF that overwrites its predecessor every month, so nobody reads it.
//
// The secretariat's e-mail domain is the cleanest identifier of the hosting
// body: it is stated by the register itself rather than inferred.
import { writeFileSync, mkdirSync, readFileSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { scrubContact } from './lib/scrub.mjs';

const URL = 'https://www.parlament.ch/centers/documents/de/gruppen-der-bundesversammlung.pdf';
const TODAY = new Date().toISOString().slice(0, 10);
mkdirSync('db/group-snapshots', { recursive: true });
const pdf = `db/group-snapshots/gruppen_${TODAY}.pdf`;

if (!existsSync(pdf)) {
  execFileSync('curl', ['-sL', '--max-time', '120', '-A', 'swiss-lobbyrinth-observatory/0.3 (open research)', URL, '-o', pdf]);
}
const txt = execFileSync('pdftotext', ['-layout', pdf, '-'], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });

// --- structure -------------------------------------------------------------
// Each entry is delimited by the trilingual section headers the register uses.
// Group titles are the lines immediately preceding the presidency header.
const H = {
  pres: 'Präsident/innen / Présidents/es / Presidenti',
  sec: 'Sekretariat / Secrétariat / Segreteria',
  const: 'Konstituierung / Constitution / Costituzione',
  purpose: 'Zweck / Objectif / Scopo',
  acts: 'Aktivitäten / Activités / Attività',
  members: 'Mitglieder / Membres / Membri',
  // Present on 75 of 139 entries. Omitting it from the delimiter set let the
  // secretariat block run on into the next section, and the header itself was
  // recorded as the organisation hosting three parliamentary groups.
  desc: 'Beschreibung / Description / Descrizione',
};
const lines = txt.split('\n')
  .map((l) => l.replace(/\s+$/, ''))
  .filter((l) => !/^\s*\d+\/\d+\s*$/.test(l));          // page footers

const presIdx = [];
lines.forEach((l, i) => { if (l.trim() === H.pres) presIdx.push(i); });

// A group's title block is the run of non-empty lines above its presidency
// header — three language variants, the German one first.
function titleAbove(i) {
  const out = [];
  for (let j = i - 1; j >= 0 && out.length < 4; j--) {
    const t = lines[j].trim();
    if (!t) { if (out.length) break; else continue; }
    out.unshift(t);
  }
  return out;
}
const sectionOf = (block, key, nextKeys) => {
  const s = block.findIndex((l) => l.trim() === key);
  if (s < 0) return [];
  let e = block.length;
  for (let j = s + 1; j < block.length; j++) {
    if (nextKeys.includes(block[j].trim())) { e = j; break; }
  }
  return block.slice(s + 1, e).map((l) => l.trim()).filter(Boolean);
};
const ALL = Object.values(H);

const groups = [];
for (let g = 0; g < presIdx.length; g++) {
  const start = presIdx[g];
  const end = g + 1 < presIdx.length ? presIdx[g + 1] - titleAbove(presIdx[g + 1]).length - 1 : lines.length;
  const block = lines.slice(start, Math.max(start + 1, end));
  const title = titleAbove(start);

  const presidents = sectionOf(block, H.pres, ALL)
    .map((l) => { const m = l.match(/^(.+?),\s*(Co-)?(Präsident|Coprésident|Presidente|Vize)/i); return m ? { name: m[1].trim(), role: l.slice(m[1].length + 1).trim() } : null; })
    .filter(Boolean);

  const secLines = sectionOf(block, H.sec, ALL);
  const email = (secLines.join(' ').match(/[\w.+-]+@[\w-]+\.[\w.-]+/) || [])[0] || null;
  // The postal block after the contact line names the hosting body — but only
  // when there is one. Some entries give a private address and no organisation,
  // and taking the first line regardless recorded a street ("Jakob
  // Signer-Strasse 4") as the body running a parliamentary group. Address lines
  // are skipped explicitly and an entry with nothing but an address gets null.
  const ADDRESS = /^(\d{4,5}\s|(postfach|case postale|casella postale|c\/o)\b|.*(strasse|str\.|weg|gasse|platz|route|rue|avenue|chemin|via|piazza)\b.*\d|SCHWEIZ|SUISSE|SVIZZERA|LIECHTENSTEIN)/i;
  const contactIdx = secLines.findIndex((l) => /@|\+41/.test(l));
  let host = contactIdx >= 0
    ? (secLines.slice(contactIdx + 1).find((l) => !ADDRESS.test(l.trim())) || null)
    : null;
  // A natural person is not a host organisation. Five entries give a private
  // secretary's name where others give a body, and recording those as
  // "the organisation running the group" put a private individual into a
  // finding about outside bodies convening parliamentarians.
  const PERSON_LINE = /^(frau|herr|mme|mr|m\.|madame|monsieur|dr\.?|prof\.?)\s+\S/i;
  if (host && PERSON_LINE.test(host.trim())) host = null;
  // Likewise a second contact line (an e-mail address, often first.last@) is not a body.
  if (host && /@/.test(host)) host = null;
  // Phone numbers and e-mails belong to secretariat staff: strip them from the host line.
  if (host) host = scrubContact(host);

  const members = sectionOf(block, H.members, ALL)
    .map((l) => {
      const m = l.match(/^(.+?)\s{2,}(NR\/CN\/CN|SR\/CE\/CS)\s{2,}(.+?)\s{2,}([A-Z]{2})\s*$/);
      if (!m) return null;
      return { name: m[1].trim(), council: m[2].startsWith('NR') ? 'Nationalrat' : 'Ständerat', faction: m[3].trim(), canton: m[4] };
    })
    .filter(Boolean);

  const constituted = (sectionOf(block, H.const, ALL)[0] || '').match(/(\d{2})\.(\d{2})\.(\d{4})/);
  // The register prints an abbreviation slot after every title and leaves it
  // empty for most groups, so titles arrive as "Cyber ()".
  const clean = (t) => (t ? t.replace(/\s*\(\s*\)\s*$/, '').trim() || null : null);
  const name = clean(title[0]);
  // The address block repeats the group's own name for groups that run their
  // own secretariat, and taking the first line after the contact recorded the
  // group as its own outside host. Four groups read that way, and each one
  // counted as "an outside organisation provides the secretariat" in a
  // finding whose whole point was that the body is a different body.
  const nameKey = (t) => String(t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  if (host && name && nameKey(host) === nameKey(name)) host = null;
  groups.push({
    name,
    name_fr: clean(title[1]),
    // The friendship register is a separate register under the same article and
    // is about bilateral relations, not domestic policy. Kept, but labelled, so
    // it never silently inflates a count about domestic lobbying.
    // Some entries are country- or people-focused ("Schweiz - Taiwan"). The
    // register's own preamble says two separate registers exist, but this
    // document does not label which entry belongs to which, so the flag is a
    // heuristic on the title and is named as one — it is used only to keep
    // bilateral groups out of counts about domestic policy lobbying.
    kind: /^(Schweiz|Suisse)\s*[-–]\s*\S/i.test(String(name)) ? 'bilateral (by title)' : 'subject',
    presidents,
    // The contact's name and e-mail local part are private individuals' data and are not
    // kept (ADR-0008 addendum); the domain and the hosting body are what the register states.
    secretariat: { email_domain: email ? email.split('@')[1].toLowerCase() : null, host_organisation: host },
    constituted: constituted ? `${constituted[3]}-${constituted[2]}-${constituted[1]}` : null,
    purpose: sectionOf(block, H.purpose, ALL).join(' ') || null,
    activities: sectionOf(block, H.acts, ALL).join(' ') || null,
    members,
  });
}

const doc = {
  schema: 'evidence-layer/parl-groups@1',
  generated_at: new Date().toISOString(),
  source: URL,
  as_of: (txt.match(/Stand \/ état \/ stato:\s*(\d{2})\.(\d{2})\.(\d{4})/) || []).slice(1).reverse().join('-') || null,
  legal_basis: 'Art. 63 ParlG: members interested in a subject may form parliamentary groups; the groups notify the Parliamentary Services of their constitution and membership, which keep a public register.',
  groups,
};
writeFileSync('public/data/parl_groups.json', JSON.stringify(doc, null, 1));
writeFileSync(`db/group-snapshots/parl_groups_${TODAY}.json`, JSON.stringify(doc, null, 1));

const subject = groups.filter((g) => g.kind === 'subject');
const withHost = subject.filter((g) => g.secretariat.email_domain);
console.log(`register as of ${doc.as_of}: ${groups.length} groups (${subject.length} subject, ${groups.length - subject.length} bilateral)`);
console.log(`secretariat contact resolved: ${withHost.length}/${subject.length} subject groups · ${new Set(withHost.map((g) => g.secretariat.email_domain)).size} distinct domains`);
console.log(`members parsed: ${subject.reduce((s, g) => s + g.members.length, 0)} seats · ${new Set(subject.flatMap((g) => g.members.map((m) => m.name))).size} distinct members`);
console.log(`groups with zero parsed members: ${subject.filter((g) => !g.members.length).length}`);
