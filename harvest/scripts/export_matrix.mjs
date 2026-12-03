// Export the loaded vote matrix from the SQLite build to the published data
// package — the reproducibility artifact (ADR-0003): every finding must be
// recomputable from these files alone.
//
//   vote_records_full.csv.gz   — complete CURRENT-term matrix (findings input;
//                                interest-tie findings use the current term
//                                only, because ties are a present-day snapshot)
//   vote_records_p<NN>.csv.gz  — one file per completed historical term
//
// Per-period files keep each blob well under git/GitHub size limits (one
// united file was 95MB, against a 100MB hard cap).
import Database from 'better-sqlite3';
import { createWriteStream } from 'node:fs';
import { createGzip } from 'node:zlib';

const db = new Database('db/swisslobby.sqlite', { readonly: true });
const COLS = ['id', 'politician_id', 'parliamentary_vote_id', 'vote_result', 'period', 'created_at'];
const periods = db.prepare(`SELECT DISTINCT period FROM vote_records ORDER BY period`).all().map((r) => r.period);
const CURRENT = Math.max(...periods);

for (const period of periods) {
  const file = period === CURRENT ? 'vote_records_full.csv.gz' : `vote_records_p${period}.csv.gz`;
  const out = createWriteStream(`public/data/${file}`);
  const gz = createGzip({ level: 9 });
  gz.pipe(out);
  gz.write(COLS.join(',') + '\n');
  let n = 0;
  const stmt = db.prepare(`SELECT ${COLS.join(', ')} FROM vote_records WHERE period = ? ORDER BY parliamentary_vote_id, politician_id`);
  for (const r of stmt.iterate(period)) {
    // cells are ids/enums/ISO dates — no comma escaping needed
    if (!gz.write(COLS.map((c) => r[c] ?? '').join(',') + '\n')) {
      await new Promise((res) => gz.once('drain', res));
    }
    n++;
  }
  gz.end();
  await new Promise((res) => out.on('finish', res));
  console.log(`period ${period}: ${n.toLocaleString()} rows -> ${file}`);
}

// Votes metadata for ALL periods (titles drive the sector classifier; dates
// drive era slicing). Small enough for one file.
{
  const out = createWriteStream('public/data/parliamentary_votes_all.csv.gz');
  const gz = createGzip({ level: 9 });
  gz.pipe(out);
  const V = ['id', 'vote_id', 'title_de', 'vote_date', 'policy_area', 'period', 'yes_count', 'no_count'];
  gz.write(V.join(',') + '\n');
  const esc = (s) => { const v = String(s ?? '').replace(/\s+/g, ' ').trim(); return /[",]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  let n = 0;
  const sel = V.map((c) => `json_extract(data,'$.${c}') AS ${c}`).join(', ');
  for (const r of db.prepare(`SELECT ${sel} FROM parliamentary_votes ORDER BY json_extract(data,'$.period'), json_extract(data,'$.vote_date')`).iterate()) {
    if (!gz.write(V.map((c) => esc(r[c])).join(',') + '\n')) await new Promise((res) => gz.once('drain', res));
    n++;
  }
  gz.end();
  await new Promise((res) => out.on('finish', res));
  console.log(`votes metadata: ${n.toLocaleString()} rows -> parliamentary_votes_all.csv.gz`);
}
db.close();
