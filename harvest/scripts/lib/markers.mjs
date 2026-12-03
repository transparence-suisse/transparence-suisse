// Strong organisation markers shared by the supplier filter (procurement_privacy.mjs) and the
// simap authority scrub (person_authority.mjs). STRICT POSITIVE policy: a name is published only
// when it carries one of these markers; the person test never lifts a name without a marker.
// No dependency on fetch_simap.mjs.
import { veto } from './person_names.mjs';

const L = '(?<![\\p{L}\\d])';
const R = '(?![\\p{L}\\d])';
const rx = (src, flags = 'u') => new RegExp(src, flags);

// ---- strong markers (a hit keeps the segment)
// case-sensitive short legal forms
export const FOREIGN_SHORT = rx(`${L}(?:AS|ASA|AB|L\\.P\\.|Sh\\.\\s?A\\.|B\\.\\s?V\\.|Oy|Oyj|A/S|ApS|NV|BV|B\\.V\\.|SpA|S\\.p\\.A\\.|S\\.r\\.l\\.|SRL|Srl|SAS|SARL|SASU|SA|S\\.A\\.|S\\.A\\.S\\.|SL|S\\.L\\.|SLU|Lda|Ltda|Kft|Zrt|Nyrt|Bhd|Pvt|Pty|KK|K\\.K\\.|AG|GmbH|mbH|GesmbH|GmbH & Co\\.|Ltd|Inc|Corp|LLC|LP|LLP|PLC|plc|Plc|SE|s\\.r\\.o\\.|s\\.r\\.o|a\\.s\\.|d\\.o\\.o\\.|doo|sp\\. ?z ?o\\. ?o\\.|Sp\\. ?z ?o\\. ?o\\.|S\\.à r\\.l\\.|Sàrl|Sagl|SAGL|EURL|SNC|SCA|SCS|Co\\.|Co|Cie|& Cie|& Co)${R}`);
const FOREIGN_SHORT_CI = rx(`${L}(?:sàrl|sarl|sagl|gmbh|ag|sa|s\\.?p\\.?a\\.?|ltd\\.?|inc\\.?|corp\\.?|limited|incorporated|corporation|gesmbh|handelsgesmbh|aktiengesellschaft|kommanditgesellschaft auf aktien)${R}`, 'iu');
const SUFFIX_AB = /\sab$/i;
const PT_PREFIX = /^(?:PT|CV|PJSC|OJSC|JSC|OOO|ZAO)\s/;
const JV = rx(`${L}(?:ARGE|Arbeitsgemeinschaft|[\\p{L}]*gemeinschaft|Consorzio|Consortium|Konsortium|Consorcio|Groupement|Raggruppamento|Joint[ -]?Venture|Gruppo)${R}`, 'iu');
const JV_CS = rx(`${L}(?:JV|IG|Ig|INGE|InGe|ATG)${R}`);
// Named institutions and companies without a legal-form word. Each entry is a distinctive name,
// matched on word boundaries. Only clearly organisations belong here, never a person.
const KNOWN_ORG_NAMES = [
  'Paul Scherrer', 'Max[- ]Planck', 'Fraunhofer', 'Helmholtz', 'Leibniz', 'Konrad[- ]Adenauer', 'Friedrich[- ]Ebert', 'Hanns[- ]Seidel',
  'Heinrich[- ]B[öo]ll', 'Rosa[- ]Luxemburg', 'Henry L\\. Stimson', 'Paul Klee', 'Albert Einstein', 'Pierre Fabre', 'Jean Monnet', 'Pestalozzi',
  'Henri Dunant', 'Swisscontact', 'SolidarMed', 'Terre des hommes', 'Pro Helvetia', 'Pro Natura', 'Pro Juventute', 'Pro Senectute', 'Oxfam',
  'Médecins', 'Ärzte ohne Grenzen', 'Greenpeace', 'Amnesty', 'WWF', 'Alpiq', 'Axpo', 'Swisscom', 'Siemens', 'Rheinmetall', 'Airbus', 'Thales',
  'Raytheon', 'Lockheed', 'Boeing', 'Saab', 'Elbit', 'Kongsberg', 'Rafael Advanced',
  // WP32: organisations that the strict marker rule would otherwise withhold (public-benefit bodies,
  // research institutes, utilities, international organisations and firms known by a trade name)
  'Energie Wasser Bern', 'Energie Service Biel', 'Services industriels de Gen[èe]ve', 'IWB Industrielle Werke Basel', 'Cegelec', 'SPIE CityNetworks',
  'T-Systems International', 'TenCate Advanced Armour', 'Smiths Detection', 'European Dynamics', 'Lufthansa Industry Solutions', 'Skyguide',
  'Electrosuisse', 'Eiffage Energie', 'Amazon Web Service', 'Swiss TPH', 'Schweiz(?:erisches|\\.) Tropen- und Public Health', 'Swiss Tropical and Public Health',
  'Swiss School of Public Health', 'Nationales Pferdezentrum', 'Save The Children', 'National Democratic Institute', 'Winrock International',
  'Schweizerische Fl[üu]chtlingshilfe', 'EspaceSuisse', 'HEKS', 'Hilfswerk der Evangelisch', 'Verkehrshaus der Schweiz', 'Land Equity International',
  'Cleantech Agentur Schweiz', 'Energie-Agentur der Wirtschaft', 'Berner Rechtsberatungsstelle', 'IHE[- ]Europe', 'ACTED', 'Wasser-Agenda 21',
  'Macedonian Center for International Cooperation', 'SUPSI', 'Istituto Dalle Molle', 'Forschungsinstitut für biologischen Landbau', 'FiBL',
  'Royal Australasian College of Surgeons', 'Aero-Club der Schweiz', 'Eidg\\. Hochschulinstitut', 'Union Européenne de Radio', 'Action Aid',
  'Centro Svizzero', 'Lungenliga', 'SUCHT SCHWEIZ', 'SWITCH', 'Nutztiergesundheit Schweiz', '7amleh', 'CENTRE DE POLITIQUE DE SECURITE',
  'Touring Club Schweiz', 'Allianz Adipositas', 'Aids-Hilfe Schweiz', 'Geneva Centre for Security', 'Ente Ospedaliero', 'Physikalisch-Meteorologisches Observatorium',
  'swenex', 'Stockholm International Peace Research', 'HEV Schweiz', 'SUVA', 'Geothermie-Schweiz', 'AGRIDEA', 'International Crisis Group', 'Fosumos',
  'MIRION Technologies', 'L3HARRIS', 'GENTEX EUROPE', 'WesCom Signal and Rescue', 'Community Partners International', 'Keller Swiss Group', 'MODON Group',
  'Ultra ProLogic', 'Centro de Ciencia y Tecnolog', 'TREE AID', 'Center for Mental Health', 'IMM Istituto Meccanica', 'SAKO OY', 'Stauffer Schienen',
  'Brandweerinformatiecentrum', 'Guichet d\'Economie Locale', 'Nationales Testinstitut für Cybersicherheit',
];
const KNOWN_ORG = new RegExp(`(?<![\\p{L}\\d])(?:${KNOWN_ORG_NAMES.join('|')})(?![\\p{L}\\d])`, 'iu');
const BODY_STRONG = rx(`${L}(?:Universit[\\p{L}]*|University|Hochschule|Fachhochschule|EPFL|Polytechni[\\p{L}]*|Academy|Akademie|Académie|Accademia|[\\p{L}-]*spital|Hospital|Hôpital|Ospedale|Klinik|Clinique|Policlinique|Verband|Vereinigung|Hilfswerk|Verein|[\\p{L}-]*verein|Association|Associazione|Asociación|Fédération|Federazione|Federation|Stiftung|[\\p{L}-]*stiftung|Foundation|Fondation|Fondazione|Fundación|Fonds|Fund|Society|Société|Società|Gesellschaft|Genossenschaft|Coopérative|Cooperativa|Cooperative|Company|Compagnie|Compagnia|Companhia|Compañía|[\\p{L}-]*verband|Charity|Trust|NGO|Rotes Kreuz|Red Cross|Croix-Rouge|Caritas|Helvetas|HELVETAS|Intercooperation|Unicef|UNICEF|UNDP|UNHCR|OSCE|OECD|OCDE|NATO|WHO|WTO|UN|UNO|IKRK|ICRC|CICR|Bund|Bundes[\\p{L}]*|Eidgenöss[\\p{L}]*|Confédération|Confederazione|Kanton[\\p{L}]*|Canton|Cantone|Gemeinde|Commune|Comune|Stadt|Ville|Città|Etat|État|Staat|Stato|State|Republic|República|République|Repubblica|Republik|Kingdom|Königreich|Royaume|Government|Gouvernement|Governo|Regierung|Ministry|Ministère|Ministerium|Ministerio|Ministero|Embassy|Botschaft|Ambassade|Ambasciata|Consulate|Armed Forces|Army|Air Force|Navy|Marines?|USMC|USN|USAF|FMS|Foreign Military Sales|Military|Militär[\\p{L}]*|Defence|Defense|Verteidigung|Armée|Armee|Esercito|Police|Polizei|Polizia|Zoll|Douane|Dogana|Patriziato|Bürgergemeinde|Azienda|Aziende|Régie|Radiotelevisione|Rundfunk|SRG|RTS|RSI|SSR|Post|SBB|CFF|FFS|BLS|Banque|Bank|[\\p{L}-]*bank|Banca|Versicherung[\\p{L}]*|Assurance[s]?|Assicurazion[ei]|Verkehrsbetriebe|Transports?|Gesundheits[\\p{L}]*|Kommission|Commission|Commissione|Organisation|Organization|Organisme|Organizzazione)${R}`, 'iu');
// public-sector suffix words inside compounds: Betreibungsamt, Generalzolldirektion, Hochbauamt
const BODY_SUFFIX = /(?:[\p{L}]{3,}(?:amt|direktion|departement|verwaltung|behörde|inspektorat|gericht|spital|kanzlei)|(?:Elektrizitäts|Wasser|Kraft|Gas|Stadt|Elektro|Fernheiz)werke?)(?![\p{L}])/iu;
const BODY_PREFIX = /^(?:ETH|Amt|Bundesamt|Département|Departement|Dipartimento|Department|Direction|Dienststelle|Service|Servizio|Office|Ufficio|Kant\.|Kantonal[\p{L}]*)\b/iu;
// soft body words: the name may be an organisation, but also "Institut Dr. X"; person test applies
const BODY_SOFT = /(?<![\p{L}\d])(?:Schule|School|College|Collège|Institut[\p{L}]*|Institute|Istituto|Zentrum|Center|Centre|Centro|Zoo[\p{L}]*|Museum|Musée|Museo|Bibliothek|Library|Théâtre|Theater|Orchester|Orchestre|Netzwerk|Network|Forschung[\p{L}]*|Observator[\p{L}]*|Forum|Kompetenzzentrum|Labor|Laboratoire|Laboratorio|Observatoire|Observatory|Council|Rat|Konferenz|Conférence|Conference|Alliance|Allianz|Plattform|Platform)(?![\p{L}\d])/iu;


export const hasLegalForm = (seg) => FOREIGN_SHORT.test(seg) || FOREIGN_SHORT_CI.test(seg) || SUFFIX_AB.test(seg) || PT_PREFIX.test(seg);
export const isJointVenture = (seg) => JV.test(seg) || JV_CS.test(seg);
export const isKnownOrg = (seg) => KNOWN_ORG.test(seg);

// Strong marker: legal form (domestic or foreign), joint venture / consortium, public body, armed
// force, association, foundation, NGO, university, hospital, bank, insurer and the like.
// A partnership or sole-trader word vetoes the marker.
export function hasMarker(seg) {
  if (veto(seg)) return false;
  return hasLegalForm(seg) || isJointVenture(seg) || KNOWN_ORG.test(seg) || BODY_STRONG.test(seg) || BODY_SUFFIX.test(seg) || BODY_PREFIX.test(seg);
}

// After the LAST legal-form token anything that follows is a contact or a branch ("Securitas AG
// Hans Muster", "3G architetti SA M.M."): it is dropped, except a short parenthetical acronym
// "(SBB)". A legal form at the very start of the name ("AG für Abwasser X") is part of the name.
const CUT_TOKEN = new RegExp(`${FOREIGN_SHORT.source}|${FOREIGN_SHORT_CI.source}|${L}(?:KGaA|KG|e\\.\\s?V\\.|eG)${R}`, 'giu');
export function cutAfterLegalForm(name) {
  const s = String(name || '').trim();
  let end = -1;
  CUT_TOKEN.lastIndex = 0;
  for (let m; (m = CUT_TOKEN.exec(s));) {
    if (m[0] === '') { CUT_TOKEN.lastIndex++; continue; }
    let e = m.index + m[0].length;
    if (s[e] === '.') e++;
    if (m.index > 0 && s[e] !== '-') end = e;
  }
  if (end < 0) return s;
  const tail = s.slice(end);
  if (!tail.trim()) return s;
  const par = /^\s*(\([^()]{1,12}\))(?=\s|$)/u.exec(tail);
  return (s.slice(0, end) + (par ? ` ${par[1]}` : '')).trim();
}

// "Stiftung X Herr Dr. Y": a salutation or title after the name starts a contact.
const SALUTATION = /(?<=\S)\s+(?:Herr(?:n)?|Frau|Hr\.|Fr\.|Mr\.?|Mrs\.?|Ms\.?|Mme\.?|Mlle\.?|Monsieur|Madame|Signor[a]?|Sig\.|Sig\.ra|Dr\.|Prof\.|Dipl\.)(?=\s|$).*$/u;
export const cutSalutation = (s) => String(s || '').replace(SALUTATION, '').trim();
