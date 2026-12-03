// The committee stage, harvested.
//
// WHY THIS ENTITY: everything published about Swiss federal legislation focuses
// on the chamber — who voted how. But our own analysis found 97.9% of floor
// votes are predicted by party membership alone, so the chamber ratifies a text
// that was already settled. The place it was settled is the committee: sessions
// are closed, no minutes are published, and amendments carry no author. The
// Preconsultation entity is the only public record of WHICH committee took
// WHICH business, and WHEN. It is the index to the room we cannot see into.
//
// Also fetched: PersonOccupation, which carries Employer and JobTitle with
// start/end dates — fields the register of interests does not have.
import { writeFileSync } from 'node:fs';

const ODATA = 'https://ws.parlament.ch/odata.svc';
const UA = 'swiss-lobbyrinth-observatory/0.3 (open research; polite crawler)';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const isoDate = (d) => (d && /\/Date\((-?\d+)/.test(d)) ? new Date(+RegExp.$1).toISOString().slice(0, 10) : null;

// Connection: close is not decoration — a kept-alive connection to this service
// carries a byte budget and starts returning truncated bodies once it is spent.
async function getAll(entity, filter, page = 1000) {
  const out = [];
  for (let skip = 0; ; skip += page) {
    const url = `${ODATA}/${entity}?$filter=${encodeURIComponent(filter)}&$top=${page}&$skip=${skip}&$format=json`;
    // The service drops connections sporadically under sustained paging; a
    // dropped page is a transport failure, not an end-of-data signal, and
    // treating it as one would silently truncate the harvest.
    let d = null;
    for (let attempt = 1; attempt <= 5 && d === null; attempt++) {
      try {
        const r = await fetch(url, { headers: { Accept: 'application/json', 'User-Agent': UA, Connection: 'close' }, signal: AbortSignal.timeout(90000) });
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        d = (await r.json()).d;
      } catch (e) {
        if (attempt === 5) throw new Error(`${entity} failed at skip=${skip} after 5 attempts: ${e.message}`);
        await sleep(2000 * attempt);
      }
    }
    const rows = Array.isArray(d) ? d : d.results;
    out.push(...rows);
    process.stdout.write(`\r${entity}: ${out.length}`);
    if (rows.length < page) break;
    await sleep(250);
  }
  process.stdout.write('\n');
  return out;
}

const pre = await getAll('Preconsultation', "Language eq 'DE'");
const rows = pre.map((x) => ({
  business: x.BusinessNumber,
  business_short: x.BusinessShortNumber,
  title: x.BusinessTitle,
  bill: x.BillNumber,
  committee: x.CommitteeName,
  committee_number: x.CommitteeNumber,
  abbreviation: x.Abbreviation,
  date: isoDate(x.PreconsultationDate),
  business_type: x.BusinessTypeName,
  treatment: x.TreatmentCategory || null,
})).filter((r) => r.date).sort((a, b) => a.date.localeCompare(b.date));
writeFileSync('public/data/preconsultations.json', JSON.stringify(rows, null, 1));

const businesses = new Set(rows.map((r) => r.business));
const committees = new Set(rows.map((r) => r.committee));
const years = rows.map((r) => r.date.slice(0, 4));
console.log(`preconsultations: ${rows.length} sittings · ${businesses.size} businesses · ${committees.size} committees · ${years[0]}–${years.at(-1)}`);

const occ = await getAll('PersonOccupation', "Language eq 'DE'");
const orows = occ.map((x) => ({
  person_number: x.PersonNumber,
  occupation: x.OccupationName,
  employer: x.Employer || null,
  job_title: x.JobTitle || null,
  start: isoDate(x.StartDate),
  end: isoDate(x.EndDate),
})).sort((a, b) => String(b.start).localeCompare(String(a.start)));
writeFileSync('public/data/occupations.json', JSON.stringify(orows, null, 1));
console.log(`occupations: ${orows.length} rows · ${new Set(orows.map((r) => r.person_number)).size} members · ${orows.filter((r) => r.employer).length} with a named employer`);
