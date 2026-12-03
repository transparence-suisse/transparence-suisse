"""Human-readable phrasing for the profile UI: predicate notes, type blurbs, canton abbreviations.

Everything here is strictly descriptive (ADR 0002): blurbs explain what a kind of entity *is* and
what a tie *records*. The relationship phrasing turns a predicate into readable English so a
non-specialist can read a profile at a glance — never an inference about wrongdoing or intent.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from sl_schema import NodeType, Predicate

# Plain-English phrasing for a tie, read as "<subject> <phrase> <object>".
PREDICATE_NOTE: dict[str, str] = {
    Predicate.BOARD_MEMBER_OF.value: "sits on the board of",
    Predicate.MEMBER_OF.value: "is a member of",
    Predicate.CONSULTANT_FOR.value: "advises (paid or pro bono)",
    Predicate.SHAREHOLDER_OF.value: "holds shares in",
    Predicate.PARTICIPATES_IN.value: "takes part in",
    Predicate.SITS_ON_COMMITTEE.value: "sits on the parliamentary committee",
    Predicate.HAS_MANDATE_IN.value: "holds a mandate in",
    Predicate.VOTED_FOR.value: "voted in favour of",
    Predicate.VOTED_AGAINST.value: "voted against",
    Predicate.AUTHORED.value: "authored",
    Predicate.CO_SIGNED.value: "co-signed",
    Predicate.RECEIVED_CONTRACT.value: "was awarded the public contract",
    Predicate.ASSOCIATED_WITH.value: "is linked to",
    Predicate.MENTIONED_IN.value: "is mentioned in",
    Predicate.LOCATED_AT.value: "is located at",
    Predicate.CLASSIFIED_IN.value: "is classified under",
}

# One-line description of what a kind of entity is and why it appears in a transparency graph.
TYPE_BLURB: dict[str, str] = {
    NodeType.PERSON.value: (
        "A person — typically a parliamentarian. Their outside roles show where an elected "
        "mandate meets private and associational interests."
    ),
    NodeType.COMPANY.value: (
        "A commercial company. A parliamentarian's board seat, advisory role or shareholding here "
        "is a direct tie between an elected office and a private firm."
    ),
    NodeType.ASSOCIATION.value: (
        "An association or federation (Verband). These coordinate a sector's interests; who sits "
        "on them shows how far a body reaches across parties."
    ),
    NodeType.FOUNDATION.value: (
        "A non-profit foundation. Board roles here are usually civic or charitable, but still "
        "record where officeholders spend institutional time."
    ),
    NodeType.AGENCY.value: (
        "A public agency or office. Ties here sit at the boundary between the state and its "
        "officeholders."
    ),
    NodeType.ORGANIZATION.value: (
        "An organisation whose precise legal form is not yet classified. Still a substantive body "
        "a parliamentarian is tied to."
    ),
    NodeType.COMMITTEE.value: (
        "A parliamentary committee. It prepares and reviews legislation in one policy area, so its "
        "members shape the agenda there."
    ),
    NodeType.PARLIAMENTARY_BUSINESS.value: (
        "A piece of parliamentary business — a motion, interpellation, postulate or initiative. "
        "Who authors and co-signs it is a record of legislative activity by topic."
    ),
    NodeType.PARTY.value: (
        "A political party. Membership is the baseline affiliation used to gauge whether a body "
        "reaches across party lines."
    ),
    NodeType.PARLIAMENTARY_GROUP.value: (
        "A parliamentary group (Fraktion) — the working bloc parties form inside the chamber."
    ),
    NodeType.COUNCIL.value: (
        "A chamber of the Federal Assembly (National Council, Council of States, or the Federal "
        "Council)."
    ),
}

CANTON_ABBR: dict[str, str] = {
    "Zürich": "ZH", "Bern": "BE", "Luzern": "LU", "Uri": "UR", "Schwyz": "SZ",
    "Waadt": "VD", "Wallis": "VS", "Genf": "GE", "Tessin": "TI", "Freiburg": "FR",
    "Aargau": "AG", "Thurgau": "TG", "St. Gallen": "SG", "Graubünden": "GR",
    "Basel-Stadt": "BS", "Basel-Landschaft": "BL", "Solothurn": "SO", "Neuenburg": "NE",
    "Schaffhausen": "SH", "Zug": "ZG", "Jura": "JU", "Glarus": "GL", "Obwalden": "OW",
    "Nidwalden": "NW", "Appenzell Ausserrhoden": "AR", "Appenzell Innerrhoden": "AI",
}


def relationship_note(predicate: str) -> str:
    return PREDICATE_NOTE.get(predicate, predicate.replace("_", " ").lower())


# Mirror of ``PREDICATE_NOTE`` for the "inverse" reading, used when a path chain walks an edge
# backwards (the target is the subject of the edge, the source is the object). Keeping these in
# the same module means the /path endpoint, profile ties and any future view all read the same
# English — no client-side phrase tables to drift out of sync.
PREDICATE_NOTE_REVERSE: dict[str, str] = {
    Predicate.BOARD_MEMBER_OF.value: "has on its board",
    Predicate.MEMBER_OF.value: "counts as a member",
    Predicate.CONSULTANT_FOR.value: "is advised by",
    Predicate.SHAREHOLDER_OF.value: "has as shareholder",
    Predicate.PARTICIPATES_IN.value: "is taken part in by",
    Predicate.SITS_ON_COMMITTEE.value: "is a seat held by",
    Predicate.HAS_MANDATE_IN.value: "is where a mandate is held by",
    Predicate.VOTED_FOR.value: "was voted in favour of by",
    Predicate.VOTED_AGAINST.value: "was voted against by",
    Predicate.AUTHORED.value: "was authored by",
    Predicate.CO_SIGNED.value: "was co-signed by",
    Predicate.RECEIVED_CONTRACT.value: "was awarded to",
    Predicate.ASSOCIATED_WITH.value: "is linked to",
    Predicate.MENTIONED_IN.value: "mentions",
    Predicate.LOCATED_AT.value: "hosts",
    Predicate.CLASSIFIED_IN.value: "classifies",
}


def path_hop_phrase(predicate: str, direction: str) -> str:
    """The connecting phrase for one hop on a path, read in the direction we walked.

    ``direction='out'`` → ``"sits on the board of"``; ``direction='in'`` → ``"has on its board"``.
    Used by the path endpoint so every UI reads the same English for the same edge.
    """
    table = PREDICATE_NOTE if direction == "out" else PREDICATE_NOTE_REVERSE
    return table.get(predicate, predicate.replace("_", " ").lower())


def type_blurb(node_type: str) -> str:
    return TYPE_BLURB.get(node_type, "An entity in the institutional graph.")


def parse_birth_year(raw: str | None) -> int | None:
    """Parse the OData ``/Date(<ms>)/`` format (ms since epoch, can be negative) into a year."""
    if not raw:
        return None
    m = re.search(r"-?\d+", raw)
    if not m:
        return None
    try:
        return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=int(m.group()))).year
    except (ValueError, OverflowError):
        return None
