# Ebene zwischen den Kantonen (Konferenzen und Konkordate)

Reproduktion: `PYTHONPATH=measures python -m st_measures.cli --only intercantonal`. Alle Zahlen stehen in `measures/st_measures/data/intercantonal.json` und in `build/measures/intercantonal_publication.json` und `build/measures/intercantonal_consultations.json`. Stand der Prüfung: 2026-12-02.

Diese Ebene war bisher nicht abgedeckt (`docs/STRATEGY.md`, Abschnitt 2, Punkt 7). Das Dokument sagt, was sich belegen lässt, was nicht, und was gemessen wurde. Es nennt keine Person: Sekretariate erscheinen nur als Organisation, Mitglieder nur als Kantone.

## Was erfasst ist

Neun Konferenzen mit Einzelprüfung: KdK, GDK, EDK, KKJPD, FDK, EnDK, BPUK, VDK, SODK. Acht weitere Konferenzen (Staatsschreiber, Geldspiele, öffentlicher Verkehr, Militär/Zivilschutz/Feuerwehr, Landwirtschaft, Wald/Wildtiere/Landschaft, Kindes- und Erwachsenenschutz, Zivilstandswesen) sind nur namentlich aufgeführt (Quelle: Übersicht der Schweizerischen Archivarinnen und Archivare, A30).

Jedes Feld im Inventar hat eine Quelle (URL) und ein Prüfdatum. Wo nicht prüfbar, steht `null` mit Grund. Drei Werte für Veröffentlichung: `yes` (Dokument unter der URL gefunden), `not_found` (auf den durchsuchten Seiten nicht gefunden, kein Beweis für Nichtexistenz), `no_by_policy` (die eigenen Grundsätze der Konferenz sagen, dass es nicht öffentlich ist).

**Rechtsform.** Die KdK beruht auf einer Vereinbarung der Kantonsregierungen (iSR 1.2-2). Bei KKJPD und EnDK nennen die Statuten einen Verein nach Art. 60 ff. ZGB, bei BPUK, VDK und SODK eine Körperschaft des öffentlichen Rechts mit beschränkter Rechtsfähigkeit. Bei GDK, EDK und FDK war die Rechtsform nicht feststellbar (GDK und EDK: per Stichwortsuche kein Satz; FDK: Statuten-PDF ohne Textebene). Die Archivfachleute (A30) halten die Direktorenkonferenzen für am ehesten öffentlich-rechtliche Körperschaften eigener Art und verweisen auf den Vorwurf mangelhafter parlamentarischer Kontrolle und demokratischer Legitimität.

**Konkordate.** Quelle ist die Interkantonale Rechtssammlung (iSR, «Intlex»), die lexfind.ch als eigene Sammlung führt. Die Weboberfläche liest sie aus einer öffentlichen JSON-Schnittstelle (`/api/frontend/v1/de/entities/28/systematics`), die ohne Anmeldung antwortet; gelesen wurden Nummer, Titel und Kapitel der geltenden Texte am 2026-12-02, keine Volltexte. Die Sammlung enthält 317 Texte, davon **215 Vereinbarungen** (Verträge, Konkordate, Übereinkommen, Beschlüsse interkantonaler Organe) und 102 nachgeordnete Texte (Verordnungen, Anhänge, Reglemente). Die Zahl 215 ist keine Zahl der Konkordate im engen Sinn: Die Sammlung führt auch zweiseitige Grenz-, Gegenrechts- und Verwaltungsvereinbarungen zwischen zwei Kantonen. Die grössten Kapitel sind Umweltschutz (23), Polizei (22) und Steuern (19). Alle sechs früher von Hand gefundenen Vereinbarungen stehen darin (6 von 6); ob die Sammlung selbst vollständig ist, sichert ihr Herausgeber nicht zu, die Liste gilt deshalb als nicht vollständig. Datum, Zahl der Vertragsparteien und zuständige Konferenz nennt die Systematik nicht; sie sind nicht aus Titeln geschätzt, die zuständige Konferenz ist bei vier Einträgen aus anderen Quellen gesetzt (KdK, SODK, GDK, BPUK). isr-sri.ch war nicht erreichbar, auf der KdK-Website fand sich keine Konkordatsliste. Die Liste steht in `intercantonal.json` (`concordats.listed`).

## Messung 1: Was die Konferenzen veröffentlichen

Von den neun Konferenzen mit Prüfung:

| Angabe | gefunden | nicht gefunden | nach eigener Regel nicht öffentlich | nicht prüfbar |
|---|---|---|---|---|
| Statuten | 9 | 0 | 0 | 0 |
| Jahresbericht | 4 | 1 | 0 | 4 |
| Rechnung (Finanzen) | 3 | 1 | 0 | 5 |
| Beschlüsse | 2 | 0 | 0 | 7 |
| Protokolle | 0 | 0 | 2 | 7 |
| Vernehmlassungsantworten | 6 | 1 | 0 | 2 |
| Verzeichnis von Interessenbindungen oder externen Mandaten des Sekretariats | 0 | 8 | 0 | 1 |
| Eigene Grundsätze zum Öffentlichkeitsprinzip | 4 | 0 | 0 | 5 |

Statuten sind bei allen neun öffentlich. Jahresbericht und Rechnung veröffentlichen KdK, GDK und BPUK (die Rechnung steht im Jahresbericht); bei den übrigen ist es nicht gefunden oder nicht geprüft. Protokolle sind bei den beiden Konferenzen, die dazu Grundsätze veröffentlichen (KdK, GDK), ausdrücklich nicht öffentlich, Beschlüsse in der Regel schon. Ein Verzeichnis von Interessenbindungen oder externen Mandaten des Sekretariats wurde bei keiner Konferenz gefunden (8 Konferenzen durchsucht, bei einer nicht prüfbar). Das sagt nichts über die Interessenbindungen selbst.

Anteile aller neun: Jahresbericht 44,4 %, Rechnung 33,3 %, Beschlüsse 22,2 %, Vernehmlassungsantworten 66,7 %. Anteile unter den Konferenzen, bei denen das Feld prüfbar war, stehen in `intercantonal_publication.json` (`share_yes_of_verified`); sie sind mit Vorsicht zu lesen, weil prüfbar meist heisst: gut auffindbar.

### Geprüfte Behauptung

«Die interkantonale Ebene ist beim Zugang zu Informationen so transparent wie die Bundesebene.» (Quelle: Hypothese, Leitfrage zu `docs/STRATEGY.md`, Abschnitt 2, Punkt 7.)

Urteil über die Behauptung: **offen** (inconclusive).

**Bundesreferenz als Regel, nicht als Zahl.** Auf Bundesebene gilt das Öffentlichkeitsgesetz (BGÖ, SR 152.3) für die Bundesverwaltung; jede Person hat ein durchsetzbares Recht auf Zugang zu amtlichen Dokumenten. Der Wortlaut von Art. 2 und 6 BGÖ wurde auf Fedlex gelesen (Fassung vom 1. November 2023): Art. 2 Abs. 1 nennt die Bundesverwaltung, Organisationen mit Verfügungsbefugnis und die Parlamentsdienste, Art. 6 gibt jeder Person das Recht auf Einsicht in amtliche Dokumente; interkantonale Konferenzen werden nicht genannt. Für die Konferenzen belegt sind nur selbstgesetzte Grundsätze (KdK, Plenarversammlung 28. Juni 2018; GDK; FDK 28. September 2018; BPUK 14. Juni 2019). Die KdK-Grundsätze halten fest, dass nur eigene Dokumente der KdK zugänglich gemacht werden, dass Amtsdokumente von Bund und Kantonen beim jeweiligen Amt einzuholen sind und dass für Personendaten das Datenschutzgesetz des Sitzkantons Bern gilt. Ob ein kantonales Öffentlichkeitsgesetz die Konferenzen unmittelbar erfasst, ob die Rahmenvereinbarung IRV (iSR 1.2-1) Transparenzpflichten enthält und ob Zugangsgesuche an Konferenzen schon gerichtlich beurteilt wurden, ist hier nicht geprüft.

**Basisrate (widerlegt die Lesart «Veröffentlichungsanteile allein entscheiden über Gleichwertigkeit»):** Der Bund hat keinen vergleichbaren Anteil, sondern eine Regel. Wer die Anteile oben gegen den Bund liest, vergleicht eine Auswahl von Dokumenttypen mit einem Rechtsanspruch.

## Messung 2: Beteiligung an Vernehmlassungen des Bundes

Grundlage: `harvest/public/data/respondents.json`, 73 ausgewertete Ergebnisberichte mit Verzeichnis der Eingaben (von 150 untersuchten). Zählweise: Eine Konferenz zählt in einer Vernehmlassung höchstens einmal, wenn der auf Leerzeichen, Bindestriche und Gross-/Kleinschreibung normalisierte Name dem amtlichen deutschen oder französischen Namen exakt gleicht (Regel nach `docs/merge/link_tiers.md`). Die Verzeichnisse enthalten keine UID, die UID-Stufe liefert deshalb 0 Treffer.

**Treffer nach Methode:** exakter Name 8; UID 0. Nicht gezählt: 9 Zeilen, die nur in der Abkürzung oder in einem abgeschnittenen Namen übereinstimmen (etwa «Konferenz der» mit Kürzel KdK), und 55 weitere Zeilen mit «Konferenz» im Namen, die keine der neun sind (Fachkonferenzen wie die Konferenz der kantonalen Ausgleichskassen).

**Anteil der ausgewerteten Vernehmlassungen mit exaktem Namenstreffer:** SODK 5,5 % (4 Vernehmlassungen), GDK, FDK und EnDK je 1,4 % (je 1), KdK, EDK, KKJPD, BPUK und VDK 0 %. Mit Abkürzungsvarianten läge der Wert höchstens bei 5,5 % (KKJPD und SODK). Diese Obergrenze ist keine Messung und wird nicht als Ergebnis geführt.

**Basisrate.** In den Verzeichnissen erscheinen 1376 verschiedene Namen; 85,2 % davon nur in einer einzigen Vernehmlassung. Die 26 Kantone erscheinen im Mittel in 17,8 Vernehmlassungen, das sind 24,4 % (Median 27,4 %). Die Liste der Eingeladenen steht nicht in den Daten; die Basisrate bezieht sich auf Eingebende, nicht auf Eingeladene.

### Geprüfte Behauptung

«Die Direktorenkonferenzen beteiligen sich an den Vernehmlassungen des Bundes ähnlich regelmässig wie die Kantone, deren Positionen sie bündeln.» (Quelle: Hypothese; der Auftrag der KdK nach Art. 1 der Vereinbarung ist Koordination und Information der Kantone in kantonsrelevanten Bundesangelegenheiten.)

Urteil über die Behauptung: **offen** (inconclusive). Die Zahlen liegen weit unter dem Wert der Kantone, tragen aber kein Urteil: Die Verzeichnisse schneiden Namen teils ab und kennen die Eingeladenen nicht, und der exakte Namensabgleich unterschätzt deshalb. Die KdK und die Direktorenkonferenzen veröffentlichen auf ihren Seiten selbst Stellungnahmen (siehe Messung 1); die Lücke liegt in der Erfassung der Verzeichnisse, nicht zwingend im Verhalten. Ein besserer Abgleich bräuchte eine feste Kennung (UID aus dem Handelsregister oder eine Zuordnung durch Menschen), keine Ähnlichkeit.

## Grenzen

- Neun Konferenzen mit Prüfung, die Mehrheit der Felder ist nicht prüfbar. Die Anteile sind Untergrenzen der Veröffentlichung, nicht Belege für ihr Fehlen.
- `edk.ch` lieferte für automatisierte Abrufe HTTP 403; die EDK ist nur über das Statut im Dokumentenserver edudoc erfasst.
- Seiten hinter Anmeldung (bei der SODK mehrere Bereiche) wurden nicht gelesen.
- Quellen-Kennungen: `fedlex` (Vernehmlassungen) und `intercantonal_conferences` (Websites der Konferenzen und ihre Dokumente); die einzelnen URLs stehen im Inventar.
- Keine Person wird genannt oder eingestuft.

## Vorschlag: neue Registerlücke «Ebene zwischen den Kantonen»

**Übernommen (WP20)** als Lücke `intercantonal_level` in `register_gaps.json`; die Evidenz wird in `register_gaps.py` direkt aus den Messungen `intercantonal_*` gelesen (Dateiangabe `build/measures/…`, im Prozess neu berechnet). Ursprünglicher Entwurf, mit angepasster Beschriftung und Basisratentext im Eintrag: Gleiche Form wie die bestehenden Einträge. Die Evidenz käme aus `build/measures/intercantonal_*.json`; `register_gaps.resolve_evidence` liest bisher nur `harvest/public/data/`, die Anbindung müsste ergänzt werden. Die Rechtsverweise sind als nicht verifiziert gekennzeichnet.

```json
{
  "slug": "intercantonal_level",
  "title": "Ebene zwischen den Kantonen (Konferenzen und Konkordate)",
  "question": "Welche Angabe zu Zugang, Rechnung und Mandaten der Sekretariate enthält ein Register oder Gesetz für die interkantonalen Konferenzen?",
  "what_is_not_recorded": "Die Konferenzen der Kantonsregierungen und der Direktorinnen und Direktoren bereiten Bundesvorlagen und Konkordate vor und geben Stellungnahmen ab. Es gibt kein Register der Konferenzen mit Rechtsform, Finanzierung und Mandaten ihrer Sekretariate; ein Verzeichnis von Interessenbindungen oder externen Mandaten des Sekretariats wurde bei {{ic_reg_found}} der {{ic_n}} geprüften Konferenzen gefunden. Eine Gesamtzahl der Konkordate ist nicht abrufbar.",
  "legal_basis": [
    {"ref": "Vereinbarung über die Konferenz der Kantonsregierungen (iSR 1.2-2)", "says": "Errichtet die KdK als ständige Konferenz mit Plenarkonferenz, Leitendem Ausschuss und Sekretariat; keine Bestimmung zu Öffentlichkeit der Dokumente.", "eli": null, "consolidation": "2006-03-24", "verified": true, "note": "Wortlaut im PDF der iSR gelesen (lexfind.ch/tol/34564)."},
    {"ref": "BGÖ Art. 2 und 6 (SR 152.3)", "says": "Zugangsrecht gilt für die Bundesverwaltung; die Konferenzen sind darin nicht genannt.", "eli": "cc/2006/355", "consolidation": null, "verified": false, "note": "Nicht gegen Fedlex gelesen; Aussage über das Fehlen ist ein offener Befund."}
  ],
  "evidence": [
    {"id": "ic_n", "label": "Geprüfte Konferenzen", "file": "build/measures/intercantonal_publication.json", "path": "results.n_conferences", "fmt": "int", "role": "effect"},
    {"id": "ic_reg_found", "label": "Konferenzen mit gefundenem Verzeichnis von Interessenbindungen oder Mandaten", "file": "build/measures/intercantonal_publication.json", "path": "results.per_field.interest_register.yes", "fmt": "int", "role": "effect"},
    {"id": "ic_fin", "label": "Konferenzen mit veröffentlichter Rechnung", "file": "build/measures/intercantonal_publication.json", "path": "results.per_field.finances.yes", "fmt": "int", "role": "effect"},
    {"id": "ic_cons_max", "label": "Höchster Anteil einer Konferenz an den ausgewerteten Vernehmlassungen (exakter Name)", "file": "build/measures/intercantonal_consultations.json", "path": "results.per_conference.sodk.share_exact_name", "fmt": "pct_frac", "role": "base_rate"},
    {"id": "ic_cantons", "label": "Mittlerer Anteil der Kantone an den ausgewerteten Vernehmlassungen", "file": "build/measures/intercantonal_consultations.json", "path": "results.base_rate.cantons_mean_share", "fmt": "pct_frac", "role": "base_rate"}
  ],
  "base_rate_ids": ["ic_cantons"],
  "base_rate_reading": "Die Kantone antworten in einem Viertel der ausgewerteten Vernehmlassungen aus Anspruch; wer Konferenzen daran misst, liest eine Erfassungslücke der Verzeichnisse als Verhalten. Die Rate widerlegt den Schluss von «Konferenz fehlt im Verzeichnis» auf «Konferenz nimmt nicht Stellung».",
  "reform": {
    "proposal": "Register der interkantonalen Konferenzen und Konkordate (Rechtsform, Sitz, Mitglieder, Sekretariatsträger als Organisation, Jahresrechnung), geführt vom Interkantonalen Publikationsorgan oder der KdK, mit Pflichtverzeichnis der externen Mandate des Sekretariats; Geltung eines Öffentlichkeitsgesetzes für die Konferenzen, entweder durch Konkordatsklausel oder durch das Gesetz des Sitzkantons.",
    "closes": "Wer die Konferenzen sind, was sie kosten, wem sie Zugang geben und welche Mandate ihre Sekretariate halten, wird an einer Stelle prüfbar.",
    "comparative": []
  },
  "history_businesses": []
}
```

Hinweis zum Beispiel: Der Pfad `results.per_conference.sodk.share_exact_name` ist der höchste Wert der aktuellen Messung; bei neuen Daten müsste die Auswahl neu getroffen werden (ein Maximum-Pfad existiert in der Messung nicht).
