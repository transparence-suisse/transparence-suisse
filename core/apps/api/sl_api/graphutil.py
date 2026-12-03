"""Back-compat façade. Helpers moved to :mod:`sl_api._helpers`; constants live in
:mod:`sl_schema`. Old import paths still resolve here so external callers don't break.
New code should import from ``_helpers`` (node_name, person_party_map) or ``sl_schema``
(TRIVIAL_HUBS, BRIDGE_TYPES, is_substantive_org) directly.
"""

from __future__ import annotations

from sl_schema import (
    BRIDGE_TYPES,
    TRIVIAL_HUBS,
    is_substantive_org,
)

from sl_api._helpers import node_name, person_party_map

__all__ = [
    "BRIDGE_TYPES",
    "TRIVIAL_HUBS",
    "is_substantive_org",
    "node_name",
    "person_party_map",
]
