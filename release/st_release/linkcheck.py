"""Check the links of the published site: its own pages and every external link on them.

    python release/st_release/linkcheck.py https://transparence-suisse.github.io/transparence-suisse/

Crawls the pages under the base URL, then requests each external link once. Exit status 1 if a link is
broken: HTTP 404 or 410, a server error that persists, or a host name that no longer resolves. Statuses
that usually mean "not for scripts" (401, 403, 429, a bot check) and connections that get no answer are listed
as warnings and do not fail the run: people with a browser get through, and some cantonal sites refuse the
cloud machines GitHub Actions runs on. A host name that no longer resolves is broken. Redirects are listed so the link can be updated.

Runs weekly in GitHub Actions (.github/workflows/linkcheck.yml). Standard library only.
"""
from __future__ import annotations

import argparse
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

UA = "Mozilla/5.0 (compatible; transparence-suisse link check; +https://github.com/transparence-suisse/transparence-suisse)"
TOLERATED = {401, 403, 429}
BROKEN = {404, 410}
HREF = re.compile(r'href="([^"]+)"')


@dataclass
class Result:
    url: str
    status: int | str  # HTTP status, or an error name when there was no HTTP answer
    final: str | None = None  # URL after redirects


Fetch = Callable[[str], tuple[int | str, str | None, str]]  # url -> (status, final url, body)


def fetch(url: str, timeout: int = 30) -> tuple[int | str, str | None, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2_000_000).decode("utf-8", "replace") if "html" in r.headers.get("Content-Type", "") else ""
            return r.status, r.geturl(), body
    except urllib.error.HTTPError as e:
        return e.code, None, ""
    except urllib.error.URLError as e:
        if isinstance(e.reason, socket.gaierror):
            return "DNS", None, ""  # the host name no longer resolves
        return "no answer", None, ""
    except Exception:  # noqa: BLE001 - any transport failure is a result, not a crash
        return "no answer", None, ""


def crawl(base: str, get: Fetch) -> tuple[list[Result], dict[str, set[str]]]:
    """Fetch every page under `base` reachable from it; return page results and external link -> pages."""
    pages: list[Result] = []
    external: dict[str, set[str]] = defaultdict(set)
    seen: set[str] = set()
    queue = [base]
    while queue:
        url = queue.pop()
        if url in seen:
            continue
        seen.add(url)
        status, _, body = get(url)
        pages.append(Result(url, status))
        for href in HREF.findall(body):
            full = urllib.parse.urljoin(url, href.replace("&amp;", "&")).split("#")[0]
            if not full:
                continue
            if full.startswith(base):
                if full.endswith((".html", "/")) and full not in seen:
                    queue.append(full)
            elif full.startswith(("http://", "https://")):
                external[full].add(url[len(base):] or "index")
    return pages, external


def check(urls: list[str], get: Fetch, retries: int = 1, pause: float = 5.0) -> list[Result]:
    def one(u: str) -> Result:
        status, final, _ = get(u)
        for _ in range(retries):  # a second try for answers that are often transient
            if isinstance(status, int) and (status < 500 or status in BROKEN):
                break
            time.sleep(pause)
            status, final, _ = get(u)
        return Result(u, status, final)

    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(one, urls))


def classify(r: Result) -> str:
    if r.status == 200:
        return "moved" if r.final and r.final.rstrip("/") != r.url.rstrip("/") else "ok"
    if r.status in TOLERATED or r.status == "no answer":
        return "warning"
    if isinstance(r.status, int) and 200 <= r.status < 400:
        return "ok"
    return "broken"


def report(base: str, get: Fetch = fetch, pause: float = 5.0) -> tuple[int, str]:
    pages, external = crawl(base, get)
    results = [(r, ["(site page)"]) for r in pages]
    results += [(r, sorted(external[r.url])) for r in check(sorted(external), get, pause=pause)]
    groups: dict[str, list[str]] = defaultdict(list)
    for r, where in results:
        kind = classify(r)
        if kind != "ok":
            extra = f" -> {r.final}" if kind == "moved" else ""
            groups[kind].append(f"  {r.status} {r.url}{extra}  (on {', '.join(where[:3])})")
    lines = [f"{len(pages)} pages, {len(external)} external links"]
    for kind, title in (("broken", "broken"), ("moved", "redirected (update the link)"),
                        ("warning", "not answered here (check in a browser)")):
        if groups[kind]:
            lines += [f"{title}: {len(groups[kind])}", *groups[kind]]
    return (1 if groups["broken"] else 0), "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("base", help="base URL of the published site, ending in /")
    a = ap.parse_args(argv)
    base = a.base if a.base.endswith("/") else a.base + "/"
    code, text = report(base)
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
