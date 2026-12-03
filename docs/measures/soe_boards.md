# Mandate in staatsnahen Betrieben (soe_boards)

Reproduktion: `PYTHONPATH=measures python -m st_measures.cli --only soe_boards`. Alle Zahlen stehen in `build/measures/soe_boards.json`.

## Frage

Wie viele Mandate von Bundesparlamentariern liegen in Betrieben, an denen Bund, Kanton oder Gemeinde die Mehrheit oder eine beherrschende Stellung halten? Und was heisst das für die Regel in Art. 14 lit. e und f ParlG?

## Daten und Vorgehen

- Mandatsregister: 7'578 Mandate, 250 Parlamentarier mit mindestens einem Mandat.
- Kandidaten: 281 Organisationen aus dem Register, die öffentlich-rechtlich oder staatlich sind oder deren Name auf Spital, Energie, Verkehr, Bank, Versicherung u. ä. weist (`soe_candidates.json`).
- Liste staatsnaher Betriebe (`soe_registry.json`): 67 Zeilen, jede mit Quelle. Nach Ebene: Bund 21, Kanton 40, Gemeinde 4, gemischt 2. Darunter alle 24 Kantonalbanken.
- Abgleich: erst über die UID, dann über exakt gleichen normalisierten Namen, nie unscharf. Gefunden: 22 Mandate in 19 Organisationen. Über die UID 20 Mandate (17 Organisationen), über den Namen 2 Mandate (2 Organisationen).

## Stand der Kandidaten

| Status | Kandidaten |
| --- | --- |
| bestätigt staatsnah | 19 |
| bestätigt nicht staatsnah (ausländische Mehrheit) | 2 |
| ausgeschlossen, kein Betrieb (Behörde, Gemeinde, Schule, Vorsorge) | 144 |
| offen | 116 |

Von den 116 offenen Kandidaten sind 11 recherchiert, aber ohne Beleg für Mehrheit oder beherrschende Stellung. 105 sind nicht recherchiert (privatrechtliche Form oder nur Namensmuster). Diese Mandate fehlen in den Summen.

## Ergebnis

22 Mandate. Nach Ebene: Bund 1, Kanton 15, Gemeinde 4, gemischt 2. Nach Kategorie: Energie 6, Verkehr 6, Spital 4, Versicherung 4, Kantonalbank 1, übrige 1, Bundesunternehmen 0. Nach Rolle: Präsidium 4, Geschäftsführung 0, Mitglied 15, übrige 3. Die 4 Präsidien liegen alle ausserhalb des Bundes.

Die Parteitabelle blendet Zellen unter 5 Mandaten aus; nur SP und FDP erreichen 5. Einzelne Betriebe werden nicht genannt.

## Vergleichswert

Die 22 Mandate sind 0,29 % aller Mandate. 21 Parlamentarier haben eines, das sind 8,4 % der Parlamentarier mit Mandat. Über alle Mandate liegen 20,26 % in Präsidium oder Geschäftsführung, in den staatsnahen Betrieben sind es 18,18 %.

## Geprüfte Aussagen

1. «Unvereinbarkeitsregeln halten Bundesparlamentarier aus den Leitungsorganen staatsnaher Betriebe fern.» Art. 14 lit. e ParlG erfasst Mitglieder der geschäftsleitenden Organe, lit. f die Vertreter des Bundes, jeweils bei Organisationen mit Verwaltungsaufgaben und beherrschender Stellung des Bundes. Urteil: **unentschieden**. Das Register zeigt 1 Bundesmandat, keines in Präsidium oder Geschäftsführung. Die Rolle «mitglied» trennt Verwaltungsrat und Geschäftsleitung nicht.
2. «Weil die Unvereinbarkeit nur den Bund erfasst, weichen Bundesparlamentarier in Leitungsämter kantonaler, kommunaler oder gemischter Betriebe aus.» Urteil: **unentschieden**. 4 Mandate in Präsidium oder Geschäftsführung ausserhalb des Bundes gegenüber 0 im Bund. Das sind Mandate in Betrieben, die Art. 14 ParlG nicht erfasst. Ein Ausweichen zeigt es nicht, weil der Vergleich von vorher fehlt.

## Grenzen

- Die Liste ist lückenhaft: Bund und Kantonalbanken sind vollständig, übrige Betriebe nur mit Beleg.
- Das Register enthält nur offengelegte Mandate; viele Betriebe sind darin keine eigene Organisation.
- Die UIDs der Liste stammen aus dem Mandatsdatensatz. Der UID-Abgleich prüft die Namensgleichheit also nicht unabhängig.
- Es werden keine Personen genannt, gezählt oder verglichen; die Betriebe der Mandate werden nicht einzeln genannt, weil sie sonst auf eine Person zurückführen.
