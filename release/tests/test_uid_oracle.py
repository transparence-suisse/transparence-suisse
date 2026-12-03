"""Offline tests for the UID-register oracle: hand-made fixtures, no network, no personal data."""

import json

from st_release.uid_oracle import (
    UNVERIFIABLE, VERIFIED_DIFFERENT, VERIFIED_SAME, UidClient, classify, getbyuid_envelope,
    interval, legal_form_of, parse_search, search_envelope, summarise, tier_quota,
)


def _item(uid_digits: str, name: str, legal: str | None = None, form: str = "0109") -> str:
    legal = legal or name
    return (
        '<uidEntitySearchResultItem xmlns="http://www.uid.admin.ch/xmlns/uid-wse/5"><organisation>'
        '<organisation xmlns="http://www.ech.ch/xmlns/eCH-0108/5">'
        '<organisationIdentification xmlns="http://www.ech.ch/xmlns/eCH-0098/5">'
        '<uid xmlns="http://www.ech.ch/xmlns/eCH-0097/5"><uidOrganisationIdCategorie>CHE</uidOrganisationIdCategorie>'
        f"<uidOrganisationId>{uid_digits}</uidOrganisationId></uid>"
        f'<organisationName xmlns="http://www.ech.ch/xmlns/eCH-0097/5">{name}</organisationName>'
        f'<organisationLegalName xmlns="http://www.ech.ch/xmlns/eCH-0097/5">{legal}</organisationLegalName>'
        f'<legalForm xmlns="http://www.ech.ch/xmlns/eCH-0097/5">{form}</legalForm>'
        "</organisationIdentification></organisation></organisation><rating>100</rating>"
        "<isHistoryMatch>false</isHistoryMatch></uidEntitySearchResultItem>"
    )


def _resp(*items: str) -> str:
    return (
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
        '<SearchResponse xmlns="http://www.uid.admin.ch/xmlns/uid-wse"><SearchResult>'
        + "".join(items) + "</SearchResult></SearchResponse></s:Body></s:Envelope>"
    )


FAULT = ('<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><s:Fault>'
         "<faultcode>s:Client</faultcode><faultstring>x</faultstring></s:Fault></s:Body></s:Envelope>")


def test_envelope_escapes_and_has_operation():
    env = search_envelope("Müller & Söhne <AG>")
    assert "Müller &amp; Söhne &lt;AG&gt;" in env and "<Search " in env
    assert "<GetByUID " in getbyuid_envelope("CHE-123.456.789") and "123456789" in getbyuid_envelope("CHE-123.456.789")


def test_parse_search():
    hits = parse_search(_resp(_item("100000001", "Beispiel Verein"), _item("100000002", "Beispiel Verein Bern", form="0110")))
    assert [h["uid"] for h in hits] == ["CHE-100.000.001", "CHE-100.000.002"]
    assert hits[0]["names"] == ["Beispiel Verein"] and hits[1]["legal_form"] == "0110"
    assert parse_search(_resp()) == []
    assert parse_search(FAULT) == []


def test_client_exact_equality_not_similarity(tmp_path):
    calls = []

    def transport(op, env):
        calls.append(op)
        return _resp(_item("100000001", "Beispiel Verein Bern"), _item("100000002", "Beispiel Verein"))

    c = UidClient(tmp_path, transport=transport, sleep=lambda s: None)
    assert c.resolve_label("  beispiel  VEREIN ") == ["CHE-100.000.002"]  # only the equal name, not the longer one
    assert c.resolve_label("Beispiel") == []


def test_client_caches_on_disk_and_throttles(tmp_path):
    t = [0.0]
    slept = []

    def sleep(s):
        slept.append(s)
        t[0] += s

    n = []

    def transport(op, env):
        n.append(1)
        return _resp(_item("100000001", "Alpha Verein"))

    c = UidClient(tmp_path, transport=transport, min_gap=3.2, sleep=sleep, clock=lambda: t[0])
    c.search("Alpha Verein")
    c.search("Beta Verein")
    assert len(n) == 2 and sum(slept) >= 3.2 - 1e-9  # second call waited out the gap
    c2 = UidClient(tmp_path, transport=lambda *_: 1 / 0, sleep=sleep)  # new instance: served from disk
    assert c2.search("Alpha Verein")[0]["uid"] == "CHE-100.000.001"
    assert c2.requests == 0
    assert len(list(tmp_path.glob("*.json"))) == 2
    assert "response" in json.loads(next(tmp_path.glob("*.json")).read_text())


def test_client_retries_then_raises(tmp_path):
    import urllib.error

    import pytest

    def transport(op, env):
        raise urllib.error.URLError("down")

    c = UidClient(tmp_path, transport=transport, sleep=lambda s: None, retries=2)
    with pytest.raises(RuntimeError):
        c.search("x")


def test_classify():
    m = {"a verein": ["U1"], "a verein bern": ["U1"], "b": ["U2"], "amb": ["U1", "U3"]}
    assert classify(["A Verein", "A Verein Bern"], m) == (VERIFIED_SAME, "single_uid")
    assert classify(["A Verein", "B"], m)[0] == VERIFIED_DIFFERENT
    assert classify(["A Verein", "unknown"], m)[0] == UNVERIFIABLE        # one side unresolved
    assert classify(["A Verein", "AMB"], m)[0] == UNVERIFIABLE            # ambiguous name is ignored
    assert classify(["A Verein", " a  verein "], m) == (UNVERIFIABLE, "single_distinct_label")
    # two different UIDs refute the merge even if a third label is unresolved
    assert classify(["A Verein", "B", "unknown"], m)[0] == VERIFIED_DIFFERENT


def test_tier_quota_waterfilling():
    q = tier_quota({"anchored": 57, "exact": 882, "fuzzy": 876}, 200)
    assert q["anchored"] == 57 and sum(q.values()) == 200 and abs(q["exact"] - q["fuzzy"]) <= 1
    assert tier_quota({"a": 5, "b": 0}, 10) == {"a": 5, "b": 0}


def test_legal_form_and_summary():
    assert legal_form_of(["Verein Beispiel"]) == "Verein"
    assert legal_form_of(["Muster AG"]) == "AG/SA"
    rows = [
        {"link_tier": "exact", "verdict": VERIFIED_SAME, "legal_form": "Verein", "reason": "single_uid", "label_uids": {"a": ["U"]}, "register_legal_forms": ["0109"]},
        {"link_tier": "exact", "verdict": UNVERIFIABLE, "legal_form": "Verein", "reason": "x", "label_uids": {"b": []}, "register_legal_forms": []},
        {"link_tier": "fuzzy", "verdict": VERIFIED_DIFFERENT, "legal_form": "AG/SA", "reason": "distinct_uids", "label_uids": {}, "register_legal_forms": []},
    ]
    s = summarise(rows)
    assert s["by_tier"]["exact"]["share"] == 0.5 and s["by_tier"]["exact"]["precision"]["k"] == 1
    assert s["by_tier"]["fuzzy"]["precision"]["point"] == 0.0
    assert s["by_tier"]["anchored"]["share"] is None
    assert s["by_legal_form"]["Verein"]["n"] == 2
    assert interval(0, 0)["lo"] is None and interval(10, 10)["lo"] > 0.69
