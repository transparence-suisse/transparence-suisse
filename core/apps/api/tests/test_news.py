"""News parser unit tests — no network. Pins the RSS + ATOM parse contracts so a feed schema
shift can't silently turn the page into blanks."""

from __future__ import annotations

from sl_api.news import FEEDS, Feed, _parse_datetime, _parse_feed


def test_rss_two_zero_items_round_trip() -> None:
    xml = b"""<?xml version="1.0"?>
    <rss version="2.0">
      <channel>
        <title>Mock RSS</title>
        <item>
          <title>Bundesrat verabschiedet Botschaft zur Reform der AHV</title>
          <link>https://www.admin.ch/news/1</link>
          <description>&lt;p&gt;Der Bundesrat hat&amp;hellip;&lt;/p&gt;</description>
          <pubDate>Wed, 28 May 2026 09:15:00 +0200</pubDate>
        </item>
        <item>
          <title>Second item with no summary</title>
          <link>https://www.admin.ch/news/2</link>
          <pubDate>Tue, 27 May 2026 12:00:00 +0000</pubDate>
        </item>
        <item>
          <title>Skipped: no link</title>
        </item>
      </channel>
    </rss>"""
    items = _parse_feed(_test_feed(), xml)
    assert len(items) == 2
    first, second = items
    assert first["title"].startswith("Bundesrat")
    assert first["link"] == "https://www.admin.ch/news/1"
    assert first["source"] == "Mock"
    assert first["source_kind"] == "official"
    assert first["published_at"] is not None and first["published_at"].endswith("+00:00")
    assert "Botschaft" in (first["summary"] or "") or "Bundesrat" in (first["summary"] or "")
    assert second["summary"] is None


def test_atom_entry_round_trip() -> None:
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Mock ATOM</title>
      <entry>
        <title>Federal Council statement on EU relations</title>
        <link rel="alternate" href="https://swissinfo.ch/eng/news/1" />
        <link rel="self" href="https://swissinfo.ch/feed" />
        <summary>Short stand-first text.</summary>
        <published>2026-05-29T08:00:00Z</published>
        <updated>2026-05-29T09:30:00Z</updated>
      </entry>
    </feed>"""
    items = _parse_feed(_test_feed(), xml)
    assert len(items) == 1
    it = items[0]
    assert it["link"] == "https://swissinfo.ch/eng/news/1"
    assert it["published_at"].startswith("2026-05-29T08:00:00")
    assert it["summary"] == "Short stand-first text."


def test_parse_datetime_iso_and_rfc822() -> None:
    assert _parse_datetime("2026-05-29T08:00:00Z").startswith("2026-05-29T08:00:00")  # type: ignore[union-attr]
    assert _parse_datetime("Wed, 28 May 2026 09:15:00 +0200") is not None
    assert _parse_datetime("nonsense") is None
    assert _parse_datetime(None) is None


def test_invalid_xml_returns_empty() -> None:
    assert _parse_feed(_test_feed(), b"<not-xml>") == []


def test_default_feed_list_is_https_and_de_or_fr_or_en() -> None:
    """A defensive check: we ship only official + reputable feeds, and only over HTTPS."""
    assert FEEDS, "at least one feed must be configured"
    for feed in FEEDS:
        assert feed.url.startswith("https://"), feed.url
        assert feed.language in {"de", "fr", "it", "en"}, feed.language
        assert feed.kind in {"official", "broadcaster", "other"}, feed.kind


def _test_feed() -> Feed:
    return Feed(name="Mock", url="https://example.test/feed", kind="official", language="de")
