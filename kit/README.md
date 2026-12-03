# Gemeinde-Kit

Material für Medienschaffende und Einwohnerinnen und Einwohner, die ihre eigene Gemeinde prüfen wollen. Leitgedanke: lokale Kontrolle stärken, statt Gemeindedaten zentral zu sammeln. Das Projekt hält keine Gemeindedaten; das Kit liefert Werkzeuge, mit denen man sie selbst beschafft und einordnet.

Das Kit ist keine Rechtsberatung. Vor einem Gesuch den aktuellen Gesetzestext über den Link prüfen.

## Inhalt

| Datei | Zweck |
|---|---|
| [`oeffentlichkeitsprinzip.json`](oeffentlichkeitsprinzip.json) | Pro Kanton: Gesetz, Nummer, Textlink, Geltung für Gemeinden, Gebühren, Antwortfrist, Eskalationsstelle. Jedes Feld mit Quelle und Prüfstatus. |
| [`kantone.md`](kantone.md) | Dieselben Angaben als volle Tabelle, aus der JSON-Datei erzeugt. |
| [`vorlagen/`](vorlagen/) | Gesuchsvorlagen auf Deutsch und Französisch: Vergaben, Interessenbindungen der Exekutive, Beratungsverträge, Boden und Zonen. |
| [`schema/gemeinde_vergaben.schema.json`](schema/gemeinde_vergaben.schema.json) | JSON-Schema für Gemeindevergaben, an OCDS angelehnt; Beispiel mit erfundenen Daten daneben. |
| [`vergleichswerte.md`](vergleichswerte.md) | Wie man eine Gemeinde mit Referenzzahlen dieses Projekts einordnet, und was fehlt. |
| `tools/` (nur im Quell-Repository, nicht im Release-Paket) | Hilfsprogramme: das eine erzeugt die Tabellen aus der JSON-Datei, das andere prüft Dateien gegen das Schema. |

## Vorgehen in vier Schritten

1. Kanton in der Tabelle nachschlagen: Gibt es ein Gesetz, gilt es für Gemeinden, wo ist der Text?
2. Passende Vorlage ausfüllen. Platzhalter wie `{{GESETZ_NAME}}` stammen aus der JSON-Datei.
3. Gesuch schriftlich einreichen, Eingang festhalten, Antwort und Fristen notieren. Bei Ablehnung die Eskalationsstelle der Tabelle nutzen oder eine anfechtbare Verfügung verlangen.
4. Erhaltene Vergabelisten ins Schema übertragen und mit den Vergleichswerten einordnen.

## Öffentlichkeitsprinzip nach Kanton (Kurzfassung)

Die Kurztabelle wird aus der JSON-Datei erzeugt. Links zu den Gesetzestexten, Nummern, Gebühren und Fristen stehen in [`kantone.md`](kantone.md) und in der JSON-Datei. «nicht geprüft» heisst: nicht verifiziert.

<!-- tabelle:start -->
| Kanton | Gesetz | Gemeinden erfasst | Eskalationsstelle im Gesetz |
|---|---|---|---|
| AG | IDAG | nicht geprüft | ja |
| AI | DIAG | ja | ja |
| AR | Informationsgesetz | ja | nein |
| BE | IMG | ja | nein |
| BL | IDG | ja | ja |
| BS | IDG | ja | ja |
| FR | InfoG | ja | ja |
| GE | LIPAD | ja | ja |
| GL | IDAG | ja | nein |
| GR | Öffentlichkeitsgesetz | nein | nein |
| JU | CPDT-JUNE | ja | ja |
| NE | CPDT-JUNE | ja | ja |
| LU | OG §§ 68a-68h | nicht geprüft | nein |
| NW | kÖG (Inkraftsetzung offen) | ja | nein |
| OW | OeG | ja | nein |
| SG | OeffG | ja | nein |
| SH | OG | nicht geprüft | nein |
| SO | InfoDG | ja | ja |
| SZ | ÖDSG | ja | ja |
| TG | ÖffG | ja | ja |
| TI | LIT | ja | ja |
| UR | OeG | ja | nein |
| VD | LInfo | ja | ja |
| VS | GIDA | ja | ja |
| ZG | ÖffG | ja | nein |
| ZH | IDG | ja | nein |
<!-- tabelle:end -->

Stand der Recherche: 2026-12-01. Quellen sind die kantonalen Gesetzessammlungen, lexfind.ch und die Amtsseiten der Beauftragten. Der Verein öffentlichkeitsgesetz.ch diente nur zur Orientierung (kein amtlicher Text).

Wichtigste Befunde:

- Für alle 26 Kantone wurde eine Regelung zum Zugang zu amtlichen Dokumenten gefunden; ein Kanton ganz ohne Regelung kam nicht vor. In Schaffhausen steht sie im Organisationsgesetz, in Luzern in dessen Titel 5a, nicht in einem eigenen Gesetz.
- Nidwalden: Gesetz am 2025-11-26 beschlossen, die Inkraftsetzung liess sich nicht bestätigen.
- Luzern: Öffentlichkeitsprinzip jung; die Geltung für Gemeinden ist offen.
- Graubünden: Gemeinden sind vom Gesetz nicht erfasst. Uri: seit 2026-01-01 erfasst.
- Zürich: Totalrevision des Gesetzes verabschiedet; Inkrafttreten laut Kanton im Juli 2027 (vorläufig).
- Mehrere Kantone kennen keine Beauftragte für den Zugang; dort ist die anfechtbare Verfügung der Weg.

## Ethik

Das Kit dient dazu, Strukturen sichtbar zu machen: wie vergeben wird, wer offenlegt, wie Beschlüsse entstehen. Es dient nicht dazu, Personen anzuklagen.

1. **Keine Anschuldigung.** Eine Liste freihändiger Vergaben, ein Mandat oder ein Beratungsvertrag ist kein Beleg für Fehlverhalten. Rechtmässig vergebene Aufträge und angegebene Mandate sind der Normalfall. Formulieren Sie Gesuche, Notizen und Beiträge als Fragen an Dokumente («Welche Rechtsgrundlage nennt die Begründung?»), nicht als Vermutungen über Motive.
2. **Strukturen beschreiben.** Vergleichen Sie Verfahren, Listen und Regeln (Gemeinde mit Gemeinde, Anteil mit Anteil), nicht Menschen. Es gibt in diesem Kit keine Bewertung und keine Rangliste von Personen. Eine Person wird nur genannt, wenn zwei Register dieselbe Tatsache ausdrücklich nennen und die Nennung der Sache dient.
3. **Zahlen aus Dateien.** Veröffentlichen Sie nur Zahlen, die Sie aus den erhaltenen Dokumenten oder einer benannten Datendatei belegen können. Jede Vergleichszahl nennt den Schluss, den sie bricht (siehe «Vergleichswerte»).
4. **Datenschutz (DSG und kantonale Datenschutzgesetze).** Amtliche Dokumente enthalten Personendaten. Das Öffentlichkeitsprinzip und der Datenschutz sind gegeneinander abzuwägen; die Gemeinde darf schwärzen. Verlangen Sie, was für Ihr Anliegen nötig ist, und nicht mehr.
5. **Private Personen in erhaltenen Dokumenten.**
   - Namen, Adressen, Kontodaten und Gesundheits- oder Sozialangaben Privater (Antragstellende, Nachbarn, Verkäufer von Grundstücken, Mitarbeitende von Firmen) nicht veröffentlichen und nicht weitergeben. Schwärzen Sie sie vor jeder Weitergabe selbst, auch wenn die Gemeinde sie nicht geschwärzt hat.
   - Das Schema enthält absichtlich keine Felder zu Einzelpersonen; erfasst werden Organisationen mit UID. Einzelfirmen sind rechtlich Personen: nur mit Zustimmung oder wenn die Behörde die Angabe selbst veröffentlicht.
   - Hat die Gemeinde irrtümlich zu viel geliefert (nicht geschwärzte Personendaten), melden Sie das der Gemeinde und verwenden Sie die Daten nicht.
   - Erhaltene Dokumente sicher aufbewahren und nach Abschluss löschen, soweit keine Berichterstattungspflicht dagegen spricht.
6. **Gegenüber den Behörden fair bleiben.** Gemeinden arbeiten oft mit kleinen Verwaltungen im Milizsystem. Gesuche möglichst eng fassen, Fristen respektieren, Gebührenhinweise ernst nehmen. Gleiche Gesuche an mehrere Gemeinden sind in Ordnung; massenhafte, unspezifische Gesuche schaden dem Anliegen.
7. **Antwort der Gemeinde einholen.** Vor einer Veröffentlichung die betroffene Gemeinde mit den konkreten Befunden konfrontieren und ihre Antwort wiedergeben.

## Regeln des Projekts

Dieses Kit unterliegt den Regeln des Projekts: keine Bewertung oder Rangliste von Personen, jede veröffentlichte Zahl aus einer Datendatei, keine zurückgezogenen Sätze, nur Allowlist-Release, jede Basisrate mit dem Schluss, den sie bricht.
