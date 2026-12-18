// Parser for the Art. 69 ParlG building-access register (Zutrittsberechtigte).
//
// Extracted so the current register and the nine-year Wayback archive are read
// by exactly the same code — a time series parsed by two slightly different
// parsers would produce fake "changes" at every layout tweak.
//
// Layout note that cost four iterations to learn: NONE of the three column
// boundaries is fixed. Member names start at column 0, holder names anywhere
// from ~20 to ~27, and function text from ~44 to ~51, because each column is
// sized to its longest entry on that page. So segments are split on runs of
// two or more spaces and assigned by where they start, never by fixed offsets.
// "V / SG"; the register sometimes leaves the group blank ("/ VD", Buffat Michaël in the 14.12.2026 edition):
// the canton still confirms the entry, and the group is then null rather than the member being dropped.
export const FACTION = /^[A-Za-zÀ-ÿ-]{0,4}\s*\/\s*[A-Z]{2}$/;
const INTEREST = /(Interessenvertret|Représentant\/e de milieux intéressés|Rappresentante di cerchie interessate)/i;
const STAFF = /(Persönliche\/r Mitarbeiter|Collaborateur\/trice personnel|Collaboratore\/trice personale)/i;

// Page footers ("2/15") sit at the far right of a content line in this PDF, so
// they land in the same column band as the function text and were being
// appended to the organisation name — the register recorded an interest
// representative employed by "Partner furrerhugi.ag 2/15".
const PAGE_MARKER = /^\d{1,3}\s*\/\s*\d{1,3}$/;

function segments(line) {
  const out = [];
  const re = /\S(?:.*?\S)?(?=\s{2,}|$)/g;
  let m;
  while ((m = re.exec(line)) !== null) if (m[0].trim() && !PAGE_MARKER.test(m[0].trim())) out.push({ col: m.index, text: m[0].trim() });
  return out;
}
const field = (segs) => ({
  member: (segs.find((s) => s.col < 18) || {}).text || '',
  holder: (segs.find((s) => s.col >= 18 && s.col < 40) || {}).text || '',
  func: segs.filter((s) => s.col >= 40).map((s) => s.text).join(' ').trim(),
});

// --- legacy layout (used until roughly 2022) ------------------------------
// Older registers put the member and their party on ONE line
// ("Addor Jean-Luc, UDC/VS") and, in the third column, name the employer
// DIRECTLY rather than prefixing it with "Interessenvertreter/in:". So the
// category has to be inferred: anything that is not a guest label and not a
// personal-staff label is an organisation the holder represents.
const LEGACY_MEMBER = /^(.+?),\s*([A-Za-zÀ-ÿ-]{1,6})\s*\/\s*([A-Z]{2})$/;
const LEGACY_GUEST = /^(gast|invit.\(e\)|invitato|ospite)$/i;
const LEGACY_STAFF = /(pers.nliche|mitarbeiter|collaborateur|collaboratrice|collaboratore)/i;

function parseLegacy(text) {
  const lines = text.split('\n');
  const members = [];
  let member = null, badge = null;
  for (const line of lines) {
    if (!line.trim()) continue;
    const segs = segments(line);
    if (!segs.length) continue;
    const first = segs[0];
    const m = first.col < 40 ? LEGACY_MEMBER.exec(first.text) : null;
    if (m) {
      member = { member: m[1].trim(), faction: m[2].trim() || null, canton: m[3].trim(), badges: [] };
      members.push(member);
      badge = null;
      const rest = segs.slice(1);
      if (rest.length && member) {
        badge = { holder: rest[0].text, function_raw: rest.slice(1).map((x) => x.text).join(' ').trim() };
        member.badges.push(badge);
      }
      continue;
    }
    if (!member) continue;
    // continuation rows: holder in the middle column, employer/function after
    const holderSeg = segs.find((x) => x.col >= 25 && x.col < 60);
    const funcSegs = segs.filter((x) => x.col >= 60);
    if (holderSeg) {
      badge = { holder: holderSeg.text, function_raw: funcSegs.map((x) => x.text).join(' ').trim() };
      member.badges.push(badge);
    } else if (badge && funcSegs.length) {
      badge.function_raw = `${badge.function_raw} ${funcSegs.map((x) => x.text).join(' ')}`.trim();
    }
  }
  for (const mm of members) {
    for (const b of mm.badges) {
      const f = (b.function_raw || '').trim();
      if (!f) { b.type = 'other'; b.employer = null; continue; }
      if (LEGACY_GUEST.test(f)) { b.type = 'guest'; b.employer = null; continue; }
      if (LEGACY_STAFF.test(f)) { b.type = 'personal_staff'; b.employer = null; continue; }
      b.type = 'interest_representative';
      b.employer = f;
    }
  }
  const stand = (text.match(/Stand:\s*([\d.]+)/) || [])[1] || null;
  return { register_date: stand, members: members.filter((x) => x.canton) };
}

// Nobody is named on a building pass in our data.
//
// The register lists three kinds of holder: interest representatives, personal
// staff and "other" (guests, speech assistance). Only ONE register (the Art. 69
// ParlG pass PDF) names any of them, and rule 1 / ADR-0008 name a person only on
// facts two registers state outright. So every holder is withheld; what stays is
// the type, the employer/function, and the sponsoring member, who is the
// accountable party. Personal staff and guests are private individuals; the
// interest representatives were withheld by the 2026-12-01 correction.
const WITHHELD = {
  interest_representative: 'interest representative (named in one register only; ADR-0008)',
  personal_staff: 'personal staff',
};
export function redactPrivateHolders(members) {
  for (const m of members) {
    for (const b of m.badges || []) {
      b.holder_withheld = WITHHELD[b.type] || 'guest or support';
      b.holder = null;
    }
  }
  return members;
}

export function parseBadgeText(text) {
  // Layout generations are distinguished by their column header.
  if (/Partei \/ Kanton/.test(text) && !/Gruppo \/ Cantone/.test(text)) return parseLegacy(text);

  const lines = text.split('\n');
  // The table starts after the trilingual header block. Older snapshots use a
  // slightly different header, so accept either marker.
  let startAt = lines.findIndex((l) => l.includes('Gruppo / Cantone'));
  if (startAt < 0) startAt = lines.findIndex((l) => /Funzione|Funktion\b/.test(l) && /Zutrittsberechtigte|Accrédités/.test(lines[Math.max(0, lines.indexOf(l) - 1)] || ''));
  if (startAt < 0) startAt = lines.findIndex((l) => FACTION.test(field(segments(l)).member)) - 1;
  if (startAt < 0) return null;
  const body = lines.slice(startAt + 1);

  // A member's name occupies TWO lines when it is long: the surname sits on the
  // line carrying that member's first badge, the forename alone on the next,
  // and the faction/canton on the one after that.
  //
  //   Schneider-Schneiter   Dätwyler Martin   Interessenvertreter/in: ...
  //   Elisabeth
  //   M-E / BL              Müller Roland A.  Interessenvertreter/in: ...
  //
  // The previous rule looked one line ahead for the faction marker and stopped
  // at the first non-empty name cell, so it registered the FORENAME as the
  // member and threw the surname away: ten members of the register were listed
  // as "Elisabeth", "Béatrice", "Patricia".
  const startsMember = new Map();     // line index -> full name
  const continuation = new Set();     // line indexes consumed as a name tail
  for (let i = 0; i < body.length; i++) {
    if (continuation.has(i)) continue;   // already consumed as a name tail
    const c1 = field(segments(body[i])).member;
    // Nobiliary particles are lowercase: requiring an initial capital dropped
    // "von Falkenstein" and promoted the forename on the next line instead.
    if (!c1 || !(/^[A-ZÀ-Ý]/.test(c1) || /^(von|van|de|di|del|della|dal|du|le|la)\s/i.test(c1)) || FACTION.test(c1)) continue;
    let next = -1;
    for (let j = i + 1; j < body.length && j <= i + 3; j++) {
      if (field(segments(body[j])).member) { next = j; break; }
    }
    if (next < 0) continue;
    const n1 = field(segments(body[next])).member;
    if (FACTION.test(n1)) { startsMember.set(i, c1); continue; }
    // one-line wrap: the tail is a single token and the faction follows it
    let after = -1;
    for (let j = next + 1; j < body.length && j <= next + 3; j++) {
      if (field(segments(body[j])).member) { after = j; break; }
    }
    if (after >= 0 && FACTION.test(field(segments(body[after])).member) && !/\s/.test(n1)) {
      startsMember.set(i, c1.endsWith('-') ? `${c1}${n1}` : `${c1} ${n1}`);
      continuation.add(next);
    }
  }

  const members = [];
  let member = null, badge = null;
  for (let i = 0; i < body.length; i++) {
    const line = body[i];
    if (!line.trim()) continue;
    const { member: c1, holder: c2, func: c3 } = field(segments(line));
    if (startsMember.has(i)) {
      member = { member: startsMember.get(i), faction: null, canton: null, badges: [] };
      members.push(member);
      badge = null;
    } else if (continuation.has(i)) {
      // the forename line: its own columns still belong to the current member
    } else if (c1 && FACTION.test(c1) && member) {
      [member.faction, member.canton] = c1.split('/').map((x) => x.trim() || null);
      // no continue: a faction line can also carry that member's first badge
    }
    if (c2 && member) {
      badge = { holder: c2, function_raw: c3 || '' };
      member.badges.push(badge);
    } else if (c3 && badge) {
      badge.function_raw = `${badge.function_raw} ${c3}`.trim();
    }
  }

  // Pass holders wrap the same way, and a wrapped fragment became its own pass:
  // "Métraux Béatrice" followed by "Frédérique" produced two badges, and
  // "Imark-Schmidhalter" followed by "Carmen" produced two more. Every holder
  // in this register is written surname-first with a forename, so a single-word
  // holder is always a fragment — it belongs to the badge above it.
  for (const m of members) {
    for (let i = m.badges.length - 1; i >= 1; i--) {
      if (/\s/.test(m.badges[i].holder)) continue;
      const prev = m.badges[i - 1];
      prev.holder = prev.holder.endsWith('-') ? `${prev.holder}${m.badges[i].holder}` : `${prev.holder} ${m.badges[i].holder}`;
      prev.function_raw = `${prev.function_raw} ${m.badges[i].function_raw}`.trim();
      m.badges.splice(i, 1);
    }
  }

  const confirmed = members.filter((m) => m.canton);
  for (const m of confirmed) {
    for (const b of m.badges) {
      b.type = INTEREST.test(b.function_raw) ? 'interest_representative'
        : STAFF.test(b.function_raw) ? 'personal_staff' : 'other';
      const i = b.function_raw.indexOf(':');
      b.employer = i >= 0 ? (b.function_raw.slice(i + 1).trim() || null) : null;
    }
  }
  const stand = (text.match(/Stand \/ .tat \/ stato:\s*([\d.]+)/) || [])[1] || null;
  return { register_date: stand, members: confirmed };
}
