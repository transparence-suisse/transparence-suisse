from datetime import date

import pytest

from st_measures import consultation_periods as CP


def test_three_months_boundaries():
    assert CP.add_months(date(2010, 1, 31), 1) == date(2010, 2, 28)
    # opened 1 Mar 2010 (no holiday): three months end 31 May (day one counts)
    assert CP.below_minimum(date(2010, 3, 1), date(2010, 5, 30))
    assert not CP.below_minimum(date(2010, 3, 1), date(2010, 5, 31))


def test_no_minimum_assumed_before_the_vlg():
    with pytest.raises(ValueError):
        CP.below_minimum(date(2004, 1, 1), date(2004, 1, 10))
    assert CP.regime(date(2005, 8, 31)) == "before_vlg"
    assert CP.regime(date(2005, 9, 1)) == "vlg_2005"
    assert CP.regime(date(2016, 3, 31)) == "vlg_2005"
    assert CP.regime(date(2016, 4, 1)) == "vlg_2016"


def test_extension_only_from_april_2016():
    # a window across 15 July - 15 August is 3 weeks longer under the 2016 rule, not before
    assert not CP.below_minimum(date(2012, 6, 20), date(2012, 9, 20))
    s, e = date(2017, 6, 20), date(2017, 9, 20)
    assert CP.extension_days(s, e) == 21
    assert CP.below_minimum(s, e)
    assert not CP.below_minimum(s, date(2017, 10, 12))


def test_easter_and_christmas_extensions():
    assert CP.easter(2024) == date(2024, 3, 31)
    assert CP.extension_days(date(2024, 3, 1), date(2024, 6, 10)) == 7
    assert CP.extension_days(date(2022, 12, 1), date(2023, 3, 30)) == 14


def test_measurement_reports_per_regime_and_validates():
    ws = [(date(2000, 1, 1), date(2000, 1, 20)), (date(2010, 3, 1), date(2010, 4, 1)),
          (date(2010, 3, 1), date(2010, 6, 1)), (date(2020, 9, 1), date(2020, 11, 30)),
          (date(2020, 9, 1), date(2020, 11, 20))]
    m = CP.measurement(ws)
    m.validate()
    r = m.results["regimes"]
    assert r["before_vlg"]["consultations"] == 1 and "pct_below_minimum" not in r["before_vlg"]
    assert (r["vlg_2005"]["consultations"], r["vlg_2005"]["below_minimum"]) == (2, 1)
    assert (r["vlg_2016"]["consultations"], r["vlg_2016"]["below_minimum"]) == (2, 1)
    assert m.base_rate["refutes"]
