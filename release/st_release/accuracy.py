"""Accuracy audit: ledger observations re-checked against the harvested record they cite.

    python -m st_release.accuracy --ledger build/ledger.json --n 300 --seed 20261201 --out ACCURACY.md

Method (after glasshouse `audit.py`, pattern B5): draw a seeded uniform random sample of
observations; for each, open the harvested file named by ``document.uri``, find the record named
by ``document.source_record_id`` and compare the field values the observation states. The checkers
below are written from the harvested files' own layout and do NOT import the adapters, so a bug
in the ingest is not inherited by the check. Runs offline (file reads only).

Outcomes per sampled observation:
  match      a source record exists and every compared field agrees
  mismatch   a source record exists and at least one field differs
  not_found  no source record with that id / key
  unchecked  the cited file has changed since ingest (content hash differs) or has no checker

The Clopper-Pearson bound is computed over checked observations (match + mismatch + not_found).
A stricter bound that counts unchecked observations as failures is reported next to it.
What this does NOT show: that the source register itself is right, or that absent observations
are absent from the source (recall). It tests ledger-versus-harvest fidelity only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from st_release.stats import clopper_pearson

REPO = Path(__file__).resolve().parents[2]
DATA_REL = "harvest/public/data"
DEFAULT_N = 300
DEFAULT_SEED = 20261201

MATCH, MISMATCH, NOT_FOUND, UNCHECKED = "match", "mismatch", "not_found", "unchecked"


# ------------------------------------------------------------------------------ normalisation
def norm(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return " ".join(str(v).split())


def tokens(v: Any) -> frozenset[str]:
    return frozenset(norm(v).casefold().replace(",", " ").split())


Check = tuple[str, Any, Any, str]  # (field, observed, expected, mode)


def person(name: str, label: Any, pn: Any, source_name: str | None) -> Check:
    """The ledger labels a person by name where a name is on the politicians file, else by the bare
    person number. Either is accepted; a different name is not."""
    if norm(label) == norm(pn):
        return eq(name, label, label)
    return tok(name, label, source_name)


def eq(name: str, observed: Any, expected: Any) -> Check:
    return (name, observed, expected, "eq")


def na(v: Any) -> Any:
    """The source writes a missing value as 'Keine Angaben'; the ledger leaves it empty."""
    return None if norm(v) == "Keine Angaben" else v


def tok(name: str, observed: Any, expected: Any) -> Check:
    return (name, observed, expected, "tokens")


def folded_tokens(v: Any) -> frozenset[str]:
    """Name tokens without accents: the badge register writes Paganini Nicolo, the parliament Nicolò Paganini."""
    t = unicodedata.normalize("NFKD", norm(v).casefold().replace(",", " ").replace("-", " "))
    return frozenset("".join(c for c in t if not unicodedata.combining(c)).split())


def register_name(name: str, observed: Any, expected: Any) -> Check:
    """A member named in a register by surname and first name, labelled in the ledger by the official name of
    the member it was matched to. Every name part of the register entry must be in the official name (accents
    aside); the official name may hold more (a second first name or surname: Christa Markwalder Bär)."""
    return (name, observed, expected, "register_name")


def failures(checks: list[Check]) -> list[str]:
    out = []
    for name, o, e, mode in checks:
        if mode == "tokens":
            ok = tokens(o) == tokens(e)
        elif mode == "register_name":
            ok = bool(folded_tokens(e)) and folded_tokens(e) <= folded_tokens(o)
        else:
            ok = norm(o) == norm(e)
        if not ok:
            out.append(f"{name}: ledger={norm(o)[:80]!r} source={norm(e)[:80]!r}")
    return out


@dataclass
class Outcome:
    status: str
    detail: list[str] = field(default_factory=list)


def evaluate(cands: list[list[Check]] | None) -> Outcome:
    if not cands:
        return Outcome(NOT_FOUND)
    best: list[str] | None = None
    for c in cands:
        f = failures(c)
        if not f:
            return Outcome(MATCH)
        if best is None or len(f) < len(best):
            best = f
    return Outcome(MISMATCH, best or [])


# ----------------------------------------------------------------------------------- context
class Ctx:
    """Lazy loader for harvested files (and indexes) under ``data_dir``."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self._json: dict[str, Any] = {}
        self._idx: dict[str, Any] = {}
        self._sha: dict[str, str | None] = {}

    def file_sha(self, name: str) -> str | None:
        if name not in self._sha:
            p = self.data_dir / name
            self._sha[name] = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        return self._sha[name]

    def load(self, name: str) -> Any:
        if name not in self._json:
            self._json[name] = json.loads((self.data_dir / name).read_text(encoding="utf-8"))
        return self._json[name]

    def by(self, file: str, listkey: str | None, field_: str) -> dict[Any, list[dict]]:
        key = f"{file}:{listkey}:{field_}"
        if key not in self._idx:
            d = self.load(file)
            rows = d[listkey] if listkey else d
            out: dict[Any, list[dict]] = {}
            for r in rows:
                out.setdefault(r.get(field_), []).append(r)
            self._idx[key] = out
        return self._idx[key]

    def person_name(self, pn: Any) -> str | None:
        if "person_names" not in self._idx:
            m: dict[str, str] = {}
            fm = self.data_dir / "former_members.json"
            if fm.is_file():
                for r in self.load("former_members.json")["members"]:
                    full = f"{r.get('first_name') or ''} {r.get('last_name') or r.get('name') or ''}".strip()
                    m.setdefault(str(r["person_number"]), full)
            for r in self.load("politicians.json"):
                m[str(r["person_number"])] = r["full_name"]
            self._idx["person_names"] = m
        return self._idx["person_names"].get(str(pn))

    def pol_name_by_id(self, pid: Any) -> str | None:
        rows = self.by("politicians.json", None, "id").get(pid)
        return rows[0]["full_name"] if rows else None


def _nodes(obs: dict) -> tuple[dict, dict]:
    return obs["subject"], obs["object"]


def _attr(node: dict, key: str) -> Any:
    return (node.get("attributes") or {}).get(key)


def _oattr(obs: dict, key: str) -> Any:
    return (obs.get("attributes") or {}).get(key)


def _rid(obs: dict) -> str:
    return obs["document"].get("source_record_id") or ""


def _val(obs: dict, key: str) -> Any:
    return (obs.get("validity") or {}).get(key)


def iso_date(v: Any) -> str | None:
    """A register date as the ledger can hold it: an ISO calendar date, else nothing. Sources write either
    ISO dates or the Swiss form 01.09.2026 (the access-badge register). The adapters leave a date they cannot
    read empty (two Basel-Landschaft entries carry a three-digit year, e.g. 190-01-01)."""
    if not isinstance(v, str) or not v.strip():
        return None
    v = v.strip()
    try:
        m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", v)
        if m:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        return date.fromisoformat(v[:10]).isoformat()
    except ValueError:
        return None


def _to_int(v: Any) -> Any:
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


# ------------------------------------------------------------------------------------ checkers
def chk_procurement(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    s, o = _nodes(obs)
    contract = o if o["type"] == "PROCUREMENT_CONTRACT" else s
    ca = contract.get("attributes") or {}
    rows = ctx.by("procurement.json", "contracts", "year").get(_to_int(ca.get("year"))) or []
    cands = []
    for r in rows:
        if norm(r.get("value_chf")) != norm(ca.get("amount_chf")):
            continue
        dept = re.sub(r"\s*,\s*", ",", (r.get("department") or "").strip())
        supplier = (r.get("supplier") or "").strip()
        checks = [
            eq("amount_chf", ca.get("amount_chf"), r.get("value_chf")),
            eq("year", ca.get("year"), r.get("year")),
            eq("procedure", ca.get("procedure"), r.get("procedure")),
            eq("awarding_department", ca.get("awarding_department"), dept),
            eq("awarding_unit", ca.get("awarding_unit"), (r.get("unit") or "").strip()),
            eq("description", ca.get("description"), r.get("object")),
            eq("publication", ca.get("publication"), r.get("publication")),
            eq("supplier_zip", ca.get("supplier_zip"), r.get("zip")),
        ]
        if obs["predicate"] == "RECEIVED_CONTRACT":
            checks.append(eq("supplier", s["label"], supplier))
        else:
            # A withheld supplier (natural person / no legal form) is labelled as such by the adapter.
            prefix = supplier or ("supplier withheld" if r.get("supplier_withheld") else "")
            checks.append(eq("contract_label_starts_with_supplier",
                             contract["label"].startswith(f"{prefix} / "), True))
        from_, to = r.get("from"), r.get("to")
        if (_val(obs, "valid_from") is None and _val(obs, "valid_to") is None
                and from_ and to and from_ > to):
            pass  # source dates out of order: the ledger omits validity by design
        else:
            checks += [eq("valid_from", _val(obs, "valid_from"), from_),
                       eq("valid_to", _val(obs, "valid_to"), to)]
        cands.append(checks)
    return cands


def chk_cantonal(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    rid = _rid(obs)
    if not rid.startswith("cantonal/"):
        return None
    canton, _, rest = rid[len("cantonal/"):].partition("/")
    # member|interest|role|category|index; an interest may itself contain "|" (Verein X | Perspektiven)
    parts = rest.split("|")
    if len(parts) < 5:
        return None
    member, interest, role, category = parts[0], "|".join(parts[1:-3]), parts[-3], parts[-2]
    role = "" if role == "None" else role  # the ledger writes a missing role as the string None
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("cantonal_interests.json", "declarations", "member").get(member, []):
        if r["canton"] != canton or norm(r["interest"]) != norm(interest):
            continue
        if norm(r.get("role")) != norm(role) or norm(r.get("category")) != norm(category):
            continue
        cands.append([
            eq("member", s["label"], r["member"]),
            eq("canton", _attr(s, "canton"), r["canton"]),
            eq("parliament", _attr(s, "parliament"), r.get("parliament")),
            eq("party", _attr(s, "party"), r.get("party")),
            eq("interest", o["label"], r["interest"]),
            eq("role", _oattr(obs, "role"), r.get("role")),
            eq("category", _oattr(obs, "category"), r.get("category")),
            eq("valid_from", _val(obs, "valid_from"), iso_date(r.get("start"))),
            eq("valid_to", _val(obs, "valid_to"), iso_date(r.get("end"))),
        ])
    return cands


def chk_finance(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"contribution/(\d+)", _rid(obs))
    rows = ctx.load("finance_disclosures.json")["donations"]
    if not m or int(m.group(1)) >= len(rows):
        return None
    r = rows[int(m.group(1))]
    s, o = _nodes(obs)
    a = obs.get("attributes") or {}
    return [[
        eq("donor", s["label"], (r.get("donor") or "").strip()),
        eq("recipient", o["label"], (r.get("actor") or "").strip()),
        eq("amount_chf", a.get("amount_chf"), r.get("value_chf")),
        eq("date", a.get("date"), r.get("granted_on")),
        eq("kind", a.get("kind"), r.get("register")),
        eq("contribution", a.get("contribution"), r.get("contribution")),
        eq("campaign", a.get("campaign"), r.get("campaign")),
        eq("campaign_id", a.get("campaign_id"), r.get("campaign_id")),
        eq("form", a.get("form"), r.get("form")),
        eq("valid_from", _val(obs, "valid_from"), r.get("granted_on")),
        eq("natural_donor_is_pseudonym", s["type"] == "PSEUDONYMOUS_DONOR",
           r.get("donor_type") == "natural"),
    ]]


def chk_consultations(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("consultations.json", None, "event_id").get(_rid(obs), []):
        cands.append([
            eq("title", s["label"], (r.get("title_de") or "").strip()),
            eq("status", _attr(s, "status"), r.get("status")),
            eq("institution_listed", o["label"] in (r.get("institutions") or []), True),
            *window(_val(obs, "valid_from"), _val(obs, "valid_to"), r.get("start"), r.get("end")),
        ])
    return cands


def window(obs_from: Any, obs_to: Any, start: Any, end: Any) -> list[Check]:
    """A consultation window whose end lies before its start (one 1992 record) is left empty in the ledger."""
    if iso_date(start) and iso_date(end) and iso_date(start) > iso_date(end):
        start = end = None
    return [eq("valid_from", obs_from, start), eq("valid_to", obs_to, end)]


def chk_historic(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("historic_consultations.json", "consultations", "id").get(_rid(obs), []):
        cands.append([
            eq("title", s["label"], r.get("title")),
            eq("type", _attr(s, "type"), r.get("type")),
            eq("year", _attr(s, "year"), r.get("year")),
            eq("addressees", _attr(s, "addressees"), r.get("addressees")),
            eq("issuer_is_listed_office_or_department",
               norm(o["label"]) in {norm(r.get("office")), norm(r.get("department")),
                                    norm(r.get("department_abbr"))}
               or norm(o["label"]) in norm(r.get("department")),
               True),
        ])
    return cands


def _consultation_title(ctx: Ctx, uri: str) -> str | None:
    rows = ctx.by("consultations.json", None, "uri").get(uri)
    return (rows[0].get("title_de") or "").strip() if rows else None


def chk_participation(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    s, o = _nodes(obs)
    title = _consultation_title(ctx, _rid(obs))
    cands = []
    for pc in ctx.by("participation.json", "per_consultation", "consultation").get(_rid(obs), []):
        for n in pc.get("names", []):
            if norm(n.get("name")) != norm(s["label"]):
                continue
            c = [
                eq("name", s["label"], n.get("name")),
                eq("statutory_category", _attr(s, "statutory_category"), n.get("category")),
            ]
            if title is not None:
                c.append(eq("consultation_title", o["label"], title))
            cands.append(c)
    return cands


def chk_respondents(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    s, o = _nodes(obs)
    cands = []
    for pc in ctx.by("respondents.json", "per_consultation", "consultation").get(_rid(obs), []):
        for n in pc.get("names", []):
            if norm(n.get("name")) != norm(s["label"]):
                continue
            cands.append([
                eq("name", s["label"], n.get("name")),
                eq("category", _attr(s, "category"), n.get("category") or "unclassified"),
                eq("abbreviation", _attr(s, "abbreviation"), n.get("abbreviation")),
                eq("consultation_title", o["label"],
                   _consultation_title(ctx, _rid(obs)) or (pc.get("title") or "").strip()),
            ])
    return cands


def chk_badges(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"badges/(.*?)\|(.*)", _rid(obs), re.S)
    if not m:
        return None
    member, employer = m.group(1), m.group(2)
    s, o = _nodes(obs)
    d = ctx.load("badges.json")
    cands = []
    for r in ctx.by("badges.json", "members", "member").get(member, []):
        n = sum(1 for b in r.get("badges", [])
                if b.get("type") == "interest_representative"
                and norm(b.get("employer")) == norm(employer))
        if n == 0:
            continue
        cands.append([
            register_name("member", s["label"], member),
            eq("employer", o["label"], employer),
            eq("badge_count", _oattr(obs, "badge_count"), n),
            eq("register_date", _oattr(obs, "register_date"), iso_date(d.get("register_date"))),
        ])
    return cands


def chk_badge_history(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"badge_history/(.*?)\|(.*)", _rid(obs), re.S)
    if not m:
        return None
    member, employer = m.group(1), m.group(2)
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("badge_history.json", "relationships", "member").get(member, []):
        if norm(r.get("employer")) != norm(employer):
            continue
        cands.append([
            register_name("member", s["label"], member),
            eq("employer", o["label"], r.get("employer")),
            eq("snapshots", _oattr(obs, "snapshots"), r.get("snapshots")),
            eq("valid_from", _val(obs, "valid_from"), r.get("first")),
            eq("valid_to", _val(obs, "valid_to"), r.get("last")),
        ])
    return cands


def chk_groups(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    sec = re.fullmatch(r"groups/(.*)/secretariat", _rid(obs), re.S)
    m = re.fullmatch(r"groups/(.*)/(\d+)", _rid(obs), re.S)
    if not m and not sec:
        return None
    gname = (sec or m).group(1)  # type: ignore[union-attr]
    s, o = _nodes(obs)
    d = ctx.load("parl_groups.json")
    cands = []
    if sec:
        for g in ctx.by("parl_groups.json", "groups", "name").get(gname, []):
            sc = g.get("secretariat") or {}
            cands.append([
                eq("host_organisation", s["label"], sc.get("host_organisation")),
                eq("email_domain", _attr(s, "email_domain"), sc.get("email_domain")),
                eq("group", o["label"], g["name"]),
                eq("as_of", _attr(o, "as_of"), d.get("as_of")),
            ])
        return cands
    for g in ctx.by("parl_groups.json", "groups", "name").get(gname, []):
        role = None
        for p in g.get("presidents", []):
            if tokens(p.get("name")) == tokens(s["label"]):
                role = p.get("role")
        for mem in g.get("members", []):
            if tokens(mem.get("name")) != tokens(s["label"]):
                continue
            cands.append([
                tok("member", s["label"], mem["name"]),
                eq("group", o["label"], g["name"]),
                eq("name_fr", _attr(o, "name_fr"), g.get("name_fr")),
                eq("kind", _attr(o, "kind"), g.get("kind")),
                eq("as_of", _attr(o, "as_of"), d.get("as_of")),
                eq("faction", _oattr(obs, "faction"), mem.get("faction")),
                eq("role", _oattr(obs, "role"), role),
            ])
    return cands


def chk_committee_memberships(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    rid = _rid(obs).removeprefix("committee_memberships/")
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("committee_memberships.json", None, "id").get(rid, []):
        com = ctx.by("committees.json", None, "id").get(r.get("committee_id")) or [{}]
        cands.append([
            tok("member", s["label"], ctx.pol_name_by_id(r.get("politician_id"))),
            eq("committee", o["label"], com[0].get("name_de")),
            eq("role", _oattr(obs, "role"), r.get("role")),
            eq("is_current", _oattr(obs, "is_current"), r.get("is_current")),
        ])
    return cands


def chk_committee_history(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    rid = _rid(obs).removeprefix("person_committee_history/")
    pn, _, rest = rid.partition("/")
    committee, _, from_ = rest.rpartition("/")
    from_ = "" if from_ == "None" else from_
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("person_committee_history.json", None, "person_number").get(_to_int(pn), []):
        if norm(r.get("committee")) != norm(committee) or norm(r.get("from")) != norm(from_):
            continue
        name = ctx.person_name(pn)
        cands.append([
            eq("committee", o["label"], r.get("committee")),
            eq("council", _attr(o, "council"), r.get("council")),
            eq("abbreviation", _attr(o, "abbreviation"), r.get("abbr")),
            eq("valid_from", _val(obs, "valid_from"), r.get("from")),
            eq("valid_to", _val(obs, "valid_to"), r.get("to")),
            person("person", s["label"], pn, name),
        ])
    return cands


def chk_party_history(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    parts = _rid(obs).removeprefix("person_party_history/").split("/")
    if len(parts) < 3:
        return None
    pn, from_, group = parts[0], parts[-1], "/".join(parts[1:-1])
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("person_party_history.json", None, "person_number").get(_to_int(pn), []):
        if norm(r.get("group")) != norm(group) or norm(r.get("from")) != norm(from_):
            continue
        name = ctx.person_name(pn)
        cands.append([
            eq("group_name", o["label"], r.get("group_name")),
            eq("code", _attr(o, "code"), r.get("group")),
            eq("valid_from", _val(obs, "valid_from"), r.get("from")),
            eq("valid_to", _val(obs, "valid_to"), r.get("to")),
            person("person", s["label"], pn, name),
        ])
    return cands


def chk_person_interest(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"person_interest/(\d+)\|(.*)\|([^|]*)", _rid(obs), re.S)
    if not m:
        return None
    pn, interest, role = m.group(1), m.group(2), m.group(3)
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("person_interest.json", None, "person_number").get(_to_int(pn), []):
        if norm(r.get("interest")) != norm(interest) or norm(r.get("role")) != norm(role):
            continue
        cands.append([
            eq("name", s["label"], r.get("name")),
            eq("interest", o["label"], r.get("interest")),
            eq("role", _oattr(obs, "role"), na(r.get("role"))),
            eq("paid", _oattr(obs, "paid"), r.get("paid")),
            eq("modified", _oattr(obs, "modified"), r.get("modified")),
            eq("legal_form", _attr(o, "legal_form"), na(r.get("interest_type"))),
        ])
    return cands


def chk_mandates(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    rid = _rid(obs).removeprefix("mandates/")
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("mandates.json", None, "id").get(rid, []):
        cands.append([
            tok("member", s["label"], ctx.pol_name_by_id(r.get("politician_id"))),
            eq("organization", o["label"], r.get("organization_name")),
            eq("role", _oattr(obs, "role"), r.get("role_title")),
            eq("is_current", _oattr(obs, "is_current"), r.get("is_current")),
            eq("org_type", _attr(o, "org_type"), r.get("org_type")),
            eq("industry_sector", _attr(o, "industry_sector"), r.get("industry_sector")),
        ])
    return cands


def chk_politicians(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"politicians/(\d+)/(party|council)", _rid(obs))
    if not m:
        return None
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("politicians.json", None, "person_number").get(_to_int(m.group(1)), []):
        cands.append([
            eq("name", s["label"], r.get("full_name")),
            eq(m.group(2), o["label"], r.get(m.group(2))),
        ])
    return cands


def chk_occupations(obs: dict, ctx: Ctx) -> list[list[Check]] | None:
    m = re.fullmatch(r"occupations/(\d+)\|(.*)\|(.*)\|([^|]*)", _rid(obs), re.S)
    if not m:
        return None
    pn, employer, occupation, start = m.groups()
    s, o = _nodes(obs)
    cands = []
    for r in ctx.by("occupations.json", None, "person_number").get(_to_int(pn), []):
        if norm(r.get("employer")) != norm(employer) or norm(r.get("occupation")) != norm(occupation):
            continue
        if norm(r.get("start")) != norm(start):
            continue
        name = ctx.person_name(pn)
        cands.append([
            eq("employer", o["label"], r.get("employer")),
            eq("occupation", _oattr(obs, "occupation"), r.get("occupation")),
            eq("valid_from", _val(obs, "valid_from"), r.get("start")),
            eq("valid_to", _val(obs, "valid_to"), r.get("end")),
            person("person", s["label"], pn, name),
        ])
    return cands


CHECKERS: dict[str, Callable[[dict, Ctx], list[list[Check]] | None]] = {
    "procurement.json": chk_procurement,
    "cantonal_interests.json": chk_cantonal,
    "finance_disclosures.json": chk_finance,
    "consultations.json": chk_consultations,
    "historic_consultations.json": chk_historic,
    "participation.json": chk_participation,
    "respondents.json": chk_respondents,
    "badges.json": chk_badges,
    "badge_history.json": chk_badge_history,
    "parl_groups.json": chk_groups,
    "committee_memberships.json": chk_committee_memberships,
    "person_committee_history.json": chk_committee_history,
    "person_party_history.json": chk_party_history,
    "person_interest.json": chk_person_interest,
    "mandates.json": chk_mandates,
    "politicians.json": chk_politicians,
    "occupations.json": chk_occupations,
}


def check_observation(obs: dict, ctx: Ctx) -> Outcome:
    doc = obs.get("document") or {}
    name = Path(doc.get("uri") or "").name
    fn = CHECKERS.get(name)
    if fn is None or not (ctx.data_dir / name).is_file():
        return Outcome(UNCHECKED, [f"no checker or file for {name!r}"])
    if doc.get("content_sha256") and ctx.file_sha(name) != doc["content_sha256"]:
        return Outcome(UNCHECKED, [f"{name} changed since ingest (content hash differs)"])
    try:
        return evaluate(fn(obs, ctx))
    except Exception as exc:  # a checker bug must be visible, never silently counted as a match
        return Outcome(UNCHECKED, [f"checker error: {type(exc).__name__}: {exc}"])


# -------------------------------------------------------------------------------- sampling / run
def _has_checker(o: dict) -> bool:
    return Path((o.get("document") or {}).get("uri") or "").name in CHECKERS


# Fields that differ between two builds of the same ledger: observation ids are random (uuid4) and the
# retrieval time is the build time. They must not decide which observations are sampled.
RUN_FIELDS = {"id", "retrieved_at"}


def _content(o: Any) -> Any:
    if isinstance(o, dict):
        return {k: _content(v) for k, v in o.items() if k not in RUN_FIELDS}
    if isinstance(o, list):
        return [_content(v) for v in o]
    return o


def stable_key(o: dict) -> str:
    """The observation without its run-dependent fields, as canonical JSON."""
    return json.dumps(_content(o), sort_keys=True, ensure_ascii=False)


def draw_sample(observations: list[dict], n: int, seed: int) -> list[dict]:
    """Uniform sample without replacement. Deterministic: the same harvest data and seed give the same sample,
    whatever ids and retrieval times a ledger build assigned and in whatever order the observations appear."""
    pool = sorted((o for o in observations if o.get("id") and _has_checker(o)), key=lambda o: (stable_key(o), o["id"]))  # the id only breaks ties of identical content
    return random.Random(f"accuracy:{seed}").sample(pool, min(n, len(pool)))


def run_audit(observations: list[dict], data_dir: Path, n: int = DEFAULT_N,
              seed: int = DEFAULT_SEED) -> dict:
    ctx = Ctx(data_dir)
    sample = draw_sample(observations, n, seed)
    rows = []
    for o in sample:
        out = check_observation(o, ctx)
        rows.append({
            "id": o["id"], "file": Path(o["document"]["uri"]).name, "predicate": o.get("predicate"),
            "record": o["document"].get("source_record_id"), "status": out.status, "detail": out.detail,
        })
    c = Counter(r["status"] for r in rows)
    checked = c[MATCH] + c[MISMATCH] + c[NOT_FOUND]
    lo, hi = clopper_pearson(c[MATCH], checked) if checked else (0.0, 1.0)
    slo = clopper_pearson(c[MATCH], len(rows))[0] if rows else 0.0
    by_file: dict[str, Counter] = {}
    for r in rows:
        by_file.setdefault(r["file"], Counter())[r["status"]] += 1
    return {
        "n_requested": n, "n_sampled": len(rows), "seed": seed,
        "population": sum(1 for o in observations if _has_checker(o)),
        "match": c[MATCH], "mismatch": c[MISMATCH], "not_found": c[NOT_FOUND], "unchecked": c[UNCHECKED],
        "checked": checked,
        "match_rate": c[MATCH] / checked if checked else None,
        "cp_lower_95": lo, "cp_upper_95": hi, "confidence": 0.95,
        "strict_cp_lower_95": slo,
        "by_file": {k: dict(v) for k, v in sorted(by_file.items())},
        "problems": [r for r in rows if r["status"] != MATCH],
    }


def _swiss(n: int) -> str:
    return f"{n:,}".replace(",", "\u2019")


def render_markdown(res: dict, command: str) -> str:
    def pct(x: float | None) -> str:
        return "n/a" if x is None else f"{100 * x:.2f}%"

    lines = [
        "# Accuracy audit",
        "",
        "Question: does what the ledger states about a record agree with the harvested source file "
        "record it cites?",
        "",
        "## Method",
        "",
        f"- Sample: {res['n_sampled']} observations drawn uniformly without replacement (fixed random seed, "
        f"given in the command below) from {_swiss(res['population'])} observations in the public ledger whose cited file "
        "has a checker. The draw sorts by observation id first, so it does not depend on file order.",
        "- Each sampled observation is re-read against the file named by `document.uri`, at the record "
        "named by `document.source_record_id`. Compared: the labels and attribute values the "
        "observation states, and the validity dates.",
        "- The checkers read the harvested files directly and do not import the ingest adapters, so an "
        "ingest bug is not inherited.",
        "- The cited file must still have the content hash recorded at ingest; otherwise the "
        "observation is `unchecked`.",
        f"- Runs offline. Reproduce: `{command}`",
        "",
        "## Result",
        "",
        "| outcome | count |",
        "|---|---|",
        f"| match | {res['match']} |",
        f"| mismatch | {res['mismatch']} |",
        f"| source record not found | {res['not_found']} |",
        f"| unchecked | {res['unchecked']} |",
        "",
        f"Checked: {res['checked']}. Agreement: {res['match']} of {res['checked']} "
        f"({pct(res['match_rate'])}). Exact (Clopper-Pearson) 95% lower bound on the true agreement "
        f"rate: **{pct(res['cp_lower_95'])}** (two-sided interval {pct(res['cp_lower_95'])} to "
        f"{pct(res['cp_upper_95'])}).",
        f"Strict bound counting unchecked observations as failures: {pct(res['strict_cp_lower_95'])}.",
        "",
        "## By source file",
        "",
        "| file | match | mismatch | not found | unchecked |",
        "|---|---|---|---|---|",
    ]
    for f, c in res["by_file"].items():
        lines.append(f"| {f} | {c.get(MATCH, 0)} | {c.get(MISMATCH, 0)} | {c.get(NOT_FOUND, 0)} "
                     f"| {c.get(UNCHECKED, 0)} |")
    lines += ["", "## Failures", ""]
    if res["problems"]:
        for p in res["problems"][:40]:
            lines.append(f"- `{p['file']}` `{p['record']}`: {p['status']}; " + "; ".join(p["detail"][:3]))
        if len(res["problems"]) > 40:
            lines.append(f"- ... {len(res['problems']) - 40} more in the JSON result")
    else:
        lines.append("None in this sample.")
    lines += [
        "",
        "## What this does not show",
        "",
        "- It checks the ledger against the harvested files, not the harvested files against the live "
        "registers; an error the harvest copied from a register is not detected here.",
        "- A clean sample cannot rule out errors below the stated bound, and says nothing about records "
        "missing from the ledger.",
        "- The sample covers only files with a checker; the table above shows which.",
        "- Cross-source organisation links are a separate question (their precision has not been established) "
        "and are not part of this release.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="st_release.accuracy")
    ap.add_argument("--ledger", type=Path, default=REPO / "build" / "ledger.json")
    ap.add_argument("--data-dir", type=Path, default=REPO / DATA_REL)
    ap.add_argument("--n", type=int, default=DEFAULT_N)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", type=Path, default=None, help="write ACCURACY.md here")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--all", action="store_true", help="check every observation that has a checker, not a sample")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 unless every checked observation matches (used by the monthly refresh)")
    args = ap.parse_args(argv)
    obs = json.loads(args.ledger.read_text(encoding="utf-8"))["observations"]
    if args.all:
        args.n = len(obs)
    res = run_audit(obs, args.data_dir, args.n, args.seed)
    cmd = f"python -m st_release.accuracy --ledger {args.ledger} --n {args.n} --seed {args.seed}"
    if args.out:
        args.out.write_text(render_markdown(res, cmd), encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"n={res['n_sampled']} match={res['match']} mismatch={res['mismatch']} "
          f"not_found={res['not_found']} unchecked={res['unchecked']} "
          f"cp_lower95={res['cp_lower_95']:.4f}")
    for p in res["problems"][:30]:
        print(" ", p["file"], p["record"], p["status"], p["detail"][:2])
    if args.strict and res["match"] != res["n_sampled"]:
        print("not every checked observation matches its source record; each case needs an explanation and a fix")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
