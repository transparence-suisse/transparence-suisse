# Bundessubventionen (subsidies)

Reproduktion: `node harvest/scripts/fetch_subsidies.mjs` (aus `harvest/`), dann `PYTHONPATH=adapters:measures python -m st_measures.cli --only subsidies`. Alle Zahlen stehen in `harvest/public/data/subsidies.json` und `build/measures/subsidies_share_of_spending.json`.

## Was es an offiziellen, maschinenlesbaren Daten gibt (Stand 2026-12-02)

| Quelle | Granularität | Lizenz | Verwendet |
| --- | --- | --- | --- |
| EFV, «Bundesfinanzen - Gesamthaushalt» (opendata.swiss, CSV, 20.8.2026): Ausgaben nach Art und nach Aufgabengebiet, Rechnung, Voranschlag und Finanzplan 1990-2030 | Aggregat. Kein Kredit, kein Empfänger. Transferausgaben nach Art: Sozialversicherungen, Kantone und Gemeinden, eigene Institutionen, Dritte | opendata.swiss «open use», Quellenangabe | ja |
| EFV, «Bundesfinanzen - Institutionen» (CSV) | Verwaltungseinheit; nur Personal, Beratung, Informatik, Vollzeitstellen. Keine Transfers | wie oben | nein |
| Staatsrechnung Band 2B / Subventionsberichte (EFV, EFK) | Pro Subventionskredit (287 Kredite 2023), als PDF. Kein Empfänger | amtliche Publikation | nein (PDF, kein Open-Data-Datensatz) |
| BFS-Datensätze (Direktzahlungen, Landwirtschaftssubventionen, Verkehr) | Aggregat nach Kanton, Beitragstyp, Bereich | opendata.swiss | nein (Aggregat zu einem Teilbereich) |
| DEZA, IATI-Activity-File (opendata.swiss, auch im IATI-Register) | Aktivität; Durchführungsorganisation meist nur als Kategorie («Donor country-based NGO», «Private sector in recipient country») | opendata.swiss «open use» | nein, siehe unten |
| SNF-Datenportal (Grant.csv, persons.csv) | Fördergesuch mit Gesuchstellern, überwiegend natürliche Personen | nicht geprüft | nein (Personendaten, Forschungsförderung durch eine Stiftung, nicht Subventionsbericht) |

Es gibt keine bundesweite Subventionsdatenbank mit Empfängern. Gesucht und nicht gefunden: opendata.swiss-Suchen nach Subventionen, Finanzhilfen, Abgeltungen, Beitragsempfängern, Subventionsdatenbank. Nicht geprüft: Einzelämter (BAK, BAG, SEM, Pronovo) auf eigenen Webseiten.

**DEZA / IATI im Detail.** Die in opendata.swiss verlinkten XML-Dateien auf `eda.admin.ch` leiten am 2026-12-02 auf eine HTML-Seite um (nicht abrufbar). Über den Spiegel d-portal.org (kein amtlicher Anbieter) liess sich die Datei 2024-Q4 abfragen: 3'629 Aktivitäten. In den ersten 4'000 Beteiligungszeilen stehen als Durchführende überwiegend Kategorien (z. B. 442 mal «Donor country-based NGO», 329 mal «Developing country-based NGO», 254 mal «Private sector in recipient country»). Namentlich genannt sind nur grosse multilaterale Organisationen (UNDP, UNICEF, WHO, IOM, OECD). Das reicht nicht, um Schweizer Verbände oder Stiftungen mit dem Interessenregister zu verknüpfen. Zudem mischt die Datei Beiträge und Aufträge, die Abgrenzung zur Beschaffung fehlt. Deshalb nicht aufgenommen.

## Was aufgenommen ist

`subsidies.json` (Schema `evidence-layer/subsidies@1`): Gesamtausgaben nach Art (2023-2030; bis Stufe 4), Ordentliche Ausgaben der Finanzierungsrechnung (1990-2022; altes Rechnungsmodell, bis Stufe 3) und Ausgaben nach Aufgabengebiet (1990-2030; bis Stufe 3). Jede Zeile hat `stage`: `actual` bis 2024, `not_flagged` 2025, `budget_or_plan` ab 2026. Die Datei kennzeichnet Rechnung und Voranschlag nicht, deshalb gilt die vorsichtige Regel «Rechnungsjahre bis Erscheinungsjahr minus 2». Provenienz (URL, `retrieved_at`, `sha256`, Lizenz) steht im Block `provenance`. Der Rohdownload liegt im Cache `harvest/db/subsidies/` (nicht eingecheckt).

**Empfänger: keine.** Die Datei enthält keinen Empfänger. Zahlungen an natürliche Personen oder Einzelunternehmen (z. B. Direktzahlungen an Landwirtschaftsbetriebe) werden nie auf Empfängerebene aufgenommen. Der Adapter (`efv_subsidies`) erzeugt eine Entität (AGENCY «Schweizerische Eidgenossenschaft (Bund)») und keine Beobachtungskante. Alle Aggregatzeilen werden in `skipped` gezählt.

### Vokabular

Es fehlt ein Prädikat für «Organisation erhielt eine Subvention». `RECEIVED_CONTRACT` bedeutet Beschaffung und passt nicht (Finanzhilfen und Abgeltungen sind keine Aufträge, SuG Art. 3). `ASSOCIATED_WITH` wäre zu unspezifisch. Falls Empfängerdaten erscheinen, braucht es `RECEIVED_SUBSIDY` (Subjekt: ORG_TYPES, Objekt: AGENCY, Attribute `amount_chf`, `year`, `credit`, `kind` = Finanzhilfe oder Abgeltung). Das Vokabular wurde nicht geändert.

## Geprüfte Behauptung

Eidg. Finanzkontrolle (Pfiffner/Aeby, *Die Volkswirtschaft*, 26.11.2024, [PDF](https://efk.admin.ch/wp-content/uploads/publikationen/fachtexte/20241126_subventionen-in-zeiten-der-krise.pdf)): Die Subventionen seien seit 2009 um 15 Mrd. Franken oder 46 Prozent gestiegen, ihr Anteil an den Gesamtausgaben von 56 auf 59 Prozent (2023: 47,6 Mrd.). Die Zahlen (15 Mrd., 46 Prozent, 56 auf 59 Prozent, 287 Subventionskredite im Jahr 2023) wurden am 3. Dezember 2026 im PDF des Artikels nachgelesen und stimmen mit dem Wortlaut überein; der Artikel nennt sie als Aussage der EFK, sie lassen sich mit der Datei dieses Projekts nicht nachrechnen.

Urteil über die Behauptung: **offen** (inconclusive).

- Die Nenner stimmen. Aus 32,6 Mrd. und 56 Prozent folgen 58,21 Mrd. Gesamtausgaben 2009 (Datei: 58,23 Mrd.), aus 47,6 Mrd. und 59 Prozent folgen 80,68 Mrd. für 2023 (Datei: 81,04 Mrd.). Beide Abweichungen liegen innerhalb der Rundung eines ganzzahligen Prozentwerts.
- Die drei EFK-Zahlen sind untereinander stimmig: Die Gesamtausgaben wuchsen 2009-2023 um 39,2 Prozent, 56 Prozent mal 1,46 geteilt durch 1,392 ergibt 58,7 Prozent.
- Der Zähler (287 Subventionskredite) steht nicht in der Datei. 46 Prozent und 56 bzw. 59 Prozent lassen sich hier nicht nachrechnen.
- Ein Näherungswert (alle Transferausgaben, deutlich weiter als Subventionen) steigt im alten Modell von 65,6 Prozent (2009) auf 68,6 Prozent (2022), im neuen von 77,0 auf 77,8 Prozent (2023-2024). Die Modelle werden nicht verbunden.

**Basisrate (widerlegt die Lesart «der steigende Anteil seit 2009 sei neu oder ungewöhnlich»):** In allen 20 Fenstern von 13 Jahren der Reihe 1990-2022 stieg der Transferanteil (Spanne 3,0 bis 11,5 Prozentpunkte, Median 8,7). Das Fenster 2009-2022 (+3,0) ist das kleinste. Ein steigender Anteil ist das langfristige Muster, die jüngste Entwicklung ist dafür flach.

## Grenzen

- Der Näherungswert enthält Anteile der Kantone an Bundeserträgen, Sozialversicherungsbeiträge und Beiträge an eigene Institutionen. Er dient nur der Richtung.
- Nominale Franken. Anteile brauchen keinen Deflator.
- Die EFK zählt ausgabenseitige Subventionen ohne Steuervergünstigungen und Bürgschaften. Diese Abgrenzung ist hier nicht anwendbar.
- Keine Person wird genannt oder eingestuft. Ein Abgleich mit dem Interessenregister (exakte und UID-Stufe, `docs/merge/link_tiers.md`) ist mangels Empfängern nicht möglich und wird nicht ersetzt.
