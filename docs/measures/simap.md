# simap: Zuschläge von Kantonen und Gemeinden

Stand der Prüfung: 2026-12-02. Daten: `harvest/public/data/simap_awards.json.gz` (Schema `evidence-layer/simap_awards@1`). Messungen: `simap_direct_awards`, `simap_direct_awards_timeseries` (`measures/st_measures/simap.py`). Adapter: `simap` (`adapters/st_adapters/sources/simap.py`).

## Zugangsweg und Bedingungen

Die Bundesdaten (`procurement.json`) decken nur die zentrale Bundesverwaltung ab. Kantone und Gemeinden publizieren Zuschläge und freihändige Vergaben auf simap.ch, der gemeinsamen Plattform von Bund, Kantonen und Gemeinden (Verein simap.ch). Die Plattform ist seit dem 1. Juli 2024 neu. Frühere Publikationen liegen im Archiv (archiv.simap.ch); sie stehen in einer eigenen Datei (siehe «Archiv vor dem Relaunch»).

**Es gibt eine dokumentierte, öffentliche Schnittstelle.** Die OpenAPI-Spezifikation liegt unter `https://www.simap.ch/api/specifications/simap.yaml` (Selbstbeschreibung: offen für alle Organisationen). Die Suche (`/api/publications/v2/project/project-search`), die Publikationsdetails (`/api/publications/v1/project/{projectId}/publication-details/{publicationId}`) und der Institutionenbaum (`/api/institutions/v1/institutions`) funktionieren ohne Login. Ein Massen-Export (Open-Data-Datei) existiert nicht; der Bezug läuft über die API, eine Publikation pro Abruf.

**Bedingungen** (Seite «Über uns», AGB «Nutzung des API», abgerufen über `/api/static/v1/pages/about`):

- Das API kann ohne Benutzerkonto genutzt werden; Zugriff auf Publikationen und Suche ist ohne Authentifizierung vorgesehen (Ziff. 3 und 6).
- Die Nutzung ist gegenwärtig kostenlos; eine Gebühr ist vorbehalten (Ziff. 7).
- Publikationsdaten dürfen auch kommerziell bezogen und weitergegeben werden (Ziff. 4). Die Daten dürfen inhaltlich nicht verändert werden und sind mit dem Hinweis zu versehen: «Dies ist keine amtliche Veröffentlichung. Massgebend sind die auf der Plattform www.simap.ch veröffentlichten Daten.» (Ziff. 5). Die Datei trägt diesen Hinweis im Feld `notice`.
- `robots.txt` sperrt nur Verwaltungs-, Konto-, Anbieter- und ähnliche Pfade; `/api` ist nicht gesperrt.
- Ratelimit: keine genannt. Der Abruf ist sequenziell, etwa drei Anfragen pro Sekunde, mit erkennbarem User-Agent; jede Antwort wird in `harvest/db/simap_cache/` gespeichert (nicht eingecheckt), ein erneuter Lauf fragt nichts zweimal ab.
- Keine Login-pflichtigen Daten, kein Scraping der Webseite. Ausschreibungsunterlagen werden nicht geladen.

Die Server liefern `award` nicht als Filter, sondern `award_tender`, `award_study_contract`, `award_competition` und `direct_award` (Parameter `newestPubTypes`). Die Behörde wird über den Institutionenbaum (`issuedByOrganizations`) bestimmt: je Kanton die Ebenen Kanton, Andere Träger kantonaler Aufgaben, Stadt/Gemeinde, Andere Träger kommunaler Aufgaben.

## Was aufgenommen ist

Je Publikation (bei Losen je Los): Behörde, Kanton, Ebene, Verfahren (offen, selektiv, Einladung, freihändig), CPV, Datum, Wert, Lieferant, Meldungsnummer und URL. Die Legalgrundlage der freihändigen Vergabe ist kein strukturiertes Feld; sie wird aus der Begründung des Auftraggebers per Muster gelesen (Artikelzitat wie «Art. 21 Abs. 2 Bst. e IVöB»). Der Freitext selbst wird nicht gespeichert.

**Datenschutz (positive Regel).** Kontaktpersonen, E-Mail, Telefon und Strassenadressen aus den Publikationen werden nicht gespeichert. Ein Lieferantenname wird nur gespeichert, wenn er als juristische Person erkennbar ist: Rechtsformzusatz (AG, SA, S.A., GmbH, Sàrl, Sagl, S.r.l., B.V., N.V., Ltd, Inc, SAS, Genossenschaft, Coopérative, Verein, Association, Stiftung, Fondation, auch in Zusammensetzungen, Versicherungsgesellschaft u. ä.) oder öffentliche Stelle (Kanton, Gemeinde, Stadt, Universität, ETH, Empa …). Personengesellschaften und Einzelfirmen (KG, OHG, e.K., Einzelfirma, «& Co.» ohne Rechtsform) gelten nicht als juristische Person. Alles andere, auch Namen ohne Rechtsform wie «SOTIMECO», erhält `kind` = «nicht als juristische Person erkennbar» und keinen Namen und keinen Ort. In gespeicherten Namen entfallen Kommasegmente und Zusätze, die Filiale, Generalagentur oder Agenturleiter nennen («Generalagentur Schwyz, Lea Lüönd»); der Firmenteil bleibt. Eine UID kann die Regel nicht aufheben: die Publikationen führen keine Lieferanten-UID, die Zuordnung zu Zefix erfolgt später über Namen. Der Adapter erzeugt für nicht genannte Lieferanten keinen Knoten, nur den Vertrag und die Kante `AWARDED_BY`.

**Dateiformat.** `simap_awards.json.gz` (gzip, kompaktes JSON; entpackt noch grösser als 8 MB). Je Meldung: `id`, `project_id` (URL: `url_template` in der Datei), `notice_number`, `procedure`, `order_type`, `cpv`, `published`, `award_date`, `authority`, `canton`, `level`, `value_chf`, `justification_stated`, `legal_ground`, `ground_stated`, `suppliers` (`name`, `kind`, `canton`, `value_chf`).

## Umfang

Fenster 2024-07-01 bis 2026-12-02. **22221** Publikationen (Zuschläge und freihändige Vergaben; bei Losen je Los), davon 20228 mit Wert. Nach Ebene: Kanton 7630, Andere Träger kantonaler Aufgaben 4651, Stadt/Gemeinde 7628, Andere Träger kommunaler Aufgaben 2312. Nach Kanton (Behörde im Institutionenbaum): ZH 4970, BE 2304, GE 2243, VD 2018, VS 1786, BS 1153, SG 1119, GR 1094, AG 1039, LU 854, TI 592, FR 518, BL 460, TG 438, NE 315, SZ 304, SO 300, ZG 198, SH 142, GL 119, JU 102, UR 53, NW 41, AR 39, OW 16, AI 4. Kleine Kantone sind kaum vertreten, weil oberhalb der Schwellen wenig vergeben wird. Die Bundesverwaltung ist ausgeschlossen (siehe `procurement.json`).

## Ergebnis (`simap_direct_awards`)

- Freihändig: 4610 von 22221 Publikationen, Anteil nach Anzahl 0,2075, nach Wert 0,1717 (CHF 7,77 Mrd. von 45,28 Mrd.).
- Nach Ebene (Anteil nach Anzahl): Kanton 0,2672, Andere Träger kantonaler Aufgaben 0,2694, Gemeinden 0,1307, Andere Träger kommunaler Aufgaben 0,1388. Nach Wert: 0,1794, 0,1884, 0,1049, 0,2482.
- Nach Auftragsart (Anzahl): Dienstleistungen 0,288, Lieferungen 0,298, Bau 0,1267.
- Streuung über Kantone mit mindestens 50 Publikationen: Median 0,1374, oberes Quartil 0,2328, höchster Wert VS mit 0,5319 (950 von 1786). Eine Erklärung für VS liefern die Daten nicht.
- **Basisrate Bund** (`procurement_direct_awards`, 2021-2023): 17451 von 30624 Verträgen freihändig, nach Anzahl 0,5698, nach Wert 0,1958. Nach Anzahl liegen alle 26 Kantone darunter; nach Wert liegt der gepoolte kantonale und kommunale Anteil (0,1717) nahe am Bund (0,1958). Der Vergleich nach Anzahl ist nicht gleichwertig: Die Bundesliste führt jeden Vertrag ab CHF 50'000 (auch freihändige unter den Schwellen), simap nur publikationspflichtige Meldungen.
- **Rechtsgrund genannt:** 2061 von 4610 freihändigen Publikationen (0,4471) zitieren in der Begründung einen Artikel; Fälle ganz ohne Begründungstext zählt die Messung getrennt (`direct_without_any_justification`). Nach Ebene zwischen 0,3781 (Gemeinden) und 0,5411 (Andere Träger kantonaler Aufgaben); je Kanton von 0,0 (UR, OW) bis 0,8312 (SZ), VS 0,1589.

## Archiv vor dem Relaunch (archiv.simap.ch)

Stand der Prüfung: 2026-12-02. Daten: `harvest/public/data/simap_awards_archive.json.gz` (Schema `evidence-layer/simap_awards_archive@1`), Abruf: `harvest/scripts/fetch_simap_archive.mjs`. Messung: `simap_direct_awards_timeseries`.

**Zugang.** Das Archiv ist eine Single-Page-Anwendung. Ihre eigene Oberfläche ruft eine kleine JSON-Schnittstelle desselben Hosts auf: `POST /api/search` (Filter als JSON, seitenweise) und `GET /api/detail?meldungsnummer=ID`. Kein Login, kein Cookie, kein Schlüssel. Es gibt keine `robots.txt` (der Host liefert für den Pfad die Anwendungsseite, keine Disallow-Regeln). Das Archiv veröffentlicht keine eigenen Nutzungsbedingungen; die AGB des Vereins simap.ch (gleicher Betreiber, abgerufen über `/api/static/v1/pages/about` von www.simap.ch) verbieten das Lesen öffentlicher Publikationen nicht, die kostenpflichtigen Teile betreffen Abonnemente für automatisierte Profilsuchen und die API von www.simap.ch. Diese Schnittstelle ist nicht dokumentiert; sie kann sich ändern. Abruf: sequenziell, höchstens eine Anfrage pro Sekunde, erkennbarer User-Agent, Rohantworten in `harvest/db/simap_archive_cache/` (nicht eingecheckt). Ein kurzer 500er auf einzelne Meldungsnummern wird nicht wiederholt.

**Was gelesen wird.** Publikationstyp Zuschlag (OB02), Fenster 2021-01-01 bis 2024-06-30, Behörden von Kantonen, Gemeinden und Trägern kantonaler und kommunaler Aufgaben (Filter Auftraggeberart und Kanton; Kanton und Ebene stammen aus dem Filter, nicht aus der Meldung). Eine Meldung ist ein Eintrag (Lose werden nicht aufgeteilt, anders als bei der Plattform). Freihändig ist Verfahren «OTHER». Die Liste (Verfahren, Behörde, CPV, Datum, Auftragsart) wird vollständig gelesen: 24614 Meldungen. Die Detailseite (Wert, Lieferant, Zuschlagsdatum, Begründung) ist nur für eine feste Stichprobe von 2424 Meldungen gelesen (Hash der Meldungsnummer, eine von zehn, unabhängig vom Verfahren), weil alle Details etwa sieben Stunden bei einer Anfrage pro Sekunde gebraucht hätten. Meldungen ohne Detail tragen `detail` = false und weder Wert noch Lieferant noch Begründung.

**Datenschutz.** Dieselbe Regel wie oben, mit derselben Funktion (`supplierIdentity` aus `fetch_simap.mjs`, importiert, nicht kopiert). Zusätzlich: Der Behördenname wird an der ersten Zeile abgeschnitten, Segmente mit Postleitzahl oder Hausnummer entfallen, ebenso Segmente mit E-Mail, Telefon oder Webadresse (im Namensfeld des Archivs steht gelegentlich Kontaktdaten; der Test der Datei hat das aufgedeckt). Kontaktpersonen, E-Mail, Telefon und Adressen werden nicht gespeichert. Die Datei ist 0,75 MB gross.

## Ergebnis Zeitreihe (`simap_direct_awards_timeseries`)

- Archiv 2021 bis Juni 2024, Anteil freihändig nach Anzahl: 0,1482 (3649 von 24614; Wilson-Intervall 0,1439 bis 0,1527). Nach Jahr: 2021 0,1459, 2022 0,1478, 2023 0,1446, 2024 (bis Juni) 0,1588. Der Anteil ist über die Jahre stabil.
- Nach Ebene (2023): Kanton 0,1873, Andere Träger kantonaler Aufgaben 0,1702, Gemeinden 0,0802, Andere Träger kommunaler Aufgaben 0,1597. Dasselbe Muster wie im Plattformfenster: Gemeinden tiefer.
- Nach Wert: Schätzung aus der Stichprobe, 0,0774 (Bootstrap-Intervall 0,0437 bis 0,1265, 2157 Meldungen mit Wert, davon 328 freihändig). Je Jahr und Ebene sind die Intervalle weit; die Schätzung ist nur als Grössenordnung zu lesen.
- Plattform nach dem Relaunch, gleiche Zählung nach Los: 2024 (Juli bis Dezember) 0,3737, 2025 0,2091, 2026 0,1748. Der höhere Anteil im ersten Halbjahr der neuen Plattform ist nicht mit dem Archiv zu verbinden: andere Zählung (Los statt Meldung), neue Erfassung, Anlaufphase. Die Reihen werden nebeneinander gezeigt, nicht verbunden.
- **IVöB 2019** (nur Kantone mit gelesenem Datum: Aargau 2021-07-01, Thurgau 2022-04-01; Quelle: [Schweizerischer Gemeindeverband, 2022-04-19](https://www.schweizer-gemeinde.ch/artikel/die-beitritte-zur-ivoeb-2019-kommen-zuegig-voran)): Aargau 0,026 (2 von 77) vor und 0,1851 (174 von 940) nach dem Datum, Differenz 0,1591 (Intervall 0,0911 bis 0,1913); Thurgau 0,0484 (3 von 62) vor und 0,1162 (33 von 284) nach, Differenz 0,0678 (Intervall -0,0226 bis 0,1209). Alle übrigen Kantone zusammen: praktisch unverändert (Differenz 0,0113 bzw. -0,002). Das Vorher-Fenster ist kurz und klein (das Fenster beginnt am 2021-01-01), und in Aargau und Thurgau stiegen die publizierten Meldungen, die freihändig sind. Ob das Vergabeverhalten oder die Publikationspraxis wechselte, zeigt die Meldung nicht; das Datum der übrigen Kantone ist hier nicht belegt, daher wird nur geprüft, was datiert ist.

Urteil über die Behauptung (siehe unten): bleibt **offen**. Die Zeitreihe zeigt einen stabilen Anteil von etwa 15 Prozent nach Anzahl über dreieinhalb Jahre; sie trennt zulässige von vermeidbaren Vergaben nicht.

## Geprüfte Behauptung

Eine hohe Freihandquote bei Kantonen und Gemeinden zeige, dass der Wettbewerb umgangen wird. Quelle für die Sorge: Finanzkontrolle Kanton Zürich, [Tätigkeitsbericht 2023](https://www.zh.ch/content/dam/zhweb/bilder-dokumente/organisation/kantonsrat/finanzkontrolle/taetigkeitsberichte/taetigkeitsbericht_2023.pdf) (in einzelnen Prüfungen lagen Auftragswerte knapp unter der Freihandschwelle und die Abrechnung überschritt sie). Die Prüfung betrifft Einzelverträge; eine Quote erreicht sie nicht.

Urteil über die Behauptung: **offen** (inconclusive). Die Quote zählt eine Verfahrensart unter publizierten Meldungen. Freihändige Vergaben sind unter den Schwellen und bei den Ausnahmetatbeständen (z. B. Art. 21 IVöB) zulässig; die Meldung sagt nicht, welche Schwelle galt. Die Basisrate des Bundes zeigt, wo die Kantone relativ liegen, nicht ob einzelne Vergaben vermeidbar waren.

**Basisrate (widerlegt die Lesart «ein hoher Freihandanteil sei an sich auffällig»):** Die Spannweite zwischen den Kantonen reicht von 0,0473 (TI) bis 0,5319 (VS), und der Bund liegt nach Anzahl bei 0,5698. Ein Anteil in dieser Grösse ist im Vergleich der Behörden der Normalfall.

## Grenzen

- Publikationspflicht hängt von Schwellen und kantonalem Recht ab. Vergaben unter den Schwellen stehen nicht auf simap; die häufigste freihändige Vergabe fehlt daher weitgehend. Der Anteil gilt für publizierte Meldungen, nicht für alle Vergaben.
- Die IVöB 2019 trat in den Kantonen zu verschiedenen Zeitpunkten in Kraft; das Publikationsverhalten unterscheidet sich.
- Das Fenster der Plattformdaten ist kurz (Relaunch 2024-07-01); 2024 und die letzten Wochen sind unvollständig. Projekte werden nach der jüngsten Publikation geführt; spätere Korrekturen oder Abbrüche nehmen einen Zuschlag aus der Liste.
- Der Rechtsgrund wird per Muster aus dem Freitext gelesen (deutsch, französisch, italienisch). Begründungen ohne Artikel und leere Begründungen zählen als «nicht genannt»; die Quote ist eine Untergrenze.
- Werte wie publiziert, MwSt.-Behandlung uneinheitlich; Lose zählen einzeln.
- Behörden sind nicht nach Grösse oder Auftrag gruppiert; keine Behörde wird eingestuft. Keine Person wird genannt oder bewertet; Lieferanten werden in der Messung nicht genannt.
- Jede Meldung trägt die URL der Plattform. Dies ist keine amtliche Veröffentlichung; massgebend sind die Publikationen auf www.simap.ch.
