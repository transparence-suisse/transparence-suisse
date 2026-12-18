# Registerlücken

Dieses Dokument wird von `st_measures.register_gaps` erzeugt (`PYTHONPATH=measures python -m st_measures.cli --only register_gaps`). Nicht von Hand ändern: Zahlen stammen aus den veröffentlichten Datendateien, die Reformgeschichte aus Curia Vista.

Jede Lücke ist eine Aussage über ein Register, nicht über Personen. Basisraten stehen neben der Lücke, die sie sichtbar macht (Regel 5). Vergleiche mit dem Ausland sind Kontext, keine Aussagen über Wirkung.

| Lücke | Belegte Zahl | Reformversuche (Geschäfte) | Direkte frühere Vorstösse (WP14) |
|---|---|---|---|
| [Wer eine parlamentarische Intervention verfasst hat](#gap_intervention_drafting) | Anteil der ausgewerteten Botschaften, die externe Mitwirkung am Entwurf offenlegen: 7,7 % | 2 von 2 | 1 |
| [Geschenke, Einladungen und Reisen von Dritten](#gap_gifts_hospitality) | keine Zahl, strukturelle Lücke | 5 von 5 | 7 |
| [Kapitalbeteiligungen von Ratsmitgliedern](#gap_member_shareholdings) | keine Zahl, strukturelle Lücke | 4 von 4 | 2 |
| [Einkommen aus Mandaten in Bandbreiten](#gap_mandate_income_bands) | Anteil bezahlt unter diesen Einträgen: 39,4 % | 15 von 15 | 16 |
| [Versionierte, maschinenlesbare Register](#gap_register_versioning) | Kantone mit maschinenlesbarem Register der Interessenbindungen (Nenner: alle Kantone, siehe unten): 3; Anteil deklarierter Arbeitgeber-Zeilen, die im Interessenregister desselben Mitglieds nicht vorkommen: 67,1 % | 14 von 14 | 3 |
| [Legislativer Fussabdruck für Entwürfe der Verwaltung](#gap_legislative_footprint) | Vernehmlassungen mit Eröffnung seit dem 1. April 2016: Anteil mit Frist unter dem damals geltenden Minimum (VlG Art. 7 Abs. 3): 11,8 %; Vernehmlassungen mit Eröffnung vom 1. September 2005 bis 31. März 2016: Anteil mit Frist unter drei Monaten (VlG Art. 7 Abs. 2): 51,8 % | 6 von 6 | 4 |
| [Finanzierung der Sekretariate parlamentarischer Gruppen](#gap_group_secretariat_funding) | Anteil registrierter Gruppen mit Sekretariat durch eine externe Organisation: 81,3 %; Wahrscheinlichkeit, dass zwei zufällig gezogene Ratsmitglieder mindestens eine Gruppe teilen: 82,0 % | 0 von 0 | 0 |
| [Karenzfristen beim Seitenwechsel](#gap_cooling_off) | Berufsangaben mit Enddatum: 7 | 4 von 4 | 6 |
| [Vergaben unter CHF 50’000 und auf kantonaler und kommunaler Ebene (OCDS)](#gap_procurement_below_threshold_ocds) | Anteil freihändiger Vergaben nach Anzahl: 56,6 %; Anteil freihändiger Vergaben nach Wert: 20,8 % | 5 von 5 | 1 |
| [Ebene zwischen den Kantonen (Konferenzen und Konkordate)](#gap_intercantonal_level) | Mittlerer Anteil der Kantone an den ausgewerteten Vernehmlassungen: 21,1 % | 0 von 0 | 1 |

## Nicht verifizierte Rechtsverweise

- **Fehlen einer Karenzregel nach Amtsende** (Karenzfristen beim Seitenwechsel): Nicht verifiziert: Abwesenheit einer Norm wurde nicht systematisch in allen Erlassen geprüft.

## Frühere Reformversuche und Basisrate (WP14)

Quelle: Curia Vista (Parlament-OData), Stand 2026-12-02, Einreichung 2000 bis 2025. Je Lücke wurde mit gespeicherten Suchbegriffen gesucht (`data/reform_attempts.json`) und jeder Treffer von Hand als direkt, verwandt oder verworfen begründet. Einreichende erscheinen nur als Gremium; Einzelpersonen werden nicht genannt, Abstimmungen nur als Summen und nach Fraktion.

**Getestete Aussage 1.** «Das Parlament wurde nie gebeten, diese Registerlücken zu schliessen.»

Befund: 9 von 10 Lücken haben mindestens einen direkten früheren Vorstoss, 1 keinen (group_secretariat_funding). Urteil über die Aussage: **inconclusive**.

**Getestete Aussage 2.** «Solche Transparenzreformen scheitern im Parlament immer.» Urteil: **not supported**. Von 36 erledigten direkten Geschäften erreichten 8 die Annahme im Sinn der Regel (Anteil 22.2 Prozent); bei gleicher Artenmischung wären 7.6 zu erwarten, die Vergleichsgesamtheit liegt bei 24.4 Prozent (4414 von 18125). Weitere 0 wurden nur im Erstrat angenommen.

**Basisrate.** Angenommen im Sinn der Statistik: Pa. Iv. und Kt. Iv. mit dem Status «Folge gegeben»; Mo. und Po. mit dem Status «Angenommen» oder «Überwiesen an den Bundesrat». Dieselbe Regel gilt für die Vergleichsgesamtheit; Basis ist der Statusverlauf in Curia Vista. Gezählt werden nur erledigte Geschäfte.

| Art | direkte Vorstösse | davon erledigt | davon angenommen | alle Vorstösse der Art | davon erledigt | davon angenommen | Anteil angenommen (Gesamtheit) | erwartet bei gleicher Artenmischung |
|---|---|---|---|---|---|---|---|---|
| Mo. | 6 | 6 | 1 | 11550 | 10448 | 1768 | 16.9 % | 1.02 |
| Po. | 3 | 3 | 1 | 5209 | 4682 | 2116 | 45.2 % | 1.36 |
| Pa. Iv. | 28 | 27 | 6 | 2579 | 2445 | 474 | 19.4 % | 5.23 |
| Kt. Iv. | 0 | 0 | 0 | 597 | 550 | 56 | 10.2 % | 0.0 |
| alle | 37 | 36 | 8 | 19935 | 18125 | 4414 | 24.4 % | 7.6 |

Direkte Vorstösse: 8 von 36 erledigten angenommen (22.2 %), Vergleichsgesamtheit 4414 von 18125 (24.4 %); bei der Artenmischung der direkten Vorstösse wären 7.6 angenommene zu erwarten. Nur im Erstrat angenommen: 0. Ausgang aller direkten Vorstösse: Folge gegeben 6, angenommen 2, hängig 1, keine Folge gegeben 21, nicht angenommen 7.

**Was die Suche nicht abdeckt.**

- Durchsucht wurden Titel und eingereichter Wortlaut der deutschen Fassung. Begründungen, Bundesratsantworten und Ratsdebatten wurden nicht durchsucht; ein Vorstoss mit allgemeinem Titel und Wortlaut ohne die gewählten Stichwörter fehlt.
- Nur änderungsfordernde Geschäftsarten: Motion, Postulat, Parlamentarische Initiative, Standesinitiative. Interpellationen, Anfragen, Petitionen und Bundesratsgeschäfte (zum Beispiel die Totalrevision des Beschaffungsrechts, 17.019) sind nicht erfasst.
- Zeitfenster 2000 bis 2025 nach Einreichungsdatum; frühere Vorstösse (zum Beispiel 95.3113 zur Offenlegung von Einkommen und Vermögen) sind ausgeschlossen.
- Kantonale und kommunale Vorstösse sind nicht in Curia Vista und nicht erfasst; für die Vergabelücke auf kantonaler und kommunaler Ebene bleibt das Fenster leer.
- Sammelvorlagen (zum Beispiel 16.457) gelten als Umsetzungsvehikel und sind nicht als eigener Versuch gezählt; ihre Inhalte werden über die Einzelinitiativen geführt.
- Der Ausgang stammt aus dem Statusverlauf von Curia Vista; er unterscheidet Ablehnung, Abschreibung und Rückzug nicht, und «Folge gegeben» oder «angenommen» heisst nicht, dass die Reform in Kraft trat.
- Abstimmungen liegen nur vor, wo der Rat elektronisch abstimmte; die Bedeutung von Ja und Nein steht nicht immer in Curia Vista und wird nicht gedeutet. Ständeratsabstimmungen per Handzeichen fehlen.

## Reformgeschichte insgesamt

51 verschiedene Geschäfte (Curia Vista), nach Art und Ausgang:

| Art | Anzahl |
|---|---|
| Geschäft des Bundesrates | 1 |
| Motion | 14 |
| Parlamentarische Initiative | 30 |
| Postulat | 6 |

| Ausgang (aus dem Statusverlauf) | Anzahl |
|---|---|
| Erstrat angenommen, Zweitrat nicht | 2 |
| Folge gegeben | 6 |
| angenommen | 3 |
| erledigt | 1 |
| hängig | 1 |
| keine Folge gegeben | 23 |
| nicht angenommen | 15 |

## Wer eine parlamentarische Intervention verfasst hat

<a id="gap_intervention_drafting"></a>

**Frage.** Welche Angabe zur Urheberschaft einer Intervention oder eines Entwurfs enthält ein Bundesregister?

**Was nicht erfasst ist.** Verzeichnet sind die einreichende Person und die Mitunterzeichnenden, nicht aber, wer den Text verfasst hat, in wessen Auftrag und mit welchem Mandat. Auch für Entwürfe der Verwaltung gibt es kein Register der beteiligten externen Stellen; nur 7,7 % der untersuchten Botschaften legen externe Mitwirkung am Entwurf selbst offen.

**Rechtsgrundlage.**

- ParlG Art. 11: Offenlegungspflicht der Ratsmitglieder: berufliche Tätigkeiten, Gremien, Beratungs- und Expertentätigkeiten, Interessengruppen, Bundesorgane. Keine Kategorie «Auftragstexte» oder «Verfasser von Vorstössen». [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut Abs. 1 Bst. a-e und Abs. 1bis auf Fedlex gelesen.

**Belege** (Datei, Pfad):

- Anteil der ausgewerteten Botschaften, die externe Mitwirkung am Entwurf offenlegen: 7,7 % (`lead_extracts.json`, `files["pre_draft.json"].values["coverage.share"]`; effect)
- Botschaften mit offengelegter externer Mitwirkung: 23 (`lead_extracts.json`, `files["pre_draft.json"].values["coverage.messages_disclosing_external_participation"]`; effect)
- Gelesene Botschaften im Index: 300 (`lead_extracts.json`, `files["pre_draft.json"].values["coverage.messages_read"]`; effect)
- Was fehlt (Beschreibung des Projekts): Who drafted a parliamentary intervention (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[0].fact"]`; context)
- Was die Register stattdessen verzeichnen: the submitting member and any co-signatories — never the author (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[0].registers_record"]`; context)
- Begründung im Datensatz: kein Register der Beteiligten am Vorentwurf: The pre-draft is where Swiss lobbying is most effective and least visible. There is no register of who takes part, no rule on who is admitted, and — per Transparency International Switzerland — no ... (`lead_extracts.json`, `files["pre_draft.json"].values["why_it_matters"]`; context)

**Basisrate.** Die Rate misst die Selbstauskunft von Botschaften, nicht den Umfang externer Mitwirkung. Ein niedriger Wert zeigt, dass das Register fehlt und die Botschaft die einzige Spur ist, nicht dass wenig mitgewirkt wird.

**Reformvorschlag.** Pflichtfeld «Verfasser/Auftraggeber» bei jeder Intervention (Name der verfassenden Stelle oder «eigene Ausarbeitung»), plus ein Verzeichnis der externen Stellen, die an Vorentwürfen der Verwaltung mitwirken (Gremium, Organisation, Zeitraum).

Schliesst: Auftragsarbeit an Vorstössen und Entwürfen wird als Feld sichtbar, ohne Lobbyisten zu registrieren.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- EU-Parlament: Berichterstatter weisen im Bericht ihre Treffen mit Interessenvertretern aus (legislativer Fussabdruck); Kontext, keine Aussage über Wirkung.

**Reformgeschichte (Curia Vista).** 2 von 2 kuratierten Geschäften abgerufen; nach Art: Motion 1, Parlamentarische Initiative 1; nach Ausgang: keine Folge gegeben 1, nicht angenommen 1.

- 19.491 (Pa. Iv., 2019-09-27, adjacent): Mit dem "legislativen Fussabdruck" das Vertrauen in Verwaltung und Parlament stärken. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2021-03-15 (Nationalrat, Frühjahrssession 2021): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 122, Nein 68, Enthaltung 0, nicht abgestimmt 10.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 29 | 0 | 0 | 2 |
    | FDP-Liberale Fraktion | 29 | 0 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 50 | 1 | 0 | 4 |
    | Grüne Fraktion | 0 | 30 | 0 | 0 |
    | Grünliberale Fraktion | 14 | 0 | 0 | 2 |
    | Sozialdemokratische Fraktion | 0 | 37 | 0 | 2 |
- 24.4235 (Mo., 2024-09-27, adjacent): Plattform für den Schriftverkehr zwischen Lobbys und Parlamentsmitgliedern zugunsten der Transparenz. Status: Erledigt; Ausgang: nicht angenommen.
  - 2025-03-19 (Nationalrat, Frühjahrssession 2025): (ohne Titel). Ja = Annahme der Motion (gemäss Antrag der Urheberin); Nein = Ablehnung der Motion (gemäss Antrag des Büros). Total Ja 67, Nein 115, Enthaltung 2, nicht abgestimmt 16.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 18 | 2 | 4 |
    | FDP-Liberale Fraktion | 0 | 25 | 0 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 0 | 63 | 0 | 4 |
    | Grüne Fraktion | 23 | 0 | 0 | 0 |
    | Grünliberale Fraktion | 0 | 9 | 0 | 2 |
    | Sozialdemokratische Fraktion | 37 | 0 | 0 | 4 |

**Frühere Reformversuche (WP14).** 1 direkte Geschäfte; 2 verwandte (nicht gezählt); 11 Treffer verworfen (von 14 geprüften). Ausgang der direkten: keine Folge gegeben 1; 1 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [19.491](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20190491) | Pa. Iv. | Mit dem "legislativen Fussabdruck" das Vertrauen in Verwaltung und Parlament stärken | 2019-09-27 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Verlangt, in den Erläuterungen zu Vernehmlassungsvorlagen die verwaltungsexternen Fachpersonen und Interessenvertretenden offenzulegen, die am Vorentwurf mitgewirkt haben; das ist genau das fehlende Verzeichnis der Mitwirkenden am Entwurf. |

- 19.491:
  - 2021-03-15 Nationalrat, (ohne Titel): Ja 122, Nein 68, Enthaltung 0, nicht abgestimmt 10. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 29/0/0; FDP-Liberale Fraktion 29/0/0; Fraktion der Schweizerischen Volkspartei 50/1/0; Grüne Fraktion 0/30/0; Grünliberale Fraktion 14/0/0; Sozialdemokratische Fraktion 0/37/0.

Verwandt, nicht gezählt:

- [19.3541](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20193541) (Po., 2019-06-04, nicht angenommen): Vorstösse mit Co-Autorenschaft. Co-Autorenschaft bei Vorstössen: betrifft, wer als Urheber geführt wird, nicht, wer den Text verfasst oder in Auftrag gegeben hat.
- [24.4235](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20244235) (Mo., 2024-09-27, nicht angenommen): Plattform für den Schriftverkehr zwischen Lobbys und Parlamentsmitgliedern zugunsten der Transparenz. Plattform für den Schriftverkehr zwischen Lobbys und Ratsmitgliedern (Abstimmungsempfehlungen, Einladungen): macht Einfluss auf Parlamentarier sichtbar, nicht aber, wer einen Vorstoss verfasst hat.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Autorenschaft, Verfasser, Ghostwrit, Vorstoss+Lobby, Vorstöss+Transparenz, Vorstösse+Interessenvertret, Fussabdruck; Wortlaut: Vorstoss+Lobbyist, Vorstöss+Lobbyist, Vorstoss+Ghostwrit, Vorstösse+Autor, Vorstoss+Verfasser, Vorstösse+von Dritten, Vorstoss+Mitarbeit, Vorentwurf+Interessenvertret.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Die Register nennen die einreichende Person, nicht die verfassende Stelle; bei Entwürfen der Verwaltung nennt nur ein Bruchteil der Botschaften (7,7 %) externe Mitwirkung. Die Kette von privatem Interesse zum Text ist an dieser Stelle nicht sichtbar.

**Vorbehalte.**

- Die Botschaftsanalyse liest Selbstauskünfte der Verwaltung; Organisationsnamen in den Passagen sind per Muster extrahiert und unzuverlässig.
- Die Lücke ist in der Literatur lange dokumentiert; dieses Projekt zitiert sie, es hat sie nicht entdeckt.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Geschenke, Einladungen und Reisen von Dritten

<a id="gap_gifts_hospitality"></a>

**Frage.** Welche Angabe zu Geschenken und gesponserten Einladungen enthält das Register der Interessenbindungen?

**Was nicht erfasst ist.** Das Register kennt pro Mandat nur die Angabe bezahlt oder ehrenamtlich, keinen Betrag. Geschenke, Einladungen und gesponserte Reisen sind in Art. 11 ParlG keine Meldekategorie. Offizielle Auslandreisen sind separat geregelt und nicht Teil dieser Lücke.

**Rechtsgrundlage.**

- ParlG Art. 11 Abs. 1 Bst. a-e, Abs. 1bis: Meldekategorien sind Tätigkeiten und Gremien; für Mandate nach Bst. b-e wird nur angegeben, ob sie ehrenamtlich oder bezahlt sind. Geschenke und Einladungen kommen im Wortlaut nicht vor. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen; die Aussage über das Fehlen ist ein Befund aus diesem Wortlaut.
- VPiB Art. 9a: Die Parlamentsdienste führen ein öffentliches Register über amtliche Auslandreisen von Ratsmitgliedern (Organ, Grund, Zielort, Teilnehmende, jährliche Kosten). [geprüft auf Fedlex (Fassung vom 2021-11-01, abgerufen 2026-12-02)] Wortlaut von Art. 9a auf Fedlex gelesen (SR 171.117).

**Belege** (Datei, Pfad):

- Was die Register verzeichnen: a paid/unpaid flag on a declared mandate, and no amount (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[1].registers_record"]`; context)
- Beschreibung der Lücke: Gifts and hospitality accepted from third parties (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[1].fact"]`; context)
- Belegt durch (Quelle im Datensatz): GRECO has asked Switzerland since 2017 to add gifts and sponsored trips to the declaration forms; the 2022 addendum still rates the recommendation only partly implemented. Official foreign TRAVEL i... (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[1].shown_by"]`; context)

**Basisrate.** Eine Basisrate existiert nicht, weil das Register keine Felder dafür hat; das ist selbst der Befund.

**Reformvorschlag.** Meldekategorie «Geschenke, Einladungen, gesponserte Reisen von Dritten über einem Bagatellwert» in Art. 11 ParlG, mit Geber, Anlass und Wertklasse.

Schliesst: Sachleistungen Dritter an Ratsmitglieder werden öffentlich sichtbar.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- EU-Parlament: Der Verhaltenskodex für Abgeordnete regelt Geschenke und Einladungen oberhalb eines Wertes; Kontext, nicht gegen die Primärquelle geprüft.
- GRECO (Europarat): Die vierte Evaluierungsrunde zur Schweiz (Bericht 2016, Addenda 2022 und 2024) betrifft die Korruptionsprävention bei Parlamentsmitgliedern; ob und wie sie Regeln zu Geschenken und gesponserten Reisen empfiehlt, wurde nicht gegen den Wortlaut geprüft (nicht verifiziert). Kontext.

**Reformgeschichte (Curia Vista).** 5 von 5 kuratierten Geschäften abgerufen; nach Art: Motion 1, Parlamentarische Initiative 4; nach Ausgang: keine Folge gegeben 4, nicht angenommen 1.

- 06.480 (Pa. Iv., 2006-12-14, direct): Geschenke und andere unentgeltliche Leistungen an Parlamentarierinnen und Parlamentarier. Status: Erledigt; Ausgang: keine Folge gegeben.
- 15.453 (Pa. Iv., 2015-06-18, direct): Mehr Transparenz. Regelung für Informationsreisen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2016-06-16 (Nationalrat, Sommersession 2016): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 113, Nein 71, Enthaltung 1, nicht abgestimmt 15.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 19 | 3 | 0 | 0 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 6 | 1 | 0 | 1 |
    | FDP-Liberale Fraktion | 25 | 3 | 0 | 5 |
    | Fraktion BD | 4 | 0 | 0 | 3 |
    | Fraktion der Schweizerischen Volkspartei | 58 | 8 | 1 | 1 |
    | Grüne Fraktion | 0 | 11 | 0 | 1 |
    | Grünliberale Fraktion | 1 | 6 | 0 | 0 |
    | Sozialdemokratische Fraktion | 0 | 39 | 0 | 4 |
- 18.4349 (Mo., 2018-12-14, direct): Transparenz auch bei Lobby-Reisen. Status: Erledigt; Ausgang: nicht angenommen.
- 18.490 (Pa. Iv., 2018-12-14, direct): Mehr Transparenz. Regelung für Lobbyreisen. Status: Erledigt; Ausgang: keine Folge gegeben.
- 18.492 (Pa. Iv., 2018-12-14, direct): Transparenz auch bei Lobbyreisen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2020-09-10 (Nationalrat, Herbstsession 2020): (ohne Titel). Ja = Proposition de la majorité (ne pas donner suite); Nein = Proposition de la minorité (donner suite). Total Ja 107, Nein 73, Enthaltung 1, nicht abgestimmt 19.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 21 | 3 | 0 | 7 |
    | FDP-Liberale Fraktion | 24 | 1 | 1 | 3 |
    | Fraktion der Schweizerischen Volkspartei | 47 | 2 | 0 | 6 |
    | Grüne Fraktion | 0 | 29 | 0 | 1 |
    | Grünliberale Fraktion | 15 | 0 | 0 | 1 |
    | Sozialdemokratische Fraktion | 0 | 38 | 0 | 1 |

**Frühere Reformversuche (WP14).** 7 direkte Geschäfte; 1 verwandte (nicht gezählt); 10 Treffer verworfen (von 18 geprüften). Ausgang der direkten: keine Folge gegeben 6, nicht angenommen 1; 4 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [06.480](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20060480) | Pa. Iv. | Geschenke und andere unentgeltliche Leistungen an Parlamentarierinnen und Parlamentarier | 2006-12-14 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 0 | Öffentliches Register über Geschenke und private Leistungen an Parlamentsmitglieder. |
| [10.419](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20100419) | Pa. Iv. | Für mehr Transparenz bei Einkünften, Entschädigungen und anderen Vorteilen von Mitgliedern der eidgenössischen Räte | 2010-03-18 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Offenlegung von Einkünften, Entschädigungen und anderen Vorteilen von Ratsmitgliedern (Art. 11 ParlG). |
| [11.463](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20110463) | Pa. Iv. | Offenlegungspflicht für Ratsmitglieder | 2011-06-17 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Verfassungsänderung: Offenlegung von Nebeneinkünften und erhaltenen Geschenken nach Geldwert und Herkunft. |
| [15.453](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150453) | Pa. Iv. | Mehr Transparenz. Regelung für Informationsreisen | 2015-06-18 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Regelung für Einladungen von Interessenorganisationen zu Informationsreisen (Kosten selber tragen); Reisen von Dritten sind Teil der Lücke. |
| [18.4349](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20184349) | Mo. | Transparenz auch bei Lobby-Reisen | 2018-12-14 | Einzelmitglied (Nationalrat) | nicht angenommen | 0 | Motion zur Transparenz bei Lobby-Reisen (Titel; Text in Curia Vista leer). |
| [18.490](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20180490) | Pa. Iv. | Mehr Transparenz. Regelung für Lobbyreisen | 2018-12-14 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 0 | Regelung für Lobbyreisen: Einladungen von Interessenorganisationen nur bei Selbstzahlung. |
| [18.492](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20180492) | Pa. Iv. | Transparenz auch bei Lobbyreisen | 2018-12-14 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Öffentliches Register über Reisen von Ratsmitgliedern auf Einladung von Behörden und Interessengruppen. |

- 10.419:
  - 2011-04-12 Nationalrat, (ohne Titel): Ja 100, Nein 59, Enthaltung 0, nicht abgestimmt 41. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 1/1/0; FDP-Liberale Fraktion 27/2/0; Fraktion BD 3/0/0; Fraktion CVP/EVP/glp 20/3/0; Fraktion der Schweizerischen Volkspartei 49/2/0; Fraktionslos 0/1/0; Grüne Fraktion 0/19/0; Sozialdemokratische Fraktion 0/31/0.
- 11.463:
  - 2012-03-16 Nationalrat, (ohne Titel): Ja 96, Nein 84, Enthaltung 16, nicht abgestimmt 4. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 8/0/0; FDP-Liberale Fraktion 25/3/2; Fraktion BD 5/2/1; Fraktion CVP-EVP 18/3/2; Fraktion der Schweizerischen Volkspartei 40/4/11; Fraktionslos 0/1/0; Grüne Fraktion 0/14/0; Grünliberale Fraktion 0/11/0; Sozialdemokratische Fraktion 0/46/0.
- 15.453:
  - 2016-06-16 Nationalrat, (ohne Titel): Ja 113, Nein 71, Enthaltung 1, nicht abgestimmt 15. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 19/3/0; Die Mitte-Fraktion. Die Mitte. EVP. 6/1/0; FDP-Liberale Fraktion 25/3/0; Fraktion BD 4/0/0; Fraktion der Schweizerischen Volkspartei 58/8/1; Grüne Fraktion 0/11/0; Grünliberale Fraktion 1/6/0; Sozialdemokratische Fraktion 0/39/0.
- 18.492:
  - 2020-09-10 Nationalrat, (ohne Titel): Ja 107, Nein 73, Enthaltung 1, nicht abgestimmt 19. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 21/3/0; FDP-Liberale Fraktion 24/1/1; Fraktion der Schweizerischen Volkspartei 47/2/0; Grüne Fraktion 0/29/0; Grünliberale Fraktion 15/0/0; Sozialdemokratische Fraktion 0/38/0.

Verwandt, nicht gezählt:

- [15.452](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150452) (Pa. Iv., 2015-06-18, keine Folge gegeben): Mehr Transparenz. Regelung bei Spenden. Spenden an Ratsmitglieder für die politische Tätigkeit: verwandt (Zuwendungen), aber Politikfinanzierung, nicht Geschenke oder Einladungen an Amtsträger.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Geschenk, Lobbyreise, Lobby-Reise, Informationsreise, Gratisreise, Einladung+Parlament, Vorteile+Parlament; Wortlaut: Geschenke+Ratsmitglieder, Geschenke+Parlamentarier, Einladungen+Ratsmitglieder, Einladungen+Parlamentarier, Reisen+Lobby, Reisen+Interessenbindung, Reisen+Ratsmitglieder, Geschenke+Behördenmitglieder, Zuwendungen+Parlamentarier, Zuwendungen+Ratsmitglieder.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Das Register hat kein Feld für Geschenke oder Einladungen; ob und wie oft sie vorkommen, lässt sich aus Registerdaten nicht beurteilen. Das ist eine Aussage über die Struktur des Registers, nicht über das Verhalten Einzelner.

**Vorbehalte.**

- Keine Zahl zur Häufigkeit: Die Lücke ist belegt durch die Registerstruktur und durch Empfehlungen, nicht durch Messung.
- Das Projekt behauptet nicht, dass Geschenke häufig oder problematisch sind.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Kapitalbeteiligungen von Ratsmitgliedern

<a id="gap_member_shareholdings"></a>

**Frage.** Welche Angabe zu Kapitalbeteiligungen an Unternehmen enthält das Register der Interessenbindungen?

**Was nicht erfasst ist.** Art. 11 ParlG knüpft an Tätigkeiten in Gremien an, nicht an Eigentum. Wer eine Beteiligung an einem regulierten Unternehmen hält, ohne dort ein Amt auszuüben, ist nicht meldepflichtig. Der Vorstoss für eine Meldepflicht bei Medienbeteiligungen wurde vom Nationalrat abgelehnt.

**Rechtsgrundlage.**

- ParlG Art. 11 Abs. 1 Bst. b: Gemeldet werden Tätigkeiten in Führungs- und Aufsichtsgremien sowie Beiräten; Eigentum ohne Gremienfunktion ist kein Tatbestand. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen. Ob blosse Gesellschafter ohne Gremienfunktion erfasst sind, ist nicht abschliessend geklärt.
- OR Art. 734d: Bei Gesellschaften mit börsenkotierten Aktien sind im Vergütungsbericht die Beteiligungsrechte und Optionen jedes Mitglieds des Verwaltungsrats, der Geschäftsleitung und des Beirats mit Namen und Funktion anzugeben. Die Offenlegung liegt damit bei der Gesellschaft, nicht beim Aktionär. [geprüft auf Fedlex (Fassung vom 2026-10-01, abgerufen 2026-12-02)] Wortlaut auf Fedlex gelesen. Der frühere Art. 663c OR ist seit dem 1. Januar 2023 aufgehoben (Aktienrechtsrevision); die Pflicht gilt nur für Gesellschaften mit börsenkotierten Aktien (Art. 732 OR), nicht für Gesellschafter von nicht kotierten Unternehmen.

**Belege** (Datei, Pfad):

- Was die Register verzeichnen: functions only. Art. 11 ParlG attaches to an office in a body, not to ownership (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[2].registers_record"]`; context)
- Beschreibung der Lücke: A member's capital holdings in a regulated company (`lead_extracts.json`, `files["leads.json"].values["three_things_no_swiss_federal_register_records[2].fact"]`; context)

**Basisrate.** Eine Basisrate existiert nicht; die Lücke ist rechtlich bewusst gezogen und von der Rats-Mehrheit bestätigt worden.

**Reformvorschlag.** Meldepflicht für Beteiligungen ab einer Schwelle (Anteil oder Wertklasse) an Unternehmen in Branchen, die der Kommission des Mitglieds unterstehen, mit Ausnahmeklausel für kollektive Anlagen.

Schliesst: Finanzielle Eigeninteressen ohne Amt werden sichtbar.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Deutschland: Der Bundestag kennt Anzeigepflichten für Beteiligungen an Kapital- und Personengesellschaften ab einem Anteil; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 4 von 4 kuratierten Geschäften abgerufen; nach Art: Motion 1, Parlamentarische Initiative 3; nach Ausgang: Folge gegeben 1, keine Folge gegeben 2, nicht angenommen 1.

- 06.462 (Pa. Iv., 2006-10-02, adjacent): Offenlegung der finanziellen Interessenbindungen. Status: Erledigt; Ausgang: keine Folge gegeben.
- 07.467 (Pa. Iv., 2007-09-26, adjacent): Finanzielle Auswirkung von Interessenbindungen. Status: Erledigt; Ausgang: Folge gegeben.
  - 2009-03-11 (Nationalrat, Frühjahrssession 2009): (ohne Titel). Ja = Proposition de la majorité (donner suite); Nein = Proposition de la minorité/Fluri (ne pas donner suite). Total Ja 101, Nein 69, Enthaltung 3, nicht abgestimmt 27.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 0 | 2 | 0 | 0 |
    | FDP-Liberale Fraktion | 1 | 25 | 0 | 9 |
    | Fraktion BD | 0 | 4 | 0 | 1 |
    | Fraktion CVP/EVP/glp | 4 | 24 | 2 | 4 |
    | Fraktion der Schweizerischen Volkspartei | 39 | 13 | 1 | 6 |
    | Fraktionslos | 0 | 1 | 0 | 0 |
    | Grüne Fraktion | 20 | 0 | 0 | 2 |
    | Sozialdemokratische Fraktion | 37 | 0 | 0 | 5 |
- 11.4209 (Mo., 2011-12-23, adjacent): Den Einfluss auf Medien als Interessenbindung offenlegen. Status: Erledigt; Ausgang: nicht angenommen.
  - 2013-03-22 (Nationalrat, Frühjahrssession 2013): (ohne Titel). Ja = Antrag der Mehrheit (Ablehnung der Motion); Nein = Antrag der Minderheit (Annahme der Motion). Total Ja 88, Nein 79, Enthaltung 10, nicht abgestimmt 23.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 3 | 4 | 1 | 0 |
    | FDP-Liberale Fraktion | 23 | 0 | 3 | 4 |
    | Fraktion BD | 3 | 1 | 2 | 3 |
    | Fraktion CVP-EVP | 12 | 5 | 4 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 47 | 1 | 0 | 8 |
    | Fraktionslos | 0 | 1 | 0 | 0 |
    | Grüne Fraktion | 0 | 13 | 0 | 2 |
    | Grünliberale Fraktion | 0 | 11 | 0 | 1 |
    | Sozialdemokratische Fraktion | 0 | 43 | 0 | 3 |
- 21.474 (Pa. Iv., 2021-06-18, adjacent): Mehr Transparenz in der Politikfinanzierung. Offenlegung der grossen Geldflüsse an Parlamentsmitglieder. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2022-12-13 (Nationalrat, Wintersession 2022): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 95, Nein 89, Enthaltung 5, nicht abgestimmt 11.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 21 | 5 | 1 | 4 |
    | FDP-Liberale Fraktion | 28 | 1 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 46 | 4 | 0 | 5 |
    | Grüne Fraktion | 0 | 30 | 0 | 0 |
    | Grünliberale Fraktion | 0 | 11 | 4 | 1 |
    | Sozialdemokratische Fraktion | 0 | 38 | 0 | 1 |

**Frühere Reformversuche (WP14).** 2 direkte Geschäfte; 1 verwandte (nicht gezählt); 14 Treffer verworfen (von 17 geprüften). Ausgang der direkten: keine Folge gegeben 1, nicht angenommen 1; 1 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [01.3124](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20013124) | Po. | Interessenbindungen, Löhne und Vermögen der Parlamentarier. Transparenz | 2001-03-21 | Einzelmitglied (Nationalrat) | nicht angenommen | 0 | Verlangt Transparenz über Interessenbindungen, Löhne und Vermögen der Parlamentarier; Vermögen schliesst Beteiligungen ein. |
| [18.476](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20180476) | Pa. Iv. | Für eine transparentere Offenlegung der Interessenbindungen von Parlamentsmitgliedern | 2018-12-13 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Offenlegung nach dem Muster des Europarats, ausdrücklich auch Aktionärsstellungen in privaten und öffentlichen Körperschaften. |

- 18.476:
  - 2020-09-07 Nationalrat, (ohne Titel): Ja 113, Nein 67, Enthaltung 9, nicht abgestimmt 11. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 25/0/4; FDP-Liberale Fraktion 27/0/1; Fraktion der Schweizerischen Volkspartei 49/2/3; Grüne Fraktion 0/28/0; Grünliberale Fraktion 12/0/1; Sozialdemokratische Fraktion 0/37/0.

Verwandt, nicht gezählt:

- [11.4209](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20114209) (Mo., 2011-12-23, nicht angenommen): Den Einfluss auf Medien als Interessenbindung offenlegen. Strenge Themenprüfung (WP33): Offenlegung des Einflusses auf Medien: betrifft Medienbindungen, nicht Kapitalbeteiligungen allgemein.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Beteiligung+Parlament, Beteiligung+Ratsmitglied, Aktien+Parlament, Aktien+Ratsmitglied, Vermögen+Parlament, Vermögen+Ratsmitglied, finanziell+Interessenbindung, finanziell+Parlament, Nebenämter; Wortlaut: Aktien+Ratsmitglieder, Beteiligungen+Ratsmitglieder, Beteiligungen+Parlamentarier, Aktienbesitz+Parlament, Vermögen+Ratsmitglieder, Vermögen+Parlamentarier, Beteiligungen+Interessenbindung, Kapitalbeteiligung+Interessenbindung, Vermögensverhältnisse+Parlament, Interessenbindung+Aktionär.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Beteiligungen ohne Gremienfunktion sind weder meldepflichtig noch im Register; aus den Registern lässt sich finanzielles Eigeninteresse über Eigentum nicht ablesen.

**Vorbehalte.**

- Keine Zahl zur Häufigkeit von Beteiligungen.
- Eine Beteiligung ist rechtmässig und im Milizsystem normal; die Lücke betrifft Sichtbarkeit, nicht Verhalten.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Einkommen aus Mandaten in Bandbreiten

<a id="gap_mandate_income_bands"></a>

**Frage.** Welche Angabe zur Höhe der Vergütung enthält das Register der Interessenbindungen?

**Was nicht erfasst ist.** Gemeldet wird nur, ob ein Mandat bezahlt oder ehrenamtlich ist. Eine Betragsangabe oder Bandbreite fehlt. Bei den Gremien der Bundesverwaltung und verwandten Strukturen ist ein erheblicher Teil der Einträge als bezahlt markiert (39,4 %), ohne dass die Höhe erkennbar wäre.

**Rechtsgrundlage.**

- ParlG Art. 11 Abs. 1bis: Bei Tätigkeiten nach Abs. 1 Bst. b-e ist anzugeben, ob das Mandat ehrenamtlich oder bezahlt ist; Spesen fallen nicht in Betracht. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.
- ParlG Art. 11 Abs. 2: Die Parlamentsdienste erstellen ein öffentliches Register über die Angaben. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.

**Belege** (Datei, Pfad):

- Als bezahlt deklarierte Einträge in Bundesgremien-Strukturen: 43 (`advisory_bodies.json`, `coverage.paid_declarations`; effect)
- Deklarationen, die einer Bundesgremien-Struktur zugeordnet sind: 109 (`advisory_bodies.json`, `coverage.matching_an_advisory_structure`; effect)
- Anteil bezahlt unter diesen Einträgen: 39,4 % (`advisory_bodies.json`, `coverage.share_paid`; effect)
- Was das Register zu einem Beiratssitz nicht verzeichnet (Befund des Datensatzes): The register does not record what an advisory seat involves: no time commitment, no fee, no minutes. A seat that means one dinner a year and a seat that means monthly influence over an association'... (`advisory_bodies.json`, `caveats[2]`; context)

**Basisrate.** Der Anteil bezahlter Mandate ist die Ausgangslage: Bezahlte Mandate sind im Milizparlament üblich und kein Hinweis auf Fehlverhalten. Er zeigt, wie viele Einträge ohne Betrag bleiben.

**Reformvorschlag.** Pflichtfeld «Einkommensklasse pro Jahr» je bezahltem Mandat (zum Beispiel Stufen von gering bis hoch), jährlich zum Stichtag nach Art. 11 Abs. 1 ParlG; Summenklasse pro Mitglied.

Schliesst: Das Gewicht bezahlter Mandate wird erkennbar, ohne genaue Beträge offenzulegen (Verhältnismässigkeit im Milizsystem).

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Deutschland: Nebeneinkünfte von Bundestagsabgeordneten werden in zehn Stufen veröffentlicht; Kontext, nicht gegen die Primärquelle geprüft.
- EU-Parlament: Abgeordnete melden Nebeneinkünfte in Bandbreiten; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 15 von 15 kuratierten Geschäften abgerufen; nach Art: Motion 1, Parlamentarische Initiative 13, Postulat 1; nach Ausgang: Folge gegeben 1, hängig 1, keine Folge gegeben 11, nicht angenommen 2.

- 95.3113 (Mo., 1995-03-14, direct): Offenlegung von Einkommen und Vermögen der Parlamentsmitglieder. Status: Erledigt; Ausgang: nicht angenommen.
- 01.3124 (Po., 2001-03-21, direct): Interessenbindungen, Löhne und Vermögen der Parlamentarier. Transparenz. Status: Erledigt; Ausgang: nicht angenommen.
- 10.419 (Pa. Iv., 2010-03-18, direct): Für mehr Transparenz bei Einkünften, Entschädigungen und anderen Vorteilen von Mitgliedern der eidgenössischen Räte. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2011-04-12 (Nationalrat, Sondersession April 2011): (ohne Titel). Ja = Proposition de la majorité (ne pas donner suite); Nein = Proposition de la minorité (donner suite). Total Ja 100, Nein 59, Enthaltung 0, nicht abgestimmt 41.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 1 | 1 | 0 | 1 |
    | FDP-Liberale Fraktion | 27 | 2 | 0 | 6 |
    | Fraktion BD | 3 | 0 | 0 | 2 |
    | Fraktion CVP/EVP/glp | 20 | 3 | 0 | 9 |
    | Fraktion der Schweizerischen Volkspartei | 49 | 2 | 0 | 10 |
    | Fraktionslos | 0 | 1 | 0 | 0 |
    | Grüne Fraktion | 0 | 19 | 0 | 3 |
    | Sozialdemokratische Fraktion | 0 | 31 | 0 | 10 |
- 12.423 (Pa. Iv., 2012-03-16, adjacent): Interessenbindungen. Unterscheidung zwischen bezahlten und ehrenamtlichen Tätigkeiten. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2014-06-02 (Nationalrat, Sommersession 2014): (ohne Titel). Ja = Antrag der Kommission (keine Folge geben); Nein = Antrag der Urheberin (Folge geben). Total Ja 109, Nein 77, Enthaltung 0, nicht abgestimmt 14.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 0 | 0 | 1 |
    | FDP-Liberale Fraktion | 23 | 5 | 0 | 2 |
    | Fraktion BD | 9 | 0 | 0 | 0 |
    | Fraktion CVP-EVP | 22 | 0 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 48 | 7 | 0 | 2 |
    | Grüne Fraktion | 0 | 12 | 0 | 3 |
    | Grünliberale Fraktion | 0 | 12 | 0 | 0 |
    | Sozialdemokratische Fraktion | 0 | 41 | 0 | 5 |
- 15.437 (Pa. Iv., 2015-06-10, adjacent): Register der Interessenbindungen. Unterscheidung von ehrenamtlichen und bezahlten Tätigkeiten. Status: Erledigt; Ausgang: Folge gegeben.
- 15.441 (Pa. Iv., 2015-06-16, direct): Offenlegungspflicht für Einkünfte aus Tätigkeiten, die unter die Offenlegungspflicht (Interessenbindungen) fallen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2016-06-13 (Nationalrat, Sommersession 2016): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 114, Nein 69, Enthaltung 1, nicht abgestimmt 16.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 17 | 3 | 0 | 2 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 1 | 0 | 0 |
    | FDP-Liberale Fraktion | 29 | 0 | 0 | 4 |
    | Fraktion BD | 6 | 0 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 51 | 14 | 1 | 2 |
    | Grüne Fraktion | 0 | 11 | 0 | 1 |
    | Grünliberale Fraktion | 4 | 0 | 0 | 3 |
    | Sozialdemokratische Fraktion | 0 | 40 | 0 | 3 |
- 15.446 (Pa. Iv., 2015-06-17, adjacent): Freiwillige Deklaration ehrenamtlicher und bezahlter Tätigkeiten, die unter die Offenlegungspflicht (Interessenbindungen) fallen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2016-06-13 (Nationalrat, Sommersession 2016): (ohne Titel). Ja = Antrag der Kommission (keine Folge geben); Nein = Antrag des Urhebers (Folge geben). Total Ja 104, Nein 73, Enthaltung 8, nicht abgestimmt 15.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 18 | 1 | 1 | 2 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 8 | 0 | 0 | 0 |
    | FDP-Liberale Fraktion | 28 | 0 | 1 | 4 |
    | Fraktion BD | 5 | 0 | 1 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 45 | 18 | 3 | 2 |
    | Grüne Fraktion | 0 | 11 | 0 | 1 |
    | Grünliberale Fraktion | 0 | 4 | 1 | 2 |
    | Sozialdemokratische Fraktion | 0 | 39 | 1 | 3 |
- 15.449 (Pa. Iv., 2015-06-18, direct): Transparenz der Einkünfte und Interessenbindungen der Parlamentsmitglieder. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2016-06-13 (Nationalrat, Sommersession 2016): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 124, Nein 60, Enthaltung 1, nicht abgestimmt 15.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 16 | 3 | 1 | 2 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 1 | 0 | 0 |
    | FDP-Liberale Fraktion | 29 | 0 | 0 | 4 |
    | Fraktion BD | 6 | 0 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 63 | 3 | 0 | 2 |
    | Grüne Fraktion | 0 | 11 | 0 | 1 |
    | Grünliberale Fraktion | 3 | 2 | 0 | 2 |
    | Sozialdemokratische Fraktion | 0 | 40 | 0 | 3 |
- 15.463 (Pa. Iv., 2015-06-19, direct): Parlamentarische Interessenbindungen mit der Angabe der finanziellen Entschädigungen ergänzen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2016-06-13 (Nationalrat, Sommersession 2016): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 119, Nein 62, Enthaltung 3, nicht abgestimmt 16.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 16 | 2 | 1 | 3 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 8 | 0 | 0 | 0 |
    | FDP-Liberale Fraktion | 29 | 0 | 0 | 4 |
    | Fraktion BD | 6 | 0 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 60 | 5 | 1 | 2 |
    | Grüne Fraktion | 0 | 11 | 0 | 1 |
    | Grünliberale Fraktion | 0 | 4 | 1 | 2 |
    | Sozialdemokratische Fraktion | 0 | 40 | 0 | 3 |
- 19.462 (Pa. Iv., 2019-06-20, direct): Schutz vor Korruption. Keine überrissenen Mandate für Parlamentarierinnen und Parlamentarier. Status: Erledigt; Ausgang: keine Folge gegeben.
- 19.473 (Pa. Iv., 2019-06-21, direct): Die Parlamentarische Versammlung des Europarates als Vorbild. Deklaration von Einkünften aus Mandaten und Tätigkeiten, die unter die Offenlegungspflicht fallen. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2021-03-09 (Nationalrat, Frühjahrssession 2021): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 100, Nein 80, Enthaltung 3, nicht abgestimmt 17.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 28 | 0 | 0 | 3 |
    | FDP-Liberale Fraktion | 25 | 0 | 1 | 3 |
    | Fraktion der Schweizerischen Volkspartei | 45 | 2 | 0 | 8 |
    | Grüne Fraktion | 0 | 30 | 0 | 0 |
    | Grünliberale Fraktion | 2 | 10 | 2 | 2 |
    | Sozialdemokratische Fraktion | 0 | 38 | 0 | 1 |
- 21.474 (Pa. Iv., 2021-06-18, direct): Mehr Transparenz in der Politikfinanzierung. Offenlegung der grossen Geldflüsse an Parlamentsmitglieder. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2022-12-13 (Nationalrat, Wintersession 2022): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 95, Nein 89, Enthaltung 5, nicht abgestimmt 11.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 21 | 5 | 1 | 4 |
    | FDP-Liberale Fraktion | 28 | 1 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 46 | 4 | 0 | 5 |
    | Grüne Fraktion | 0 | 30 | 0 | 0 |
    | Grünliberale Fraktion | 0 | 11 | 4 | 1 |
    | Sozialdemokratische Fraktion | 0 | 38 | 0 | 1 |
- 22.474 (Pa. Iv., 2022-09-29, direct): Ratsmitglieder, die für Krankenkassen lobbyieren, sollen wenigstens offenlegen müssen, wie hohe Entschädigungen sie von ihnen erhalten. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2023-03-15 (Nationalrat, Frühjahrssession 2023): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 69, Nein 106, Enthaltung 14, nicht abgestimmt 11.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 22 | 4 | 1 | 4 |
    | FDP-Liberale Fraktion | 18 | 6 | 3 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 19 | 29 | 5 | 2 |
    | Grüne Fraktion | 0 | 28 | 0 | 2 |
    | Grünliberale Fraktion | 10 | 1 | 5 | 0 |
    | Sozialdemokratische Fraktion | 0 | 38 | 0 | 1 |
- 22.485 (Pa. Iv., 2022-12-01, direct): Transparenz bei Einkünften aus Nebentätigkeiten von Parlamentarierinnen und Parlamentariern durch Spannbreiten. Status: Erledigt; Ausgang: keine Folge gegeben.
- 25.471 (Pa. Iv., 2025-09-24, direct): Deklarationspflicht für Einkünfte aus ausserparlamentarischen Mandaten nach Einkommensklassen. Status: In Nationalrat geplant; Ausgang: hängig.

**Frühere Reformversuche (WP14).** 16 direkte Geschäfte; 3 verwandte (nicht gezählt); 17 Treffer verworfen (von 36 geprüften). Ausgang der direkten: Folge gegeben 2, hängig 1, keine Folge gegeben 12, nicht angenommen 1; 11 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [01.3124](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20013124) | Po. | Interessenbindungen, Löhne und Vermögen der Parlamentarier. Transparenz | 2001-03-21 | Einzelmitglied (Nationalrat) | nicht angenommen | 0 | Löhne der Parlamentarier aus Interessenbindungen sollen offengelegt werden. |
| [06.462](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20060462) | Pa. Iv. | Offenlegung der finanziellen Interessenbindungen | 2006-10-02 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 0 | Bruttoeinkünfte pro Jahr und Mandat im Interessenregister ab einer Schwelle. |
| [07.467](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20070467) | Pa. Iv. | Finanzielle Auswirkung von Interessenbindungen | 2007-09-26 | Einzelmitglied (Nationalrat) | Folge gegeben | 1 | Jährliche Einkünfte aus jeder Interessenbindung melden. |
| [10.419](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20100419) | Pa. Iv. | Für mehr Transparenz bei Einkünften, Entschädigungen und anderen Vorteilen von Mitgliedern der eidgenössischen Räte | 2010-03-18 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Einkünfte, Entschädigungen und andere Vorteile zu Tätigkeiten nach Art. 11 ParlG melden. |
| [11.463](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20110463) | Pa. Iv. | Offenlegungspflicht für Ratsmitglieder | 2011-06-17 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Nebeneinkünfte nach Geldwert und Herkunft melden. |
| [12.423](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20120423) | Pa. Iv. | Interessenbindungen. Unterscheidung zwischen bezahlten und ehrenamtlichen Tätigkeiten | 2012-03-16 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Angabe, ob eine Tätigkeit entschädigt wird; Vorstufe der Bandbreiten, heute im Register umgesetzt. |
| [15.437](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150437) | Pa. Iv. | Register der Interessenbindungen. Unterscheidung von ehrenamtlichen und bezahlten Tätigkeiten | 2015-06-10 | Einzelmitglied (Nationalrat) | Folge gegeben | 0 | Unterscheidung ehrenamtlich und bezahlt im Register der Interessenbindungen. |
| [15.441](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150441) | Pa. Iv. | Offenlegungspflicht für Einkünfte aus Tätigkeiten, die unter die Offenlegungspflicht (Interessenbindungen) fallen | 2015-06-16 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Zehn Einkommensstufen für Einkünfte aus Tätigkeiten, die der Offenlegung unterliegen. |
| [15.446](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150446) | Pa. Iv. | Freiwillige Deklaration ehrenamtlicher und bezahlter Tätigkeiten, die unter die Offenlegungspflicht (Interessenbindungen) fallen | 2015-06-17 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Freiwillige Deklaration von Einkünften und ehrenamtlichen Tätigkeiten. |
| [15.449](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150449) | Pa. Iv. | Transparenz der Einkünfte und Interessenbindungen der Parlamentsmitglieder | 2015-06-18 | Fraktion Sozialdemokratische Fraktion (Nationalrat) | keine Folge gegeben | 1 | Meldung der Einkünfte aus Tätigkeiten und Interessenbindungen ab einer zu bestimmenden Höhe. |
| [15.463](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150463) | Pa. Iv. | Parlamentarische Interessenbindungen mit der Angabe der finanziellen Entschädigungen ergänzen | 2015-06-19 | Fraktion Grüne Fraktion (Nationalrat) | keine Folge gegeben | 1 | Angabe des finanziellen Rahmens der Entschädigung zu jeder Interessenbindung. |
| [19.473](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20190473) | Pa. Iv. | Die Parlamentarische Versammlung des Europarates als Vorbild. Deklaration von Einkünften aus Mandaten und Tätigkeiten, die unter die Offenlegungspflicht fallen | 2019-06-21 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Deklaration von Einkünften aus Mandaten nach dem Vorbild der Parlamentarischen Versammlung des Europarats. |
| [21.474](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20210474) | Pa. Iv. | Mehr Transparenz in der Politikfinanzierung. Offenlegung der grossen Geldflüsse an Parlamentsmitglieder | 2021-06-18 | Fraktion Sozialdemokratische Fraktion (Nationalrat) | keine Folge gegeben | 1 | Angabe ehrenamtlich oder bezahlt, bei Entgelten über einer Schwelle der Betrag. |
| [22.474](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20220474) | Pa. Iv. | Ratsmitglieder, die für Krankenkassen lobbyieren, sollen wenigstens offenlegen müssen, wie hohe Entschädigungen sie von ihnen erhalten | 2022-09-29 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Offenlegung der Entschädigungen für Mandate bei Krankenversicherern und deren Dachorganisationen. |
| [22.485](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20220485) | Pa. Iv. | Transparenz bei Einkünften aus Nebentätigkeiten von Parlamentarierinnen und Parlamentariern durch Spannbreiten | 2022-12-01 | Einzelmitglied (Ständerat) | keine Folge gegeben | 0 | Bandbreiten (Spannen) der jährlichen Entschädigung je Tätigkeit; entspricht dem Reformvorschlag der Lücke. |
| [25.471](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20250471) | Pa. Iv. | Deklarationspflicht für Einkünfte aus ausserparlamentarischen Mandaten nach Einkommensklassen | 2025-09-24 | Einzelmitglied (Nationalrat) | hängig | 0 | Deklaration nach Einkommensklassen für Einkünfte aus ausserparlamentarischen Mandaten. |

- 07.467:
  - 2009-03-11 Nationalrat, (ohne Titel): Ja 101, Nein 69, Enthaltung 3, nicht abgestimmt 27. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 0/2/0; FDP-Liberale Fraktion 1/25/0; Fraktion BD 0/4/0; Fraktion CVP/EVP/glp 4/24/2; Fraktion der Schweizerischen Volkspartei 39/13/1; Fraktionslos 0/1/0; Grüne Fraktion 20/0/0; Sozialdemokratische Fraktion 37/0/0.
- 10.419:
  - 2011-04-12 Nationalrat, (ohne Titel): Ja 100, Nein 59, Enthaltung 0, nicht abgestimmt 41. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 1/1/0; FDP-Liberale Fraktion 27/2/0; Fraktion BD 3/0/0; Fraktion CVP/EVP/glp 20/3/0; Fraktion der Schweizerischen Volkspartei 49/2/0; Fraktionslos 0/1/0; Grüne Fraktion 0/19/0; Sozialdemokratische Fraktion 0/31/0.
- 11.463:
  - 2012-03-16 Nationalrat, (ohne Titel): Ja 96, Nein 84, Enthaltung 16, nicht abgestimmt 4. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 8/0/0; FDP-Liberale Fraktion 25/3/2; Fraktion BD 5/2/1; Fraktion CVP-EVP 18/3/2; Fraktion der Schweizerischen Volkspartei 40/4/11; Fraktionslos 0/1/0; Grüne Fraktion 0/14/0; Grünliberale Fraktion 0/11/0; Sozialdemokratische Fraktion 0/46/0.
- 12.423:
  - 2014-06-02 Nationalrat, (ohne Titel): Ja 109, Nein 77, Enthaltung 0, nicht abgestimmt 14. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 7/0/0; FDP-Liberale Fraktion 23/5/0; Fraktion BD 9/0/0; Fraktion CVP-EVP 22/0/0; Fraktion der Schweizerischen Volkspartei 48/7/0; Grüne Fraktion 0/12/0; Grünliberale Fraktion 0/12/0; Sozialdemokratische Fraktion 0/41/0.
- 15.437: Folge gegeben; ging in die Sammelvorlage 16.457 ein (deren Wortlaut nennt 15.437).
- 15.441:
  - 2016-06-13 Nationalrat, (ohne Titel): Ja 114, Nein 69, Enthaltung 1, nicht abgestimmt 16. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 17/3/0; Die Mitte-Fraktion. Die Mitte. EVP. 7/1/0; FDP-Liberale Fraktion 29/0/0; Fraktion BD 6/0/0; Fraktion der Schweizerischen Volkspartei 51/14/1; Grüne Fraktion 0/11/0; Grünliberale Fraktion 4/0/0; Sozialdemokratische Fraktion 0/40/0.
- 15.446:
  - 2016-06-13 Nationalrat, (ohne Titel): Ja 104, Nein 73, Enthaltung 8, nicht abgestimmt 15. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 18/1/1; Die Mitte-Fraktion. Die Mitte. EVP. 8/0/0; FDP-Liberale Fraktion 28/0/1; Fraktion BD 5/0/1; Fraktion der Schweizerischen Volkspartei 45/18/3; Grüne Fraktion 0/11/0; Grünliberale Fraktion 0/4/1; Sozialdemokratische Fraktion 0/39/1.
- 15.449:
  - 2016-06-13 Nationalrat, (ohne Titel): Ja 124, Nein 60, Enthaltung 1, nicht abgestimmt 15. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 16/3/1; Die Mitte-Fraktion. Die Mitte. EVP. 7/1/0; FDP-Liberale Fraktion 29/0/0; Fraktion BD 6/0/0; Fraktion der Schweizerischen Volkspartei 63/3/0; Grüne Fraktion 0/11/0; Grünliberale Fraktion 3/2/0; Sozialdemokratische Fraktion 0/40/0.
- 15.463:
  - 2016-06-13 Nationalrat, (ohne Titel): Ja 119, Nein 62, Enthaltung 3, nicht abgestimmt 16. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 16/2/1; Die Mitte-Fraktion. Die Mitte. EVP. 8/0/0; FDP-Liberale Fraktion 29/0/0; Fraktion BD 6/0/0; Fraktion der Schweizerischen Volkspartei 60/5/1; Grüne Fraktion 0/11/0; Grünliberale Fraktion 0/4/1; Sozialdemokratische Fraktion 0/40/0.
- 19.473:
  - 2021-03-09 Nationalrat, (ohne Titel): Ja 100, Nein 80, Enthaltung 3, nicht abgestimmt 17. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 28/0/0; FDP-Liberale Fraktion 25/0/1; Fraktion der Schweizerischen Volkspartei 45/2/0; Grüne Fraktion 0/30/0; Grünliberale Fraktion 2/10/2; Sozialdemokratische Fraktion 0/38/0.
- 21.474:
  - 2022-12-13 Nationalrat, (ohne Titel): Ja 95, Nein 89, Enthaltung 5, nicht abgestimmt 11. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 21/5/1; FDP-Liberale Fraktion 28/1/0; Fraktion der Schweizerischen Volkspartei 46/4/0; Grüne Fraktion 0/30/0; Grünliberale Fraktion 0/11/4; Sozialdemokratische Fraktion 0/38/0.
- 22.474:
  - 2023-03-15 Nationalrat, (ohne Titel): Ja 69, Nein 106, Enthaltung 14, nicht abgestimmt 11. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 22/4/1; FDP-Liberale Fraktion 18/6/3; Fraktion der Schweizerischen Volkspartei 19/29/5; Grüne Fraktion 0/28/0; Grünliberale Fraktion 10/1/5; Sozialdemokratische Fraktion 0/38/0.

Verwandt, nicht gezählt:

- [05.469](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20050469) (Pa. Iv., 2005-09-09, Folge gegeben): Offenlegung der Interessenbindungen. Revision des Parlamentsgesetzes. Strenge Themenprüfung (WP33): Allgemeine Revision der Offenlegung der Interessenbindungen; Einkünfte sind nicht der Kern.
- [16.3276](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20163276) (Po., 2016-04-26, angenommen): Sicherstellung der Offenlegung der Interessenbindungen. Sicherstellung der Offenlegung der Interessenbindungen: betrifft die Vollständigkeit der Meldungen, nicht die Höhe der Einkünfte.
- [19.462](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20190462) (Pa. Iv., 2019-06-20, keine Folge gegeben): Schutz vor Korruption. Keine überrissenen Mandate für Parlamentarierinnen und Parlamentarier. Deckelt Entschädigungen für Mandate auf die Höhe der Parlamentsentschädigung: begrenzt die Höhe, schafft aber keine Angabe im Register.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Einkünfte+Parlament, Einkünfte+Ratsmitglied, Einkünfte+Interessenbindung, Einkommen+Parlament, Einkommen+Ratsmitglied, Entschädigung+Interessenbindung, Mandat+Transparenz, Mandate+Transparenz, Nebeneinkünfte, bezahlt+Interessenbindung, ehrenamtlich+Interessenbindung, Interessenbindung+Offenlegung, Nebenämter; Wortlaut: Interessenbindung+Einkünfte, Interessenbindung+Einkommen, Interessenbindung+Honorar, Interessenbindung+entschädigt, Interessenbindung+bezahlt, Interessenbindung+Höhe, Mandate+Einkünfte+Ratsmitglieder, Parlamentarier+Einkünfte+offen, Interessenregister.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Das Register zeigt, ob ein Mandat bezahlt ist, nicht wie viel; wie stark finanzielle Bindungen ins Gewicht fallen, ist daraus nicht ablesbar.

**Vorbehalte.**

- Der Anteil bezahlter Einträge bezieht sich auf die Teilmenge, die einer Bundesgremien-Struktur zugeordnet werden konnte, nicht auf alle Mandate.
- Bezahlt heisst nicht unangemessen; die Zahl ist eine Ausgangslage.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Versionierte, maschinenlesbare Register

<a id="gap_register_versioning"></a>

**Frage.** Welche Register sind als historisierte, maschinenlesbare Daten verfügbar?

**Was nicht erfasst ist.** Das Zutrittsregister erscheint als PDF, das sich selbst überschreibt: Der amtliche Bestand zeigt nur den aktuellen Zustand. Die Reihe musste aus Web-Archiv-Schnappschüssen rekonstruiert werden. Kantonale Register der Interessenbindungen sind nur in wenigen Kantonen maschinenlesbar (3 von 26). Angaben zu Beruf und Interessenbindungen stehen in getrennten Registern; 67,1 % der deklarierten Arbeitgeber-Zeilen erscheinen im Interessenregister desselben Mitglieds nicht.

**Rechtsgrundlage.**

- ParlG Art. 69 Abs. 2: Personen mit Zutrittskarte und ihre Funktionen sind in ein öffentlich einsehbares Register einzutragen. Eine Pflicht zur Historisierung oder zu maschinenlesbarer Publikation steht nicht im Text. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.
- ParlG Art. 11 Abs. 2: Die Parlamentsdienste erstellen ein öffentliches Register; Format und Historie sind nicht geregelt. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.

**Belege** (Datei, Pfad):

- Aus dem Web-Archiv rekonstruierte Versionen des Zutrittsregisters: 53 (`badge_history.json`, `coverage.archived_versions`; effect)
- Davon lesbar: 48 (`badge_history.json`, `coverage.parsed`; effect)
- Erste rekonstruierte Version: 2017-02-15 (`badge_history.json`, `coverage.span[0]`; effect)
- Letzte rekonstruierte Version: 2026-02-16 (`badge_history.json`, `coverage.span[1]`; effect)
- Verschiedene Paare aus Passgebendem und Arbeitgeber, die in mindestens einer rekonstruierten Version vorkommen: 1’091 (`badge_history.json`, `coverage.distinct_sponsor_employer_relationships`; effect)
- Davon Paare, die in mindestens drei rekonstruierten Versionen vorkommen: 757 (`badge_history.json`, `relationships`; effect)
- Begründung im Datensatz: The federal register is republished as a PDF that overwrites its predecessor, so the official record shows only the current state. This series is reconstructed from Internet Archive captures. (`badge_history.json`, `why_this_is_not_otherwise_available`; context)
- Kantone mit maschinenlesbarem Register der Interessenbindungen (Nenner: alle Kantone, siehe unten): 3 (`lead_extracts.json`, `files["cantonal_findings.json"].values["coverage.cantons_publishing_a_machine_readable_register"]`; effect)
- Kantone insgesamt: 26 (`lead_extracts.json`, `files["cantonal_findings.json"].values["coverage.of_cantons"]`; effect)
- Anteil deklarierter Arbeitgeber-Zeilen, die im Interessenregister desselben Mitglieds nicht vorkommen: 67,1 % (`lead_extracts.json`, `files["occupation_findings.json"].values["findings.employer_invisible_in_the_interest_register.share_invisible"]`; effect)
- Berufsangaben mit Enddatum: 7 (`lead_extracts.json`, `files["occupation_findings.json"].values["census.rows_carrying_an_end_date"]`; effect)
- Berufsangaben insgesamt: 239 (`lead_extracts.json`, `files["occupation_findings.json"].values["census.rows"]`; effect)

**Basisrate.** Der Anteil der Arbeitgeber, die im Interessenregister nicht vorkommen, ist kein Verstoss: Beruf und Interessenbindung sind getrennte Pflichten (Datensatz-Hinweis). Er zeigt, wie unvollständig das Dokument ist, das die Öffentlichkeit tatsächlich liest.

**Reformvorschlag.** Pflicht der Parlamentsdienste, Zutritts-, Interessen- und Gruppenregister als versionierte offene Daten (stabile Kennung, Gültig-von/bis, Änderungsprotokoll, Schema) zu publizieren; ältere Stände bleiben abrufbar.

Schliesst: Veränderungen im Zeitverlauf werden belegbar, ohne dass Dritte Archive rekonstruieren müssen.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Deutschland: Das Lobbyregister des Bundestags wird als Datenbank mit Änderungshistorie geführt (Lobbyregistergesetz); Kontext, nicht gegen die Primärquelle geprüft.
- EU: Das Transparenzregister stellt Daten als offene Daten bereit; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 14 von 14 kuratierten Geschäften abgerufen; nach Art: Motion 5, Parlamentarische Initiative 8, Postulat 1; nach Ausgang: Erstrat angenommen, Zweitrat nicht 1, Folge gegeben 3, angenommen 1, keine Folge gegeben 5, nicht angenommen 4.

- 09.3835 (Mo., 2009-09-23, direct): Transparentes Lobbyregister. Status: Erledigt; Ausgang: nicht angenommen.
- 09.486 (Pa. Iv., 2009-09-24, direct): Lobbying und Transparenz im Bundeshaus. Status: Erledigt; Ausgang: keine Folge gegeben.
- 11.448 (Pa. Iv., 2011-06-15, direct): Lobbyismus im Schweizer Parlament. Transparenz und Regulierung. Status: Erledigt; Ausgang: keine Folge gegeben.
- 11.3871 (Mo., 2011-09-28, adjacent): Öffnung der Datenbestände des Bundes. Open Government Data. Status: Erledigt; Ausgang: Erstrat angenommen, Zweitrat nicht.
  - 2013-09-23 (Nationalrat, Herbstsession 2013): (ohne Titel). Ja = Annahme der Motion (Punkte 1 und 3); Nein = Ablehnung der Motion (Punkte 1 und 3). Total Ja 97, Nein 77, Enthaltung 4, nicht abgestimmt 22.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 2 | 3 | 1 | 2 |
    | FDP-Liberale Fraktion | 23 | 2 | 0 | 5 |
    | Fraktion BD | 0 | 8 | 0 | 1 |
    | Fraktion CVP-EVP | 6 | 14 | 1 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 1 | 50 | 0 | 5 |
    | Fraktionslos | 0 | 0 | 0 | 1 |
    | Grüne Fraktion | 11 | 0 | 0 | 4 |
    | Grünliberale Fraktion | 11 | 0 | 0 | 1 |
    | Sozialdemokratische Fraktion | 43 | 0 | 2 | 1 |
- 12.430 (Pa. Iv., 2012-05-03, direct): Interessenvertretung im Bundeshaus. Klare Spielregeln und Transparenz. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2014-06-02 (Nationalrat, Sommersession 2014): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 113, Nein 66, Enthaltung 7, nicht abgestimmt 14.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 0 | 0 | 1 |
    | FDP-Liberale Fraktion | 21 | 3 | 4 | 2 |
    | Fraktion BD | 1 | 7 | 1 | 0 |
    | Fraktion CVP-EVP | 19 | 2 | 1 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 53 | 2 | 0 | 2 |
    | Grüne Fraktion | 0 | 11 | 1 | 3 |
    | Grünliberale Fraktion | 12 | 0 | 0 | 0 |
    | Sozialdemokratische Fraktion | 0 | 41 | 0 | 5 |
- 13.4040 (Mo., 2013-12-02, adjacent): Gleichbehandlung aller Organe bei der Publikation der Interessenbindungen. Status: Erledigt; Ausgang: angenommen.
- 14.472 (Pa. Iv., 2014-12-12, direct): Mehr Transparenz bei der Offenlegung der Interessenbindungen von Ratsmitgliedern. Status: Erledigt; Ausgang: Folge gegeben.
- 15.3453 (Mo., 2015-05-06, direct): Eidgenössische Räte. Transparentes Lobbyregister. Status: Erledigt; Ausgang: nicht angenommen.
  - 2016-09-14 (Nationalrat, Herbstsession 2016): (ohne Titel). Ja = Annahme der Motion; Nein = Ablehnung der Motion. Total Ja 70, Nein 105, Enthaltung 0, nicht abgestimmt 25.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 1 | 18 | 0 | 3 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 0 | 7 | 0 | 1 |
    | FDP-Liberale Fraktion | 0 | 27 | 0 | 6 |
    | Fraktion BD | 0 | 6 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 21 | 43 | 0 | 4 |
    | Grüne Fraktion | 6 | 3 | 0 | 3 |
    | Grünliberale Fraktion | 5 | 0 | 0 | 2 |
    | Sozialdemokratische Fraktion | 37 | 1 | 0 | 5 |
- 15.433 (Pa. Iv., 2015-06-03, direct): Transparenz über die Mandate von Lobbyisten im Bundeshaus. Status: Erledigt; Ausgang: Folge gegeben.
- 15.438 (Pa. Iv., 2015-06-10, direct): Eine Regelung für transparentes Lobbying im eidgenössischen Parlament. Status: Erledigt; Ausgang: Folge gegeben.
  - 2019-12-02 (Nationalrat, Wintersession 2019): Eintreten (gilt auch für Entwurf 2 Verordnung zum Parlamentsgesetz und über die Parlamentsverwaltung). Ja = Antrag der Mehrheit (Festhalten = Nichteintreten); Nein = Antrag der Minderheit (Eintreten). Total Ja 66, Nein 107, Enthaltung 4, nicht abgestimmt 23.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 13 | 8 | 2 | 8 |
    | FDP-Liberale Fraktion | 11 | 10 | 1 | 7 |
    | Fraktion der Schweizerischen Volkspartei | 42 | 8 | 1 | 4 |
    | Grüne Fraktion | 0 | 27 | 0 | 3 |
    | Grünliberale Fraktion | 0 | 15 | 0 | 1 |
    | Sozialdemokratische Fraktion | 0 | 39 | 0 | 0 |
- 15.464 (Pa. Iv., 2015-06-19, adjacent): Transparenz über das Lobbying via Tages-Zugangsbewilligungen der Parlamentarierinnen und Parlamentarier. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2017-03-15 (Nationalrat, Frühjahrssession 2017): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 112, Nein 53, Enthaltung 2, nicht abgestimmt 33.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 20 | 0 | 0 | 2 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 4 | 0 | 0 | 4 |
    | FDP-Liberale Fraktion | 23 | 2 | 1 | 7 |
    | Fraktion BD | 5 | 1 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 54 | 4 | 1 | 9 |
    | Grüne Fraktion | 0 | 10 | 0 | 2 |
    | Grünliberale Fraktion | 6 | 0 | 0 | 1 |
    | Sozialdemokratische Fraktion | 0 | 36 | 0 | 7 |
- 15.4055 (Mo., 2015-09-25, adjacent): Interessenbindungen vor und nicht erst nach den Wahlen offenlegen. Status: Erledigt; Ausgang: nicht angenommen.
  - 2016-09-14 (Nationalrat, Herbstsession 2016): (ohne Titel). Ja = Annahme der Motion; Nein = Ablehnung der Motion. Total Ja 69, Nein 119, Enthaltung 2, nicht abgestimmt 10.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 1 | 18 | 1 | 2 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 1 | 7 | 0 | 0 |
    | FDP-Liberale Fraktion | 0 | 28 | 0 | 5 |
    | Fraktion BD | 3 | 3 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 4 | 63 | 1 | 0 |
    | Grüne Fraktion | 11 | 0 | 0 | 1 |
    | Grünliberale Fraktion | 6 | 0 | 0 | 1 |
    | Sozialdemokratische Fraktion | 43 | 0 | 0 | 0 |
- 17.4192 (Po., 2017-12-14, adjacent): Open Data. Bestandsaufnahme der Datenfreigabe durch die Bundesverwaltung. Status: Erledigt; Ausgang: nicht angenommen.
- 18.476 (Pa. Iv., 2018-12-13, direct): Für eine transparentere Offenlegung der Interessenbindungen von Parlamentsmitgliedern. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2020-09-07 (Nationalrat, Herbstsession 2020): (ohne Titel). Ja = Proposition de la majorité (ne pas donner suite) ; Nein = Proposition de la minorité (donner suite). Total Ja 113, Nein 67, Enthaltung 9, nicht abgestimmt 11.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 25 | 0 | 4 | 2 |
    | FDP-Liberale Fraktion | 27 | 0 | 1 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 49 | 2 | 3 | 1 |
    | Grüne Fraktion | 0 | 28 | 0 | 2 |
    | Grünliberale Fraktion | 12 | 0 | 1 | 3 |
    | Sozialdemokratische Fraktion | 0 | 37 | 0 | 2 |

**Frühere Reformversuche (WP14).** 3 direkte Geschäfte; 8 verwandte (nicht gezählt); 32 Treffer verworfen (von 43 geprüften). Ausgang der direkten: Folge gegeben 2, keine Folge gegeben 1; 1 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [14.472](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20140472) | Pa. Iv. | Mehr Transparenz bei der Offenlegung der Interessenbindungen von Ratsmitgliedern | 2014-12-12 | Einzelmitglied (Nationalrat) | Folge gegeben | 0 | Im Register der Interessenbindungen sollen Arbeitgeber und Funktion genannt werden; betrifft die getrennten Angaben zu Beruf und Interessenbindungen. |
| [15.433](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150433) | Pa. Iv. | Transparenz über die Mandate von Lobbyisten im Bundeshaus | 2015-06-03 | Einzelmitglied (Nationalrat) | Folge gegeben | 0 | Lobbyisten mit Zutrittskarte sollen im bestehenden öffentlichen Zutrittsregister ihre Mandate angeben: ändert den Inhalt des veröffentlichten Registers. |
| [15.464](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150464) | Pa. Iv. | Transparenz über das Lobbying via Tages-Zugangsbewilligungen der Parlamentarierinnen und Parlamentarier | 2015-06-19 | Fraktion Grüne Fraktion (Nationalrat) | keine Folge gegeben | 1 | Neben der Liste der dauerhaften Zutrittsberechtigungen soll auch die Liste der temporären veröffentlicht werden. |

- 14.472: Folge gegeben; ging in die Sammelvorlage 16.457 ein. Dort lehnte der Nationalrat laut SDA-Meldung in Curia Vista die Angabe des Arbeitgebers im Register mit 104 zu 80 Stimmen ab.
- 15.464:
  - 2017-03-15 Nationalrat, (ohne Titel): Ja 112, Nein 53, Enthaltung 2, nicht abgestimmt 33. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 20/0/0; Die Mitte-Fraktion. Die Mitte. EVP. 4/0/0; FDP-Liberale Fraktion 23/2/1; Fraktion BD 5/1/0; Fraktion der Schweizerischen Volkspartei 54/4/1; Grüne Fraktion 0/10/0; Grünliberale Fraktion 6/0/0; Sozialdemokratische Fraktion 0/36/0.

Verwandt, nicht gezählt:

- [09.3835](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20093835) (Mo., 2009-09-23, nicht angenommen): Transparentes Lobbyregister. Schaffung eines neuen verbindlichen Lobbyistenregisters: neues Register, nicht Versionierung oder Offenheit der bestehenden.
- [09.486](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20090486) (Pa. Iv., 2009-09-24, keine Folge gegeben): Lobbying und Transparenz im Bundeshaus. Eigene Akkreditierung für Lobbyisten mit öffentlichem Register: neues Register.
- [11.448](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20110448) (Pa. Iv., 2011-06-15, keine Folge gegeben): Lobbyismus im Schweizer Parlament. Transparenz und Regulierung. Akkreditierung und öffentliches, laufend aktualisiertes Register der Akkreditierungen: Lobbyregulierung, nicht Versionierung der bestehenden Register.
- [12.430](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20120430) (Pa. Iv., 2012-05-03, keine Folge gegeben): Interessenvertretung im Bundeshaus. Klare Spielregeln und Transparenz. Allgemeine Spielregeln für Interessenvertretung im Bundeshaus.
- [13.4040](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20134040) (Mo., 2013-12-02, angenommen): Gleichbehandlung aller Organe bei der Publikation der Interessenbindungen. Veröffentlichung der Interessenbindungen von Leitungsorganen von Bundesanstalten: anderes Register.
- [15.3453](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20153453) (Mo., 2015-05-06, nicht angenommen): Eidgenössische Räte. Transparentes Lobbyregister. Wiederholung von 09.3835 (Lobbyistenregister): neues Register, nicht Versionierung der bestehenden.
- [15.438](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20150438) (Pa. Iv., 2015-06-10, Folge gegeben): Eine Regelung für transparentes Lobbying im eidgenössischen Parlament. Akkreditierung von Lobbyisten und öffentliches Register: Lobbyregulierung, nicht Versionierung.
- [15.4055](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20154055) (Mo., 2015-09-25, nicht angenommen): Interessenbindungen vor und nicht erst nach den Wahlen offenlegen. Register der Interessenbindungen auf Kandidierende ausweiten: erweitert den Personenkreis, nicht die Versionierung.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Lobbyregister, Lobbying, Lobbyist, Lobbyismus, Interessenbindung+Register, Zutritt+Parlament, Zugang+Bundeshaus, Zugangsberechtigung+Parlament, Zutrittsbadge, Tages-Zugangsbewilligung, Tageskarte, Interessenvertretung+Transparenz, Register+Interessen, Interessenregister, Register+Parlament, Zutritt; Wortlaut: Register der Interessenbindungen+Version, Register+Interessenbindungen+maschinenlesbar, Register+Interessenbindungen+Archiv, Zutrittsberechtigung+Register, Zugangsbadge+Lobbyist, Lobbyregister, Register der Lobbyisten, Lobbyistenregister, Register der Interessenbindungen, Zutrittskarte, Zutrittsberechtigung, Lobbyisten+Zutritt.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Wer wissen will, wer wann Zugang hatte, findet im amtlichen Bestand nur den aktuellen Zustand; ältere Stände existieren nur, weil sie aus Archiven rekonstruiert wurden (48 lesbare Versionen).

**Vorbehalte.**

- Die Rekonstruktion hängt vom Web-Archiv ab; Lücken in den Schnappschüssen sind möglich.
- Der Arbeitgeber-Anteil ist ein Mindestwert für Unvollständigkeit; der Abgleich unterschätzt eher als er überschätzt.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Legislativer Fussabdruck für Entwürfe der Verwaltung

<a id="gap_legislative_footprint"></a>

**Frage.** Welche Spuren hinterlässt das Mitwirken privater Stellen an Entwürfen der Verwaltung im Verfahren?

**Was nicht erfasst ist.** Es gibt kein Verzeichnis, wer wann an einem Entwurf beteiligt war oder wen die Verwaltung angehört hat. Sichtbar sind nur die Vernehmlassung (bei den seit dem 1. April 2016 eröffneten Verfahren liegt die Frist bei 11,8 % unter dem damals geltenden Minimum, 118 von 1’001; bei den von 2005 bis März 2016 eröffneten bei 51,8 % unter drei Monaten) und einzelne Sätze in Botschaften (7,7 % offenbaren externe Mitwirkung). Teilnehmerlisten waren nur in 68 von 150 untersuchten Berichten lesbar.

**Rechtsgrundlage.**

- VlG Art. 7: Die Vernehmlassungsfrist beträgt mindestens drei Monate (so seit 1. April 2016; von 2005 bis 2016: drei Monate) und wird über Ferien- und Feiertage verlängert; seit 2016 verlängert sich die Mindestfrist um drei Wochen über den 15. Juli bis 15. August, um zwei Wochen über Weihnachten und Neujahr und um eine Woche über Ostern. Bei Dringlichkeit kann sie ausnahmsweise verkürzt werden. [geprüft auf Fedlex (Fassung vom 2023-12-04, abgerufen 2026-12-02)] Wortlaut beider Fassungen auf Fedlex gelesen (Fassung 2005: Abs. 2 und 3; Fassung 2016: Abs. 3 und 4, AS 2016 925).
- ParlG Art. 11 Abs. 1 Bst. c, e: Beratungs- und Expertentätigkeiten für Bundesstellen und Mitwirkung in Bundesorganen sind meldepflichtig, aber nur für Ratsmitglieder, nicht für Dritte im Entwurfsprozess. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.

**Belege** (Datei, Pfad):

- Vernehmlassungen mit Eröffnung seit dem 1. April 2016: Anteil mit Frist unter dem damals geltenden Minimum (VlG Art. 7 Abs. 3): 11,8 % (`consultation_periods.json`, `results.regimes.vlg_2016.pct_below_minimum`; effect)
- Vernehmlassungen seit dem 1. April 2016 mit Frist unter dem Minimum: 118 (`consultation_periods.json`, `results.regimes.vlg_2016.below_minimum`; effect)
- Vernehmlassungen mit Eröffnung seit dem 1. April 2016 und datierter Frist: 1’001 (`consultation_periods.json`, `results.regimes.vlg_2016.consultations`; effect)
- Vernehmlassungen mit Eröffnung vom 1. September 2005 bis 31. März 2016: Anteil mit Frist unter drei Monaten (VlG Art. 7 Abs. 2): 51,8 % (`consultation_periods.json`, `results.regimes.vlg_2005.pct_below_minimum`; effect)
- Vernehmlassungen von 2005 bis März 2016 mit Frist unter drei Monaten: 573 (`consultation_periods.json`, `results.regimes.vlg_2005.below_minimum`; effect)
- Vernehmlassungen mit Eröffnung vom 1. September 2005 bis 31. März 2016 und datierter Frist: 1’107 (`consultation_periods.json`, `results.regimes.vlg_2005.consultations`; effect)
- Vernehmlassungen vor dem 1. September 2005 (kein Minimum unterstellt, nicht beurteilt): 430 (`consultation_periods.json`, `results.regimes.before_vlg.consultations`; context)
- Anteil der ausgewerteten Botschaften, die externe Mitwirkung am Entwurf offenlegen: 7,7 % (`lead_extracts.json`, `files["pre_draft.json"].values["coverage.share"]`; effect)
- Untersuchte Vernehmlassungsberichte: 150 (`respondents.json`, `coverage.reports_examined`; effect)
- Berichte mit lesbarer Teilnehmerliste: 68 (`respondents.json`, `coverage.parsed`; effect)

**Basisrate.** Der Anteil kurzer Fristen wird je nach Regelzeitraum getrennt ausgewiesen, weil das Minimum sich geändert hat: bis 31. März 2016 drei Monate, seither drei Monate plus gesetzliche Verlängerungen. Er ist eine Ausgangslage für Fristenfragen, kein Urteil über einzelne Verfahren; eine Verkürzung ist bei Dringlichkeit zulässig. Vernehmlassungen vor dem 1. September 2005 (430) werden nicht beurteilt.

**Reformvorschlag.** Legislativer Fussabdruck: Für jede Vorlage der Verwaltung ein öffentliches Verzeichnis der angehörten und beteiligten externen Stellen (Organisation, Datum, Form, Dokument), mit der Botschaft zu publizieren; für parlamentarische Kommissionen analog die angehörten Organisationen.

Schliesst: Der Weg privater Interessen in den Entwurf wird nachvollziehbar.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- EU-Parlament: Berichterstatter legen ihre Treffen mit Interessenvertretern im Bericht offen (legislativer Fussabdruck); Kontext, nicht gegen die Primärquelle geprüft.
- Deutschland: Das Lobbyregistergesetz verlangt Angaben zu Stellungnahmen und Gutachten im Gesetzgebungsverfahren; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 6 von 6 kuratierten Geschäften abgerufen; nach Art: Motion 3, Parlamentarische Initiative 1, Postulat 2; nach Ausgang: angenommen 1, keine Folge gegeben 1, nicht angenommen 4.

- 09.4011 (Po., 2009-11-25, adjacent): Transparenz bei den Expertenmandaten der Bundesverwaltung. Status: Erledigt; Ausgang: angenommen.
- 09.4063 (Mo., 2009-12-03, adjacent): Eintrag in die Listen der Vernehmlassungsteilnehmerinnen und -teilnehmer. Mehr Transparenz. Status: Erledigt; Ausgang: nicht angenommen.
- 17.3095 (Mo., 2017-03-13, adjacent): Erstellung eines öffentlichen Registers über die Interessenbindungen der in die Vorbereitung politischer Entscheide eingebundenen Bundesangestellten. Status: Erledigt; Ausgang: nicht angenommen.
  - 2018-03-06 (Nationalrat, Frühjahrssession 2018): (ohne Titel). Ja = Adopter la motion; Nein = Rejeter la motion. Total Ja 77, Nein 112, Enthaltung 4, nicht abgestimmt 7.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 1 | 16 | 0 | 3 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 0 | 10 | 0 | 0 |
    | FDP-Liberale Fraktion | 11 | 20 | 1 | 1 |
    | Fraktion BD | 0 | 7 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 63 | 3 | 0 | 2 |
    | Grüne Fraktion | 0 | 12 | 0 | 0 |
    | Grünliberale Fraktion | 0 | 7 | 0 | 0 |
    | Sozialdemokratische Fraktion | 2 | 37 | 3 | 1 |
- 17.3423 (Po., 2017-06-12, direct): Transparenz auch beim Verwaltungslobbying. Status: Erledigt; Ausgang: nicht angenommen.
  - 2019-06-13 (Nationalrat, Sommersession 2019): (ohne Titel). Ja = Accettare il postulato; Nein = Respingere il postulato. Total Ja 61, Nein 112, Enthaltung 2, nicht abgestimmt 24.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 0 | 15 | 0 | 1 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 1 | 10 | 0 | 2 |
    | FDP-Liberale Fraktion | 0 | 24 | 0 | 9 |
    | Fraktion BD | 0 | 6 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 60 | 0 | 1 | 7 |
    | Grüne Fraktion | 0 | 10 | 1 | 1 |
    | Grünliberale Fraktion | 0 | 7 | 0 | 1 |
    | Sozialdemokratische Fraktion | 0 | 40 | 0 | 2 |
- 19.491 (Pa. Iv., 2019-09-27, direct): Mit dem "legislativen Fussabdruck" das Vertrauen in Verwaltung und Parlament stärken. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2021-03-15 (Nationalrat, Frühjahrssession 2021): (ohne Titel). Ja = Antrag der Mehrheit (keine Folge geben); Nein = Antrag der Minderheit (Folge geben). Total Ja 122, Nein 68, Enthaltung 0, nicht abgestimmt 10.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 29 | 0 | 0 | 2 |
    | FDP-Liberale Fraktion | 29 | 0 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 50 | 1 | 0 | 4 |
    | Grüne Fraktion | 0 | 30 | 0 | 0 |
    | Grünliberale Fraktion | 14 | 0 | 0 | 2 |
    | Sozialdemokratische Fraktion | 0 | 37 | 0 | 2 |
- 24.4235 (Mo., 2024-09-27, adjacent): Plattform für den Schriftverkehr zwischen Lobbys und Parlamentsmitgliedern zugunsten der Transparenz. Status: Erledigt; Ausgang: nicht angenommen.
  - 2025-03-19 (Nationalrat, Frühjahrssession 2025): (ohne Titel). Ja = Annahme der Motion (gemäss Antrag der Urheberin); Nein = Ablehnung der Motion (gemäss Antrag des Büros). Total Ja 67, Nein 115, Enthaltung 2, nicht abgestimmt 16.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 7 | 18 | 2 | 4 |
    | FDP-Liberale Fraktion | 0 | 25 | 0 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 0 | 63 | 0 | 4 |
    | Grüne Fraktion | 23 | 0 | 0 | 0 |
    | Grünliberale Fraktion | 0 | 9 | 0 | 2 |
    | Sozialdemokratische Fraktion | 37 | 0 | 0 | 4 |

**Frühere Reformversuche (WP14).** 4 direkte Geschäfte; 2 verwandte (nicht gezählt); 6 Treffer verworfen (von 12 geprüften). Ausgang der direkten: angenommen 1, keine Folge gegeben 1, nicht angenommen 2; 2 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [09.4011](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20094011) | Po. | Transparenz bei den Expertenmandaten der Bundesverwaltung | 2009-11-25 | Einzelmitglied (Nationalrat) | angenommen | 0 | Bericht, der Transparenz über Expertenmandate und Beratungsdienstleistungen der Bundesverwaltung schafft. |
| [09.4063](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20094063) | Mo. | Eintrag in die Listen der Vernehmlassungsteilnehmerinnen und -teilnehmer. Mehr Transparenz | 2009-12-03 | Einzelmitglied (Nationalrat) | nicht angenommen | 0 | Listen der Vernehmlassungsadressaten allgemein zugänglich machen. |
| [17.3423](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20173423) | Po. | Transparenz auch beim Verwaltungslobbying | 2017-06-12 | Einzelmitglied (Nationalrat) | nicht angenommen | 1 | Bericht darüber, wie Akteure der Bundesverwaltung Gesetzgebungsprozesse formell und informell beeinflussen. |
| [19.491](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20190491) | Pa. Iv. | Mit dem "legislativen Fussabdruck" das Vertrauen in Verwaltung und Parlament stärken | 2019-09-27 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 1 | Der Vorstoss heisst «legislativer Fussabdruck»: Dokumentation der externen Mitwirkung in allen wichtigen Phasen des Gesetzgebungsprozesses. |

- 17.3423:
  - 2019-06-13 Nationalrat, (ohne Titel): Ja 61, Nein 112, Enthaltung 2, nicht abgestimmt 24. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 0/15/0; Die Mitte-Fraktion. Die Mitte. EVP. 1/10/0; FDP-Liberale Fraktion 0/24/0; Fraktion BD 0/6/0; Fraktion der Schweizerischen Volkspartei 60/0/1; Grüne Fraktion 0/10/1; Grünliberale Fraktion 0/7/0; Sozialdemokratische Fraktion 0/40/0.
- 19.491:
  - 2021-03-15 Nationalrat, (ohne Titel): Ja 122, Nein 68, Enthaltung 0, nicht abgestimmt 10. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 29/0/0; FDP-Liberale Fraktion 29/0/0; Fraktion der Schweizerischen Volkspartei 50/1/0; Grüne Fraktion 0/30/0; Grünliberale Fraktion 14/0/0; Sozialdemokratische Fraktion 0/37/0.

Verwandt, nicht gezählt:

- [17.3095](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20173095) (Mo., 2017-03-13, nicht angenommen): Erstellung eines öffentlichen Registers über die Interessenbindungen der in die Vorbereitung politischer Entscheide eingebundenen Bundesangestellten. Register der Interessenbindungen von Bundesangestellten, die Entscheide vorbereiten: Personenregister, kein Verzeichnis der Beteiligten je Vorlage.
- [24.4235](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20244235) (Mo., 2024-09-27, nicht angenommen): Plattform für den Schriftverkehr zwischen Lobbys und Parlamentsmitgliedern zugunsten der Transparenz. Plattform für den Schriftverkehr zwischen Lobbys und Ratsmitgliedern: betrifft das Parlament, nicht Entwürfe der Verwaltung.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Fussabdruck, Verwaltungslobbying, Verwaltungs-Lobbying, Vernehmlassung+Transparenz, Expertenkommission+Transparenz, Expertengruppe+Transparenz, Gesetzgebung+Transparenz, Gesetzgebungsprozess+Transparenz, Expertenmandat, Verwaltung+Lobby, Gesetzgebung+Einfluss, Gesetzgebung+Interessen, Botschaft+Interessen; Wortlaut: Fussabdruck+Gesetz, Lobbying+Bundesverwaltung, Lobbyisten+Bundesverwaltung, Verwaltung+Lobbyist+Gesetz, Botschaft+Lobbyist, Entwurf+Interessenvertreter, Vernehmlassung+Teilnehmer+Transparenz, Kontakte+Bundesverwaltung+Lobby.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Der Entwurfsprozess der Verwaltung hinterlässt ausserhalb der Vernehmlassung kaum Register-Spuren; selbst dort ist die Teilnehmerliste oft nicht lesbar (68 von 150).

**Vorbehalte.**

- Die Fristzahlen gelten je Regelzeitraum (Eröffnungsdatum); für die Zeit vor dem 1. September 2005 wird kein Minimum unterstellt. Seit 2016 werden die gesetzlichen Verlängerungen nur gezählt, wenn die Frist die genannte Zeit vollständig umfasst; das Ergebnis ist eher unterschätzt.
- Die Botschaftsanalyse ist eine Untergrenze: Nicht jede externe Mitwirkung wird in der Botschaft erwähnt.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Finanzierung der Sekretariate parlamentarischer Gruppen

<a id="gap_group_secretariat_funding"></a>

**Frage.** Welche Angabe zu Träger und Finanzierung des Sekretariats einer parlamentarischen Gruppe enthält das Gruppenregister?

**Was nicht erfasst ist.** Das Register nennt die Gruppe, ihre Mitglieder und eine Kontaktstelle. Wer das Sekretariat führt, steht dort häufig als Adresse, wer es bezahlt und zu welchen Bedingungen, nicht. Für 81,3 % der Gruppen wird das Sekretariat von einer externen Organisation gestellt; dass das die Regel ist, folgt aus dem Milizsystem, macht aber die Finanzierung zur entscheidenden, nicht erfassten Angabe.

**Rechtsgrundlage.**

- ParlG Art. 63 Abs. 2: Die Gruppen melden Konstituierung und Mitglieder den Parlamentsdiensten; diese führen ein öffentliches Register. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.
- ParlG Art. 63 Abs. 3: Die Gruppen erhalten, soweit möglich, administrative Arbeitserleichterungen und Sitzungszimmer; kein Budget, keine Offenlegung ihrer Finanzierung. [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Wortlaut gelesen.
- BPR Art. 76b, 76c: Offenlegungspflichten gelten für Parteien und für Kampagnen; parlamentarische Gruppen und ihre Sekretariatsträger sind nicht erfasst. [geprüft auf Fedlex (Fassung vom 2022-10-23, abgerufen 2026-12-02)] Wortlaut gelesen; die Aussage über das Fehlen der Gruppen ist ein Befund aus diesem Wortlaut.

**Belege** (Datei, Pfad):

- Anteil registrierter Gruppen mit Sekretariat durch eine externe Organisation: 81,3 % (`lead_extracts.json`, `files["refutations.json"].values["refutations[0].base_rate"]`; base_rate)
- Wahrscheinlichkeit, dass zwei zufällig gezogene Ratsmitglieder mindestens eine Gruppe teilen: 82,0 % (`lead_extracts.json`, `files["refutations.json"].values["refutations[1].base_rate"]`; base_rate)
- Zurückgezogene Aussage, die diese Rate widerlegt: In all 23 attributed slates the group's secretariat is provided by an outside organisation (`lead_extracts.json`, `files["refutations.json"].values["refutations[0].kills.claimed"]`; refuted_claim) <!-- st-rules: quotes-retraction -->
- Untersuchte Gruppen: 137 (`lead_extracts.json`, `files["group_findings.json"].values["census.subject_groups"]`; effect)
- Gruppen mit erkennbarem Sekretariatsträger: 115 (`lead_extracts.json`, `files["group_findings.json"].values["census.groups_with_an_identified_host"]`; effect)
- Unternehmen, die das Sekretariat einer parlamentarischen Gruppe führen: 5 (`lead_extracts.json`, `files["group_findings.json"].values["findings.secretariats_provided_by_a_company.count"]`; effect)
- Gruppen mit Sekretariat durch ein Unternehmen (Gruppen, nicht Unternehmen): 13 (`lead_extracts.json`, `files["group_findings.json"].values["findings.secretariats_provided_by_a_company.groups|sum_len_groups"]`; effect)
- Anteil dieser Gruppen an allen untersuchten Gruppen (ohne bilaterale Gruppen): 9,5 % (`lead_extracts.json`, `files["group_findings.json"].values["findings.secretariats_provided_by_a_company.groups|sum_len_groups"]`; effect)
- Gruppen, deren Träger zugleich eine Zutrittskarte im Haus hält: 16 (`lead_extracts.json`, `files["group_findings.json"].values["findings.host_also_holds_building_access.count"]`; effect)

**Basisrate.** Externe Sekretariate sind die Ausgangslage: Das Milizparlament stellt den Gruppen weder Budget noch Personal. Die Rate widerlegt den Schluss von «Organisation X führt das Sekretariat» auf besondere Nähe; sie macht die Finanzierungsangabe nicht überflüssig, sondern zeigt, wo sie fehlt.
- Widerlegte Aussage: In all 23 attributed slates the group's secretariat is provided by an outside organisation <!-- st-rules: quotes-retraction -->

**Reformvorschlag.** Pflichtangabe im Gruppenregister: Träger des Sekretariats (Organisation), Art der Leistung (Eigenleistung, Mandat, Spende) und Wertklasse pro Jahr; jährlich zu aktualisieren.

Schliesst: Wer die Infrastruktur der Gruppen stellt und bezahlt, wird sichtbar; die Basisrate bleibt als Referenz.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Deutschland: Das Lobbyregister verlangt von Interessenvertretern Angaben zu Aufwendungen und Auftraggebern; Kontext, nicht gegen die Primärquelle geprüft.
- EU: Das Transparenzregister erfasst Mitgliedschaften und Finanzierungsangaben der Organisationen; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 0 von 0 kuratierten Geschäften abgerufen; nach Art: keine; nach Ausgang: keine.


**Frühere Reformversuche (WP14).** 0 direkte Geschäfte; 0 verwandte (nicht gezählt); 17 Treffer verworfen (von 17 geprüften). Kein direkter früherer Vorstoss gefunden; die Suche kann Vorstösse mit anderen Stichwörtern nicht ausschliessen.


Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Parlamentarische Gruppe, parlamentarischen Gruppe, Parlamentarische Gruppen, parlamentarischer Gruppen, Fraktionssekretariat, Fraktionsbeiträge, Gruppe+Sekretariat, Sekretariat+Parlament, Intergruppe, Gruppen+Parlament, Zutritt; Wortlaut: parlamentarische Gruppe+Sekretariat, parlamentarischen Gruppe+Sekretariat, parlamentarischen Gruppen+Sekretariat, parlamentarischen Gruppen+Finanzierung, parlamentarischen Gruppen+Transparenz, parlamentarische Gruppen+Transparenz, parlamentarische Gruppen+Finanzierung, Fraktionssekretariat, Gruppen+Lobbyorganisation, parlamentarischen Gruppen.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Das Gruppenregister zeigt, dass externe Sekretariate die Regel sind (81,3 %), nicht, wer sie finanziert; die Einflusskette bleibt an dieser Stelle unsichtbar.
- «In all 23 attributed slates the group's secretariat is provided by an outside organisation» (retraction ledger: slate-secretariats): **not supported**. Der Schluss von externer Sekretariatsführung auf besondere Nähe scheitert an der Basisrate (81,3 % aller Gruppen). <!-- st-rules: quotes-retraction -->

**Vorbehalte.**

- Rechtsform wird aus dem Namen im Register abgeleitet; ob ein Unternehmen entgeltlich oder als Verbandsfunktion handelt, sagt kein Register.
- Die Basisrate sagt nichts über die Wirkung von Sekretariaten, nur über deren Normalität.
- Die Basisrate (81,3 %) gilt für alle registrierten Gruppen. Der Anteil der Gruppen mit erkennbarem Sekretariatsträger (115 von 137 untersuchten Gruppen, ohne bilaterale Gruppen) ist eine andere Grösse und wird nicht als Basisrate verwendet.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Karenzfristen beim Seitenwechsel

<a id="gap_cooling_off"></a>

**Frage.** Welche Angaben erlauben es, Wechsel zwischen Amt und regulierter Branche nachzuvollziehen?

**Was nicht erfasst ist.** Das Berufsregister verzeichnet aktuelle Tätigkeiten, keine Laufbahnen: Nur wenige Einträge tragen ein Enddatum (7 von 239). Ein Wechsel aus dem Parlament oder der Verwaltung in eine regulierte Branche ist daher nicht messbar. Eine allgemeine Karenzfrist nach Amtsende kennt das Parlamentsrecht nicht; ParlG Art. 14 regelt Unvereinbarkeiten während des Amtes.

**Rechtsgrundlage.**

- ParlG Art. 14: Unvereinbarkeiten: wer der Bundesversammlung nicht angehören darf (während des Mandats). [geprüft auf Fedlex (Fassung vom 2026-03-02, abgerufen 2026-12-02)] Anfang des Artikels gelesen.
- Fehlen einer Karenzregel nach Amtsende: Ein negativer Befund (kein Artikel) lässt sich nicht durch Nachschlagen eines Artikels belegen. [NICHT VERIFIZIERT] Nicht verifiziert: Abwesenheit einer Norm wurde nicht systematisch in allen Erlassen geprüft.

**Belege** (Datei, Pfad):

- Berufsangaben mit Enddatum: 7 (`lead_extracts.json`, `files["occupation_findings.json"].values["census.rows_carrying_an_end_date"]`; effect)
- Berufsangaben insgesamt: 239 (`lead_extracts.json`, `files["occupation_findings.json"].values["census.rows"]`; effect)
- Lässt sich der Seitenwechsel aus dem Register messen: nein (`lead_extracts.json`, `files["occupation_findings.json"].values["findings.revolving_door.answerable"]`; effect)

**Basisrate.** Es gibt keine Ausgangsrate, weil der Datensatz sie nicht hergibt; der Datensatz selbst verzichtet bewusst auf einen Ersatz.

**Reformvorschlag.** Meldepflicht für Amtsträger und Ratsmitglieder: neue Tätigkeiten in regulierten Branchen während einer Frist nach Amtsende melden; Karenzfrist für Mandate mit Bezug zum früheren Zuständigkeitsbereich.

Schliesst: Laufbahnen werden registriert; Seitenwechsel werden messbar.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Deutschland: Für ausscheidende Regierungsmitglieder gilt eine Karenzzeit mit Genehmigungspflicht; Kontext, nicht gegen die Primärquelle geprüft.
- EU: Für ehemalige Kommissionsmitglieder gelten Karenzzeiten nach dem Verhaltenskodex; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 4 von 4 kuratierten Geschäften abgerufen; nach Art: Motion 2, Parlamentarische Initiative 2; nach Ausgang: Erstrat angenommen, Zweitrat nicht 1, Folge gegeben 1, keine Folge gegeben 1, nicht angenommen 1.

- 10.511 (Pa. Iv., 2010-12-02, direct): Karenzfrist bei Mandaten und Funktionen für ehemalige Bundesräte. Status: Erledigt; Ausgang: Folge gegeben.
  - 2013-09-18 (Nationalrat, Herbstsession 2013): Gesamtabstimmung. Ja = Annahme der Vorlage; Nein = Ablehnung der Vorlage. Total Ja 99, Nein 86, Enthaltung 5, nicht abgestimmt 10.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 1 | 7 | 0 | 0 |
    | FDP-Liberale Fraktion | 0 | 30 | 0 | 0 |
    | Fraktion BD | 0 | 9 | 0 | 0 |
    | Fraktion CVP-EVP | 2 | 19 | 0 | 2 |
    | Fraktion der Schweizerischen Volkspartei | 53 | 0 | 0 | 3 |
    | Fraktionslos | 1 | 0 | 0 | 0 |
    | Grüne Fraktion | 5 | 5 | 2 | 3 |
    | Grünliberale Fraktion | 0 | 12 | 0 | 0 |
    | Sozialdemokratische Fraktion | 37 | 4 | 3 | 2 |
- 11.4029 (Mo., 2011-09-30, adjacent): Transparenzregeln auch für lobbyierende ehemalige Ratsmitglieder. Status: Erledigt; Ausgang: Erstrat angenommen, Zweitrat nicht.
- 18.463 (Pa. Iv., 2018-11-02, direct): Ehemalige Mitglieder des Bundesrates. Karenzfrist. Status: Erledigt; Ausgang: keine Folge gegeben.
  - 2019-06-03 (Nationalrat, Sommersession 2019): (ohne Titel). Ja = Proposta della maggioranza (dare seguito); Nein = Proposta della minoranza (non dare seguito). Total Ja 109, Nein 58, Enthaltung 0, nicht abgestimmt 32.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 0 | 15 | 0 | 1 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 0 | 11 | 0 | 2 |
    | FDP-Liberale Fraktion | 0 | 26 | 0 | 7 |
    | Fraktion BD | 0 | 6 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 55 | 0 | 0 | 13 |
    | Grüne Fraktion | 11 | 0 | 0 | 1 |
    | Grünliberale Fraktion | 6 | 0 | 0 | 2 |
    | Sozialdemokratische Fraktion | 37 | 0 | 0 | 5 |
- 23.3276 (Mo., 2023-03-16, direct): Vom SECO in den Nestlé-Verwaltungsrat. Der Werdegang von hohen Bundesangestellten. Status: Erledigt; Ausgang: nicht angenommen.
  - 2024-03-13 (Nationalrat, Frühjahrssession 2024): (ohne Titel). Ja = Annahme der Motion; Nein = Ablehnung der Motion. Total Ja 59, Nein 132, Enthaltung 1, nicht abgestimmt 8.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | Die Mitte-Fraktion. Die Mitte. EVP. | 0 | 31 | 0 | 0 |
    | FDP-Liberale Fraktion | 0 | 27 | 0 | 1 |
    | Fraktion der Schweizerischen Volkspartei | 0 | 64 | 0 | 3 |
    | Grüne Fraktion | 21 | 0 | 0 | 2 |
    | Grünliberale Fraktion | 0 | 10 | 0 | 0 |
    | Sozialdemokratische Fraktion | 38 | 0 | 1 | 2 |

**Frühere Reformversuche (WP14).** 6 direkte Geschäfte; 1 verwandte (nicht gezählt); 13 Treffer verworfen (von 20 geprüften). Ausgang der direkten: Folge gegeben 2, keine Folge gegeben 1, nicht angenommen 3; 3 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [05.3437](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20053437) | Mo. | Verbot bezahlter Mandate der Wirtschaft für ehemalige Bundesräte | 2005-06-17 | Einzelmitglied (Nationalrat) | nicht angenommen | 0 | Verbot bezahlter Mandate der Wirtschaft für ehemalige Bundesräte. |
| [10.3896](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20103896) | Mo. | Verbot bezahlter Mandate der Wirtschaft für ehemalige Bundesräte | 2010-11-29 | Einzelmitglied (Ständerat) | nicht angenommen | 0 | Verbot bezahlter Mandate der Wirtschaft für ehemalige Bundesräte in den ersten vier Jahren nach dem Rücktritt. |
| [10.511](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20100511) | Pa. Iv. | Karenzfrist bei Mandaten und Funktionen für ehemalige Bundesräte | 2010-12-02 | Einzelmitglied (Nationalrat) | Folge gegeben | 1 | Karenzfrist von vier Jahren für bezahlte Mandate ehemaliger Bundesräte in Wirtschaftsunternehmen. |
| [10.517](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20100517) | Pa. Iv. | Einschränkung von Mandaten von ehemaligen Bundesräten und Bundesrätinnen | 2010-12-09 | Einzelmitglied (Nationalrat) | Folge gegeben | 0 | Keine bezahlten Mandate in eng verwandten Wirtschaftsunternehmen nach dem Ausscheiden aus dem Bundesrat. |
| [18.463](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20180463) | Pa. Iv. | Ehemalige Mitglieder des Bundesrates. Karenzfrist | 2018-11-02 | nicht angegeben (Nationalrat) | keine Folge gegeben | 1 | Karenzfrist für ehemalige Bundesratsmitglieder bei Unternehmen mit engem Bezug zum früheren Departement. |
| [23.3276](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20233276) | Mo. | Vom SECO in den Nestlé-Verwaltungsrat. Der Werdegang von hohen Bundesangestellten | 2023-03-16 | Einzelmitglied (Nationalrat) | nicht angenommen | 1 | Monitoring der Wechsel hoher Bundesangestellter in Verwaltungsräte und Führungspositionen von Privatunternehmen. |

- 10.511: Der Nationalrat stimmte der Karenzfrist zu, zuletzt mit 101 zu 74 Stimmen bei 8 Enthaltungen; der Ständerat trat nicht darauf ein. Laut SDA-Meldung in Curia Vista war das Projekt damit vom Tisch.
  - 2013-09-18 Nationalrat, Gesamtabstimmung: Ja 99, Nein 86, Enthaltung 5, nicht abgestimmt 10. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 1/7/0; FDP-Liberale Fraktion 0/30/0; Fraktion BD 0/9/0; Fraktion CVP-EVP 2/19/0; Fraktion der Schweizerischen Volkspartei 53/0/0; Fraktionslos 1/0/0; Grüne Fraktion 5/5/2; Grünliberale Fraktion 0/12/0; Sozialdemokratische Fraktion 37/4/3.
- 10.517: Gemeinsame Vorlage mit 10.511 (die Meldung spricht vom Resultat zweier parlamentarischer Initiativen); der Ständerat trat nicht ein.
- 18.463:
  - 2019-06-03 Nationalrat, (ohne Titel): Ja 109, Nein 58, Enthaltung 0, nicht abgestimmt 32. Fraktionen (Ja/Nein/Enthaltung): CVP-Fraktion 0/15/0; Die Mitte-Fraktion. Die Mitte. EVP. 0/11/0; FDP-Liberale Fraktion 0/26/0; Fraktion BD 0/6/0; Fraktion der Schweizerischen Volkspartei 55/0/0; Grüne Fraktion 11/0/0; Grünliberale Fraktion 6/0/0; Sozialdemokratische Fraktion 37/0/0.
- 23.3276:
  - 2024-03-13 Nationalrat, (ohne Titel): Ja 59, Nein 132, Enthaltung 1, nicht abgestimmt 8. Fraktionen (Ja/Nein/Enthaltung): Die Mitte-Fraktion. Die Mitte. EVP. 0/31/0; FDP-Liberale Fraktion 0/27/0; Fraktion der Schweizerischen Volkspartei 0/64/0; Grüne Fraktion 21/0/0; Grünliberale Fraktion 0/10/0; Sozialdemokratische Fraktion 38/0/1.

Verwandt, nicht gezählt:

- [11.4029](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20114029) (Mo., 2011-09-30, Erstrat angenommen, Zweitrat nicht): Transparenzregeln auch für lobbyierende ehemalige Ratsmitglieder. Eintrag ehemaliger Ratsmitglieder mit Lobby-Auftrag im Lobbyistenregister: Transparenz nach dem Amt, aber keine Karenz- oder Meldefrist für neue Tätigkeiten.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Karenz, Seitenwechsel, Drehtür, ehemalige+Parlament, ehemalige+Ratsmitglied, ehemalige+Bundesrat, Revolving, Wechsel+Verwaltung+Privatwirtschaft, Wechsel+Wirtschaft+Bund, Cooling, Interessenbindung+ehemalige, Mandate+Bundesrat; Wortlaut: Karenzfrist, Karenzzeit, Seitenwechsel, Drehtür, Revolving, Cooling, Wartefrist+Bundesrat+Mandat, ehemalige+Bundesräte+Mandat, Bundesangestellte+Verwaltungsrat.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Der Wechsel zwischen öffentlichem Amt und Branche ist aus den Registern nicht rekonstruierbar: Das Berufsregister führt nur aktuelle Tätigkeiten (7 Einträge mit Enddatum).

**Vorbehalte.**

- Das Projekt behauptet nicht, dass Seitenwechsel häufig oder problematisch sind; es zeigt, dass sie nicht gemessen werden können.
- Die Frage der Wirksamkeit einer Karenzfrist ist politisch und wird hier nicht beurteilt.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Vergaben unter CHF 50’000 und auf kantonaler und kommunaler Ebene (OCDS)

<a id="gap_procurement_below_threshold_ocds"></a>

**Frage.** Welche Vergaben sind als strukturierte, einheitliche Daten veröffentlicht?

**Was nicht erfasst ist.** Der Bund veröffentlicht Vergaben ab CHF 50’000 einmal jährlich als Liste; darunter nichts. Für Kantone und Gemeinden gibt es keine einheitliche Datenpublikation. Die vorhandene Bundesliste umfasst 51’929 Verträge; 56,6 % davon sind freihändig vergeben, nach Wert aber nur 20,8 %.

**Rechtsgrundlage.**

- BöB Art. 48: Publikation von Vorankündigung, Ausschreibung, Zuschlag und Abbruch im offenen und selektiven Verfahren sowie von freihändigen Zuschlägen ab dem massgebenden Schwellenwert auf der gemeinsamen Plattform. [geprüft auf Fedlex (Fassung vom 2026-01-01, abgerufen 2026-12-02)] Wortlaut gelesen.
- VöB Art. 27: Die Auftraggeberinnen informieren mindestens einmal jährlich elektronisch über ihre dem BöB unterstellten öffentlichen Aufträge ab CHF 50’000 (Name, Gegenstand, Wert, Verfahren, Zeitraum). [geprüft auf Fedlex (Fassung vom 2023-09-01, abgerufen 2026-12-02)] Wortlaut gelesen.
- BöB Art. 16 und Anhang 4: Die Verfahrenswahl richtet sich nach Schwellenwerten. [geprüft auf Fedlex (Fassung vom 2026-01-01, abgerufen 2026-12-02)] Art. 16 Abs. 1 und der Verweis auf Anhang 4 (Schwellenwerte) auf Fedlex gelesen.

**Belege** (Datei, Pfad):

- Verträge der Bundesliste (ab der Schwelle): 51’929 (`procurement.json`, `coverage.contracts`; effect)
- Anteil freihändiger Vergaben nach Anzahl: 56,6 % (`procurement_direct_awards.json`, `results.federal_pooled.share_count`; base_rate)
- Anteil freihändiger Vergaben nach Wert: 20,8 % (`procurement_direct_awards.json`, `results.federal_pooled.share_value`; base_rate)
- Rechtsgrundlage laut Datensatz: Art. 48 BöB / Art. 27 VöB: the central federal administration publishes every contract above CHF 50,000, once a year. (`procurement.json`, `legal_basis`; context)
- Verträge ohne veröffentlichten Lieferantennamen (natürliche Personen oder nicht als juristische Person erkennbar): 3’015 (`procurement.json`, `coverage.suppliers_withheld_contracts`; context)
- Anteil der Verträge ohne veröffentlichten Lieferantennamen: 5,8 % (`procurement.json`, `coverage.suppliers_withheld_contracts`; context)
- Vertragswert der Verträge ohne veröffentlichten Lieferantennamen (CHF): 906’620’684 (`procurement.json`, `coverage.suppliers_withheld_chf`; context)

**Basisrate.** Freihändige Vergabe ist im Rahmen der Schwellenwerte der rechtliche Normalfall und nach Wert deutlich seltener als nach Anzahl. Die Zahl ist eine Ausgangslage, kein Hinweis auf Einzelfälle.

**Reformvorschlag.** Alle Vergaben aller Ebenen als Open Contracting Data Standard (OCDS) publizieren, mit Schwelle null für den Eintrag (Mindestfelder bei Kleinvergaben), stabilen Lieferanten- und Auftraggeberkennungen und Änderungsprotokoll.

Schliesst: Kleinvergaben und kantonale und kommunale Vergaben werden vergleichbar; Geld und Einfluss lassen sich erstmals über Ebenen hinweg zusammenführen.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):

- Mehrere Staaten: OCDS wird international von öffentlichen Auftraggebern verwendet; Kontext, nicht gegen die Primärquelle geprüft.

**Reformgeschichte (Curia Vista).** 5 von 5 kuratierten Geschäften abgerufen; nach Art: Geschäft des Bundesrates 1, Motion 1, Postulat 3; nach Ausgang: angenommen 1, erledigt 1, nicht angenommen 3.

- 13.3577 (Po., 2013-06-21, adjacent): Freigabe von öffentlichen Finanzzahlen als Open Government Data. Status: Erledigt; Ausgang: nicht angenommen.
- 14.3208 (Po., 2014-03-20, adjacent): Bekämpfung der Korruption im öffentlichen Beschaffungswesen. Status: Erledigt; Ausgang: angenommen.
- 15.3251 (Mo., 2015-03-19, direct): Öffentliches Beschaffungswesen. Transparenz bei den Vergabekriterien. Status: Erledigt; Ausgang: nicht angenommen.
- 17.019 (BRG, 2017-02-15, adjacent): Bundesgesetz über das öffentliche Beschaffungswesen. Totalrevision. Status: Erledigt; Ausgang: erledigt.
  - 2019-06-21 (Nationalrat, Sommersession 2019): Votazione finale. Ja = Accettare il progetto; Nein = Respingere il progetto. Total Ja 194, Nein 0, Enthaltung 2, nicht abgestimmt 3.
    | Fraktion | Ja | Nein | Enthaltung | nicht abgestimmt |
    |---|---|---|---|---|
    | CVP-Fraktion | 16 | 0 | 0 | 0 |
    | Die Mitte-Fraktion. Die Mitte. EVP. | 13 | 0 | 0 | 0 |
    | FDP-Liberale Fraktion | 32 | 0 | 0 | 1 |
    | Fraktion BD | 7 | 0 | 0 | 0 |
    | Fraktion der Schweizerischen Volkspartei | 68 | 0 | 0 | 0 |
    | Grüne Fraktion | 11 | 0 | 0 | 1 |
    | Grünliberale Fraktion | 6 | 0 | 2 | 0 |
    | Sozialdemokratische Fraktion | 41 | 0 | 0 | 1 |
- 17.4192 (Po., 2017-12-14, adjacent): Open Data. Bestandsaufnahme der Datenfreigabe durch die Bundesverwaltung. Status: Erledigt; Ausgang: nicht angenommen.

**Frühere Reformversuche (WP14).** 1 direkte Geschäfte; 2 verwandte (nicht gezählt); 12 Treffer verworfen (von 15 geprüften). Ausgang der direkten: angenommen 1; 0 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [14.3045](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20143045) | Mo. | Publikation der Basisinformationen aller Beschaffungen des Bundes ab 50 000 Franken | 2014-03-05 | Einzelmitglied (Nationalrat) | angenommen | 0 | Alle Beschaffungen ab 50 000 Franken sollen mindestens jährlich maschinenlesbar publiziert werden; Kern der Lücke, nur mit gleicher Schwelle. |


Verwandt, nicht gezählt:

- [14.3208](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20143208) (Po., 2014-03-20, angenommen): Bekämpfung der Korruption im öffentlichen Beschaffungswesen. Verhandlungsverbot und wettbewerbliche Verfahren unterhalb des Staatsvertragsbereichs: Verfahrensregel gegen Korruption, keine Datenpublikation.
- [15.3251](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20153251) (Mo., 2015-03-19, nicht angenommen): Öffentliches Beschaffungswesen. Transparenz bei den Vergabekriterien. Transparenz über Subunternehmen und Herkunft der Komponenten bei Vergaben: betrifft Inhalte, nicht die Publikation aller Vergaben.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Beschaffung+Transparenz, Beschaffungswesen+Transparenz, Open Contracting, Vergabe+Transparenz, Beschaffungsstatistik, Beschaffung+Daten, Beschaffung+Statistik, Beschaffung+Korruption, Beschaffung+Publikation, Beschaffungs+Zahlen, Beschaffung+Offenlegung, Beschaffung+Datenbank, Beschaffung+Monitoring, Beschaffung+Controlling, Vergabe+Veröffentlichung, Zuschlag+Veröffentlichung, Direktvergabe, freihändig, Auftrag+Transparenz, simap, Beschaffungen+Bund, Vergaben+Bund; Wortlaut: Open Contracting, Beschaffung+maschinenlesbar, Beschaffung+Open Data, Beschaffung+Datensatz, Beschaffung+Datenstandard, Beschaffung+offene Daten, Beschaffungsstatistik, Vergabestatistik, Beschaffung+kantonale+Daten, Schwellenwert+Beschaffung+Transparenz.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Die veröffentlichten Daten decken nur Vergaben ab der Bundesschwelle ab (51’929 Verträge); Kleinvergaben und die kantonale und kommunale Ebene sind nicht als strukturierte Daten verfügbar, die Frage nach dem Weg von Geld und Einfluss bleibt dort offen.

**Vorbehalte.**

- Das Projekt hat Bundesdaten; für Kantone und Gemeinden liegen keine Vergleichsdaten vor, die Lücke ist dort aus der Rechtslage, nicht aus Zahlen belegt.
- Bei 3’015 von 51’929 Verträgen (5,8 %, Vertragswert CHF 906’620’684) ist der Lieferantenname nicht veröffentlicht, weil der Lieferant eine natürliche Person oder nicht als juristische Person erkennbar ist. Diese Verträge zählen in den Anteilen nach Anzahl und Wert mit.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.

## Ebene zwischen den Kantonen (Konferenzen und Konkordate)

<a id="gap_intercantonal_level"></a>

**Frage.** Welche Angabe zu Zugang, Rechnung und Mandaten der Sekretariate enthält ein Register oder Gesetz für die interkantonalen Konferenzen?

**Was nicht erfasst ist.** Die Konferenzen der Kantonsregierungen und der Direktorinnen und Direktoren bereiten Bundesvorlagen und Konkordate vor und geben Stellungnahmen ab. Es gibt kein Register der Konferenzen mit Rechtsform, Finanzierung und Mandaten ihrer Sekretariate; von 9 betrachteten Konferenzen wurde ein Verzeichnis von Interessenbindungen oder externen Mandaten des Sekretariats bei 0 gefunden, bei 8 gesucht und nicht gefunden, bei 1 nicht geprüft. Die Interkantonale Rechtssammlung führt 215 Vereinbarungen, ohne Gewähr für Vollständigkeit; bei 211 davon nennt keine Quelle die zuständige Konferenz.

**Rechtsgrundlage.**

- Vereinbarung über die Konferenz der Kantonsregierungen (iSR 1.2-2): Errichtet die KdK als ständige Konferenz mit Plenarkonferenz, Leitendem Ausschuss und Sekretariat; keine Bestimmung zu Öffentlichkeit der Dokumente. [gelesen auf lexfind.ch (Fassung vom 2006-03-24)] Wortlaut im PDF der interkantonalen Systematischen Rechtssammlung gelesen (lexfind.ch); Fedlex führt interkantonale Verträge nicht.
- BGÖ Art. 2 und 6 (SR 152.3): Zugangsrecht gilt für die Bundesverwaltung; die Konferenzen sind darin nicht genannt. [geprüft auf Fedlex (Fassung vom 2023-11-01, abgerufen 2026-12-02)] Art. 2 und 6 auf Fedlex gelesen; dass die interkantonalen Konferenzen nicht genannt sind, ist ein Befund aus diesem Wortlaut.

**Belege** (Datei, Pfad):

- Geprüfte Konferenzen: 9 (`intercantonal_publication.json`, `results.n_conferences`; effect)
- Vereinbarungen in der Interkantonalen Rechtssammlung: 215 (`intercantonal_publication.json`, `results.concordats.agreements_in_collection`; context)
- Vereinbarungen ohne genannte zuständige Konferenz: 211 (`intercantonal_publication.json`, `results.concordats.responsible_conference_not_stated`; context)
- Konferenzen mit gefundenem Verzeichnis von Interessenbindungen oder Mandaten: 0 (`intercantonal_publication.json`, `results.per_field.interest_register.yes`; effect)
- Konferenzen mit veröffentlichter Rechnung (gefunden): 3 (`intercantonal_publication.json`, `results.per_field.finances.yes`; effect)
- Konferenzen, bei denen ein Verzeichnis von Interessenbindungen oder Mandaten gesucht und nicht gefunden wurde: 8 (`intercantonal_publication.json`, `results.per_field.interest_register.not_found`; effect)
- Konferenzen, bei denen ein Verzeichnis von Interessenbindungen oder Mandaten nicht geprüft wurde: 1 (`intercantonal_publication.json`, `results.per_field.interest_register.unverified`; context)
- Konferenzen, bei denen eine Rechnung gesucht und nicht gefunden wurde: 1 (`intercantonal_publication.json`, `results.per_field.finances.not_found`; effect)
- Konferenzen, bei denen die Rechnung nicht geprüft wurde: 5 (`intercantonal_publication.json`, `results.per_field.finances.unverified`; context)
- Anteil der SODK an den ausgewerteten Vernehmlassungen (exakter Name; höchster Wert der Konferenzen in den heutigen Daten): 4,4 % (`intercantonal_consultations.json`, `results.per_conference.sodk.share_exact_name`; base_rate)
- Mittlerer Anteil der Kantone an den ausgewerteten Vernehmlassungen: 21,1 % (`intercantonal_consultations.json`, `results.base_rate.cantons_mean_share`; base_rate)

**Basisrate.** Die Kantone erscheinen im Mittel in 21,1 % der ausgewerteten Vernehmlassungen als Eingebende, die SODK als häufigste Konferenz in 4,4 %. Wer Konferenzen daran misst, liest eine Erfassungslücke der Verzeichnisse als Verhalten. Die Rate widerlegt den Schluss «Konferenz fehlt im Verzeichnis, also nimmt sie nicht Stellung»; die Verzeichnisse schneiden Namen teils ab und kennen die Eingeladenen nicht.

**Reformvorschlag.** Register der interkantonalen Konferenzen und Konkordate (Rechtsform, Sitz, Mitglieder, Sekretariatsträger als Organisation, Jahresrechnung), geführt vom Interkantonalen Publikationsorgan oder der KdK, mit Pflichtverzeichnis der externen Mandate des Sekretariats; Geltung eines Öffentlichkeitsgesetzes für die Konferenzen, entweder durch Konkordatsklausel oder durch das Gesetz des Sitzkantons.

Schliesst: Wer die Konferenzen sind, was sie kosten, wem sie Zugang geben und welche Mandate ihre Sekretariate halten, wird an einer Stelle prüfbar.

Vergleichbare Praxis (Kontext, keine Aussage über Wirkung):


**Reformgeschichte (Curia Vista).** 0 von 0 kuratierten Geschäften abgerufen; nach Art: keine; nach Ausgang: keine.


**Frühere Reformversuche (WP14).** 1 direkte Geschäfte; 2 verwandte (nicht gezählt); 49 Treffer verworfen (von 52 geprüften). Ausgang der direkten: keine Folge gegeben 1; 0 mit elektronischer Abstimmung.

| Geschäft | Art | Titel | eingereicht | Einreichende Stelle | Ausgang | Abstimmungen | Begründung der Zuordnung |
|---|---|---|---|---|---|---|---|
| [06.446](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20060446) | Pa. Iv. | Verfassungsgrundlage für die Konferenz der Kantonsregierungen | 2006-06-23 | Einzelmitglied (Nationalrat) | keine Folge gegeben | 0 | Verlangt eine Verfassungsgrundlage für Stellung, Funktion und Kompetenzen der Konferenz der Kantonsregierungen: betrifft die Rechtsgrundlage der Ebene zwischen den Kantonen selbst (Wortlaut gelesen). |


Verwandt, nicht gezählt:

- [09.3619](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20093619) (Mo., 2009-06-11, angenommen): Rückführung der Tätigkeiten der Schweizerischen Steuerkonferenz auf die informelle Ebene. Strenge Themenprüfung (WP33): Rückführung der Steuerkonferenz auf die informelle Ebene: betrifft deren Tätigkeit, nicht ihre Transparenz.
- [09.3640](https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId=20093640) (Mo., 2009-06-12, nicht angenommen): Rückführung der Tätigkeiten der Schweizerischen Steuerkonferenz auf die informelle Ebene. Strenge Themenprüfung (WP33): Rückführung der Steuerkonferenz auf die informelle Ebene: betrifft deren Tätigkeit, nicht ihre Transparenz.

Suchbegriffe (Titel / eingereichter Wortlaut): Titel: Konkordat, Kantonsregierungen, Steuerkonferenz, Direktorenkonferenz, Regierungskonferenz, interkantonal+Konferenz, interkantonal+Transparenz, interkantonal+Aufsicht, interkantonal+Parlament, Demokratiedefizit; Wortlaut: Konferenz der Kantonsregierungen, Steuerkonferenz, Direktorenkonferenz, Konkordat, interkantonale Vereinbarung, interkantonalen Vereinbarung, interkantonal+Parlament, Konferenz+Öffentlichkeitsprinzip, Artikel 48 der Bundesverfassung, Art. 48 BV.

**Getestete Aussage.**

- «Die Schweizer Register genügen, um zu sehen, wie private Interessen öffentliche Entscheide erreichen.» (hypothesis (Leitfrage der Registerlücken-Schicht)): **not supported**. Von 9 betrachteten Konferenzen hat 0 ein auffindbares Verzeichnis von Interessenbindungen oder Mandaten, bei 8 wurde keines gefunden, bei 1 wurde es nicht geprüft. Eine veröffentlichte Rechnung fand sich bei 3, bei 1 nicht, bei 5 wurde sie nicht geprüft. Ein Register der Konferenzen mit Rechtsform, Finanzierung und Mandaten der Sekretariate gibt es nicht. «Nicht gefunden» heisst nicht «nicht vorhanden», und «nicht geprüft» ist keine Aussage über das Vorhandensein; die Lücke liegt in dem, was die Register erfassen.

**Vorbehalte.**

- Nur die geprüften Konferenzen sind erfasst, die übrigen sind nur namentlich genannt; die Interkantonale Rechtssammlung zählt auch zweiseitige Vereinbarungen und sichert ihre Vollständigkeit nicht zu.
- Die Anteile sind Untergrenzen der Veröffentlichung, nicht Belege für ihr Fehlen; Seiten hinter Anmeldung oder mit Zugriffssperre wurden nicht gelesen.
- Das Fehlen eines Verzeichnisses sagt nichts über Interessenbindungen selbst; Sekretariate werden nur als Organisation genannt, keine Person.
- Der Vernehmlassungsabgleich beruht auf exaktem Namen ohne feste Kennung und unterschätzt; er trägt kein Urteil über das Verhalten der Konferenzen.
- Die Reformgeschichte listet kuratierte, einschlägige Geschäfte, nicht jede parlamentarische Erwähnung des Themas.
- Der Ausgang wird aus dem Statusverlauf in Curia Vista abgeleitet (dieselbe Regel wie bei den früheren Reformversuchen). Curia Vista unterscheidet im Verlauf nicht zwischen Ablehnung, Abschreibung und Rückzug; «nicht angenommen» umfasst alle drei. Abstimmungen im Rat gibt es nur, wo elektronisch abgestimmt wurde.
- Abstimmungen werden pro Fraktion gezeigt; «Ja» folgt dem Bedeutungstext der Abstimmung, der den Antrag der Mehrheit oder den der Minderheit meinen kann.
