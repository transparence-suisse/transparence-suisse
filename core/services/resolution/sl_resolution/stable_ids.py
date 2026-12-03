"""Stable canonical ids for resolution clusters.

Problem (docs/merge/swisslobby.md, section 8): ids were ``uuid5`` of the *sorted member keys*
(or ``org-name:{norm}`` / ``uid:{uid}`` depending on which pass last touched the cluster), so every
change of cluster membership — a new source, a better normaliser, a Zefix hit — minted a new id.

Scheme (the id is ``uuid5(NS, key)``; ``key`` is human-readable and stored for audit):

1. **Anchored** cluster: ``<class>|<scheme>=<id>`` (``person|parliament/PersonNumber=4052``,
   ``org|zefix/UID=CHE-105.962.823``). Never changes while the anchor is the same.
2. **Unanchored** cluster: ``<class>|name=<smallest normalised label of any member>``. Adding a
   member changes the id only if the newcomer's normalised label sorts *before* every existing one.
   Merging two clusters keeps the id of whichever has the smaller key — one of the two old ids
   survives (reported in ``alt_ids``) instead of both being replaced.
3. Two distinct clusters with the same key (same name, not merged: e.g. two homonymous
   persons) get ``#<smallest member key>`` appended to the later one.

``class`` is ``person`` / ``org`` (all organisation node types, which the resolver may relabel) /
the node type value for everything else, so a type re-vote does not change an id.

``alt_ids`` on a cluster lists the ids that *other* schemes would have given it (name-keyed id for
an anchored cluster), so a consumer holding the pre-anchoring id can redirect.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable

from sl_schema import ORG_TYPES, NodeType

STABLE_NS = uuid.UUID("5b6f7d2e-0000-4000-8000-5731734f5354")


def id_class(node_type: NodeType) -> str:
    if node_type is NodeType.PERSON:
        return "person"
    if node_type in ORG_TYPES:
        return "org"
    return node_type.value


def name_key(
    node_type: NodeType, labels: Iterable[str], normalise: Callable[[NodeType, str], str]
) -> str | None:
    norms = sorted({n for lbl in labels if (n := normalise(node_type, lbl))})
    return f"{id_class(node_type)}|name={norms[0]}" if norms else None


def anchor_key(node_type: NodeType, scheme: str, anchor_id: str) -> str:
    return f"{id_class(node_type)}|{scheme}={anchor_id}"


def id_for_key(key: str) -> uuid.UUID:
    return uuid.uuid5(STABLE_NS, key)
