# The Influence Graph Observatory — composing what already exists

**The creative insight:** every institution has built *nouns* — databases of
ties (Lobbywatch), votes (parlament.ch), companies (Zefix/SHAB), promises
(smartvote), laws & consultations (Fedlex), money (EFK). Nobody has built the
*verbs* — the joins between them. And the join keys **already exist and are
maintained by others**: Switzerland has accidentally built a distributed
knowledge graph of political influence that has never been queried as one.

## The three spines (all maintained by someone else)

| Spine | Key | Maintainer |
|---|---|---|
| **People** | Wikidata: parliament ID (P1307) ↔ lobbywatch.ch ID (P8474) ↔ smartvote profiles; eCH-0294 recommends Wikidata IDs for political actors | Wikimedia community + standard |
| **Organizations** | UID/CHE numbers: Zefix REST API + LINDAS linked data + daily SHAB mutations ↔ Lobbywatch orgs ↔ EFK donors ↔ consultation submitters | Federal registry (EHRA) |
| **Legislation** | Fedlex persistent URIs + SPARQL: bill ↔ consultation procedure ↔ votes ↔ final law | Federal Chancellery |

## The five edges (each = a finding type; each mostly composed, not built)

1. **ties ↔ votes** — BUILT and hardened (party-matched, dossier-clustered,
   Bonferroni). Our proven core.
2. **promises ↔ votes** — smartvote answers are *public pre-election
   commitments* (4,000+ candidates, ~70% coverage); compare to actual roll-calls
   → a "word-vs-deed index". Powers electoral accountability. (Check smartvote
   data terms; research-collaboration model exists.)
3. **ties ↔ committees** — automate the Uni Basel mechanism (interest groups
   target new MPs on key committees). Data already in hand; the field
   (OpenSecrets, academia) says committee level is where signal lives.
4. **SHAB mutations ↔ declared mandates** — daily Zefix/SHAB diff of board
   changes involving the 246 MPs vs the parliamentary register + Lobbywatch DB
   → an **undeclared-mandate lead detector**. This automates candidate
   generation for Lobbywatch's manual crown-jewel work. NOTE the defamation
   calculus flips here: "voted with their paycheck" is inferential and risky;
   "the SHAB lists MP X on board Y since March; the register doesn't" is
   binary, factual, verifiable — the safest and most direct
   "forcing transparency" lever we have. Output = *private leads for human
   verification* (shared with Lobbywatch), never auto-published accusations.
5. **consultation positions ↔ votes** — organizations state positions in
   writing in Vernehmlassungen (Fedlex; demokratis.ch structures some); do MPs
   tied to those orgs vote the org's way? Documented intent → outcome. Most
   novel, hardest (PDF extraction — our LLM enrichment loop is the right tool).
   Check demokratis.ch before building.

## The distribution model: reciprocity, not competition

Every institution gets something it lacks; we get standing and channels:

- **Lobbywatch** ← the lead detector (edge 4) + the statistical layer. They gave
  a free data export; we give automated lead generation.
- **SRF Data** ← pre-hardened, reproducible story leads (they already publish
  open methods on GitHub — same culture).
- **Academia** ← versioned datasets + preregistered replications (Gesundheit
  lead on next session's votes is the first).
- **TI Schweiz** ← evidence for policy asks.
- **Wikidata** ← we backfill missing P8474/P1307 links (commons contribution).

## Build order (effort-ranked)

1. **Now:** adopt Wikidata IDs as the canonical person spine; committee-level
   finding types (edge 3) — data in hand.
2. **Next:** edge 4 MVP — SHAB/Zefix monitor for MP names on board mutations,
   LLM-assisted name matching (homonym risk → birthdate/canton validation +
   human verification), diff vs declarations, leads list.
3. **Then:** edge 2 (smartvote terms permitting), edge 5 (consultation NLP).

## Why this serves the mission better than anything standalone

The mission is *forcing transparency*. Edge 4 forces it literally (declare or
be flagged — factual, safe, enforcement-grade). Edge 2 forces it electorally
(word vs deed, at election time). Edge 5 exposes the influence pathway in the
actors' own written words. All of it rides on data other institutions are
already paying to maintain — our cost is joins, statistics, and honesty, which
is exactly the layer we've proven we can build.
