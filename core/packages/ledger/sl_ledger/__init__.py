"""SwissLobby Tier-1 observation ledger.

Append-only store of immutable source facts. ``InMemoryLedger`` for tests/dev; ``PostgresLedger``
(import lazily; needs the ``postgres`` extra) for production. Both satisfy ``ObservationLedger``.
"""

from sl_ledger.memory import InMemoryLedger
from sl_ledger.repository import ObservationLedger
from sl_ledger.snapshot import dump_ledger, load_ledger

__all__ = ["InMemoryLedger", "ObservationLedger", "dump_ledger", "load_ledger"]
