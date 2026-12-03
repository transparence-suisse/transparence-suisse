# site

Static, bilingual (German primary, French) website built only from a release bundle. Nothing is deployed or uploaded.

- Pages: Start, Registerlücken (index plus one page per gap), Messungen, Daten, Methode & Ethik, Gemeinde-Kit, each in `/` (DE) and `/fr/`.
- No JavaScript, no tracking, no external requests (system fonts, one stylesheet). Light and dark via `prefers-color-scheme`.
- Every number is read from a bundle file at build time (CLAUDE.md rule 2). Only bundle files feed the site (rule 4). Retracted sentences are filtered and the build stops if one survives (rule 3).
- Interface texts and, on the French pages, the content too (gap titles, results, caveats, claims, reform proposals, measure texts, datasheet, accuracy note, correction log, Gemeinde-Kit guidance) are translated; see Französisch below. The letter templates in `kit/vorlagen/` exist in German (shown on the German page) and in French (`*_fr.md`, shown on the French page).

## Build

From the repository root, with the Python environment of `core/` (stdlib only, no extra packages):

```
PYTHONPATH=release:rules:measures python site/build.py
```

It uses the newest bundle in `build/release/<version>/`. If there is none it runs `python -m st_release.publish --version v<today> --out build/release --allow-dirty` first (needs `build/ledger.json` and `build/measures/`; see `docs/RELEASE.md`). Options: `--bundle DIR`, `--out DIR` (default `build/site`, gitignored), `--rebuild-bundle`, `--build-dir DIR`, `--no-zip`.

## Preview

```
python -m http.server -d build/site
```

then open http://localhost:8000/ (the pages also work from `file://`; links are relative).

## Tests

```
PYTHONPATH=release:rules:measures python -m pytest site/tests -q
```

Builds into a temp dir and checks: `lang` and title on every page, no scripts, no external asset URLs, internal links resolve, every numeric token traces to a bundle file (reusing `st_rules.numbers`), no member names from `politicians.json`, no retracted sentence, caveats present next to every result. Skipped when no bundle exists (set `ST_BUNDLE` to point at one).

## Gemeinde-Kit

`kit/` is not in the release allowlist, so the Gemeinde-Kit page shows a notice. If the bundle contains `kit/*.md`, the page renders them.

## Französisch (`site/i18n/`)

French pages show translations of the bundle's content strings (German or English sources) from `site/i18n/fr.json`: `{key: {"src": original, "fr": translation}}`, key = first 16 hex digits of the sha256 of the exact source string. A translation is used only if its `src` equals the string being rendered and `fr` is not empty. A missing or stale entry (the source changed) falls back to the original, which then carries its own `lang` (`de`/`en`). Numbers, code spans and link targets must stay exactly as in the source (tested); law references and organisation names stay unchanged.

The build prints a coverage line, for example `i18n fr: 711 / 711 content strings translated (100.0 %)`. After a data change (every new bundle changes some strings, for instance the commit line of the datasheet), refresh:

```
PYTHONPATH=release:rules:measures python site/i18n/extract.py            # list missing / stale strings with their keys
PYTHONPATH=release:rules:measures python site/i18n/extract.py --json todo.json   # {key: {"src", "fr": ""}} to translate
PYTHONPATH=release:rules:measures python site/i18n/extract.py --merge   # add empty entries, drop unused ones
```

Fill in `fr`, rebuild. Register: neutral Swiss-French administrative (Conseil national, Conseil des États, adjudication de gré à gré, consultation, groupe parlementaire, message du Conseil fédéral, initiative parlementaire).

Rule 3 in French: `site/i18n/retractions_fr.json` holds French forbid phrases for every retraction of the ledger (a missing retraction fails a test). The build compares them, case-insensitively with apostrophes and spaces normalised, to every French translation, every source line and every French page, and stops on a hit. Add the French wording when a retraction is added.

## Deutsch (`site/i18n/de.json`)

The release documents (datasheet, accuracy note, corrections) and the measure envelopes are written in English. German pages show them through `site/i18n/de.json`, which has the same layout and keys as `fr.json` (`{key: {"src": english, "de": german}}`). A string that is already German is shown as it is. List missing entries with `python site/i18n/extract.py --lang de`. `site/i18n/rekey.py OLD NEW` applies a literal change to the sources of both tables and re-keys them (for typos and URLs). Build-specific lines (commit line, measurement lines of the datasheet) are translated by template in `build.py`, with source ids replaced by their names from `site/labels.py` (which also holds the labels of the data keys shown in measure tables).

Number format: English-formatted numbers inside running text (the release documents and some measure texts are English) are converted at page level by `localize_html` (thousands separators become ’, the decimal point becomes a comma, and a space goes before %); statute and Curia Vista numbers are left alone.

Data files that evidence cites are linked: files of the bundle to the download, all others to the public source repository at the release commit (`REPO_URL` in `site/build.py`).

Content tests that read the built pages: `site/tests/test_content_quality.py` (language, structure, number format, no internal references such as paths, decision ids, commit hashes or snake_case field names in prose, withheld-supplier coverage, link targets).
