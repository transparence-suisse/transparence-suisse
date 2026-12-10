# Vorlage: Gesuch um Zugang zu Vergabeunterlagen einer Gemeinde

**Ausfüllhilfe (vor dem Versand löschen)**

| Platzhalter | Einsetzen | Wo nachschlagen |
|---|---|---|
| `{{GESETZ_NAME}}` | Name des kantonalen Gesetzes | `kit/oeffentlichkeitsprinzip.json`, Feld `gesetz.titel` |
| `{{GESETZ_NUMMER}}` | Systematische Nummer | Feld `gesetz.systematische_nummer` |
| `{{GESETZ_LINK}}` | Link zum Erlass | Feld `gesetz.text_url` |
| `{{GEMEINDE}}` | Name der Gemeinde | |
| `{{ZEITRAUM}}` | Zum Beispiel «1. Januar 2024 bis 31. Dezember 2025» | |
| `{{SCHWELLE_CHF}}` | Betrag, ab dem Vergaben aufgelistet werden sollen | Wählen Sie einen Betrag, der zum kommunalen Reglement passt |
| `{{ABSENDER}}` | Ihr Name und Ihre Postadresse | Die meisten Gesetze verlangen eine Zustelladresse; eine Begründung ist in der Regel nicht nötig |
| `{{ORT}}`, `{{DATUM}}` | Ort und Datum des Briefs | |
| `{{FRIST_HINWEIS}}` | Frist für den Entscheid laut Gesetz, oder «keine bestimmte Frist» | Feld `antwortfrist.hinweis` |

Prüfen Sie vorher in der Tabelle, ob das Gesetz Ihres Kantons für Gemeinden gilt (`gilt_fuer_gemeinden`). Gilt es nicht (zum Beispiel Graubünden), nennen Sie stattdessen das kommunale Reglement, sofern die Gemeinde eines hat, oder bitten Sie um die Dokumente ohne Gesetzesbezug.

---

{{ABSENDER}}

An den Gemeinderat / die Gemeindeverwaltung von {{GEMEINDE}}

{{ORT}}, {{DATUM}}

**Gesuch um Zugang zu amtlichen Dokumenten: Vergaben {{ZEITRAUM}}**

Sehr geehrte Damen und Herren

Gestützt auf {{GESETZ_NAME}} ({{GESETZ_NUMMER}}, {{GESETZ_LINK}}) ersuche ich um Zugang zu den folgenden amtlichen Dokumenten der Gemeinde {{GEMEINDE}}.

**Gewünschte Dokumente**

Für Beschaffungen (Lieferungen, Bau- und Dienstleistungen) im Zeitraum {{ZEITRAUM}} mit einem Auftragswert von mindestens {{SCHWELLE_CHF}} Franken:

1. die Liste oder das Verzeichnis der vergebenen Aufträge, soweit die Gemeinde ein solches führt (bitte, wenn möglich, als Tabelle in einem maschinenlesbaren Format wie CSV oder Excel). Falls keine solche Liste besteht, bitte ich um eine kurze schriftliche Bestätigung und um die Dokumente nach den Ziffern 2 bis 5;
2. die Zuschlagsverfügungen oder Vergabeentscheide der zuständigen Behörde zu diesen Aufträgen;
3. bei jeder Vergabe die Angaben zur Verfahrensart (offenes, selektives, Einladungs- oder freihändiges Verfahren), zum Zuschlagsempfänger (Name und, falls vorhanden, UID) und zum Auftragswert;
4. bei freihändigen Vergaben und Einladungsverfahren das Dokument, das die Verfahrenswahl begründet, samt Angabe der angewendeten Rechtsgrundlage;
5. die zugehörigen Verträge oder Auftragsbestätigungen.

**Form der Bearbeitung**

- Ich bitte um die Zustellung in elektronischer Form an die oben genannte Adresse.
- Es geht mir um Dokumente, nicht um Einschätzungen. Es müssen keine neuen Auswertungen erstellt werden; vorhandene Dokumente und Listen genügen.
- Enthalten Dokumente Personendaten Dritter oder Geschäftsgeheimnisse, bitte ich um Zugang zu den Dokumenten mit entsprechenden Schwärzungen, soweit dies das Gesetz verlangt, statt um eine vollständige Ablehnung.
- Sollte nur ein Teil der Dokumente zugänglich sein, bitte ich um Zugang zu diesem Teil und um die Angabe der Gesetzesbestimmung, auf die sich die Einschränkung stützt.
- Falls das Gesetz Gebühren vorsieht und die Bearbeitung kostenpflichtig wird, bitte ich um eine vorgängige Information über den voraussichtlichen Betrag.
- Das Gesetz sieht gegebenenfalls eine Frist für den Entscheid vor: {{FRIST_HINWEIS}}. Ich danke für eine zeitnahe Bearbeitung.
- Bei vollständiger oder teilweiser Ablehnung bitte ich um eine anfechtbare Verfügung oder um den Hinweis auf das Schlichtungsverfahren, sofern Ihr Kanton eines kennt.

Für Rückfragen stehe ich gerne zur Verfügung. Vielen Dank für Ihre Bemühungen.

Freundliche Grüsse

{{ABSENDER}}
