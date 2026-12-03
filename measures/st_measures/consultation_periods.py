"""Consultation periods against the rule in force when each consultation opened.

Input: harvest/public/data/consultations.json (Fedlex SPARQL: opening and closing date of every federal
consultation since 1992). The earlier harvest summary (consultation_structure.json) judged all consultations
since 1992 against today's three-month rule and subtracted every July/August and Christmas day from the window.
That is neither the rule in force at the time nor the statutory extension. This measure replaces it.

Rule history (VlG, SR 172.061, Art. 7; texts read on Fedlex, consolidations listed in RULES):

  before 1 Sept 2005   Vernehmlassungsverordnung of 17 June 1991 (SR 172.062, repealed). Its wording on the
                       period was not read for this measure, so no statutory minimum is assumed: these
                       consultations are described (number, median window), not judged.
  1 Sept 2005 - 31 Mar 2016   Art. 7 Abs. 2: the period is three months and is extended appropriately for holidays
                       and the content of the draft; Abs. 3 allows a shortening if urgent. The extension is not
                       quantified, so only the three-month period is tested.
  from 1 April 2016    Art. 7 Abs. 3: at least three months; the minimum is extended by three weeks if the period
                       covers 15 July - 15 August, by two weeks if it covers Christmas and New Year, by one week if it
                       covers Easter; Abs. 4 allows a shortening if urgent.

Each consultation is judged by its opening date. A window counts as below the minimum if it closes before the
minimum ends (the opening day counts as day one). The extensions apply only where the window covers the
named period completely (15 July - 15 August; 25 December - 1 January; Good Friday - Easter Monday), so partial
overlaps are not counted: the share below the minimum is, if anything, understated. Nothing here says that a
short window was unlawful: urgency permits it, and the data do not record the reason.
"""

from __future__ import annotations

import calendar
import json
import statistics
from datetime import date, timedelta
from typing import Any

from .envelope import REPO_ROOT, ClaimTested, Measurement

DATA = REPO_ROOT / "harvest" / "public" / "data" / "consultations.json"
REPRO = "PYTHONPATH=measures python -m st_measures.cli --only consultation_periods"
VLG_IN_FORCE = date(2005, 9, 1)
REVISION_IN_FORCE = date(2016, 4, 1)
MAX_DAYS = 400  # as in the harvest: longer windows are treated as data errors

CLAIM = {"claim": "Die Vernehmlassungsfrist des Bundes unterschreitet das gesetzliche Minimum nur in Ausnahmefällen.",
         "source": "hypothesis (Leitfrage der Registerlücken-Schicht, Gap «Legislativer Fussabdruck»)"}

RULES = [
    {"id": "before_vlg", "from": "1991-06-17", "to": "2005-08-31",
     "rule": "Vernehmlassungsverordnung vom 17. Juni 1991 (SR 172.062, aufgehoben). Der Wortlaut zur Frist wurde nicht "
             "gelesen; es wird kein Minimum unterstellt.",
     "judged": False, "source": "https://www.fedlex.admin.ch/eli/cc/2005/542/de"},
    {"id": "vlg_2005", "from": "2005-09-01", "to": "2016-03-31",
     "rule": "VlG Art. 7 Abs. 2 (Fassung vom 1. September 2005): Die Vernehmlassungsfrist beträgt drei Monate und wird "
             "unter Berücksichtigung von Ferien- und Feiertagen sowie Inhalt und Umfang der Vorlage angemessen verlängert. "
             "Geprüft wird nur die Dauer von drei Monaten, weil die Verlängerung nicht beziffert ist.",
     "judged": True, "source": "https://fedlex.data.admin.ch/eli/cc/2005/542/20050901"},
    {"id": "vlg_2016", "from": "2016-04-01", "to": None,
     "rule": "VlG Art. 7 Abs. 3 (Fassung vom 1. April 2016, AS 2016 925): Die Frist beträgt mindestens drei Monate; die "
             "Mindestfrist verlängert sich um drei Wochen, wenn sie die Zeit vom 15. Juli bis 15. August umfasst, um "
             "zwei Wochen über Weihnachten und Neujahr, um eine Woche über Ostern.",
     "judged": True, "source": "https://fedlex.data.admin.ch/eli/cc/2005/542/20160401"},
]


def add_months(d: date, m: int) -> date:
    y, mo = divmod(d.year * 12 + d.month - 1 + m, 12)
    return date(y, mo + 1, min(d.day, calendar.monthrange(y, mo + 1)[1]))


def easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    mo, day = divmod(h + el - 7 * m + 114, 31)
    return date(y, mo, day + 1)


def _covers(s: date, e: date, a: date, b: date) -> bool:
    return s <= a and e >= b


def extension_days(s: date, e: date) -> int:
    """Statutory extension of the minimum (Art. 7 Abs. 3 in the version of 1 April 2016)."""
    extra = 0
    for y in range(s.year, e.year + 1):
        if _covers(s, e, date(y, 7, 15), date(y, 8, 15)):
            extra += 21
        if _covers(s, e, date(y, 12, 25), date(y + 1, 1, 1)):
            extra += 14
        ea = easter(y)
        if _covers(s, e, ea - timedelta(days=2), ea + timedelta(days=1)):
            extra += 7
    return extra


def regime(start: date) -> str:
    return "before_vlg" if start < VLG_IN_FORCE else "vlg_2005" if start < REVISION_IN_FORCE else "vlg_2016"


def below_minimum(start: date, end: date) -> bool:
    """True if the window closes before the minimum in force at its opening ends. Not defined before the VlG."""
    r = regime(start)
    if r == "before_vlg":
        raise ValueError("no statutory minimum is assumed before the VlG")
    minimum_end = add_months(start, 3) + timedelta(days=extension_days(start, end) if r == "vlg_2016" else 0)
    return end < minimum_end - timedelta(days=1)  # the opening day counts as day one


def load_windows() -> list[tuple[date, date]]:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    return [(date.fromisoformat(r["start"]), date.fromisoformat(r["end"])) for r in rows
            if r.get("duration_days") and 0 < r["duration_days"] < MAX_DAYS]


def _num(n: int) -> str:
    return f"{n:,}".replace(",", "\u2019")


def _share(x: float) -> str:
    return f"{x:.1f}".replace(".", ",") + " %"


def _pct(n: int, d: int) -> float:
    return round(100 * n / d, 1) if d else 0.0


def compute(windows: list[tuple[date, date]]) -> dict[str, Any]:
    by: dict[str, list[tuple[date, date]]] = {r["id"]: [] for r in RULES}
    for s, e in windows:
        by[regime(s)].append((s, e))
    regimes: dict[str, Any] = {}
    for r in RULES:
        ws = by[r["id"]]
        row: dict[str, Any] = {"consultations": len(ws), "from": r["from"], "to": r["to"], "judged": r["judged"],
                               "median_days": statistics.median((e - s).days for s, e in ws) if ws else None}
        if r["judged"]:
            n_below = sum(1 for s, e in ws if below_minimum(s, e))
            row.update(below_minimum=n_below, pct_below_minimum=_pct(n_below, len(ws)))
        regimes[r["id"]] = row
    judged = [w for r in RULES if r["judged"] for w in by[r["id"]]]
    return {"rule_history": RULES, "regimes": regimes,
            "dated_consultations": len(windows),
            "not_judged_before_vlg": regimes["before_vlg"]["consultations"],
            "judged_consultations": len(judged)}


def measurement(windows: list[tuple[date, date]] | None = None) -> Measurement:
    res = compute(windows if windows is not None else load_windows())
    a, b = res["regimes"]["vlg_2005"], res["regimes"]["vlg_2016"]
    return Measurement(
        name="consultation_periods",
        question="Wie oft ist die Vernehmlassungsfrist kürzer als das Minimum, das bei der Eröffnung der Vernehmlassung galt?",
        method=("Pro Vernehmlassung (Eröffnungs- und Schlussdatum aus Fedlex) wird die Frist mit dem Minimum verglichen, das am "
                "Eröffnungsdatum galt: ab 1. September 2005 drei Monate (VlG Art. 7), ab 1. April 2016 drei Monate plus die "
                "gesetzlichen Verlängerungen für 15. Juli bis 15. August, Weihnachten und Neujahr sowie Ostern, soweit die "
                "Frist die Zeit vollständig umfasst. Vor dem 1. September 2005 wird kein Minimum unterstellt; diese "
                "Vernehmlassungen werden nur beschrieben. Ergebnis pro Regelzeitraum, nie als Gesamtanteil über alle Jahre."),
        coverage={"consultations_with_dated_window": res["dated_consultations"],
                  "judged": res["judged_consultations"], "not_judged_before_vlg": res["not_judged_before_vlg"],
                  "source_file": "harvest/public/data/consultations.json"},
        results=res,
        base_rate={"kind": "share of consultations below the minimum in force at their opening, per regime",
                   "vlg_2005_pct": a["pct_below_minimum"], "vlg_2016_pct": b["pct_below_minimum"],
                   "refutes": CLAIM["claim"]},
        claims_tested=[ClaimTested(
            claim=CLAIM["claim"], source=CLAIM["source"], verdict="inconclusive",
            why=(f"Für Vernehmlassungen, die zwischen dem 1. September 2005 und dem 31. März 2016 eröffnet wurden, liegt die Frist "
                 f"bei {_share(a['pct_below_minimum'])} von {_num(a['consultations'])} unter drei Monaten; das trägt die Aussage nicht. "
                 f"Für Eröffnungen seit dem 1. April 2016 sind es {_share(b['pct_below_minimum'])} von {_num(b['consultations'])}; "
                 f"Ausnahme ist das nicht, aber seltener. Die Daten enthalten den Grund einer Verkürzung nicht (Dringlichkeit ist "
                 f"zulässig), also lässt sich keine einzelne Verkürzung als unzulässig beurteilen."))],
        caveats=[
            "Eine kürzere Frist ist bei Dringlichkeit zulässig (VlG Art. 7); das Mass zählt, wie oft das vorkommt, nicht ob ein Einzelfall begründet war.",
            "Vor dem 1. September 2005 galt die Vernehmlassungsverordnung von 1991; deren Fristvorschrift wurde nicht gelesen, diese Vernehmlassungen werden deshalb nicht beurteilt.",
            "Von 2005 bis März 2016 ist die Verlängerung über Ferien nicht beziffert; geprüft wird nur die Dauer von drei Monaten.",
            "Die Verlängerungen seit 2016 werden nur gezählt, wenn die Frist die genannte Zeit vollständig umfasst; der Anteil unter dem Minimum ist eher unterschätzt.",
            "Der Fedlex-Datensatz kann auch Anhörungen enthalten, für die das Minimum von drei Monaten nicht gilt; Verlängerungen der Frist während des Verfahrens sind nicht immer erfasst.",
        ],
        sources=["fedlex"], reproducibility=REPRO)


def run() -> list[Measurement]:
    return [measurement()]
