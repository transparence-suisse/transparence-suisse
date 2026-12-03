"""Per-entity / per-name "card" payloads served to the UI.

Single pass over the graph per payload (no nested store scans). Every figure here is descriptive
and source-backed — never an implication of wrongdoing, conflict or coordination (ADR 0002).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sl_analytics.sector import classify_sector
from sl_reconciliation import InMemoryGraphStore
from sl_schema import MANDATE_PREDICATES, Lang, NodeType, Predicate

from sl_api.graphutil import is_substantive_org, person_party_map
from sl_api.graphutil import node_name as _name
from sl_api.loaders import load_photos, load_voting
from sl_api.narrative import CANTON_ABBR, parse_birth_year

# --- helpers ---------------------------------------------------------------

def _person_mandate_sectors(store: InMemoryGraphStore, entity: Any) -> set[str]:
    """Sectors of the organisations a person holds a mandate in (for the alignment cross-check)."""
    out: set[str] = set()
    for e in store.edges_for(entity.id):
        if e.predicate in MANDATE_PREDICATES and e.subject_id == entity.id:
            o = store.get_node(e.object_id)
            if o and is_substantive_org(o.type):
                sec = classify_sector(o.canonical_name.preferred(Lang.DE) or "")
                if sec:
                    out.add(sec.value)
    return out


# --- profile enrichment ----------------------------------------------------

def photo_for(entity: Any) -> dict[str, str] | None:
    """Openly-licensed portrait for a person entity, with attribution, or None."""
    if entity.anchor_scheme != "parliament/PersonNumber":
        return None
    rec = load_photos().get(entity.anchor_id or "")
    if not rec:
        return None
    return {
        "url": rec["photo_url"],
        "source": rec.get("source", ""),
        "credit": rec.get("wikidata", ""),
    }


# --- public references -----------------------------------------------------

def references_for(entity: Any) -> list[dict[str, str]]:
    """Stable, openly-attestable references for an entity — derived deterministically from its
    anchor + the photo side-car, so no new ingestion is needed. SwissLobby's stance forbids news
    scraping (fragile, ToS-y, and editorialises a structural tool); these are the official
    register pages where a reader can verify the entity for themselves.

    Returns an ordered list of ``{label, url, kind}`` items. Kinds:
        ``register``  — the federal UID detail page (orgs).
        ``parliament`` — the parliament biography card (MPs).
        ``wikidata``  — the Wikidata Q-page (when a portrait record gave us one).
        ``commons``   — the Wikimedia Commons file (the photo's source page).
    """
    refs: list[dict[str, str]] = []
    anchor_scheme = getattr(entity, "anchor_scheme", None)
    anchor_id = getattr(entity, "anchor_id", None) or ""

    if anchor_scheme == "parliament/PersonNumber" and anchor_id:
        refs.append({
            "label": "Parliament biography",
            # Parlament.ch's councillor card. Stable URL for the German-language site.
            "url": f"https://www.parlament.ch/de/ratsmitglieder/ratsmitglied?CouncillorId={anchor_id}",
            "kind": "parliament",
        })
        rec = load_photos().get(anchor_id)
        if rec:
            if rec.get("wikidata"):
                refs.append({
                    "label": "Wikidata entity",
                    "url": rec["wikidata"],
                    "kind": "wikidata",
                })
            # Derive the Commons file page from the portrait URL: ``Special:FilePath/<name>`` → the
            # canonical ``/wiki/File:<name>`` page that carries authorship + licence metadata.
            photo_url = rec.get("photo_url") or ""
            marker = "/wiki/Special:FilePath/"
            if marker in photo_url:
                filename = photo_url.split(marker, 1)[1]
                refs.append({
                    "label": "Wikimedia Commons",
                    "url": f"https://commons.wikimedia.org/wiki/File:{filename}",
                    "kind": "commons",
                })
    elif anchor_scheme == "zefix/UID" and anchor_id:
        refs.append({
            "label": "Federal UID register",
            # The federal UID register detail page — same source the resolver anchored against.
            "url": f"https://www.uid.admin.ch/Detail.aspx?uid_id={anchor_id}",
            "kind": "register",
        })
        refs.append({
            "label": "Zefix commercial register",
            "url": f"https://www.zefix.ch/de/search/entity/list?name=&uid={anchor_id}",
            "kind": "register",
        })
    return refs


def entity_facts(store: InMemoryGraphStore, entity: Any) -> dict[str, Any]:
    """Type-specific 'key facts' shown at the top of a profile. Only includes what's known."""
    nid = entity.id
    edges = list(store.edges_for(nid))
    facts: dict[str, Any] = {}

    if entity.type is NodeType.PERSON:
        party = person_party_map(store).get(nid)
        attrs = entity.attributes or {}
        canton = attrs.get("canton")
        council = None
        entered: int | None = None
        for e in edges:
            if e.predicate is Predicate.MEMBER_OF and e.subject_id == nid:
                obj = store.get_node(e.object_id)
                if obj and obj.type is NodeType.COUNCIL:
                    vf = e.temporal.validity.valid_from
                    yr = int(str(vf)[:4]) if vf else None
                    if e.temporal.validity.valid_to is None:
                        council = obj.canonical_name.preferred(Lang.DE)
                    if yr is not None and (entered is None or yr < entered):
                        entered = yr
        mandates = sum(
            1
            for e in edges
            if e.subject_id == nid
            and e.predicate in MANDATE_PREDICATES
            and (o := store.get_node(e.object_id))
            and is_substantive_org(o.type)
        )
        committees = sum(
            1
            for e in edges
            if e.subject_id == nid
            and (o := store.get_node(e.object_id))
            and o.type is NodeType.COMMITTEE
        )
        birth_city = attrs.get("birth_place_city")
        birth_canton = attrs.get("birth_place_canton")
        birth_place = ", ".join(p for p in (birth_city, birth_canton) if p) or None
        facts = {
            "party": party,
            "canton": canton,
            "canton_abbr": CANTON_ABBR.get(canton or "", canton),
            "occupation": attrs.get("occupation"),
            "employer": attrs.get("employer"),
            "gender": attrs.get("gender"),
            "birth_year": parse_birth_year(attrs.get("date_of_birth")),
            "birth_place": birth_place,
            "citizenship": attrs.get("citizenship"),
            "native_language": attrs.get("native_language"),
            "council": council,
            "entered": entered,
            "tenure_years": (datetime.now(UTC).year - entered) if entered else None,
            "mandates": mandates,
            "committees": committees,
        }

    elif is_substantive_org(entity.type):
        members = {
            e.subject_id
            for e in edges
            if e.predicate in MANDATE_PREDICATES
            and (s := store.get_node(e.subject_id))
            and s.type is NodeType.PERSON
        }
        pmap = person_party_map(store)
        parties_counter = Counter(pmap[m] for m in members if m in pmap)
        parties = sorted(parties_counter)
        sec = classify_sector(entity.canonical_name.preferred(Lang.DE) or "")
        facts = {
            "sector": sec.value if sec else None,
            "uid": entity.anchor_id if entity.anchor_scheme == "zefix/UID" else None,
            "members": len(members),
            "parties_spanned": len(parties),
            "parties": parties,
            "parties_breakdown": [
                {"party": p, "count": c} for p, c in parties_counter.most_common()
            ],
        }

    elif entity.type in (NodeType.PARTY, NodeType.PARLIAMENTARY_GROUP):
        members = [
            e.subject_id
            for e in edges
            if e.predicate is Predicate.MEMBER_OF
            and (s := store.get_node(e.subject_id))
            and s.type is NodeType.PERSON
        ]
        cantons: dict[str, int] = {}
        for m in members:
            mn = store.get_node(m)
            c = (mn.attributes or {}).get("canton") if mn else None
            if c:
                cantons[c] = cantons.get(c, 0) + 1
        facts = {
            "members": len(set(members)),
            "cantons_represented": len(cantons),
            "top_cantons": [c for c, _ in sorted(cantons.items(), key=lambda kv: -kv[1])[:5]],
        }

    elif entity.type is NodeType.COMMITTEE:
        members_set = {
            e.subject_id
            for e in edges
            if (s := store.get_node(e.subject_id)) and s.type is NodeType.PERSON
        }
        cm_sectors: Counter[str] = Counter()
        cm_orgs: Counter[tuple[str, str]] = Counter()
        for mid in members_set:
            for e in store.edges_for(mid):
                if e.predicate not in MANDATE_PREDICATES or e.subject_id != mid:
                    continue
                o = store.get_node(e.object_id)
                if not o or not is_substantive_org(o.type):
                    continue
                nm = o.canonical_name.preferred(Lang.DE) or "?"
                cm_orgs[(str(e.object_id), nm)] += 1
                sec = classify_sector(nm)
                if sec:
                    cm_sectors[sec.value] += 1
        facts = {
            "members": len(members_set),
            "committee_top_sectors": [
                {"sector": s, "count": c} for s, c in cm_sectors.most_common(8)
            ],
            "committee_top_orgs": [
                {"id": oid, "name": nm, "count": c}
                for (oid, nm), c in cm_orgs.most_common(8)
            ],
        }

    elif entity.type is NodeType.COUNCIL:
        sitting = {
            e.subject_id
            for e in edges
            if e.predicate is Predicate.MEMBER_OF
            and e.temporal.validity.valid_to is None
            and (s := store.get_node(e.subject_id))
            and s.type is NodeType.PERSON
        }
        facts = {"members": len(sitting)}

    return {k: v for k, v in facts.items() if v not in (None, "", [], 0)}


# --- per-name summaries ----------------------------------------------------

def sector_summary(store: InMemoryGraphStore, name: str) -> dict[str, Any]:
    """The orgs in a sector and how many members hold a mandate there (a count, no ranking of persons)."""
    target = name.lower().strip()
    org_sector: dict[Any, str] = {}
    for n in store.nodes.values():
        if is_substantive_org(n.type):
            sec = classify_sector(n.canonical_name.preferred(Lang.DE) or "")
            if sec:
                org_sector[n.id] = sec.value

    org_members: dict[Any, set[Any]] = defaultdict(set)
    mp_orgs: dict[Any, set[Any]] = defaultdict(set)
    for e in store.edges.values():
        if e.predicate not in MANDATE_PREDICATES:
            continue
        if org_sector.get(e.object_id) != target:
            continue
        subj = store.get_node(e.subject_id)
        if subj and subj.type is NodeType.PERSON:
            org_members[e.object_id].add(e.subject_id)
            mp_orgs[e.subject_id].add(e.object_id)

    pmap = person_party_map(store)
    orgs = sorted(
        ({"id": str(oid), "name": _name(store, oid), "members": len(ms)}
         for oid, ms in org_members.items()),
        key=lambda o: -o["members"],
    )
    return {
        "sector": target,
        "n_orgs": len(org_members),
        "n_members": len(mp_orgs),
        "orgs": orgs[:30],
    }


def sectors_index(store: InMemoryGraphStore) -> dict[str, Any]:
    """Every classified sector with org count + members reached (for the /sectors landing page)."""
    org_sector: dict[Any, str] = {}
    sector_orgs: Counter[str] = Counter()
    for n in store.nodes.values():
        if is_substantive_org(n.type):
            sec = classify_sector(n.canonical_name.preferred(Lang.DE) or "")
            if sec:
                org_sector[n.id] = sec.value
                sector_orgs[sec.value] += 1
    sector_members: dict[str, set[Any]] = defaultdict(set)
    for e in store.edges.values():
        if e.predicate in MANDATE_PREDICATES:
            s = org_sector.get(e.object_id)
            if s:
                subj = store.get_node(e.subject_id)
                if subj and subj.type is NodeType.PERSON:
                    sector_members[s].add(e.subject_id)
    rows = sorted(
        (
            {"sector": k, "orgs": sector_orgs[k], "members": len(sector_members.get(k, set()))}
            for k in sector_orgs
        ),
        key=lambda r: -r["members"],
    )
    return {"sectors": rows}


def _party_cohesion(name: str) -> float | None:
    for c in load_voting().get("party_cohesion", []):
        if c.get("party") == name:
            return c.get("cohesion")
    return None


def party_summary(store: InMemoryGraphStore, name: str) -> dict[str, Any] | None:
    """At-a-glance party view: members (with photos), demographics, mandate sectors, cohesion."""
    pmap = person_party_map(store)
    members = [
        n for n in store.nodes.values()
        if n.type is NodeType.PERSON and pmap.get(n.id) == name
    ]
    if not members:
        return None
    photos = load_photos()
    year = datetime.now(UTC).year
    ages: list[int] = []
    gen: Counter[str] = Counter()
    cantons: Counter[str] = Counter()
    sectors: Counter[str] = Counter()
    member_rows: list[dict[str, Any]] = []
    for m in members:
        attrs = m.attributes or {}
        by = parse_birth_year(attrs.get("date_of_birth"))
        if by:
            ages.append(year - by)
        if attrs.get("gender"):
            gen[attrs["gender"]] += 1
        if attrs.get("canton"):
            cantons[attrs["canton"]] += 1
        for e in store.edges_for(m.id):
            if e.predicate in MANDATE_PREDICATES and e.subject_id == m.id:
                o = store.get_node(e.object_id)
                if o and is_substantive_org(o.type):
                    sec = classify_sector(o.canonical_name.preferred(Lang.DE) or "")
                    if sec:
                        sectors[sec.value] += 1
        member_rows.append({
            "id": str(m.id),
            "name": m.canonical_name.preferred(Lang.DE),
            "canton": attrs.get("canton"),
            "birth_year": by,
            "occupation": attrs.get("occupation"),
            "photo_url": (photos.get(m.anchor_id or "") or {}).get("photo_url"),
        })
    member_rows.sort(key=lambda r: (r["name"] or ""))
    median_age = sorted(ages)[len(ages) // 2] if ages else None
    return {
        "party": name,
        "n_members": len(members),
        "median_age": median_age,
        "gender": dict(gen),
        "cantons": [{"canton": c, "count": n} for c, n in cantons.most_common()],
        "top_sectors": [{"sector": s, "count": n} for s, n in sectors.most_common(10)],
        "cohesion": _party_cohesion(name),
        "members": member_rows,
    }


def canton_summary(store: InMemoryGraphStore, name: str) -> dict[str, Any] | None:
    """At-a-glance canton view: its delegation, party makeup, mandate sectors."""
    pmap = person_party_map(store)
    members = [
        n for n in store.nodes.values()
        if n.type is NodeType.PERSON and (n.attributes or {}).get("canton") == name
    ]
    if not members:
        return None
    photos = load_photos()
    year = datetime.now(UTC).year
    parties: Counter[str] = Counter()
    sectors: Counter[str] = Counter()
    gen: Counter[str] = Counter()
    ages: list[int] = []
    member_rows: list[dict[str, Any]] = []
    for m in members:
        attrs = m.attributes or {}
        if pmap.get(m.id):
            parties[pmap[m.id]] += 1
        if attrs.get("gender"):
            gen[attrs["gender"]] += 1
        by = parse_birth_year(attrs.get("date_of_birth"))
        if by:
            ages.append(year - by)
        for e in store.edges_for(m.id):
            if e.predicate in MANDATE_PREDICATES and e.subject_id == m.id:
                o = store.get_node(e.object_id)
                if o and is_substantive_org(o.type):
                    sec = classify_sector(o.canonical_name.preferred(Lang.DE) or "")
                    if sec:
                        sectors[sec.value] += 1
        member_rows.append({
            "id": str(m.id),
            "name": m.canonical_name.preferred(Lang.DE),
            "party": pmap.get(m.id, ""),
            "birth_year": by,
            "occupation": attrs.get("occupation"),
            "photo_url": (photos.get(m.anchor_id or "") or {}).get("photo_url"),
        })
    member_rows.sort(key=lambda r: r["name"] or "")
    return {
        "canton": name,
        "n_members": len(members),
        "median_age": sorted(ages)[len(ages) // 2] if ages else None,
        "gender": dict(gen),
        "parties": [{"party": p, "count": c} for p, c in parties.most_common()],
        "top_sectors": [{"sector": s, "count": c} for s, c in sectors.most_common(10)],
        "members": member_rows,
    }


# --- per-MP relations ------------------------------------------------------

def compare_members(
    store: InMemoryGraphStore, a_id: str, b_id: str
) -> dict[str, Any] | None:
    """Two MPs side-by-side: their shared mandates, committees, mandate sectors and topics."""
    try:
        a = store.get_node(UUID(a_id))
        b = store.get_node(UUID(b_id))
    except (ValueError, KeyError):
        return None
    if not a or not b or a.type is not NodeType.PERSON or b.type is not NodeType.PERSON:
        return None

    def mandate_orgs(p: Any) -> dict[Any, Any]:
        out: dict[Any, Any] = {}
        for e in store.edges_for(p.id):
            if e.predicate in MANDATE_PREDICATES and e.subject_id == p.id:
                o = store.get_node(e.object_id)
                if o and is_substantive_org(o.type):
                    out[e.object_id] = o
        return out

    def committees(p: Any) -> dict[Any, Any]:
        out: dict[Any, Any] = {}
        for e in store.edges_for(p.id):
            if e.subject_id != p.id:
                continue
            o = store.get_node(e.object_id)
            if o and o.type is NodeType.COMMITTEE:
                out[e.object_id] = o
        return out

    am, bm = mandate_orgs(a), mandate_orgs(b)
    shared_mandates = [
        {"id": str(oid), "name": o.canonical_name.preferred(Lang.DE)}
        for oid, o in am.items()
        if oid in bm
    ]
    ac, bc = committees(a), committees(b)
    shared_committees = [
        {"id": str(oid), "name": o.canonical_name.preferred(Lang.DE)}
        for oid, o in ac.items()
        if oid in bc
    ]
    shared_sectors = sorted(_person_mandate_sectors(store, a) & _person_mandate_sectors(store, b))
    pmap = person_party_map(store)
    photos = load_photos()

    def info(p: Any) -> dict[str, Any]:
        attrs = p.attributes or {}
        return {
            "id": str(p.id),
            "name": p.canonical_name.preferred(Lang.DE),
            "party": pmap.get(p.id, ""),
            "canton": attrs.get("canton"),
            "photo_url": (photos.get(p.anchor_id or "") or {}).get("photo_url"),
        }

    return {
        "a": info(a),
        "b": info(b),
        "shared_mandates": shared_mandates,
        "shared_committees": shared_committees,
        "shared_sectors": shared_sectors,
    }


# --- directory -------------------------------------------------------------

def directory_rows(store: InMemoryGraphStore) -> list[dict[str, Any]]:
    """Flat, enriched list of every entity for the browsable, filterable/sortable directory."""
    pmap = person_party_map(store)
    degree: dict[UUID, int] = {}
    mandate_in: dict[UUID, int] = {}  # members reaching an org/committee
    mandate_out: dict[UUID, int] = {}  # mandates a person holds
    for e in store.edges.values():
        degree[e.subject_id] = degree.get(e.subject_id, 0) + 1
        degree[e.object_id] = degree.get(e.object_id, 0) + 1
        if e.predicate in MANDATE_PREDICATES:
            mandate_out[e.subject_id] = mandate_out.get(e.subject_id, 0) + 1
            mandate_in[e.object_id] = mandate_in.get(e.object_id, 0) + 1

    photos = load_photos()
    rows: list[dict[str, Any]] = []
    for nid, n in store.nodes.items():
        is_person = n.type is NodeType.PERSON
        # "weight" = the natural size for this type: mandates held (person) or members reached.
        weight = mandate_out.get(nid, 0) if is_person else mandate_in.get(nid, 0)
        photo = (
            photos.get(n.anchor_id or "", {}).get("photo_url")
            if is_person and n.anchor_scheme == "parliament/PersonNumber"
            else None
        )
        rows.append(
            {
                "id": str(nid),
                "type": n.type.value,
                "name": n.canonical_name.preferred(Lang.DE),
                "labels": sorted(lbl.value for lbl in n.labels),
                "anchor": f"{n.anchor_scheme}={n.anchor_id}" if n.anchor_scheme else None,
                "confidence": n.confidence,
                "party": pmap.get(nid) if is_person else None,
                "canton": (n.attributes or {}).get("canton") if is_person else None,
                "profession": (n.attributes or {}).get("occupation") if is_person else None,
                "photo_url": photo,
                "connections": degree.get(nid, 0),
                "weight": weight,
                # Number of stable public references we can offer for this entity (parliament
                # biography, Wikidata, Commons, federal UID register). Sorting on this surfaces
                # the entities whose record is most independently verifiable.
                "references": len(references_for(n)),
            }
        )
    return rows
