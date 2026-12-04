"""Link check of the published site, with a fake fetcher (offline)."""
from __future__ import annotations

from st_release import linkcheck as lc

BASE = "https://site.example/p/"


def fake(pages: dict[str, str], answers: dict[str, object], calls: list | None = None):
    def get(url):
        if calls is not None:
            calls.append(url)
        if url in pages:
            return 200, url, pages[url]
        a = answers.get(url, 200)
        if isinstance(a, tuple):
            return a[0], a[1], ""
        return a, url if a == 200 else None, ""
    return get


SITE = {
    BASE: '<a href="a.html">a</a> <a href="https://ok.ch/x">x</a> <a href="#top">t</a> <a href="mailto:a@b.ch">m</a>',
    BASE + "a.html": '<a href="./">home</a> <a href="https://gone.ch/y">y</a> <a href="https://ok.ch/x#part">x</a>'
                     ' <a href="https://wall.ch/z">z</a> <a href="https://moved.ch/old">o</a> <a href="b.html">b</a>',
}


def test_crawl_follows_own_pages_and_collects_external_links():
    pages, ext = lc.crawl(BASE, fake(SITE, {BASE + "b.html": 404}))
    assert sorted(r.url for r in pages) == [BASE, BASE + "a.html", BASE + "b.html"]
    assert set(ext) == {"https://ok.ch/x", "https://gone.ch/y", "https://wall.ch/z", "https://moved.ch/old"}
    assert ext["https://ok.ch/x"] == {"index", "a.html"}


def test_report_classifies_and_fails_only_on_broken_links():
    answers = {BASE + "b.html": 200, "https://gone.ch/y": 404, "https://wall.ch/z": 403,
               "https://moved.ch/old": (200, "https://moved.ch/new")}
    code, text = lc.report(BASE, fake(SITE, answers), pause=0)
    assert code == 1
    assert "broken: 1\n  404 https://gone.ch/y  (on a.html)" in text
    assert "redirected (update the link): 1\n  200 https://moved.ch/old -> https://moved.ch/new" in text
    assert "not answered here (check in a browser): 1\n  403 https://wall.ch/z" in text


def test_warnings_and_redirects_alone_pass():
    answers = {BASE + "b.html": 200, "https://gone.ch/y": 429, "https://wall.ch/z": 401,
               "https://moved.ch/old": (200, "https://moved.ch/new")}
    code, _ = lc.report(BASE, fake(SITE, answers), pause=0)
    assert code == 0


def test_a_missing_own_page_is_broken():
    code, text = lc.report(BASE, fake(SITE, {BASE + "b.html": 404}), pause=0)
    assert code == 1 and f"404 {BASE}b.html  (on (site page))" in text


def test_transport_errors_and_persistent_server_errors_are_broken():
    assert lc.classify(lc.Result("u", "DNS")) == "broken"
    assert lc.classify(lc.Result("u", "no answer")) == "warning"
    assert lc.classify(lc.Result("u", 503)) == "broken"
    assert lc.classify(lc.Result("u", 301)) == "ok"
    assert lc.classify(lc.Result("u", 200, "u/")) == "ok"


def test_server_errors_are_retried_once_but_404_is_not():
    calls: list[str] = []
    seq = {"https://flaky.ch/": [503, 200]}

    def get(url):
        calls.append(url)
        s = seq[url].pop(0) if url in seq else 404
        return s, url if s == 200 else None, ""

    res = lc.check(["https://flaky.ch/", "https://gone.ch/"], get, pause=0)
    assert [r.status for r in res] == [200, 404]
    assert calls.count("https://flaky.ch/") == 2 and calls.count("https://gone.ch/") == 1


def test_fetch_tells_a_dead_host_name_from_a_refused_connection(monkeypatch):
    import socket
    import urllib.error

    def raise_(exc):
        def f(*a, **k):
            raise exc
        return f
    monkeypatch.setattr(lc.urllib.request, "urlopen", raise_(urllib.error.URLError(socket.gaierror(8, "nodename"))))
    assert lc.fetch("https://gone.invalid/")[0] == "DNS"
    monkeypatch.setattr(lc.urllib.request, "urlopen", raise_(urllib.error.URLError(ConnectionRefusedError())))
    assert lc.fetch("https://x.ch/")[0] == "no answer"
    monkeypatch.setattr(lc.urllib.request, "urlopen", raise_(TimeoutError()))
    assert lc.fetch("https://x.ch/")[0] == "no answer"
