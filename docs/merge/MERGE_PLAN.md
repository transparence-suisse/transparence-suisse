# Merge-Plan: ein Schweizer Transparenz-Tool

Grundlage sind die Berichte in [inventory/](inventory/).

## 1. Was jedes Projekt einbringt

| | Stark | Schwach |
|---|---|---|
| **Lobbyrinth v2** (Node) | ~20 echte Quellen; 4,4 Mio. Stimmen; 30'624 Bundesaufträge; EFK-Finanzen; Vernehmlassungen 1960–2026; **neun Jahre Badge-Register (einzigartig)**; Regeln: `layers.mjs`, Retraktions-Ledger mit `forbid`-Tests, ADR-0008/0013; `orgmatch.mjs` | Entity Resolution ist die schwächste Schicht; `bake_site.mjs` ist ein Monolith mit 2'366 Zeilen; Zahlen sind im Fliesstext hart codiert und driften; 6,5 GB lokaler Cache; eingefrorene Schemas pro Datei |
| **SwissLobby** (Python) | Sauberes Datenmodell (17 Knoten- und 16 Kantentypen, mit Domain/Range-Prüfung); unveränderliches Ledger und deterministischer Graph mit Digest; Provenienz, Zeitgültigkeit, Noisy-OR; erklärbarer Fellegi-Sunter-Abgleich; Interlocks gegen Nullmodell; 262 grüne Tests; läuft ohne Datenbank | Nur eine echte Quelle (Parlament); 71 UIDs; Splink wird nicht genutzt; SOGC und simap nur als Mapping; Nebendaten werden über Namen verknüpft |
| **Lobbyrinth v1** | UI-Ideen (Netzwerk, Filter), Alert-Schema, Entity/Alias-Tabellen | **Synthetische Daten aus `random()`**: nichts davon übernehmen. Keine Scores. |
| **Glasshouse** (Methodik) | Integritätsbefehl in CI; Quarantäne und menschliche Freigabe; Export nur über Allowlist mit Checksummen; Stichproben-Audit gegen die Quelle (Clopper-Pearson); Prüfung von Entwürfen, öffentliches Korrekturlog; DOI-Releases; DuckDB-WASM-Explorer | Anderes Thema (USA) |
| **OSINT-Chat** | Personenabgleich über Heimatort und Wohnort aus dem SHAB; Vergabemessungen (Stückelung, einzelne Angebote/HHI, junge Firma beim Zuschlag, Drehtür); Sanktionslisten; kantonales simap; FtM-Export; rechtliche Leitplanken | Teils schon widerlegt (Abstimmungen, Deklarationslücke nach Art. 11) |

**Die Teile ergänzen sich:** v2 hat die Daten und die Regeln, SwissLobby das Modell und den Abgleich. Genau dort, wo v2 am schwächsten ist (Entity Resolution), ist SwissLobby am stärksten.

## 2. Zielarchitektur (Empfehlung: „Python-Kern, Node-Harvester bleiben vorerst“)

```
harvest/        Lobbyrinth-v2-Fetcher (Node) unverändert, schreiben in raw/ und db/
                → werden erst portiert, wenn man sie ohnehin anfassen muss
core/           SwissLobby-Pakete: schema, provenance, ledger, resolution, reconciliation
adapters/       NEU: ein Adapter pro v2-Ausgabe → Ledger-Beobachtungen (mit Quelle, Hash, Datum)
rules/          NEU in Python: layers (record/lead/retired), Retraktions-Ledger + forbid,
                ADR-0008 (keine Personen-Rankings), Gate mit zwei Registern (ADR-0013)
measures/       Messungen statt Detektoren: v2-Basisraten + neue Vergabemessungen
release/        Glasshouse-Muster: Integritätsprüfung, Audit, Allowlist-Export,
                DATASHEET, Checksummen, Korrekturlog
site/           Kurzfristig: v2-Bake, Zahlen aber aus den Daten injiziert.
                Mittelfristig: statische Seiten + DuckDB-WASM-Explorer
```

Regeln, die im Code durchgesetzt werden (CI bricht ab):
1. Keine Bewertung oder Rangliste von Personen. Personen werden nur mit Fakten genannt, die zwei Register explizit nennen.
2. Jede publizierte Zahl kommt aus einer Datei. Im Fliesstext stehen Platzhalter, keine Zahlen.
3. Retrahierte Sätze sind über `forbid` gesperrt, überall (auch im README).
4. Was publiziert wird, steht auf einer Allowlist. Rohdaten und `db/` gehen nie in ein Release.
5. Jede Basisrate nennt die Behauptung, die sie widerlegt (Regel aus refutations.json).

## 3. Arbeitspakete (Delegation)

| WP | Inhalt | Modell | Hängt ab von |
|---|---|---|---|
| 0 | Repo-Gerüst: beide Historien per `git subtree` übernehmen, Monorepo-Layout, CI (pytest + vitest) | Sonnet | Entscheid zu Ordner und Name |
| 1a–c | Adapter v2 → Ledger, parallel nach Quellgruppen: (a) Parlament, Register, Gruppen, Badges; (b) Vergaben + EFK; (c) Vernehmlassungen und Fedlex | Sonnet ×3 | 0 |
| 2 | Entity Resolution: `orgmatch`-Regressionsfälle als Python-Tests, FS-Resolver erweitern, UID-Anker über Zefix REST + LINDAS, stabile IDs | Sonnet | 1 |
| 3 | Regeln in Python + Integritätsbefehl in CI | Sonnet | 0 |
| 4 | Neue Messungen auf Vergabedaten: Stückelung, einzelne Angebote/HHI, Anteil freihändiger Vergaben pro Stelle (jeweils mit Basisrate) | Sonnet | 1b, 3 |
| 5 | SHAB-Historie: abklären, ob die API Zeiträume erlaubt; falls ja, Harvester für die Historie → „junge Firma beim Zuschlag“ und Drehtür | Haiku (Abklärung) → Sonnet | 0 |
| 6 | Sanktionslisten (SECO, OpenSanctions) mit Lieferanten abgleichen | Haiku | 1b, 2 |
| 7 | Zahlen-Drift beheben: Platzhalter in Texten, Generator, stale CI-Job und `influenceScore` entfernen | Haiku | 3 |
| 8 | Release-Pipeline nach Glasshouse (Audit, DATASHEET, Allowlist) | Sonnet | 1–3 |

Orchestrierung: Unabhängige Pakete laufen parallel, jedes in einem eigenen Worktree mit eigenem Branch. Jedes liefert Tests und eine Zusammenfassung von höchstens 250 Wörtern. Ich prüfe jeden Diff, bevor er gemergt wird.

## 4. Offen / Risiken
- Der `db/`-Cache (6,5 GB) wird nicht kopiert, sondern über die Konfiguration referenziert. Zehn publizierte Dateien lassen sich ohne ihn nicht reproduzieren.
- Zwei Sprachen (Node + Python) sind ein Preis, aber kleiner als 70 Harvester neu zu schreiben.
- Rechtliches (DSG-Folgenabschätzung, Recht auf Antwort) braucht eine Fachperson, bevor etwas Neues publiziert wird.

## 5. Stand 2026-12-01 (nach der ersten Runde)

Erledigt und in `main`: WP0 (Gerüst), WP1a–c (15 Adapter, Ledger mit 45'341 Entitäten und 129'933 Beobachtungen), WP2 (Abgleich), WP3 (st_rules), WP7 (Bereinigung). In der CI: core 345 Tests, adapters 46, rules 45, harvest 181, Ledger-Build plus Regelprüfung (0 Verstösse).

Bekannte Grenzen:
- **Organisationen über Quellen hinweg:** In der Stichprobe sind etwa 5–10 % der Verschmelzungen falsch (docs/merge/resolution_report.md). Verknüpfungen über Quellen hinweg sind deshalb **nicht publizierbar**, bis ein Glasshouse-Audit (gezogene Stichprobe, Clopper-Pearson-Schranke) eine Präzision von mindestens 98 % belegt. Personen werden ohnehin nur nach ADR-0008/0013 genannt.
- **Historische Badge-Sponsoren:** 273 von 294 Beobachtungen bleiben ohne Schlüssel, weil im Repo die Namen früherer Ratsmitglieder fehlen (die Historie-Dateien enthalten nur PersonNumbers). Lösung: ein Harvester für die Namen früherer Mitglieder aus parlament.ch OData.
- Vergaben: Die Lieferanten haben keine UID, Zefix-Anker gibt es nur für 64 Cluster.
- `group_alignment_votes` bleibt null bis zum nächsten echten Build von `build_local_data.mjs` (braucht Netzwerk).

Nächste Pakete: WP4 (Vergabemessungen mit Basisraten), Audit der Präzision beim Org-Abgleich, Harvester für frühere Mitglieder, Schicht für Registerlücken (docs/STRATEGY.md), WP8 Release-Pipeline.

## 6. Stand nach Runde 2 (2026-12-01)

Neu in `main`:
- Vergabemessungen (drei Behauptungen getestet: unklar, nicht gestützt, nicht gestützt)
- frühere Ratsmitglieder (292 von 294 historischen Badge-Sponsoren verankert)
- Schicht für Registerlücken (9 Lücken, docs/gaps/README.md)
- Audit des Org-Abgleichs (UID-Orakel: 98,5 % nicht überprüfbar)
- Sperrregeln und Stufen für Verknüpfungen (publizierbar nur `anchored` + `exact`, siehe docs/merge/link_tiers.md)
- Release-Pipeline (Allowlist, DATASHEET, Genauigkeit 300/300, untere CP-Schranke 98,8 %)
- Bereinigung von Personendaten: Badge-Inhaber, Sekretariatspersonal und Interessenvertreter zurückgehalten, neue Regel `private-persons`. Die Basisrate für externe Sekretariate sinkt dadurch von 84,2 % auf 82,0 %.

Offen:
- Git-Historie: Sie enthält weiterhin die entfernten Personendaten (aus den Subtree-Importen). Vor jeder Veröffentlichung dieses Repos muss die Historie umgeschrieben werden (z. B. git filter-repo), oder es wird ohne Historie neu gestartet.
- Zweites Orakel für Verbände und Vereine.
- Staatsnahe Betriebe, die Ebene zwischen den Kantonen, Alarm-Abos, Gemeinde-Kit (docs/STRATEGY.md).

## 7. Stand nach Runde 3 (2026-12-01)

Neu in `main`:
- WP10, staatsnahe Betriebe (`measures/st_measures/soe_boards.py`, docs/measures/soe_boards.md): Register mit 67 Betrieben, alle mit Quelle. Die Messung prüft die Behauptung zu ParlG Art. 14 (Ergebnis: unklar, weil die Rolle «Mitglied» Verwaltungsrat und Geschäftsleitung nicht trennt). Von 281 Kandidaten sind 116 offen; die Zahlen sind deshalb eine Untergrenze.
- WP11, UID-Register als zweites Orakel (docs/merge/uid_oracle.md): Nur 1 % der Cluster ist überprüfbar, also keine Grundlage, unscharfe Verknüpfungen zu veröffentlichen. Ein verankerter Cluster war falsch. Folge: Die Stufe `anchored` verlangt jetzt exakte UID-Namen und den Anker auf jedem Mitglied (57 → 51 verankert).
- WP12, Gemeinde-Kit (`kit/`): Öffentlichkeitsprinzip in allen 26 Kantonen, Vorlagen für Gesuche, Schema für Gemeindevergaben, Vergleichswerte mit Dateipfaden.

Offen:
- `refutations.json`: Die Aussage «ein hoher Anteil freihändiger Vergaben beweist Günstlingswirtschaft» (kit/vergleichswerte.md) ist dort noch nicht eingetragen.
- WP10: 105 nicht recherchierte Kandidaten; Rollen in Verwaltungsrat und Geschäftsleitung trennen (z. B. über Handelsregister).
- WP11: Suche mit normalisierten Namen; verschiedene UIDs als Veto im Resolver.
- Gemeinde-Kit: Inkrafttreten in NW und ZH, aktuelle Fassungen VD und TI prüfen.

## 8. Stand nach Runde 4 (2026-12-02)

Entscheid der Nutzerin bzw. des Nutzers: Veröffentlichung an ein breites Publikum erst, wenn alles bereit ist. Bis dahin wird nur lokal gebaut.

Neu in `main`:
- WP13, lokale Website (`site/`, Bau mit `site/build.py`, Ausgabe nach `build/site/`): 30 Seiten auf Deutsch und Französisch, nur aus dem Release-Paket gebaut, ohne JavaScript und ohne externe Anfragen.
- WP14, Reformversuche aus Curia Vista je Registerlücke (`measures/st_measures/reform_attempts.py`): 40 direkte Vorstösse. Sie werden etwa so oft angenommen wie vergleichbare Vorstösse (Basisrate). Die Behauptungen «nie verlangt» und «scheitert immer» sind nicht gestützt.
- WP15, Bundesausgaben (`subsidies.json`): Beim Bund gibt es keine Daten auf Ebene der Empfänger; übernommen sind nur Aggregate. Die Behauptung der EFK zum Wachstum der Subventionen bleibt unklar.
- WP16, Alarm-Feeds (`harvest/public/feeds/`): Atom-Feeds aus dem Vergleich mit dem letzten Stand der Datendateien, nur aus Sicht der Organisationen.
- Release: zusätzlich `soe_boards`, `reform_attempts`, `subsidies_share_of_spending` und das Gemeinde-Kit. In der CI wird die Website gebaut und getestet.

Offen bis zur Veröffentlichung:
- Französische Übersetzung der Inhalte; heute ist nur die Navigation übersetzt.
- Git-Historie bereinigen; Ort und Name der Veröffentlichung entscheiden.
- Unscharfe Verknüpfungen von Hand prüfen lassen, durch eine Person, die den Abgleich nicht gebaut hat.
- `refutations.json`: Behauptung zu den freihändigen Vergaben aus dem Gemeinde-Kit nachtragen.
- Kantonale Vergaben (simap) und die Ebene zwischen den Kantonen.

## 9. Stand nach Runde 5 (2026-12-02)

Neu in `main`:
- WP17, französische Inhalte der Website (`site/i18n/fr.json`, rund 99,9 % übersetzt). Zurückgezogene Aussagen sind auch auf Französisch gesperrt.
- WP18, Vergaben von Kantonen und Gemeinden über die öffentliche API von simap.ch, seit 2024-07-01: Freihändig vergeben sind 20,8 % nach Anzahl und 17,2 % nach Wert. Die Aussage der Finanzkontrolle Zürich bleibt unklar. Lieferanten werden nur genannt, wenn sie als juristische Person erkennbar sind.
- WP19 und WP20, Ebene zwischen den Kantonen: was die Konferenzen veröffentlichen und wie sie an Vernehmlassungen teilnehmen. Daraus wird die zehnte Registerlücke `intercantonal_level`.
- `refutations.json` bleibt den eigenen Rücknahmen vorbehalten; das Gemeinde-Kit verweist für seine Aussage auf die Vergabemessung.

Offen bis zur Veröffentlichung:
- Unscharfe Verknüpfungen von Hand prüfen lassen (durch eine Person, die den Abgleich nicht gebaut hat).
- Git-Historie bereinigen; Ort und Name der Veröffentlichung entscheiden.

## 10. Nachträge (2026-12-02)

- Prüfwerkzeug für Verknüpfungen (`python -m st_release.adjudicate serve`, docs/merge/adjudication.md): 120 unscharfe und 80 exakte Paare, blind. Die Prüfung macht die Nutzerin bzw. der Nutzer selbst.
- Interkantonale Lücke: 3 direkte Reformversuche aus Curia Vista; 215 Vereinbarungen in der Interkantonalen Rechtssammlung (lexfind-API).
- simap-Archiv 2021-01 bis 2024-06 (24'614 Meldungen, Details für jede zehnte): Der Anteil freihändiger Vergaben bleibt pro Jahr stabil.
