import httpx
from sl_ingestion.client import ODataClient


def _make_client(handler) -> ODataClient:  # type: ignore[no-untyped-def]
    transport = httpx.MockTransport(handler)
    http = httpx.Client(transport=transport, base_url="https://ws.parlament.ch")
    # rate 0 disables sleeping in tests.
    return ODataClient(
        "https://ws.parlament.ch/odata.svc",
        requests_per_second=0,
        page_size=2,
        backoff_base=0,  # no sleeping in tests
        client=http,
    )


def test_paging_follows_skip_until_exhausted() -> None:
    pages = {
        0: [{"PersonNumber": "1"}, {"PersonNumber": "2"}],
        2: [{"PersonNumber": "3"}],  # short page → stop
    }
    seen_skips = []

    def handler(request: httpx.Request) -> httpx.Response:
        skip = int(request.url.params.get("$skip", "0"))
        seen_skips.append(skip)
        return httpx.Response(200, json={"d": {"results": pages.get(skip, [])}})

    client = _make_client(handler)
    rows = list(client.entities("MemberCouncil"))
    assert [r["PersonNumber"] for r in rows] == ["1", "2", "3"]
    assert seen_skips == [0, 2]


def test_language_filter_is_applied() -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["filter"] = request.url.params.get("$filter")
        return httpx.Response(200, json={"d": {"results": []}})

    client = _make_client(handler)
    list(client.entities("Person", language="FR"))
    assert "Language eq 'FR'" in captured["filter"]


def test_retries_then_succeeds_on_500() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503, text="busy")
        return httpx.Response(200, json={"d": {"results": []}})

    client = _make_client(handler)
    # Should not raise; first attempt 503, retried, second 200.
    list(client.entities("Committee"))
    assert calls["n"] == 2
