// Matching organisation names across registers.
//
// This is the single most dangerous operation in the project, because a false
// join becomes a false statement about a named person. It lives in its own file
// so that every register-to-register join uses the same rule and the same
// regression tests.
//
// The first version accepted a single shared token and produced six false
// pairings out of eighteen NAMED cases: a cantonal trade association joined to
// the national one on "Gewerbeverband", a climate alliance to a film-industry
// alliance on "Allianz", Amnesty International to a bio-certification body on
// "International", two unrelated firms on "Consulting", and the national
// home-care umbrella to the private-provider association on "Spitex".

export const norm = (x) => (x || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
export const GENERIC = new Set([
  // legal forms and country words
  'ag', 'sa', 'gmbh', 'sarl', 'srl', 'holding', 'schweiz', 'schweizer', 'schweizerische', 'schweizerischer',
  'schweizerischen', 'suisse', 'suissa', 'svizzera', 'svizzero', 'swiss', 'nationale', 'national', 'sektion', 'section',
  // structural words every Swiss body's name contains
  'verband', 'verein', 'vereinigung', 'association', 'federation', 'dachverband', 'fachverband', 'organisation',
  'organisations', 'stiftung', 'fondation', 'group', 'gruppe', 'allianz', 'alliance', 'union', 'kammer',
  'gesellschaft', 'genossenschaft', 'institut', 'institute', 'office', 'buro', 'bureau', 'zentrum', 'centre',
  'konferenz', 'conference', 'komitee', 'comite', 'forum', 'netzwerk', 'network', 'plattform', 'plateforme',
  // service words shared by unrelated firms
  'consulting', 'conseil', 'conseils', 'communications', 'kommunikation', 'partner', 'partners', 'company',
  'international', 'internationale', 'public', 'affairs', 'geschaftsfuhrer', 'geschaftsfuhrerin', 'president',
  'prasident', 'sekretariat', 'secretariat',
  // linguistic regions are structural, not places: "Fédération romande des
  // consommateurs" and "Fédération romande immobilière" are different bodies
  // and must not join on "romande"
  'romande', 'romand', 'romandie',
  // grammar
  'und', 'der', 'die', 'das', 'den', 'des', 'von', 'fur', 'mit', 'aus', 'pour', 'avec', 'dans', 'les', 'del',
  'della', 'per', 'con',
]);
// A place is a DISQUALIFIER, never an identifier. Leaving place names in the
// key set let "ETH Zürich" match "Zürich Versicherungs-Gesellschaft AG",
// "Wilhelm AG Bern" match "TCS Sektion Bern", and "Tozzo AG Aargau" match "SVP
// Aargau" — all on the city alone, all in a table about who the state pays.
export function keys(x) {
  return new Set(norm(beforeAddress(x)).split(' ')
    .filter((w) => w.length >= 4 && !GENERIC.has(w) && !PLACE.test(w)));
}

// Matching organisation names across registers is where a project like this
// gets people wrong. The first version of this test accepted a single shared
// token and produced six false positives out of eighteen NAMED cases: it paired
// a cantonal trade association with the national one on "Gewerbeverband", a
// climate alliance with a film-industry alliance on "Allianz", Amnesty
// International with a bio-certification body on "International", and the
// national home-care umbrella with the private-provider association on
// "Spitex". Every one of those would have been a false statement about a named
// person. The test below requires the shorter name to be almost entirely
// contained in the longer one, and allows the longer one at most one extra
// distinctive word.
// A PLACE is not noise when it is part of the body's identity. Swiss
// organisation names carry their head office after a comma ("Pro Familia
// Suisse, Berne") and their SCOPE without one ("Hauseigentümerverband
// Zürich" is the cantonal section, not the national body). Treating every city
// as noise merged the two; treating none as noise split a body from itself.
// So: strip the address that follows a comma, then any remaining place name is
// identifying, and a place present on only one side means the two are
// different bodies.
const PLACE = new RegExp('\\b(' + [
  'aargau', 'aargauer', 'aargauisch\\w*', 'appenzell', 'basel', 'basler', 'bern', 'berne', 'berna', 'berner', 'bernisch\\w*',
  'bernois', 'freiburg', 'fribourg', 'fribourgeois', 'freiburger', 'genf', 'geneve', 'ginevra', 'genevois',
  'glarus', 'glarner', 'z(ü|u)richer', 'graub(ü|u)nden', 'b(ü|u)ndner', 'jura', 'jurassi\\w*', 'luzern', 'lucerne', 'luzerner',
  'neuenburg', 'neuch(â|a)tel', 'neuch(â|a)telois', 'nidwalden', 'nidwaldner', 'obwalden', 'obwaldner',
  'schaffhausen', 'schaffhauser', 'schwyz', 'schwyzer', 'solothurn', 'solothurner', 'stgallen', 'st\\.? ?gallen',
  'galler', 'tessin', 'ticino', 'ticinese', 'thurgau', 'thurgauer', 'uri', 'urner', 'waadt', 'vaud', 'vaudois',
  'wallis', 'valais', 'walliser', 'valaisan', 'zug', 'zuger', 'z(ü|u)rich', 'z(ü|u)rcher', 'lausanne', 'lugano',
  'winterthur', 'biel', 'bienne', 'chur', 'sion', 'olten', 'aarau', 'liechtenstein',
].join('|') + ')\\b', 'i');

// Strip a trailing POSTAL ADDRESS, not every comma. "SSC, Swiss Shippers'
// Council" puts the abbreviation first and would otherwise be reduced to
// "SSC", which identifies nothing. A trailing segment counts as an address
// only if it is a bare place name or carries a postcode or a street word.
const ADDRESS_TAIL = /^\s*(\d{4,5}\b|.*\b(strasse|str\.|weg|gasse|platz|route|rue|avenue|chemin|via|piazza|case postale|casella|postfach|c\/o)\b)/i;
function beforeAddress(x) {
  let parts = String(x || '').split(',');
  while (parts.length > 1) {
    const tail = parts[parts.length - 1];
    const bare = norm(tail);
    if (ADDRESS_TAIL.test(tail) || (bare && bare.split(' ').length <= 2 && PLACE.test(bare))) parts.pop();
    else break;
  }
  return parts.join(',');
}
const placesIn = (x) => {
  const out = new Set();
  const words = norm(beforeAddress(x)).split(' ');
  for (const w of words) if (PLACE.test(w)) out.add(w);
  return out;
};

// Words that cannot identify a body on their own. "Auto AG Uri" reduces to
// {auto} once the legal form and the canton are removed, and {auto} matched
// every other organisation with "Auto" in its name.
const WEAK_ALONE = new Set(['auto', 'energie', 'energy', 'medien', 'media', 'sport', 'kultur', 'culture',
  'gesundheit', 'sante', 'wasser', 'digital', 'mobil', 'mobilite', 'natur', 'nature', 'umwelt', 'bildung',
  'jugend', 'familie', 'famille', 'wohnen', 'bauen', 'handel', 'verkehr', 'technik', 'technique', 'wissen',
  'zukunft', 'schweizerinnen', 'burger', 'citoyens', 'suisses']);

export function sameBody(a, b) {
  if (!a || !b) return false;
  if (norm(a) === norm(b)) return true;
  // a place on one side only means two different bodies
  const pa = placesIn(a), pb = placesIn(b);
  if (pa.size !== pb.size || [...pa].some((p) => !pb.has(p))) return false;
  const A = keys(a), B = keys(b);
  if (!A.size || !B.size) return false;
  // a single weak word is not an identity
  if (A.size === 1 && WEAK_ALONE.has([...A][0])) return false;
  if (B.size === 1 && WEAK_ALONE.has([...B][0])) return false;
  const [short, long] = A.size <= B.size ? [A, B] : [B, A];
  const shared = [...short].filter((w) => long.has(w));
  if (!shared.length) return false;
  if (shared.length / short.size < 0.6) return false;
  const extras = long.size - shared.length;
  // A name that reduces to ONE distinctive word is the dangerous case: it is
  // trivially "contained" in any longer name sharing that word. "Pro Familia
  // Schweiz" reduces to {familia} and matched "bio-familia AG Nahrungsmittel";
  // "Swiss Institute for Global Affairs" reduces to {global} and matched
  // "Global IT AG". So a single-token match needs the longer name to add
  // nothing distinctive, or to literally contain the shorter one.
  if (short.size === 1 && extras > 0) {
    const [na, nb] = [norm(beforeAddress(a)), norm(beforeAddress(b))];
    const [sh, lo] = na.length <= nb.length ? [na, nb] : [nb, na];
    return lo.startsWith(sh) || lo.includes(` ${sh} `) || lo.endsWith(` ${sh}`);
  }
  return extras <= 1;
}
