# Vergleichswerte: eine Gemeinde mit den Zahlen dieses Projekts einordnen

Dieses Dokument sagt, welche Referenzzahlen es gibt, wo sie stehen und was sie nicht leisten. Jede Zahl unten steht in einer Datendatei des Projekts; die Datei und der Pfad darin sind angegeben. Wer die Zahl zitiert, soll sie aus der Datei lesen und nicht von hier abschreiben.

Gemeinden sind in diesem Projekt nicht erfasst. Es gibt **keine** Basisrate für Gemeindevergaben, Gemeindemandate oder Bodengeschäfte (siehe «Was fehlt»). Was es gibt, sind Bundeszahlen und drei Kantonsparlamente. Sie taugen als Gegengewicht zu einem voreiligen Schluss, nicht als Massstab, den eine Gemeinde «bestehen» muss.

Gemessen werden Strukturen: ein Verfahren, eine Liste, ein Register. Es werden keine Personen bewertet, verglichen oder gereiht. Namen von Personen gehören nur dann in eine Veröffentlichung, wenn zwei Register dieselbe Tatsache ausdrücklich nennen.

## 1. Anteil freihändiger Vergaben

**Der Schluss, den die Zahl bricht:** «Ein hoher Anteil freihändiger Vergaben in einer Einheit zeigt, dass der Wettbewerb umgangen wird.» Diese Behauptung prüft die Messung «Freihändige Vergaben» (Messdatei `procurement_direct_awards.json` im Release, Abschnitt «Geprüfte Aussage»); ihr Ergebnis ist «offen». Der Schritt vom Verfahrensnamen zum Motiv gilt nicht: Die Zahl zeigt, wie oft ohne Wettbewerb vergeben wird, nicht warum. Das Verzeichnis der zurückgezogenen Aussagen (Korrekturverzeichnis) führt nur Aussagen, die dieses Projekt selbst veröffentlicht und zurückgezogen hat; diese gehört nicht dazu.

| Grösse | Wert | Datei und Pfad |
|---|---|---|
| Anteil freihändiger Vergaben nach Anzahl, Bundesverwaltung | 57 % | Messdatei `procurement_direct_awards.json`, `results.federal_pooled.share_count` (0,5698) |
| Anteil freihändiger Vergaben nach Wert, Bundesverwaltung | 19,6 % | Messdatei `procurement_direct_awards.json`, `results.federal_pooled.share_value` (0,1958) |
| Zugrunde liegende Verträge | 30’624 | Messdatei `procurement_direct_awards.json`, `results.federal_pooled.contracts` |
| Jahre | 2021, 2022, 2023 | Messdatei `procurement_direct_awards.json`, `coverage.years` |

**So vergleichen:**

1. Stellen Sie aus den erhaltenen Dokumenten eine Liste nach dem Schema `kit/schema/gemeinde_vergaben.schema.json` zusammen.
2. Berechnen Sie für die Gemeinde beide Anteile mit derselben Definition wie die Bundesdaten: freihändige Vergaben geteilt durch alle Vergaben, einmal nach Anzahl, einmal nach Wert. Vergleichen Sie Anzahl mit Anzahl und Wert mit Wert, nie gemischt. Die Bundeswerte zeigen, warum: 57 % der Vergaben nach Anzahl, aber 19,6 % nach Wert; die Anzahl überzeichnet das frei vergebene Geld.
3. Lesen Sie das Ergebnis als Frage an die Dokumente, nicht als Befund: Welche Rechtsgrundlage nennt die Begründung der freihändigen Vergabe (Feld `tender.x_rechtsgrundlage`)? Liegt der Auftragswert unter der Schwelle, die der kantonale Erlass für das freihändige Verfahren vorsieht?

**Grenzen (aus der Datei und aus dem Recht):**

- Die Bundeszahlen betreffen nur die zentrale Bundesverwaltung, nur Verträge über der Veröffentlichungsschwelle und nur drei Jahre. Die Messdatei hält fest, dass Kantone, Gemeinden und öffentliche Unternehmen nicht erfasst sind (`procurement_direct_awards.json`, `caveats[3]`).
- Gemeinden vergeben nach kantonalem Recht, mit eigenen Schwellen und Verfahren. Eine Gemeinde mit vielen kleinen Aufträgen unter diesen Schwellen hat fast zwangsläufig einen höheren freihändigen Anteil nach Anzahl. Der Bundeswert ist dafür kein Vergleichsmassstab.
- Die Messdatei sagt selbst (`caveats[0]`): Der Ausnahmegrund steht nicht in den Daten, rechtmässige und vermeidbare freihändige Vergaben lassen sich darin nicht unterscheiden. Das Verfahren erklärt nicht, wie ein Lieferant gewählt wurde. Rechtmässig freihändig heisst nicht verdächtig, und eine offene Ausschreibung schliesst Probleme nicht aus.

## 2. Beratungsaufträge

**Der Schluss, den die Zahl bricht:** «Jeder Beratungsauftrag einer Behörde ist erklärungsbedürftig oder ein Zeichen von Verschwendung.» Die Messung «Beratungsaufträge» (Messdatei `kit_consultancy_contracts.json` im Release, Abschnitt «Geprüfte Aussage») prüft den Kern davon, dass eine Behörde schon auffällt, weil sie Beratungsaufträge vergibt; ihr Ergebnis ist «nicht gestützt». Beratungsaufträge sind in der Bundesverwaltung die Regel, nicht die Ausnahme.

| Grösse | Wert | Datei und Pfad |
|---|---|---|
| Beratungsverträge der Bundesverwaltung | 2’484 | Messdatei `kit_consultancy_contracts.json`, `results.consultancy_contracts` |
| Davon Gesamtvolumen in Franken | 693’959’717 | Messdatei `kit_consultancy_contracts.json`, `results.consultancy_chf` |
| Vergabestellen mit mindestens einem Beratungsvertrag | 59 von 64 | Messdatei `kit_consultancy_contracts.json`, `results.units_with_consultancy` und `results.units` |

Grenze: Die Kategorie «Beratung» wird aus der Bezeichnung des Beschaffungsobjekts gelesen und ist grob; sie fasst laut Messdatei Strategieberatung mit IT-Unterstützung und Übersetzung zusammen (`caveats[0]`). Für eine Gemeinde gibt es keine Entsprechung. Vergleichbar wäre allenfalls nur: «Wie viele Beratungsaufträge im selben Zeitraum, nach einer klar definierten Liste von Aufträgen?», und das ohne Bundeswert als Schwelle.

## 3. Mandate und Interessenbindungen

**Der Schluss, den die Zahl bricht:** «Wer mehrere angegebene Mandate hat, ist deshalb auffällig.» Diese Behauptung prüft die Messung «Interessenbindungen je Ratsmitglied» (Messdatei `kit_declarations_per_member.json` im Release, Abschnitt «Geprüfte Aussage»); ihr Ergebnis ist «nicht gestützt». Die Messung zählt nur Ratsmitglieder mit mindestens einer Angabe und nennt keine Person.

| Grösse | Wert | Datei und Pfad |
|---|---|---|
| Angegebene Interessenbindungen je Ratsmitglied, Bundesparlament | 8,1 | Messdatei `kit_declarations_per_member.json`, `results.federal.declarations_per_member` |
| Median je Ratsmitglied, Bundesparlament | 8 | Messdatei `kit_declarations_per_member.json`, `results.federal.median_per_member` |
| Anteil der Ratsmitglieder mit mindestens zwei Angaben, Bundesparlament | 94,7 % | Messdatei `kit_declarations_per_member.json`, `results.federal.share_of_members_with_at_least_2` (0,947) |
| Dasselbe, Landrat Basel-Landschaft | 7,5 | Messdatei `kit_declarations_per_member.json`, `results.per_canton.BL.declarations_per_member` |
| Dasselbe, Grosser Rat Bern | 6,8 | Messdatei `kit_declarations_per_member.json`, `results.per_canton.BE.declarations_per_member` |
| Dasselbe, Grosser Rat Basel-Stadt | 4 | Messdatei `kit_declarations_per_member.json`, `results.per_canton.BS.declarations_per_member` |

Grenzen (aus der Messdatei, `caveats[1]` und `caveats[2]`): Es sind drei Kantone, die ein maschinenlesbares Register veröffentlichen, vermutlich die transparenteren. Die drei Register fragen Unterschiedliches (Kategorie und Funktion, Art und Daten, Art und Rolle); die Zahlen sind deshalb zwischen den Kantonen nicht vergleichbar und nur lose mit dem Bund. Es sind Parlamente, keine Gemeindeexekutiven, und die Zahlen sagen nichts über Entschädigungen. Sie dürfen daher **nicht** als Schwelle für ein Gemeinderatsmitglied dienen. Sie zeigen nur, dass mehrere angegebene Bindungen in Parlamenten üblich sind und dass die Frage nicht «wie viele», sondern «welche Bindung trifft auf welchen Beschluss» heissen muss (Ausstandsregeln, Vorlage `kit/vorlagen/interessenbindungen_exekutive.md`).

## 4. Bodengeschäfte und Zonenplanung

Es gibt keine Datei mit Referenzwerten. Das Gesuch (Vorlage «Boden und Zonen») liefert Beschlüsse; ein Vergleichswert müsste erst erhoben werden.

## Was fehlt (und was man bräuchte)

- **Gemeindevergaben:** Eine Datei mit Vergabedaten von Gemeinden und Kantonen, mit Definition der Verfahrensarten und der jeweils geltenden Schwellen, aus den amtlichen Publikationen oder aus Gesuchen. Daraus liessen sich Anteile je Kanton und Gemeindegrösse berechnen, mit dem Schluss, den sie brechen, benannt (jede Basisrate nennt den Schluss, den sie bricht). Bis dahin: keine Gemeindezahl veröffentlichen, die auf einem Bundesvergleich beruht.
- **Gemeindemandate:** Eine Erhebung der Offenlegungsregeln der Gemeinden (wer führt ein Register, mit welchen Angaben). Das ist ein Strukturmerkmal der Gemeinde, kein Personenmerkmal.
- **Boden und Zonen:** Eine Quelle für Häufigkeiten von Zonenplanänderungen und Grundstückgeschäften je Gemeinde. Im Projekt ist keine vorhanden.
- **Zählung der Gesuche:** Wie viele Gesuche nach den Vorlagen vollständig, teilweise oder gar nicht beantwortet werden, wäre selbst eine Messgrösse für die Gemeinden. Sie entsteht nur, wenn Gesuche protokolliert werden.
