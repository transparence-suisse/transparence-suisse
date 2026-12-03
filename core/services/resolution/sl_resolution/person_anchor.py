"""Deterministic anchoring of label-only PERSON subjects to ``parliament/PersonNumber``.

Scope: the Wayback badge history (``internet_archive``) names pass-sponsoring members as
``"Lastname Firstname"`` strings; those not found in the current ``politicians.json`` stay
label-only. This module anchors a label only when ALL of the following hold, otherwise the label
stays label-only and is *counted with a reason* (never a fuzzy guess; rule 1 of CLAUDE.md):

1. **Name**: the normalised, order-insensitive token set of the label equals the token set of
   exactly one PersonNumber's known names (``"Schneider Schüttel Ursula"`` ==
   ``"Ursula Schneider Schüttel"``; diacritics folded). Several PersonNumbers → ``ambiguous``.
2. **Period**: every observation of the label carries a validity period that overlaps a seat
   period (party/faction history or committee history) of that PersonNumber. No history rows →
   ``no_period_evidence``; no overlap → ``period_mismatch``.

Name sources are the only files in the repository that pair a PersonNumber with a name:
``politicians.json``, ``person_interest.json``, ``former_members.json`` (OData
MemberCouncilHistory: name + council stints, also usable via the ``parliament_former_members``
ledger entities) and the ledger's own anchored PERSON nodes. The
party/committee history files and the Wikidata spine carry PersonNumbers without names, so they
supply the *period* evidence only (the spine adds a Wikidata QID to the evidence string).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sl_ledger import InMemoryLedger, ObservationLedger
from sl_provenance import ObservedNode
from sl_schema import NodeType

from sl_resolution.text import normalize_person

PN_SCHEME = "parliament/PersonNumber"

_OPEN_END = date.max


def name_key(label: str) -> str:
    """Order-insensitive normalised name key (handles ``Last First`` and ``First Last``)."""
    return " ".join(sorted(normalize_person(label).split()))


def _d(x: Any) -> date | None:
    if x is None or x == "":
        return None
    if isinstance(x, date):
        return x
    return date.fromisoformat(str(x)[:10])


@dataclass
class PersonDirectory:
    """PersonNumber → names (from name-bearing sources) and → seat periods (history files)."""

    names: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    seats: dict[str, list[tuple[date, date]]] = field(default_factory=lambda: defaultdict(list))
    wikidata: dict[str, str] = field(default_factory=dict)

    def add_name(self, person_number: int | str, label: str) -> None:
        if label and label.strip() and not label.strip().isdigit():
            self.names[str(person_number)].add(label.strip())

    def add_seat(self, person_number: int | str, start: Any, end: Any) -> None:
        s = _d(start)
        if s is None:
            return
        self.seats[str(person_number)].append((s, _d(end) or _OPEN_END))

    def by_name_key(self) -> dict[str, set[str]]:
        idx: dict[str, set[str]] = defaultdict(set)
        for pn, labels in self.names.items():
            for lbl in labels:
                k = name_key(lbl)
                if k:
                    idx[k].add(pn)
        return idx

    @classmethod
    def build(
        cls,
        *,
        politicians: Iterable[Mapping[str, Any]] = (),
        person_interest: Iterable[Mapping[str, Any]] = (),
        party_history: Iterable[Mapping[str, Any]] = (),
        committee_history: Iterable[Mapping[str, Any]] = (),
        former_members: Iterable[Mapping[str, Any]] = (),
        wikidata_spine: Mapping[str, Mapping[str, Any]] | None = None,
        ledger: ObservationLedger | None = None,
    ) -> PersonDirectory:
        d = cls()
        for r in politicians:
            pn = r["person_number"]
            full = r.get("full_name") or f"{r.get('first_name', '')} {r.get('last_name', '')}"
            d.add_name(pn, full)
        for r in person_interest:
            d.add_name(r["person_number"], r.get("name", ""))
        for r in (*party_history, *committee_history):
            d.add_seat(r["person_number"], r.get("from"), r.get("to"))
        for pn, row in (wikidata_spine or {}).items():
            if row.get("wikidata_qid"):
                d.wikidata[str(pn)] = row["wikidata_qid"]
        for r in former_members:  # former_members.json "members": name + council stint
            pn = r["person_number"]
            first, last = (r.get("first_name") or "").strip(), (r.get("last_name") or "").strip()
            d.add_name(pn, f"{first} {last}".strip() or r.get("name", ""))
            d.add_seat(pn, r.get("from"), r.get("to"))
        if ledger is not None:
            for node in _ledger_person_nodes(ledger):
                d.add_name(node.source_key or "", node.label)
            # parliament_former_members entities: one per council stint, validity = the stint
            for eo in ledger.iter_entities():
                n = eo.node
                if (
                    n.type is NodeType.PERSON
                    and n.source_key_scheme == PN_SCHEME
                    and n.source_key
                    and n.attributes.get("context") == "POLITICIAN"
                    and eo.validity.valid_from
                ):
                    d.add_seat(n.source_key, eo.validity.valid_from, eo.validity.valid_to)
        return d


def _ledger_person_nodes(ledger: ObservationLedger) -> Iterable[ObservedNode]:
    for eo in ledger.iter_entities():
        n = eo.node
        if n.type is NodeType.PERSON and n.source_key_scheme == PN_SCHEME and n.source_key:
            yield n
    for o in ledger.iter_all():
        for n in (o.subject, o.object):
            if n.type is NodeType.PERSON and n.source_key_scheme == PN_SCHEME and n.source_key:
                yield n


@dataclass(frozen=True)
class PersonAnchor:
    label: str
    person_number: str
    evidence: str


@dataclass
class PersonAnchorResult:
    anchors: dict[str, PersonAnchor] = field(default_factory=dict)
    unresolved: dict[str, str] = field(default_factory=dict)  # label -> reason
    observations_by_label: dict[str, int] = field(default_factory=dict)

    def reasons(self) -> dict[str, int]:
        out: dict[str, int] = defaultdict(int)
        for lbl, reason in self.unresolved.items():
            out[reason] += 1
        return dict(out)

    def observations_anchored(self) -> int:
        return sum(self.observations_by_label[lbl] for lbl in self.anchors)

    def observations_unresolved(self) -> int:
        return sum(self.observations_by_label[lbl] for lbl in self.unresolved)


def _overlaps(
    vf: date | None, vt: date | None, seats: list[tuple[date, date]]
) -> bool:
    lo, hi = vf or date.min, vt or _OPEN_END
    return any(s <= hi and lo <= e for s, e in seats)


def anchor_label_only_persons(
    ledger: ObservationLedger,
    directory: PersonDirectory,
    *,
    source_id: str | None = "internet_archive",
) -> PersonAnchorResult:
    """Decide, per distinct label-only PERSON subject, whether it can be anchored."""
    idx = directory.by_name_key()
    obs_by_label: dict[str, list[Any]] = defaultdict(list)
    for o in ledger.iter_all():
        if source_id is not None and o.source_id != source_id:
            continue
        s = o.subject
        if s.type is NodeType.PERSON and not (s.source_key and s.source_key_scheme):
            obs_by_label[s.label].append(o)

    res = PersonAnchorResult(
        observations_by_label={lbl: len(v) for lbl, v in obs_by_label.items()}
    )
    for label, observations in sorted(obs_by_label.items()):
        cands = idx.get(name_key(label), set())
        if not cands:
            res.unresolved[label] = "no_name_match"
            continue
        if len(cands) > 1:
            res.unresolved[label] = "ambiguous_name"
            continue
        pn = next(iter(cands))
        seats = directory.seats.get(pn, [])
        if not seats:
            res.unresolved[label] = "no_period_evidence"
            continue
        if not all(
            _overlaps(o.validity.valid_from, o.validity.valid_to, seats) for o in observations
        ):
            res.unresolved[label] = "period_mismatch"
            continue
        qid = directory.wikidata.get(pn)
        res.anchors[label] = PersonAnchor(
            label=label,
            person_number=pn,
            evidence=(
                f"exact normalised name == {sorted(directory.names[pn])[0]!r}; "
                f"{len(observations)} observation(s) overlap a seat period"
                + (f"; wikidata {qid}" if qid else "")
            ),
        )
    return res


def apply_person_anchors(
    ledger: ObservationLedger, anchors: Mapping[str, PersonAnchor], *, source_id: str | None
) -> InMemoryLedger:
    """Copy of ``ledger`` where anchored label-only subjects carry the PersonNumber anchor."""
    out = InMemoryLedger()
    out.append_entities(list(ledger.iter_entities()))
    rewritten = []
    for o in ledger.iter_all():
        s = o.subject
        a = anchors.get(s.label)
        if (
            a is not None
            and (source_id is None or o.source_id == source_id)
            and s.type is NodeType.PERSON
            and not s.source_key
        ):
            attrs = {**s.attributes, "anchored_by": "person_anchor:name+period"}
            node = s.model_copy(
                update={
                    "source_key": a.person_number,
                    "source_key_scheme": PN_SCHEME,
                    "attributes": attrs,
                }
            )
            o = o.model_copy(update={"subject": node})
        rewritten.append(o)
    out.append_many(rewritten)
    return out
