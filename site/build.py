"""Static, bilingual (DE primary, FR) site built only from a release bundle.

    python site/build.py                       # use build/release/<newest>, or build one
    python site/build.py --bundle build/release/v2026-12-01 --out build/site

Rules this file keeps (CLAUDE.md):
  2. No number is typed in a template. Every figure is read from a bundle file at build time.
  3. A retracted sentence never reaches a page: sentences quoted in docs/CORRECTIONS.md (and the
     retraction ledger, when the repository is at hand) are filtered, and the build fails if one survives.
  4. Only files of the release bundle feed the site. Nothing is read from harvest/, db/ or build/ledger.json.
Nothing is uploaded. No external request is made at runtime: system fonts, one stylesheet, no script.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import labels  # noqa: E402
import legal  # noqa: E402
import mdlite  # noqa: E402
import polish  # noqa: E402

LANGS = ("de", "fr")
I18N_DIR = HERE / "i18n"
# Public source repository: evidence that cites a data file links to it at the release commit.
REPO_URL = "https://github.com/transparence-suisse/transparence-suisse"
CITED_FILES_DIR = "harvest/public/data"  # where the repository keeps the data files the evidence cites (link target only)

# --------------------------------------------------------------------------------------------- texts
T: dict[str, dict[str, str]] = {
    "de": {
        "site": "Transparence Suisse",
        "tagline": "Wie Einfluss in der Schweiz strukturell wirkt, und welche Register das nicht zeigen.",
        "skip": "Zum Inhalt springen",
        "nav_home": "Start", "nav_gaps": "Registerlücken", "nav_measures": "Messungen", "nav_data": "Daten",
        "nav_method": "Methode & Ethik", "nav_kit": "Gemeinde-Kit",
        "other_lang": "Français", "other_lang_label": "Cette page en français",
        "main_nav": "Hauptnavigation",
        "foot_no_tracking": "Keine Cookies, kein Tracking, keine externen Anfragen; die Seite funktioniert ohne JavaScript.",
        "foot_not_official": "Keine amtliche Veröffentlichung. Massgebend sind die Veröffentlichungen der zitierten Register und Behörden.",
        "foot_version": "Datenstand",
        "foot_dev": "Entwicklungsstand: aus einem nicht bereinigten Arbeitsbaum gebaut.",
        "content_lang_note": "Die Inhalte dieser Seite stammen aus den Dateien des Releases. Zitierte Titel (etwa von parlamentarischen Geschäften) und Abstimmungstexte stehen in der Sprache der Quelle; das Parlament führt manche Abstimmungstexte auch in der deutschen Fassung nur auf Italienisch oder Französisch.",
        # home
        "home_title": "Struktur statt Verdacht",
        "home_lede": "Dieses Projekt misst, wie Einfluss im Schweizer Politikbetrieb strukturell verteilt ist, und belegt, wo öffentliche Register nichts verzeichnen. Zu jeder Lücke gehört ein Reformvorschlag.",
        "thesis_h": "Die Leitthese",
        "thesis_p": "Einfluss ist in der Schweiz strukturell, allgegenwärtig und weitgehend deklariert. Er ist nicht anomal und nicht verborgen. Deshalb findet eine Suche nach Auffälligkeiten in öffentlichen Registern nichts Verwertbares. Was fehlt, sind Register, die zeigen, wo Einfluss tatsächlich wirkt: beim Entwurf in der Verwaltung, in Kommissionen, bei Gruppensekretariaten, bei staatsnahen Betrieben.",
        "thesis_p2": "Darum liefert die Seite Basisraten statt Verdachtsmomente: eine Zahl wird immer mit der Aussage gezeigt, die sie widerlegt, und mit der Lücke, die sie sichtbar macht.",
        "figures_h": "Vier Zahlen aus dem Release",
        "figures_p": "Jede Zahl steht neben der Lücke, die sie belegt. Eine hohe Basisrate bedeutet nicht, dass etwas Verbotenes geschieht; sie zeigt, was normal ist.",
        "figures_more": "Zur Lücke",
        "not_h": "Was diese Seite nicht tut",
        "not_items": [
            "Sie bewertet, ordnet oder vergleicht keine Personen. Es gibt keine Punktzahl und keine Rangliste von Menschen.",
            "Sie behauptet keine Korruption. Bestechung wird in Registern praktisch nie festgehalten; ein Register-Werkzeug kann sie nicht finden.",
            "Sie schliesst aus einer fehlenden Eintragung nicht, dass keine Verbindung besteht. Die Register sind teils Selbstauskunft, teils lückenhaft.",
            "Sie nennt Personen nur dort, wo zwei Register dieselbe Tatsache ausdrücklich bestätigen. Diese Seite nennt keine.",
            "Sie verwendet keine zurückgezogenen Aussagen. Korrekturen stehen offen im Korrekturverzeichnis.",
        ],
        "start_h": "Wo anfangen",
        "start_items": ["gaps", "measures", "data", "kit"],
        "start_gaps": "Registerlücken: was Bundesregister nicht verzeichnen, mit Beleg und Reformvorschlag",
        "start_measures": "Messungen: Fragen, Methoden, Basisraten und Vorbehalte, zu Vergaben, staatsnahen Betrieben und Lücken",
        "start_data": "Daten: Datenblatt, Download, Genauigkeit, Korrekturen",
        "start_kit": "Gemeinde-Kit: Vorlagen für Öffentlichkeitsgesuche, damit man die eigene Gemeinde selbst prüfen kann",
        # gaps
        "gaps_title": "Registerlücken",
        "gaps_lede": "Jede Lücke ist eine Aussage über ein Register, nicht über Personen. Zu jeder Lücke: was fehlt, der Beleg, die Basisrate, die geprüfte Aussage, die Vorbehalte und ein Reformvorschlag mit den bisherigen Reformversuchen im Parlament.",
        "gaps_reform_attempts": "Reformversuche (Geschäfte)",
        "gaps_number": "Belegte Zahl",
        "gaps_none_number": "keine Zahl, strukturelle Lücke",
        "unverified_h": "Nicht verifizierte Rechtsverweise",
        "unverified_p": "Diese Verweise sind im Datensatz als nicht gegen Fedlex geprüft markiert.",
        "gap_missing_h": "Was nicht erfasst ist",
        "gap_question": "Frage",
        "gap_legal_h": "Rechtsgrundlage",
        "gap_verified": "auf Fedlex geprüft", "gap_verified_lexfind": "auf lexfind.ch gelesen",
        "gap_unverified": "nicht verifiziert", "gap_as_of": "Stand",
        "gap_version": "Fassung vom", "gap_retrieved": "abgerufen am",
        "gap_no_history": "Für diese Lücke sind keine früheren Reformgeschäfte erfasst.",
        "gap_evidence_h": "Beleg",
        "gap_evidence_p": "Datei und Pfad zeigen, woher jede Angabe stammt. Die Spalte «Rolle» sagt, wofür die Angabe dient: Messwert (das Ergebnis der Messung), Kontext (Hintergrund) oder Basisrate (die Vergleichsgrösse).",
        "gap_role_h": "Rolle",
        "gap_history_n": "{r} von {c} kuratierten Geschäften abgerufen.",
        "gaps_history_n": "{r} von {c} kuratierten Geschäften abgerufen",
        "gap_role_effect": "Messwert", "gap_role_context": "Kontext", "gap_role_base_rate": "Basisrate",
        "gap_baserate_h": "Basisrate und Einordnung",
        "gap_claim_h": "Geprüfte Aussage",
        "gap_claim_withdrawn": "Eine frühere, zurückgezogene Aussage wurde ebenfalls geprüft und widerlegt. Wortlaut und Begründung stehen im Korrekturverzeichnis.",
        "gap_verdict": "Ergebnis der Prüfung",
        "gap_caveats_h": "Vorbehalte",
        "gap_reform_h": "Reformvorschlag",
        "gap_closes": "Schliesst",
        "gap_comparative_h": "Vergleichbare Praxis (Kontext, keine Aussage über Wirkung)",
        "gap_history_h": "Bisherige Reformversuche",
        "gap_history_p": "Geschäfte aus Curia Vista; die Auswahl ist kuratiert und nicht vollständig.",
        "gap_by_type": "nach Art", "gap_by_outcome": "nach Ausgang",
        "gap_business": "Geschäft", "gap_type": "Art", "gap_title": "Titel", "gap_status": "Status",
        "gap_submitted": "eingereicht", "gap_votes": "Abstimmungen im Rat (Gesamtzahlen)",
        "gap_yes": "Ja", "gap_no": "Nein", "gap_abstain": "Enthaltung", "gap_notvoting": "nicht abgestimmt",
        "gap_repro": "Reproduzieren", "gap_all": "Alle Registerlücken",
        "gap_sources": "Quellen",
        # measures
        "meas_title": "Messungen",
        "meas_lede": "Jede Messung nennt ihre Frage, ihre Methode, die Basisrate, die Aussage, die sie prüft, und ihre Vorbehalte. Die Vorbehalte stehen gleichrangig neben den Ergebnissen.",
        "meas_proc_h": "Vergaben des Bundes",
        "meas_soe_h": "Staatsnahe Betriebe",
        "meas_sub_h": "Bundesausgaben und Subventionen",
        "meas_ic_h": "Ebene zwischen den Kantonen",
        "meas_cons_h": "Vernehmlassungsfristen",
        "meas_soe_missing": "Die Messung zu den Verwaltungsräten staatsnaher Betriebe ist in diesem Release nicht enthalten. Die Datei steht nicht auf der Freigabeliste.",
        "meas_gaps_h": "Registerlücken",
        "meas_gaps_p": "Die {n} Lückenmessungen sind auf den Seiten der Registerlücken im Einzelnen dargestellt.",
        "m_question": "Frage", "m_method": "Methode", "m_coverage": "Abdeckung",
        "m_baserate": "Basisrate", "m_claim": "Geprüfte Aussage", "m_verdict": "Ergebnis der Prüfung",
        "m_caveats": "Vorbehalte", "m_figures": "Kennzahlen", "m_population": "Grundgesamtheit",
        "m_repro": "Reproduzieren", "m_sources": "Quellen", "m_download": "Datei im Release",
        "m_by_year": "nach Jahr", "m_departments": "nach Departement", "m_thresholds": "Schwellenwerte",
        "m_quantiles": "Verteilung (Quantile)", "m_key": "Grösse", "m_value": "Wert",
        "m_note": "Hinweis",
        # data
        "data_title": "Daten",
        "data_lede": "Das Release ist ein Paket mit Prüfsummen. Alles, was hier steht, stammt aus diesen Dateien; nichts ausserhalb der Freigabeliste ist enthalten.",
        "data_dl_h": "Download",
        "data_dl_zip": "Release als ZIP-Datei",
        "data_dl_sha": "Prüfsumme (SHA-256)",
        "data_dl_verify": "Prüfen: Prüfsumme der heruntergeladenen Datei berechnen und mit der Angabe vergleichen.",
        "data_dl_files": "Einzelne Messdateien (JSON)",
        "data_manifest_h": "Dateien im Release",
        "data_file": "Datei", "data_bytes": "Bytes", "data_inzip": "nur im ZIP",
        "data_datasheet_h": "Datenblatt",
        "data_accuracy_h": "Genauigkeit",
        "data_corrections_h": "Korrekturverzeichnis",
        "data_corrections_p": "Zurückgezogene Aussagen werden hier nicht wiederholt. Gezeigt werden Datum, Begründung und betroffene Dateien; der volle Wortlaut steht im Korrekturverzeichnis des Release-Pakets.",
        "data_lang_note": "Die Dokumente des Releases sind auf Englisch verfasst und hier ins Deutsche übersetzt; der englische Originaltext im Release gilt.",
        "data_licence_h": "Lizenz und Quellenhinweise",
        "data_licence_p": "Daten und Texte stehen unter CC BY-SA 4.0. Der Code steht unter der MIT-Lizenz, der Kern der Datenverarbeitung unter AGPL-3.0. Jede Beobachtung nennt ihre Quelle; die Hinweise der Quellen (Parlament, Lobbywatch, opendata.swiss, EFK, simap.ch, lexfind.ch, Internet Archive, kantonale Parlamente) stehen in der Lizenzdatei des Release-Pakets. Nichts hier ist eine amtliche Veröffentlichung.",
        "data_dev": "Dieses Release wurde mit der Option für nicht bereinigte Arbeitsbäume gebaut. Es ist ein Entwicklungsstand.",
        "data_report": "Fehler melden: siehe Datenblatt.",
        # method
        "method_title": "Methode & Ethik",
        "method_lede": "Wie hier gemessen wird, wie Ergebnisse gelesen werden sollen, und welche Regeln nicht verhandelbar sind.",
        "method_rules_h": "Fünf Regeln",
        "method_rules": [
            "Keine Bewertung und keine Rangliste von Personen. Personen werden nur genannt, wenn zwei Register dieselbe Tatsache ausdrücklich bestätigen.",
            "Jede veröffentlichte Zahl stammt aus einer Datendatei des Releases. Diese Seite schreibt keine Zahl von Hand.",
            "Zurückgezogene Aussagen sind verboten. Ein Verzeichnis hält sie fest, und das Release bricht ab, wenn eine wieder auftaucht.",
            "Das Release besteht nur aus Dateien auf einer Freigabeliste. Rohdaten und die lokale Datenbank gehören nie dazu.",
            "Jede Basisrate nennt die Aussage, die sie widerlegt oder prüft.",
        ],
        "method_base_h": "Basisraten statt Verdacht",
        "method_base_p": "Eine Auffälligkeit ist nur auffällig im Vergleich zu dem, was üblich ist. Darum steht neben jedem Ergebnis die Basisrate: bei freihändigen Vergaben etwa die Verteilung über alle Einheiten des Bundes. Eine Einheit am oberen Rand der Verteilung ist dadurch nicht verdächtig; das Gesetz erlaubt freihändige Vergaben aus mehreren Gründen, und die Veröffentlichung nennt den Grund nicht.",
        "method_verdict_h": "Wie «Ergebnis der Prüfung» zu lesen ist",
        "method_verdicts": [
            ("nicht gestützt", "Die Daten stützen die geprüfte Aussage nicht, zum Beispiel weil die Basisrate dasselbe Bild ergibt. Das ist kein Beweis des Gegenteils."),
            ("offen", "Die Daten reichen nicht aus, um über die Aussage zu entscheiden. Der Grund steht dabei."),
            ("gestützt", "Die Daten sind mit der Aussage vereinbar. Auch das ist kein Beweis."),
        ],
        "method_limits_h": "Grenzen",
        "method_limits_p": "Register sind teils Selbstauskunft, teils lückenhaft. Eine fehlende Eintragung ist kein Beleg für das Fehlen einer Verbindung. Verknüpfungen von Organisationen über Quellen hinweg werden nicht veröffentlicht, solange eine Prüfung ihre Genauigkeit nicht belegt; jede Organisation erscheint so, wie die jeweilige Quelle sie nennt.",
        "method_datasheet_h": "Ethikregeln und Grenzen laut Datenblatt",
        "method_datasheet_p": "Auszug aus dem Datenblatt des Releases (Original englisch, hier übersetzt).",
        "method_repro_h": "Reproduzierbarkeit",
        "method_repro_p": "Jede Messdatei nennt den Befehl, der sie erzeugt. Das Release ist für einen Stand von Code, Ledger und Zeitstempel deterministisch; die Prüfsummen erlauben den Vergleich zweier Builds.",
        # kit
        "kit_title": "Gemeinde-Kit",
        "kit_lede": "Material für alle, die ihre eigene Gemeinde prüfen wollen: Vorlagen für Öffentlichkeitsgesuche, ein Schema für Gemeindevergaben und Vergleichswerte. Das Projekt sammelt keine Gemeindedaten zentral.",
        "kit_missing": "Das Gemeinde-Kit ist nicht Teil dieses Release und wird deshalb hier nicht dargestellt. Sobald das Kit auf der Freigabeliste steht, erscheint es an dieser Stelle.",
        "kit_disclaimer": "Das Kit ist keine Rechtsberatung. Vor einem Gesuch den aktuellen Gesetzestext prüfen.",
        "kit_templates_note": "Die Briefvorlagen stehen hier auf Deutsch; sie richten sich an deutschsprachige Gemeindebehörden. Dieselben Vorlagen gibt es auf der französischen Seite auf Französisch.",
        "kit_templates_h": "Dokumente",
        "table": "Tabelle",
        "m_cov_withheld": "Bei {n} von {total} Verträgen ({share}, im Wert von CHF {chf}, {share_chf} des Gesamtwerts) wird der Lieferantenname nicht veröffentlicht, weil der Lieferant eine natürliche Person ist oder sich nicht als juristische Person erkennen lässt.",
        "m_cov_concentration": "Die Konzentration wird nur über Lieferanten mit veröffentlichtem Namen berechnet. Verträge ohne Lieferantennamen fehlen in dieser Berechnung; kleine Lieferanten sind daher untervertreten.",
        "m_cov_shares": "Diese Verträge sind in allen Anteilen nach Verfahren, Anzahl und Wert enthalten, lassen sich aber keinem Lieferanten zuordnen.",
        "corr_entry": "Nr.",
        "verdicts": {"not supported": "nicht gestützt", "inconclusive": "offen", "supported": "gestützt"},
        "yes": "ja", "no": "nein",
    },
    "fr": {
        "site": "Transparence Suisse",
        "tagline": "Comment l’influence agit structurellement en Suisse, et ce que les registres ne montrent pas.",
        "skip": "Aller au contenu",
        "nav_home": "Accueil", "nav_gaps": "Lacunes des registres", "nav_measures": "Mesures", "nav_data": "Données",
        "nav_method": "Méthode et éthique", "nav_kit": "Kit communal",
        "other_lang": "Deutsch", "other_lang_label": "Diese Seite auf Deutsch",
        "main_nav": "Navigation principale",
        "foot_no_tracking": "Pas de cookies, pas de suivi, aucune requête externe; le site fonctionne sans JavaScript.",
        "foot_not_official": "Ce n’est pas une publication officielle. Seules font foi les publications des registres et des autorités citées.",
        "foot_version": "État des données",
        "foot_dev": "État de développement: construit à partir d’un arbre de travail non nettoyé.",
        "content_lang_note": "Le contenu de cette page provient du fichier de la publication; il est traduit en français. Un passage sans traduction à jour reste dans la langue de la source (allemand ou anglais) et est signalé comme tel. Les titres d’objets parlementaires et les textes de vote cités restent dans la langue de la source.",
        "home_title": "La structure plutôt que le soupçon",
        "home_lede": "Ce projet mesure comment l’influence se répartit structurellement dans la politique suisse et documente ce que les registres publics ne consignent pas. Chaque lacune est accompagnée d’une proposition de réforme.",
        "thesis_h": "La thèse centrale",
        "thesis_p": "En Suisse, l’influence est structurelle, omniprésente et en grande partie déclarée. Elle n’est ni anormale ni cachée. C’est pourquoi la recherche d’anomalies dans les registres publics ne donne rien d’exploitable. Ce qui manque, ce sont des registres qui montrent où l’influence agit réellement: dans la rédaction des projets par l’administration, dans les commissions, dans les secrétariats de groupes, dans les entreprises proches de l’État.",
        "thesis_p2": "C’est pourquoi le site fournit des taux de référence plutôt que des soupçons: un chiffre est toujours montré avec l’affirmation qu’il réfute et avec la lacune qu’il rend visible.",
        "figures_h": "Quatre chiffres de la publication",
        "figures_p": "Chaque chiffre figure à côté de la lacune qu’il documente. Un taux de référence élevé ne signifie pas qu’il se passe quelque chose d’interdit; il montre ce qui est habituel.",
        "figures_more": "Vers la lacune",
        "not_h": "Ce que ce site ne fait pas",
        "not_items": [
            "Il n’évalue, ne classe et ne compare aucune personne. Il n’y a ni note ni palmarès de personnes.",
            "Il n’affirme aucune corruption. La corruption n’est quasiment jamais consignée dans un registre; un outil fondé sur les registres ne peut pas la trouver.",
            "Il ne conclut pas de l’absence d’une inscription qu’aucun lien n’existe. Les registres reposent en partie sur l’autodéclaration et sont en partie lacunaires.",
            "Il ne nomme une personne que si deux registres confirment expressément le même fait. Ce site n’en nomme aucune.",
            "Il n’utilise aucune affirmation retirée. Les corrections figurent ouvertement dans le journal des corrections.",
        ],
        "start_h": "Par où commencer",
        "start_items": ["gaps", "measures", "data", "kit"],
        "start_gaps": "Lacunes des registres: ce que les registres fédéraux ne consignent pas, avec preuve et proposition de réforme",
        "start_measures": "Mesures: questions, méthodes, taux de référence et réserves sur les marchés publics, les entreprises proches de l’État et les lacunes",
        "start_data": "Données: fiche technique, téléchargement, exactitude, corrections",
        "start_kit": "Kit communal: modèles de demandes d’accès aux documents officiels pour examiner sa propre commune",
        "gaps_title": "Lacunes des registres",
        "gaps_lede": "Chaque lacune est un constat sur un registre, pas sur des personnes. Pour chacune: ce qui manque, la preuve, le taux de référence, l’affirmation testée, les réserves et une proposition de réforme avec les tentatives antérieures au Parlement.",
        "gaps_reform_attempts": "Tentatives de réforme (objets)",
        "gaps_number": "Chiffre documenté",
        "gaps_none_number": "pas de chiffre, lacune structurelle",
        "unverified_h": "Références juridiques non vérifiées",
        "unverified_p": "Ces références sont signalées dans les données comme non vérifiées sur Fedlex.",
        "gap_missing_h": "Ce qui n’est pas consigné",
        "gap_question": "Question",
        "gap_legal_h": "Base juridique",
        "gap_verified": "vérifié sur Fedlex", "gap_verified_lexfind": "lu sur lexfind.ch",
        "gap_unverified": "non vérifié", "gap_as_of": "état au",
        "gap_version": "version du", "gap_retrieved": "consultée le",
        "gap_no_history": "Aucun objet de réforme antérieur n’est recensé pour cette lacune.",
        "gap_evidence_h": "Preuve",
        "gap_evidence_p": "Le fichier et le chemin indiquent l’origine de chaque donnée. La colonne «Rôle» indique à quoi sert la donnée: valeur mesurée (le résultat de la mesure), contexte (arrière-plan) ou taux de référence (la grandeur de comparaison).",
        "gap_role_h": "Rôle",
        "gap_history_n": "{r} objets sur {c} retenus ont pu être consultés.",
        "gaps_history_n": "{r} objets sur {c} retenus ont pu être consultés",
        "gap_role_effect": "Valeur mesurée", "gap_role_context": "Contexte", "gap_role_base_rate": "Taux de référence",
        "gap_baserate_h": "Taux de référence et lecture",
        "gap_claim_h": "Affirmation testée",
        "gap_claim_withdrawn": "Une affirmation antérieure, retirée, a également été testée et réfutée. Son texte et sa justification figurent dans le journal des corrections.",
        "gap_verdict": "Résultat du test",
        "gap_caveats_h": "Réserves",
        "gap_reform_h": "Proposition de réforme",
        "gap_closes": "Comble",
        "gap_comparative_h": "Pratiques comparables (contexte, pas une affirmation sur l’effet)",
        "gap_history_h": "Tentatives de réforme antérieures",
        "gap_history_p": "Objets de Curia Vista; la sélection est établie par le projet et n’est pas exhaustive.",
        "gap_by_type": "par type", "gap_by_outcome": "par issue",
        "gap_business": "Objet", "gap_type": "Type", "gap_title": "Titre", "gap_status": "Statut",
        "gap_submitted": "déposé", "gap_votes": "Votes au conseil (totaux)",
        "gap_yes": "oui", "gap_no": "non", "gap_abstain": "abstention", "gap_notvoting": "n’a pas voté",
        "gap_repro": "Reproduire", "gap_all": "Toutes les lacunes",
        "gap_sources": "Sources",
        "meas_title": "Mesures",
        "meas_lede": "Chaque mesure indique sa question, sa méthode, son taux de référence, l’affirmation testée et ses réserves. Les réserves ont le même rang que les résultats.",
        "meas_proc_h": "Marchés publics de la Confédération",
        "meas_soe_h": "Entreprises proches de l’État",
        "meas_sub_h": "Dépenses fédérales et subventions",
        "meas_ic_h": "Niveau intercantonal",
        "meas_cons_h": "Délais de consultation",
        "meas_soe_missing": "La mesure sur les conseils d’administration des entreprises proches de l’État ne fait pas partie de cette publication. Le fichier ne figure pas sur la liste d’autorisation.",
        "meas_gaps_h": "Lacunes des registres",
        "meas_gaps_p": "Les {n} mesures des lacunes sont présentées en détail sur les pages des lacunes des registres.",
        "m_question": "Question", "m_method": "Méthode", "m_coverage": "Couverture",
        "m_baserate": "Taux de référence", "m_claim": "Affirmation testée", "m_verdict": "Résultat du test",
        "m_caveats": "Réserves", "m_figures": "Chiffres clés", "m_population": "Population",
        "m_repro": "Reproduire", "m_sources": "Sources", "m_download": "Fichier de la publication",
        "m_by_year": "par année", "m_departments": "par département", "m_thresholds": "Seuils",
        "m_quantiles": "Distribution (quantiles)", "m_key": "Grandeur", "m_value": "Valeur",
        "m_note": "Remarque",
        "data_title": "Données",
        "data_lede": "La publication est un paquet accompagné de sommes de contrôle. Tout ce qui figure ici provient de ces fichiers; rien en dehors de la liste d’autorisation n’y figure.",
        "data_dl_h": "Téléchargement",
        "data_dl_zip": "Publication au format ZIP",
        "data_dl_sha": "Somme de contrôle (SHA-256)",
        "data_dl_verify": "Vérifier: calculer la somme de contrôle du fichier téléchargé et la comparer.",
        "data_dl_files": "Fichiers de mesure individuels (JSON)",
        "data_manifest_h": "Fichiers de la publication",
        "data_file": "Fichier", "data_bytes": "Octets", "data_inzip": "dans le ZIP seulement",
        "data_datasheet_h": "Fiche technique",
        "data_accuracy_h": "Exactitude",
        "data_corrections_h": "Journal des corrections",
        "data_corrections_p": "Les affirmations retirées ne sont pas répétées ici. Sont montrés la date, la justification et les fichiers concernés; le texte intégral figure dans le journal des corrections de la publication.",
        "data_lang_note": "Les documents de la publication sont rédigés en anglais; ils sont traduits ici en français. Le texte original fait foi.",
        "data_licence_h": "Licence et mentions des sources",
        "data_licence_p": "Les données et les textes sont sous CC BY-SA 4.0. Le code est sous licence MIT, le noyau du traitement des données sous AGPL-3.0. Chaque observation indique sa source; les mentions des sources (Parlement, Lobbywatch, opendata.swiss, CDF, simap.ch, lexfind.ch, Internet Archive, parlements cantonaux) figurent dans le fichier de licence de la publication. Rien ici n’est une publication officielle.",
        "data_dev": "Cette publication a été construite avec l’option pour arbres de travail non nettoyés. C’est un état de développement.",
        "data_report": "Signaler une erreur: voir la fiche technique.",
        "method_title": "Méthode et éthique",
        "method_lede": "Comment on mesure ici, comment lire les résultats, et quelles règles ne sont pas négociables.",
        "method_rules_h": "Cinq règles",
        "method_rules": [
            "Aucune évaluation ni classement de personnes. Une personne n’est nommée que si deux registres confirment expressément le même fait.",
            "Chaque chiffre publié provient d’un fichier de données de la publication. Ce site n’écrit aucun chiffre à la main.",
            "Les affirmations retirées sont interdites. Un journal les consigne et la publication est interrompue si l’une d’elles réapparaît.",
            "La publication ne contient que des fichiers d’une liste d’autorisation. Les données brutes et la base locale n’en font jamais partie.",
            "Chaque taux de référence nomme l’affirmation qu’il réfute ou teste.",
        ],
        "method_base_h": "Des taux de référence plutôt que des soupçons",
        "method_base_p": "Une anomalie n’en est une que par rapport à ce qui est habituel. C’est pourquoi chaque résultat est accompagné de son taux de référence: pour les adjudications de gré à gré, par exemple, la distribution sur toutes les unités de la Confédération. Une unité en haut de la distribution n’est pas suspecte pour autant; la loi autorise les adjudications de gré à gré pour plusieurs motifs, et la publication n’indique pas le motif.",
        "method_verdict_h": "Comment lire le «résultat du test»",
        "method_verdicts": [
            ("non étayée", "Les données n’étayent pas l’affirmation testée, par exemple parce que le taux de référence donne la même image. Ce n’est pas la preuve du contraire."),
            ("indéterminée", "Les données ne suffisent pas pour trancher. La raison est indiquée."),
            ("étayée", "Les données sont compatibles avec l’affirmation. Ce n’est pas non plus une preuve."),
        ],
        "method_limits_h": "Limites",
        "method_limits_p": "Les registres reposent en partie sur l’autodéclaration et sont en partie lacunaires. Une inscription absente ne prouve pas l’absence de lien. Les liens entre organisations d’une source à l’autre ne sont pas publiés tant qu’un contrôle n’a pas établi leur exactitude; chaque organisation apparaît telle que la source la désigne.",
        "method_datasheet_h": "Règles d’éthique et limites selon la fiche technique",
        "method_datasheet_p": "Extrait de la fiche technique de la publication (original en anglais, traduit ici).",
        "method_repro_h": "Reproductibilité",
        "method_repro_p": "Chaque fichier de mesure indique la commande qui le produit. La publication est déterministe pour un état donné du code, du registre des observations et de l’horodatage; les sommes de contrôle permettent de comparer deux versions construites.",
        "kit_title": "Kit communal",
        "kit_lede": "Matériel pour toute personne qui veut examiner sa propre commune: modèles de demandes d’accès aux documents officiels, schéma pour les marchés communaux et valeurs de comparaison. Le projet ne collecte pas de données communales de façon centralisée.",
        "kit_missing": "Le kit communal ne fait pas partie de cette publication et n’est donc pas présenté ici. Dès que le kit figurera sur la liste d’autorisation, il apparaîtra à cet endroit.",
        "kit_disclaimer": "Le kit ne constitue pas un conseil juridique. Vérifier le texte de loi en vigueur avant toute demande.",
        "kit_templates_note": "Les modèles de lettre sont présentés ici en français. Les mêmes modèles existent en allemand sur la page allemande, pour les autorités communales de langue allemande.",
        "kit_templates_h": "Documents",
        "table": "Tableau",
        "m_cov_withheld": "Pour {n} contrats sur {total} ({share}, d’une valeur de CHF {chf}, soit {share_chf} de la valeur totale), le nom du fournisseur n’est pas publié, parce que le fournisseur est une personne physique ou ne peut pas être identifié comme personne morale.",
        "m_cov_concentration": "La concentration n’est calculée que sur les fournisseurs dont le nom est publié. Les contrats sans nom de fournisseur n’y figurent pas; les petits fournisseurs sont donc sous-représentés.",
        "m_cov_shares": "Ces contrats sont inclus dans toutes les parts par procédure, en nombre et en valeur, mais ne peuvent être attribués à aucun fournisseur.",
        "corr_entry": "N°",
        "verdicts": {"not supported": "non étayée", "inconclusive": "indéterminée", "supported": "étayée"},
        "yes": "oui", "no": "non",
    },
}

# The simap.ch notice is quoted verbatim (German, as simap.ch requires it); the note on withheld names is ours.
SIMAP_NOTICE = "Dies ist keine amtliche Veröffentlichung. Massgebend sind die Publikationen auf simap.ch."
SIMAP_WITHHELD = {
    "de": "Namen von Lieferanten und Behördenbezeichnungen, die nicht als Organisation erkennbar sind, sind zurückgehalten.",
    "fr": "Les noms de fournisseurs et les désignations d’autorités qui ne sont pas reconnaissables comme organisations sont retenus.",
}

MEASURE_NAMES = {
    "de": {"consultation_periods": "Vernehmlassungsfristen nach der bei der Eröffnung geltenden Regel",
           "procurement_direct_awards": "Freihändige Vergaben",
           "procurement_supplier_concentration": "Konzentration der Lieferanten",
           "procurement_threshold_bunching": "Häufung unter Schwellenwerten",
           "soe_boards": "Verwaltungsräte staatsnaher Betriebe",
           "subsidies_share_of_spending": "Anteil der Transferausgaben",
           "simap_direct_awards": "Freihändige Vergaben der Kantone und Gemeinden (simap)",
           "simap_direct_awards_timeseries": "Freihändige Vergaben der Kantone und Gemeinden, 2021 bis heute",
           "intercantonal_publication": "Was die interkantonalen Konferenzen veröffentlichen",
           "intercantonal_consultations": "Konferenzen in Vernehmlassungen des Bundes"},
    "fr": {"procurement_direct_awards": "Adjudications de gré à gré",
           "procurement_supplier_concentration": "Concentration des fournisseurs",
           "procurement_threshold_bunching": "Concentration sous les seuils",
           "soe_boards": "Conseils d’administration des entreprises proches de l’État",
           "subsidies_share_of_spending": "Part des dépenses de transfert",
           "simap_direct_awards": "Adjudications de gré à gré des cantons et communes (simap)",
           "simap_direct_awards_timeseries": "Adjudications de gré à gré des cantons et communes, de 2021 à aujourd’hui",
           "consultation_periods": "Durée des consultations selon la règle en vigueur à l’ouverture",
           "intercantonal_publication": "Ce que publient les conférences intercantonales",
           "intercantonal_consultations": "Les conférences dans les consultations fédérales"},
}
PROCUREMENT = ["procurement_direct_awards", "procurement_supplier_concentration", "procurement_threshold_bunching",
               "simap_direct_awards", "simap_direct_awards_timeseries"]
HOME_FIGURES = [("gap_group_secretariat_funding", "grp_ext"), ("gap_legislative_footprint", "cp_2016_pct"),
                ("gap_intervention_drafting", "pd_share"), ("gap_procurement_below_threshold_ocds", "pr_direct_count")]


# ------------------------------------------------------------------------------------------ i18n
def tkey(src: str) -> str:
    """Stable key of a content string: first 16 hex digits of the sha256 of the exact source text."""
    return hashlib.sha256(src.encode("utf-8")).hexdigest()[:16]


_IDENT = re.compile(r"^[\w./:#@+\-]+$")


def translatable(s: str) -> bool:
    """A content string worth translating: has a word of 3+ letters and is not an identifier, file name or number."""
    if not re.search(r"[^\W\d_]{3,}", s):
        return False
    if _IDENT.match(s) and re.search(r"[_./:#@\d]", s):
        return False
    if re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)+", s) or re.fullmatch(r"\{\{[^}]+\}\}(\W+\{\{[^}]+\}\})*", s):
        return False  # a slug (retraction id) or a template placeholder
    if not re.search(r"[a-zäöüéèàç]", s):
        return False  # an abbreviation or a label in capitals (BRG, CORRECT)
    if " " not in s.strip() and re.fullmatch(r"[A-Za-zÄÖÜäöüß]+", s) and re.search(r"(?<=[A-Za-zäöüß])[A-ZÄÖÜ]", s):
        return False  # a law abbreviation in camel case (InfoDG, OeffG)
    if re.fullmatch(r"\[[^\]]*\d[^\]]*\]\([^)]*\)", s.strip()):
        return False  # a bare link to a law (law reference, kept as it is)
    return True


BUILT_FROM = re.compile(r"^Built from commit `(?P<commit>\w+)` at (?P<at>\S+?)(?P<dirty> \(working tree was dirty: development build, not for publication\))?\.$")
BUILT_FROM_T = {"de": "Erzeugt aus Commit `{commit}` am {at}", "fr": "Construit à partir du commit `{commit}` le {at}"}
BUILT_FROM_DIRTY = {"de": " (Arbeitsbaum war nicht bereinigt: Entwicklungsstand, nicht zur Veröffentlichung).",
                    "fr": " (arbre de travail non nettoyé: état de développement, non destiné à la publication)."}


DATASHEET_TITLE = re.compile(r"^Datasheet: Swiss transparency release (?P<v>\S+)$")
DATASHEET_TITLE_T = {"de": "Datenblatt: Release Transparence Suisse {v}", "fr": "Fiche technique: publication Transparence Suisse {v}"}

MEASURE_LINE = re.compile(r"^`(?P<name>[\w]+)` \((?P<schema>[^)]*)\): sources (?P<sources>[\w, ]+); (?P<n>\d+) claim\(s\) tested\.$")
MEASURE_LINE_T = {"de": "`{name}` ({schema}): Quellen: {sources}; {n} Aussage(n) geprüft.",
                  "fr": "`{name}` ({schema}): sources: {sources}; {n} affirmation(s) testée(s)."}


class I18n:
    """French translations of content strings (site/i18n/fr.json). A missing or stale entry (its `src` no longer
    equals the string) is not used: the page then shows the original with its own `lang`."""

    def __init__(self, path: Path | None = None, fr_forbid: list[str] | None = None, lang: str = "fr"):
        self.lang = lang
        path = path or I18N_DIR / f"{lang}.json"
        self.table: dict[str, dict] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self.fr_forbid = fr_forbid or []
        self.seen: dict[str, bool] = {}
        self.stale: set[str] = set()

    def get(self, s: str) -> str | None:
        m = BUILT_FROM.match(s)
        if m:  # build-specific line (commit, time): translated by template, not by table entry
            self.seen[s] = True
            return BUILT_FROM_T[self.lang].format(commit=m["commit"], at=m["at"]) + \
                (BUILT_FROM_DIRTY[self.lang] if m["dirty"] else ".")
        mt = DATASHEET_TITLE.match(s)
        if mt:  # the heading names the release: translated by template, so a new version needs no table entry
            self.seen[s] = True
            return DATASHEET_TITLE_T[self.lang].format(v=mt["v"])
        mm = MEASURE_LINE.match(s)
        if mm:  # datasheet line of a measurement: raw source ids become human names
            self.seen[s] = True
            srcs = ", ".join(labels.source_name(x.strip(), self.lang) for x in mm["sources"].split(","))
            return MEASURE_LINE_T[self.lang].format(name=mm["name"], schema=mm["schema"], sources=srcs, n=mm["n"])
        ent = self.table.get(tkey(s))
        fr = None
        if ent is not None and ent.get("src") == s and str(ent.get(self.lang, "")).strip():
            fr = ent[self.lang]
            low = norm_fr(fr)
            for f in self.fr_forbid:
                if f in low:
                    raise SystemExit(f"retracted sentence {f!r} in the French translation of {s[:60]!r}; build stopped (rule 3)")
        elif ent is not None and ent.get("src") != s:
            self.stale.add(s)
        self.seen[s] = fr is not None
        return fr

    def coverage(self) -> tuple[int, int]:
        return sum(self.seen.values()), len(self.seen)


def norm_fr(s: str) -> str:
    """Lower case, typographic apostrophes and non-breaking spaces made plain, runs of white space collapsed."""
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"[\s\u00a0\u202f]+", " ", s)


def load_fr_forbid() -> list[str]:
    p = I18N_DIR / "retractions_fr.json"
    if not p.is_file():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    return sorted({norm_fr(f) for r in d.get("retractions", []) for f in r.get("forbid", []) if f})


# ------------------------------------------------------------------------------------- bundle model
class Bundle:
    def __init__(self, root: Path):
        self.root = root
        self.manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
        self.measures: dict[str, dict] = {}
        for p in sorted((root / "data/measures").glob("*.json")):
            self.measures[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        self.gap_order = self._gap_order()
        self.gaps = [n for n in self.gap_order if n in self.measures]
        self.datasheet = self.text("DATASHEET.md")
        self.accuracy = self.text("ACCURACY.md")
        self.corrections = self.text("docs/CORRECTIONS.md")
        self.kit: dict[str, str] = {}
        kit = root / "kit"
        if kit.is_dir():
            for p in sorted(kit.rglob("*.md")):
                self.kit[p.relative_to(kit).as_posix()] = p.read_text(encoding="utf-8")
        self.forbidden = self._forbidden()
        self.forbidden_fr = load_fr_forbid()

    def text(self, rel: str) -> str:
        p = self.root / rel
        return p.read_text(encoding="utf-8") if p.is_file() else ""

    def _gap_order(self) -> list[str]:
        names = sorted(n.stem for n in (self.root / "data/measures").glob("gap_*.json"))
        order = re.findall(r"\(#(gap_[a-z_]+)\)", self.text("docs/gaps/README.md"))
        seen: list[str] = []
        for n in order + names:
            if n in names and n not in seen:
                seen.append(n)
        return seen

    def _forbidden(self) -> list[str]:
        """Retracted sentences, lower case. From the bundle's correction log; plus the retraction ledger
        when the repository is at hand (it is a guard, no content comes from it)."""
        out = {m.group(1).strip().lower() for m in re.finditer(r"^- Claimed: (.+?)(?:\s*<!--.*)?$",
                                                              self.corrections, re.M)}
        led = REPO / "harvest/scripts/data/retractions.json"
        if led.is_file():
            for r in json.loads(led.read_text(encoding="utf-8")).get("retractions", []):
                out.update(f.lower() for f in r.get("forbid", []))
        return sorted(x for x in out if x)

    def is_retracted(self, s: str) -> bool:
        low = s.lower()
        nlow = norm_fr(s)
        return any(f in low for f in self.forbidden) or any(f in nlow for f in self.forbidden_fr)


# -------------------------------------------------------------------------------------- formatting
def e(s) -> str:
    return html.escape(str(s), quote=True)


# English-formatted numbers inside running text (the release documents and measure texts are written in English)
# become Swiss format on the German and French pages: 50,000 -> 50’000, 70.8% -> 70,8 %, 1531.0 -> 1531,0.
_THOUSANDS = re.compile(r"(?<![\w.,/’-])([1-9]\d{0,2}(?:,\d{3})+)(?![\d]|[.,]\d)")
_PCT_COMPOUND = re.compile(r"(?<![\w.,/])(\d+(?:[.,]\d+)?)%-(?=[A-Za-zÄÖÜäöü])")
_PCT = re.compile(r"(?<![\w.,/-])(\d+(?:[.,]\d+)?)\s?%")
_DECIMAL = re.compile(r"(?<![\w.,/’-])(\d+)\.(\d{1,4})(?![\w]|[.,]\d|-\d)")
_BIGINT = re.compile(r"(?<![\w.,/#:’-])(\d{5,9})(?![\w.,’-])")
_REF_WORDS = re.compile(r"(Art\.|Ziff\.|Abs\.|Anhang|annexe|§|Nr\.|N°|Kap\.|Ch\.|ch\.|BBl|Lit\.)\s*$")
_ABBREV = re.compile(r"(?<![A-Za-z])([A-Z]{2,5}|[a-z][A-Z]{1,3})\.?\s*$")
_CURRENCY = {"CHF", "EUR", "USD", "GBP"}


def systematic_before(before: str) -> bool:
    """True when the number that follows is a statute, section or systematic-collection number (SR 172.056.1,
    SAR 150.700, bGS 133.1, Art. 8.1): what precedes it is a reference word or a capitalised abbreviation that is
    not a currency."""
    if _REF_WORDS.search(before):
        return True
    m = _ABBREV.search(before)
    return bool(m) and m.group(1) not in _CURRENCY


def localize_text(t: str) -> str:
    """Swiss number format in one text node: apostrophe thousands, decimal comma, a space before the percent sign.
    Years, dates, statute and Curia Vista numbers (24.4235), versions and codes are left alone."""
    def thousands(m: re.Match) -> str:
        return m.group(1).replace(",", "\u2019")

    def decimal(m: re.Match) -> str:
        whole, frac = m.group(1), m.group(2)
        if len(whole) == 2 and len(frac) in (3, 4):  # Curia Vista business number 24.4235, 09.486
            return m.group(0)
        if systematic_before(t[:m.start()]):  # a statute or section number
            return m.group(0)
        return f"{whole},{frac}"

    def pct(m: re.Match) -> str:
        return m.group(1).replace(".", ",") + " %"

    def bigint(m: re.Match) -> str:
        return f"{int(m.group(1)):,}".replace(",", "\u2019")

    t = _THOUSANDS.sub(thousands, t)
    t = _PCT_COMPOUND.sub(lambda m: m.group(1).replace(".", ",") + "-%-", t)  # 95%-Intervall -> 95-%-Intervall
    t = _PCT.sub(pct, t)
    t = _DECIMAL.sub(decimal, t)
    return _BIGINT.sub(bigint, t)


def localize_html(body: str) -> str:
    """localize_text on the text nodes of an HTML fragment, leaving tags, code, links' targets and scripts alone."""
    parts = re.split(r"(<[^>]+>)", body)
    skip = 0
    for i, part in enumerate(parts):
        if part.startswith("<"):
            tag = re.match(r"</?([a-zA-Z0-9]+)", part)
            if tag and tag.group(1).lower() in ("code", "pre", "script", "style"):
                skip += -1 if part.startswith("</") else 1
                skip = max(skip, 0)
            continue
        if not skip and part.strip():
            parts[i] = html.escape(localize_text(html.unescape(part)), quote=False)
    return "".join(parts)


def fint(n: int) -> str:
    return f"{n:,}".replace(",", "’")


def fdec(x: float, places: int = 4) -> str:
    s = f"{x:.{places}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def fpct(x: float) -> str:
    """A fraction (0.196) as a percentage: 19,6 %."""
    return f"{x * 100:.1f}".replace(".", ",") + " %"


def fpct_value(x: float) -> str:
    """A value that is a percentage already (0.29 means 0.29 %): 0,29 %. Keys with `pct` in their name."""
    return fdec(x, 2) + " %"


def is_pct_key(key: str) -> bool:
    """A key that holds a percentage already: `..._pct` or `pct_...` (not `within_1pct_below`)."""
    return re.search(r"(^|_)pct($|_)", key) is not None


def fval(key: str, v) -> str:
    if key == "seed" and isinstance(v, int):  # a seed is an identifier, not a quantity
        return str(v)
    if isinstance(v, bool):
        return "ja" if v else "nein"
    if key in ("q1", "q3", "iqr") and isinstance(v, float):  # quartiles of a share: shown as a percentage
        return fpct(v)
    if isinstance(v, int) and not is_pct_key(key):
        return str(v) if (1800 < v < 2200 and "year" in key) else fint(v)
    if isinstance(v, float) or (isinstance(v, int) and is_pct_key(key)):
        if is_pct_key(key):
            return fpct_value(float(v))
        if 0 <= v <= 1 and any(w in key for w in ("share", "rate")):
            return fpct(v)
        return fdec(v)
    if isinstance(v, list):
        return ", ".join(fval(key, x) for x in v) if all(not isinstance(x, (dict, list)) for x in v) else ""
    return str(v)


def lg(s: str) -> str:
    """Language of a free-form data string: the envelopes mix German and English."""
    low = s.lower()
    de = (len(re.findall(r"\b(der|die|das|und|nicht|ist|ein|eine|einer|von|mit|für|zu|den|dem|im|auf|bei|sind|wird|werden|"
                         r"dass|auch|nur|über|oder|wie|nach|aus|dies|diese|keine|kein|als|es|zur|zum|am|um|wo|sich|hier)\b", low))
          + 2 * len(re.findall(r"[äöüß]", low)))
    en = len(re.findall(r"\b(the|is|of|and|are|not|to|in|for|that|with|by|as|it|who|every|once|publishes|drafted|above|year|which|were|was|their|between|each|any)\b", low))
    return "en" if en > de else "de"


_FR_VOTE = re.compile(r"\b(Proposition|Adopter|Rejeter|minorité|majorité|Votation|donner suite)\b")
_IT_VOTE = re.compile(r"\b(Proposta|Accettare|Respingere|maggioranza|minoranza|Votazione|dare seguito|dare)\b")


def vote_lang(text: str) -> str:
    """Language of a vote's meaning text: the OData vote record carries French and Italian texts in its German rows."""
    if _FR_VOTE.search(text):
        return "fr"
    if _IT_VOTE.search(text):
        return "it"
    return "de"


class Page:
    def __init__(self, path: str, lang: str, title: str, body: str, nav: str, desc: str = ""):
        self.path, self.lang, self.title, self.body, self.nav, self.desc = path, lang, title, body, nav, desc


OMITTED = {"de": "[zurückgezogene Aussage; Wortlaut wird nicht wiederholt]",
           "fr": "[affirmation retirée ; formulation non reprise]"}


class Site:
    def __init__(self, b: Bundle, i18n: I18n | None = None, i18n_de: I18n | None = None,
                 legal_cfg: dict[str, str] | None = None):
        self.b = b
        # the legal page exists only once site/legal.json names the responsible party and a contact
        self.legal = legal_cfg if legal_cfg is not None else legal.load()
        self.i18n = i18n or I18n(fr_forbid=b.forbidden_fr)
        self.i18n_de = i18n_de or I18n(lang="de")
        self.pages: list[Page] = []

    def c(self, lang: str, s, src: str | None = None) -> tuple[str, str]:
        """Content string for a page: (escaped text, language of that text). On French pages the translation from
        i18n/fr.json is used; with none (or a stale one) the original is shown and keeps its own language."""
        s = str(s)
        sl = src or lg(s)
        tr = self.translator(lang, sl)
        if tr is not None and translatable(s):
            out = tr.get(s)
            if out is not None:
                return e(out), lang
        return e(s), sl

    def translator(self, lang: str, src_lang: str) -> "I18n | None":
        """The table that translates a string of `src_lang` for a page in `lang`, or None. French pages translate
        German and English; German pages translate only English (the release documents and measure texts)."""
        if lang == "fr" and src_lang in ("de", "en"):
            return self.i18n
        if lang == "de" and src_lang == "en":
            return self.i18n_de
        return None

    def raw(self, lang: str, s, src: str | None = None) -> str:
        """The same content string, not escaped (page title, meta description)."""
        return html.unescape(self.c(lang, s, src)[0])

    def sp(self, lang: str, s, src: str | None = None) -> str:
        """Inline span with a content string and its language."""
        txt, lc = self.c(lang, s, src)
        return f'<span lang="{lc}">{txt}</span>'

    # ------------------------------------------------------------ chrome
    def base(self, path: str) -> str:
        return "../" * path.count("/")

    def href(self, path: str, lang: str, target: str) -> str:
        return self.base(path) + ("fr/" if lang == "fr" else "") + target

    def wrap(self, p: Page) -> str:
        t = T[p.lang]
        base = self.base(p.path)
        other = "fr" if p.lang == "de" else "de"
        sw_target = (p.path[3:] if p.path.startswith("fr/") else p.path)
        sw = base + ("fr/" if other == "fr" else "") + sw_target
        navs = [("home", "index.html", "nav_home"), ("gaps", "luecken/index.html", "nav_gaps"),
                ("measures", "messungen.html", "nav_measures"), ("data", "daten.html", "nav_data"),
                ("method", "methode.html", "nav_method"), ("kit", "kit.html", "nav_kit")]
        # `path` of a fr page already lives under fr/, so base() accounts for the extra level
        items = "".join(
            f'<li><a href="{e(self.href(p.path, p.lang, tgt))}"'
            f'{" aria-current=\"page\"" if p.nav == key else ""}>{e(t[lbl])}</a></li>'
            for key, tgt, lbl in navs)
        m = self.b.manifest
        dev = f"<br>{e(t['foot_dev'])}" if m.get("allow_dirty") or m.get("dirty") else ""
        legal_link = (f'\n<p><a href="{e(self.href(p.path, p.lang, legal.PATH))}">{e(legal.TITLE[p.lang])}</a></p>'
                      if self.legal else "")
        return polish.polish_html(f"""<!doctype html>
<html lang="{p.lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(p.title)} – {e(t['site'])}</title>
<meta name="description" content="{e(p.desc or t['tagline'])}">
<meta name="color-scheme" content="light dark">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="stylesheet" href="{base}static/style.css">
<link rel="icon" href="data:,">
</head>
<body>
<a class="skip" href="#main">{e(t['skip'])}</a>
<header class="site"><div class="wrap">
<a class="brand" href="{e(self.href(p.path, p.lang, 'index.html'))}">{e(t['site'])}</a>
<nav aria-label="{e(t['main_nav'])}"><ul>{items}</ul></nav>
<a class="lang" href="{e(sw)}" hreflang="{other}" lang="{other}" aria-label="{e(t['other_lang_label'])}">{e(t['other_lang'])}</a>
</div></header>
<main id="main"><div class="wrap">
{polish.drop_empty_headings(localize_html(p.body))}
</div></main>
<footer class="site"><div class="wrap">
<p>{e(t['foot_not_official'])}</p>
<p>{e(t['foot_no_tracking'])}</p>{legal_link}
<p>{e(t['foot_version'])}: <code>{e(m['version'])}</code>, <code>{e(m['git_commit'][:7])}</code>, {e(m['generated_at'][:10])}{dev}</p>
</div></footer>
</body>
</html>
""", p.lang)

    def add(self, path: str, lang: str, title: str, body: str, nav: str, desc: str = "") -> None:
        self.pages.append(Page(("fr/" if lang == "fr" else "") + path, lang, title, body, nav, desc))

    # ------------------------------------------------------------ helpers
    def file_link(self, lang: str, path: str, source: str, label: str | None = None) -> str:
        """A cited data file as a link: files of the release bundle (build/measures/...) point at the download of the
        bundle, every other file at the public source repository at the release commit (traceability, rule 2).
        `path` is the page path, to reach the download folder from a page in a sub-directory."""
        name = Path(source).name
        text = f"<code>{e(label or name)}</code>"
        if source.startswith("build/measures/"):
            href = self.base(("fr/" if lang == "fr" else "") + path) + f"download/measures/{name}"
            return f'<a href="{e(href)}">{text}</a>'
        href = f"{REPO_URL}/blob/{self.b.manifest['git_commit']}/{source}"
        return f'<a href="{e(href)}" rel="noopener">{text}</a>'

    @staticmethod
    def up(lang: str) -> str:
        """Prefix from a top-level page of this language to the shared files at the site root."""
        return "../" if lang == "fr" else ""

    def md(self, lang: str, text: str, lang_of_text: str, label: str, h_shift: int = 1, extra_omit=None,
           translate: bool = True, id_prefix: str = "") -> str:
        def omit(line: str) -> bool:
            return self.b.is_retracted(line) or bool(extra_omit and extra_omit(line))
        tr = self.translator(lang, lang_of_text)
        if tr is not None and not translate:
            body = mdlite.render(text, h_shift=h_shift, table_label=label, omit=omit, id_prefix=id_prefix,
                                 omitted=OMITTED[lang], omitted_lang=lang)
            return f'<div lang="{lang_of_text}">{body}</div>'
        if tr is not None:
            orig = mdlite.inline

            def inline_fr(piece: str) -> str:
                bare = re.sub(r"\]\([^)]*\)", "]", re.sub(r"`[^`]*`", "", piece))
                if not translatable(bare) or not translatable(piece):
                    return orig(piece)
                fr = tr.get(piece)
                if fr is not None:
                    return orig(fr)
                return f'<span lang="{lang_of_text}">{orig(piece)}</span>'

            mdlite.inline = inline_fr
            try:
                body = mdlite.render(text, h_shift=h_shift, table_label=label, omit=omit, id_prefix=id_prefix,
                                 omitted=OMITTED[lang], omitted_lang=lang)
            finally:
                mdlite.inline = orig
            return f'<div lang="{lang}">{self.humanise(lang, body)}</div>'
        body = mdlite.render(text, h_shift=h_shift, table_label=label, omit=omit, id_prefix=id_prefix,
                                 omitted=OMITTED[lang], omitted_lang=lang)
        return f'<div lang="{lang_of_text}">{body}</div>'

    def humanise(self, lang: str, body: str) -> str:
        """Source ids and tier names that a document prints as table cells become human names; a data file name in a
        cell becomes a link to the file in the public repository."""
        def cell(m: re.Match) -> str:
            v = m.group(1)
            if re.fullmatch(r"[a-z][a-z0-9_]+\.json", v):
                return f"<td>{self.file_link(lang, 'daten.html', CITED_FILES_DIR + '/' + v)}</td>"
            if v in labels.SOURCES:
                return f"<td>{e(labels.source_name(v, lang))}</td>"
            if v in labels.TIERS:
                return f"<td>{e(labels.TIERS[v][0 if lang == 'de' else 1])}</td>"
            return m.group(0)
        body = re.sub(r"<td>([a-z][a-z0-9_.]+)</td>", cell, body)
        # ids inside running text (source pairs such as lobbywatch+parliament_odata), outside code spans
        parts = re.split(r"(<code>.*?</code>)", body, flags=re.S)
        for i in range(0, len(parts), 2):
            parts[i] = re.sub(r"\b[a-z]+_[a-z]+\b", lambda m: labels.source_short(m.group(0), lang)
                              if m.group(0) in labels.SOURCES else m.group(0), parts[i])
        return "".join(parts)

    def verdict(self, lang: str, v: str) -> str:
        return T[lang]["verdicts"].get(v, v)

    def table(self, head: list[str], rows: list[list[str]], label: str, numeric_from: int = 1) -> str:
        h = "".join(f'<th scope="col"{" class=\"num\"" if i >= numeric_from else ""}>{e(c)}</th>'
                    for i, c in enumerate(head))
        r = "".join("<tr>" + "".join(
            f'<td{" class=\"num\"" if i >= numeric_from else ""}>{e(c)}</td>' for i, c in enumerate(row)) + "</tr>"
                    for row in rows)
        return (f'<div class="scroll" role="region" tabindex="0" aria-label="{e(label)}">'
                f"<table><thead><tr>{h}</tr></thead><tbody>{r}</tbody></table></div>")

    def caveats(self, lang: str, items: list[str]) -> str:
        t = T[lang]
        li = "".join('<li lang="%s">%s</li>' % (lc, tx) for tx, lc in (self.c(lang, x) for x in items))
        return f'<section class="box caveat" aria-labelledby="cav"><h2 id="cav">{e(t["m_caveats"])}</h2><ul>{li}</ul></section>'

    @staticmethod
    def cl(lang: str) -> str:
        return "de"

    def content_lang(self, name: str) -> str:
        return "de" if name.startswith("gap_") else "en"

    # ------------------------------------------------------------ pages
    def build_all(self) -> None:
        for lang in LANGS:
            self.home(lang)
            self.gaps_index(lang)
            for n in self.b.gaps:
                self.gap_page(lang, n)
            self.measures_page(lang)
            self.data_page(lang)
            self.method_page(lang)
            self.kit_page(lang)
            if self.legal:
                self.add(legal.PATH, lang, legal.TITLE[lang], legal.body(lang, self.legal, REPO_URL),
                         "legal", legal.LEDE[lang])

    def figure_data(self, name: str, rid: str):
        env = self.b.measures.get(name)
        if not env:
            return None
        for r in env["base_rate"].get("rates", []):
            if r.get("id") == rid:
                return env, r
        return None

    def home(self, lang: str) -> None:
        t = T[lang]
        figs = []
        for name, rid in HOME_FIGURES:
            got = self.figure_data(name, rid)
            if not got:
                continue
            env, r = got
            link = f"luecken/{name}.html"
            figs.append(f'<li><span class="n">{self.sp(lang, r["display"], "de")}</span>'
                        f'<span class="l">{self.sp(lang, r["label"], "de")}</span>'
                        f'<span class="l"><a href="{e(link)}">{e(t["figures_more"])}: {self.sp(lang, env["results"]["title"], "de")}</a></span></li>')
        starts = "".join(
            f'<li><a href="{e(tgt)}">{e(t[key])}</a></li>'
            for tgt, key in (("luecken/index.html", "start_gaps"), ("messungen.html", "start_measures"),
                             ("daten.html", "start_data"), ("kit.html", "start_kit")))
        nots = "".join(f"<li>{e(x)}</li>" for x in t["not_items"])
        body = f"""<p class="kicker">{e(t['site'])}</p>
<h1>{e(t['home_title'])}</h1>
<p class="lede">{e(t['home_lede'])}</p>
<h2>{e(t['thesis_h'])}</h2>
<p>{e(t['thesis_p'])}</p>
<p>{e(t['thesis_p2'])}</p>
<h2>{e(t['figures_h'])}</h2>
<p>{e(t['figures_p'])}</p>
<ul class="figures">{''.join(figs)}</ul>
<section class="box" aria-labelledby="not"><h2 id="not">{e(t['not_h'])}</h2><ul>{nots}</ul></section>
<h2>{e(t['start_h'])}</h2>
<ul>{starts}</ul>
"""
        self.add("index.html", lang, t["home_title"], body, "home", t["home_lede"])

    def gaps_index(self, lang: str) -> None:
        t = T[lang]
        cards = []
        for n in self.b.gaps:
            env = self.b.measures[n]
            res = env["results"]
            rates = env["base_rate"].get("rates", [])
            num = "; ".join(f'{self.c(lang, r["label"], "de")[0]}: {self.c(lang, r["display"], "de")[0]}'
                            for r in rates) or e(t["gaps_none_number"])
            att = res.get("reform_history", {})
            cards.append(
                f'<li><a href="{n}.html">{self.sp(lang, res["title"], "de")}</a>'
                f'<br><span class="muted">{e(t["gaps_number"])}: <span lang="{"fr" if lang == "fr" else "de"}">{num}</span></span>'
                f'<br><span class="muted">{e(t["gaps_reform_attempts"])}: {e(t["gaps_history_n"].format(r=att.get("retrieved", 0), c=att.get("curated", 0)))}</span></li>')
        unver = []
        for n in self.b.gaps:
            for lb in self.b.measures[n]["results"].get("legal_basis", []):
                if not lb.get("verified"):
                    unver.append(f'<li><strong>{e(self.ref(lang, lb))}</strong> '
                                 f'({self.sp(lang, self.b.measures[n]["results"]["title"], "de")})'
                                 f'{": " + self.sp(lang, lb["note"], "de") if lb.get("note") else ""}</li>')
        body = f"""<h1>{e(t['gaps_title'])}</h1>
<p class="lede">{e(t['gaps_lede'])}</p>
<p class="muted">{e(t['content_lang_note'])}</p>
<ul class="cards">{''.join(cards)}</ul>
<section class="box caveat" aria-labelledby="unv"><h2 id="unv">{e(t['unverified_h'])}</h2><p>{e(t['unverified_p'])}</p><ul>{''.join(unver)}</ul></section>
"""
        self.add("luecken/index.html", lang, t["gaps_title"], body, "gaps", t["gaps_lede"])

    def gap_page(self, lang: str, name: str) -> None:
        t = T[lang]
        env = self.b.measures[name]
        res = env["results"]
        title = res["title"]
        out: list[str] = []
        out.append(f'<p class="kicker"><a href="index.html">{e(t["gaps_title"])}</a></p>')
        out.append(f'<h1>{self.sp(lang, title, "de")}</h1>')
        out.append(f'<p class="muted">{e(t["content_lang_note"])}</p>')
        out.append(f'<h2>{e(t["gap_missing_h"])}</h2><p class="lede">{self.sp(lang, res.get("what_is_not_recorded", ""), "de")}</p>')
        out.append(f'<p><strong>{e(t["gap_question"])}.</strong> {self.sp(lang, env["question"], "de")}</p>')
        # legal basis
        lb = res.get("legal_basis", [])
        if lb:
            lis = []
            for x in lb:
                if not x.get("verified"):
                    flag = t["gap_unverified"]
                elif x.get("source") == "lexfind":
                    flag = t["gap_verified_lexfind"]
                else:
                    flag = t["gap_verified"]
                when = ""
                if x.get("verified") and x.get("consolidation"):
                    when = f'; {t["gap_version"]} {x["consolidation"]}'
                    if x.get("retrieved"):
                        when += f', {t["gap_retrieved"]} {x["retrieved"]}'
                note = f' <span class="muted">{self.sp(lang, x["note"])}</span>' if x.get("note") else ""
                ref = e(self.ref(lang, x))
                if x.get("url"):
                    ref = f'<a href="{e(x["url"])}" rel="noopener">{ref}</a>'
                lis.append(f'<li><strong>{ref}</strong> ({e(flag)}{e(when)}): {self.sp(lang, x.get("says", ""))}{note}</li>')
            out.append(f'<h2>{e(t["gap_legal_h"])}</h2><ul>{"".join(lis)}</ul>')
        # evidence
        ev = [x for x in res.get("evidence", []) if x.get("role") != "refuted_claim"
              and not self.b.is_retracted(str(x.get("display", "")))]
        if ev:
            rows = []
            for x in ev:
                role = {"effect": t["gap_role_effect"], "context": t["gap_role_context"],
                        "base_rate": t["gap_role_base_rate"]}.get(x.get("role"), x.get("role", ""))
                rows.append(f'<tr><td>{self.sp(lang, x["label"], "de")}</td><td>{self.sp(lang, x["display"])}</td>'
                            f'<td>{e(role)}</td><td>{self.file_link(lang, f"luecken/{name}.html", x["source"])} '
                            f'<code>{e(x["path"])}</code></td></tr>')
            out.append(f'<h2>{e(t["gap_evidence_h"])}</h2><p>{e(t["gap_evidence_p"])}</p>'
                       f'<div class="scroll" role="region" tabindex="0" aria-label="{e(t["gap_evidence_h"])}"><table><thead><tr>'
                       f'<th scope="col">{e(t["m_key"])}</th><th scope="col">{e(t["m_value"])}</th><th scope="col">{e(t["gap_role_h"])}</th>'
                       f'<th scope="col">{e(t["gap_sources"])}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        # base rate
        br = env["base_rate"]
        parts = []
        for r in br.get("rates", []):
            parts.append(f'<li>{self.sp(lang, r["label"], "de")}: <strong>{self.sp(lang, r["display"], "de")}</strong> '
                         f'{self.file_link(lang, f"luecken/{name}.html", r["source"])}</li>')
        out.append(f'<h2>{e(t["gap_baserate_h"])}</h2>')
        if parts:
            out.append(f'<ul>{"".join(parts)}</ul>')
        if br.get("reading"):
            out.append(f'<p>{self.sp(lang, br["reading"])}</p>')
        if br.get("note"):
            out.append(f'<p class="muted">{self.sp(lang, br["note"])}</p>')
        # claims
        out.append(f'<h2>{e(t["gap_claim_h"])}</h2>')
        withdrawn = False
        for c in env["claims_tested"]:
            if str(c.get("source", "")).startswith("retraction ledger") or self.b.is_retracted(c["claim"]):
                withdrawn = True
                continue
            out.append(f'<p>«{self.sp(lang, c["claim"])}»</p>'
                       f'<p>{e(t["gap_verdict"])}: <span class="verdict">{e(self.verdict(lang, c["verdict"]))}</span></p>'
                       f'<p>{self.sp(lang, c.get("why", ""))}</p>')
        if withdrawn:
            out.append(f'<p><a href="{e(self.corr_href(lang))}">{e(t["gap_claim_withdrawn"])}</a></p>')
        # caveats, as prominent as results
        out.append(self.caveats(lang, env["caveats"]))
        # reform
        rf = res.get("reform", {})
        if rf:
            out.append(f'<h2>{e(t["gap_reform_h"])}</h2><p class="lede">{self.sp(lang, rf.get("proposal", ""), "de")}</p>')
            if rf.get("closes"):
                out.append(f'<p><strong>{e(t["gap_closes"])}:</strong> {self.sp(lang, rf["closes"], "de")}</p>')
            comp = rf.get("comparative", [])
            if comp:
                lis = "".join(f'<li><strong>{self.sp(lang, c["jurisdiction"], "de")}:</strong> {self.sp(lang, c["what"], "de")}</li>'
                              for c in comp)
                out.append(f'<h3>{e(t["gap_comparative_h"])}</h3><ul>{lis}</ul>')
        # history
        rh = res.get("reform_history")
        if rh:
            out.append(f'<h2>{e(t["gap_history_h"])}</h2>')
            shown = [bz for bz in rh.get("businesses", []) if bz.get("available", True)]
            if not shown:
                out.append(f'<p>{e(t["gap_no_history"])}</p>')
            else:
                out.append(f'<p>{e(t["gap_history_p"])} {e(t["gap_history_n"].format(r=rh["retrieved"], c=rh["curated"]))}</p>')
                summ = []
                for key, field in (("gap_by_type", "by_type"), ("gap_by_outcome", "by_outcome")):
                    items = ", ".join(f'{self.c(lang, k, "de")[0]} {v}' for k, v in rh.get(field, {}).items())
                    if items:
                        summ.append(f'{e(t[key])}: {items}')
                if summ:
                    out.append(f'<p lang="{lang}">{"<br>".join(summ)}.</p>')
                lis = []
                for bz in shown:
                    votes = ""
                    for v in bz.get("roll_call_votes", []):
                        # a vote is shown only with the meaning of Yes and No from the vote record; without it
                        # "Ja 88, Nein 79" says nothing (Yes may be the committee majority's motion to reject)
                        if not (v.get("meaning_yes") and v.get("meaning_no")):
                            continue
                        tt = v["totals"]
                        subject = v.get("subject")
                        subj = f' ({self.sp(lang, subject, vote_lang(subject))})' if subject and subject != "(ohne Titel)" else ""
                        votes += (f'<br><span class="muted">{e(v["date"])}, {self.sp(lang, v.get("chamber_inferred", ""), "de")}{subj}: '
                                  f'{e(t["gap_yes"])} (= {self.sp(lang, v["meaning_yes"], vote_lang(v["meaning_yes"]))}) {e(tt["yes"])}, '
                                  f'{e(t["gap_no"])} (= {self.sp(lang, v["meaning_no"], vote_lang(v["meaning_no"]))}) {e(tt["no"])}, '
                                  f'{e(t["gap_abstain"])} {e(tt["abstain"])}, {e(t["gap_notvoting"])} {e(tt["not_voting"])}</span>')
                    number = e(bz["short_number"])
                    if bz.get("link"):
                        number = f'<a href="{e(bz["link"])}" rel="noopener">{number}</a>'
                    lis.append(f'<li><strong>{number}</strong> '
                               f'({self.sp(lang, bz.get("type_abbreviation", ""), "de")}, {e(t["gap_submitted"])} {e(bz.get("submitted", ""))}): '
                               f'{self.sp(lang, bz["title"], "de")}. {e(t["gap_status"])}: {self.sp(lang, bz.get("status", ""), "de")}'
                               f'{"; " + self.sp(lang, bz["outcome"], "de") if bz.get("outcome") and bz.get("outcome").casefold() != (bz.get("status") or "").casefold() else ""}'
                               f'{votes}</li>')
                out.append(f'<ul>{"".join(lis)}</ul>')
        out.append(f'<h2>{e(t["gap_repro"])}</h2><p><code>{e(env["reproducibility"])}</code></p>'
                   f'<p class="muted">{e(t["gap_sources"])}: {e(", ".join(labels.source_name(x, lang) for x in env["sources"]))}</p>'
                   f'<p><a href="index.html">{e(t["gap_all"])}</a></p>')
        self.add(f"luecken/{name}.html", lang, self.raw(lang, title), "\n".join(out), "gaps",
                 self.raw(lang, res.get("what_is_not_recorded", ""))[:200])

    @staticmethod
    def ref(lang: str, lb: dict) -> str:
        """A statute citation in the page language (`ref_fr` from the data for French pages)."""
        return lb.get("ref_fr") or lb["ref"] if lang == "fr" else lb["ref"]

    def corr_href(self, lang: str) -> str:
        return "../daten.html#corrections"

    # ------------------------------------------------------------ measures
    def cell(self, lang: str, key: str, v) -> str:
        """A table cell: strings are content (translated), numbers follow the formatting contract of fval."""
        if v is None or v == "":
            return ""
        if isinstance(v, str):
            return self.raw(lang, v)
        if isinstance(v, bool):
            return T[lang]["yes" if v else "no"]
        return fval(key, v)

    def kv_table(self, lang: str, d: dict, label: str) -> str:
        t = T[lang]
        rows = [[labels.label(k, lang), self.cell(lang, k, v)] for k, v in d.items()
                if k != "seed" and (not isinstance(v, (dict, list)) or (isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v)))]
        rows = [r for r in rows if r[1] != ""]
        return self.table([t["m_key"], t["m_value"]], rows, label) if rows else ""

    def quantiles(self, lang: str, d: dict, label: str) -> str:
        keys = list(d.keys())
        head = [""] + [labels.label(k, lang) for k in keys]
        row = [labels.label(label, lang)] + [fval("share" if "share" in label else "x", d[k]) for k in keys]
        return self.table(head, [row], labels.label(label, lang))

    def dict_rows(self, lang: str, rows: list[dict], label: str, limit: int = 12) -> str:
        if not rows:
            return ""
        cols = [k for k, v in rows[0].items() if not isinstance(v, (dict, list))]
        cols.sort(key=lambda k: not isinstance(rows[0][k], str))  # labels first, stable otherwise
        trs = [[self.cell(lang, c, r.get(c)) for c in cols] for r in rows[:limit]]
        return self.table([labels.label(c, lang) for c in cols], trs, label, numeric_from=1)

    def measure_block(self, lang: str, name: str) -> str:
        t = T[lang]
        env = self.b.measures[name]
        title = MEASURE_NAMES[lang].get(name, name.replace("_", " "))
        o = [f'<section aria-labelledby="m-{name}"><h3 id="m-{name}">{e(title)}</h3>',
             f'<p><strong>{e(t["m_question"])}.</strong> {self.sp(lang, env["question"])}</p>',
             f'<p><strong>{e(t["m_method"])}.</strong> {self.sp(lang, env["method"])}</p>']
        res, br = env["results"], env["base_rate"]
        cov = self.coverage_block(lang, name, env)
        if cov:
            o.append(cov)
        # key figures: a heading only when a table follows
        fig_blocks = []

        def block(heading: str | None, table: str) -> None:
            if table:
                fig_blocks.append((f'<h5>{e(heading)}</h5>' if heading else "") + table)

        if isinstance(res.get("federal_pooled"), dict):
            block(None, self.kv_table(lang, res["federal_pooled"], t["m_figures"]))
        if isinstance(res.get("federal_pooled_by_year"), dict):
            rows = [{"year": labels.label(y, lang) if y == "no_year" else y, **v}
                    for y, v in res["federal_pooled_by_year"].items()]
            block(t["m_by_year"], self.dict_rows(lang, rows, t["m_by_year"]))
        if isinstance(res.get("departments"), list):
            block(t["m_departments"], self.dict_rows(lang, res["departments"], t["m_departments"]))
        if isinstance(res.get("thresholds"), list):
            block(t["m_thresholds"], self.dict_rows(lang, res["thresholds"], t["m_thresholds"], 8))
        sc = {k: v for k, v in res.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        if sc and not fig_blocks:
            block(None, self.kv_table(lang, sc, t["m_figures"]))
        if fig_blocks:
            o.append(f'<h4>{e(t["m_figures"])}</h4>' + "".join(fig_blocks))
        # base rate: a heading only when something follows
        bl = []
        if br.get("population"):
            bl.append(f'<p>{e(t["m_population"])}: {self.sp(lang, br["population"])}</p>')
        for k, v in br.items():
            if k.endswith("quantiles") and isinstance(v, dict):
                bl.append(f'<p class="muted">{e(t["m_quantiles"])}: {e(labels.label(k, lang))}</p>' + self.quantiles(lang, v, k))
        scal = {k: v for k, v in br.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        if scal:
            bl.append(self.kv_table(lang, scal, t["m_baserate"]))
        if br.get("note"):
            bl.append(f'<p class="muted">{self.sp(lang, br["note"])}</p>')
        if bl:
            o.append(f'<h4>{e(t["m_baserate"])}</h4>' + "".join(bl))
        # claim
        o.append(f'<h4>{e(t["m_claim"])}</h4>')
        for c in env["claims_tested"]:
            o.append(f'<p>«{self.sp(lang, c["claim"])}»</p>'
                     f'<p>{e(t["m_verdict"])}: <span class="verdict">{e(self.verdict(lang, c["verdict"]))}</span></p>'
                     f'<p>{self.sp(lang, c.get("why", ""))}</p>')
        o.append(self.caveats_box(lang, env["caveats"], None, f"c-{name}"))
        srcs = ", ".join(labels.source_name(s, lang) for s in env["sources"])
        o.append(f'<p class="muted">{e(t["m_sources"])}: {e(srcs)}. {e(t["m_repro"])}: '
                 f'<code>{e(env["reproducibility"])}</code>. {e(t["m_download"])}: '
                 f'<a href="{self.up(lang)}download/measures/{name}.json">{name}.json</a></p></section>')
        return "\n".join(o)

    def coverage_block(self, lang: str, name: str, env: dict) -> str:
        """Coverage of a procurement measure: how many contracts carry no supplier name, by count and by value, and
        what that means for the figures. Every number is read from the envelope's coverage."""
        t = T[lang]
        c = env.get("coverage", {})
        if "suppliers_withheld_contracts" not in c:
            return ""
        total = c["contracts"]
        scope = t["m_cov_concentration"] if name == "procurement_supplier_concentration" else t["m_cov_shares"]
        sentence = t["m_cov_withheld"].format(
            n=fint(c["suppliers_withheld_contracts"]), total=fint(total),
            share=fpct(c["suppliers_withheld_share_of_contracts"]), chf=fint(c["suppliers_withheld_chf"]),
            share_chf=fpct(c["suppliers_withheld_share_of_chf"]))
        keys = ["contracts", "contracts_with_named_supplier", "suppliers_withheld_contracts",
                "suppliers_withheld_share_of_contracts", "suppliers_withheld_chf", "suppliers_withheld_share_of_chf",
                "total_chf"]
        table = self.kv_table(lang, {k: c[k] for k in keys if k in c}, t["m_coverage"])
        return (f'<h4>{e(t["m_coverage"])}</h4><p>{e(sentence)} {e(scope)}</p>{table}')

    def caveats_box(self, lang: str, items: list[str], cl: str | None, ident: str) -> str:
        t = T[lang]
        li = "".join('<li lang="%s">%s</li>' % (lc, tx) for tx, lc in (self.c(lang, x, cl) for x in items))
        return (f'<div class="box caveat" role="group" aria-labelledby="{ident}"><h4 id="{ident}" class="flush">'
                f'{e(t["m_caveats"])}</h4><ul>{li}</ul></div>')

    def measures_page(self, lang: str) -> None:
        t = T[lang]
        o = [f'<h1>{e(t["meas_title"])}</h1><p class="lede">{e(t["meas_lede"])}</p>',
             f'<p class="muted">{e(t["content_lang_note"])}</p>',
             f'<h2>{e(t["meas_proc_h"])}</h2>']
        for n in PROCUREMENT:
            if n in self.b.measures:
                o.append(self.measure_block(lang, n))
        o.append(f'<h2>{e(t["meas_soe_h"])}</h2>')
        if "soe_boards" in self.b.measures:
            o.append(self.measure_block(lang, "soe_boards"))
        else:
            o.append(f'<div class="box caveat"><p>{e(t["meas_soe_missing"])}</p></div>')
        if "subsidies_share_of_spending" in self.b.measures:
            o.append(f'<h2>{e(t["meas_sub_h"])}</h2>')
            o.append(self.measure_block(lang, "subsidies_share_of_spending"))
        if "consultation_periods" in self.b.measures:
            o.append(f'<h2>{e(t["meas_cons_h"])}</h2>')
            o.append(self.measure_block(lang, "consultation_periods"))
        ic = [n for n in ("intercantonal_publication", "intercantonal_consultations") if n in self.b.measures]
        if ic:
            o.append(f'<h2>{e(t["meas_ic_h"])}</h2>')
            o.extend(self.measure_block(lang, n) for n in ic)
        o.append(f'<h2>{e(t["meas_gaps_h"])}</h2><p>{e(t["meas_gaps_p"].format(n=len(self.b.gaps)))}</p><ul class="cards">')
        for n in self.b.gaps:
            env = self.b.measures[n]
            cl_ = [c for c in env["claims_tested"] if not str(c.get("source", "")).startswith("retraction")]
            v = self.verdict(lang, cl_[0]["verdict"]) if cl_ else ""
            o.append(f'<li><a href="luecken/{n}.html">{self.sp(lang, env["results"]["title"], "de")}</a>'
                     f'<br><span class="muted">{e(t["m_verdict"])}: {e(v)}</span></li>')
        o.append("</ul>")
        self.add("messungen.html", lang, t["meas_title"], "\n".join(o), "measures", t["meas_lede"])

    # ------------------------------------------------------------ data
    def corrections_html(self, lang: str) -> str:
        def omit(line: str) -> bool:
            s = line.strip()
            return (s.startswith("- Claimed:") or s.startswith("- Reintroduced as:") or s.startswith("- Where:"))
        text = "\n".join(ln for ln in self.b.corrections.splitlines() if "harvest/" not in ln)  # internal paths
        text = self.corrections_headings(lang, text)
        return self.md(lang, text, "en", T[lang]["data_corrections_h"], h_shift=2, extra_omit=omit,
                       id_prefix="corr-")

    @staticmethod
    def corrections_headings(lang: str, text: str) -> str:
        """Entries are headed by internal ids in the log; the pages show a running number and the date instead."""
        lines = text.splitlines()
        out: list[str] = []
        n = 0
        for i, ln in enumerate(lines):
            if ln.startswith("### "):
                n += 1
                nxt = "\n".join(lines[i + 1:i + 8])
                m = re.search(r"- (?:Retracted|Date): (\d{4}-\d\d-\d\d)", nxt)
                out.append(f"### {T[lang]['corr_entry']} {n}" + (f" ({m.group(1)})" if m else ""))
            else:
                out.append(ln)
        return "\n".join(out)

    def data_page(self, lang: str) -> None:
        t = T[lang]
        m = self.b.manifest
        zipname = f'{m["version"]}.zip'
        sha = self.b.zip_sha if hasattr(self.b, "zip_sha") else ""
        files = m.get("files", [])
        rows = []
        for f in files:
            p = f["path"]
            cell = (f'<a href="{self.up(lang)}download/measures/{Path(p).name}"><code>{e(p)}</code></a>'
                    if p.startswith("data/measures/") else f"<code>{e(p)}</code>")
            where = "" if p.startswith("data/measures/") else f' <span class="muted">({e(t["data_inzip"])})</span>'
            rows.append(f'<tr><td>{cell}{where}</td><td class="num">{e(fint(f["bytes"]))}</td></tr>')
        dev = f'<div class="box caveat"><p>{e(t["data_dev"])}</p></div>' if m.get("allow_dirty") or m.get("dirty") else ""
        o = [f'<h1>{e(t["data_title"])}</h1><p class="lede">{e(t["data_lede"])}</p>', dev,
             f'<p class="muted">{e(t["data_lang_note"])}</p>',
             f'<h2 id="download">{e(t["data_dl_h"])}</h2>',
             f'<p><a href="{self.up(lang)}download/{e(zipname)}" download>{e(t["data_dl_zip"])}: <code>{e(zipname)}</code></a></p>']
        if sha:
            o.append(f'<p>{e(t["data_dl_sha"])}: <code>{e(sha)}</code><br><span class="muted">{e(t["data_dl_verify"])}</span></p>')
        o.append(f'<h3>{e(t["data_manifest_h"])}</h3><div class="scroll" role="region" tabindex="0" aria-label="{e(t["data_manifest_h"])}">'
                 f'<table><thead><tr><th scope="col">{e(t["data_file"])}</th><th scope="col" class="num">{e(t["data_bytes"])}</th></tr></thead>'
                 f'<tbody>{"".join(rows)}</tbody></table></div>')
        o.append(f'<h2 id="datasheet">{e(t["data_datasheet_h"])}</h2>')
        o.append(self.md(lang, self.b.datasheet, "en", t["table"], h_shift=2, id_prefix="ds-"))
        o.append(f'<h2 id="accuracy">{e(t["data_accuracy_h"])}</h2>')
        o.append(self.md(lang, self.b.accuracy, "en", t["table"], h_shift=2, id_prefix="acc-"))
        o.append(f'<h2 id="corrections">{e(t["data_corrections_h"])}</h2><p>{e(t["data_corrections_p"])}</p>')
        o.append(self.corrections_html(lang))
        o.append(f'<p>{e(t["data_report"])}</p>')
        o.append(f'<h2 id="licence">{e(t["data_licence_h"])}</h2><p>{e(t["data_licence_p"])}</p>'
                 f'<p>simap.ch: <q lang="de">{e(SIMAP_NOTICE)}</q> {e(SIMAP_WITHHELD[lang])}</p>')
        self.add("daten.html", lang, t["data_title"], "\n".join(o), "data", t["data_lede"])

    # ------------------------------------------------------------ method
    def section_of(self, text: str, heading: str) -> str:
        m = re.search(rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
        return m.group(0) if m else ""

    def method_page(self, lang: str) -> None:
        t = T[lang]
        rules = "".join(f"<li>{e(x)}</li>" for x in t["method_rules"])
        verd = "".join(f"<dt><span class=\"verdict\">{e(a)}</span></dt><dd>{e(b)}</dd>" for a, b in t["method_verdicts"])
        o = [f'<h1>{e(t["method_title"])}</h1><p class="lede">{e(t["method_lede"])}</p>',
             f'<h2>{e(t["method_rules_h"])}</h2><ol>{rules}</ol>',
             f'<h2>{e(t["method_base_h"])}</h2><p>{e(t["method_base_p"])}</p>',
             f'<h2>{e(t["method_verdict_h"])}</h2><dl class="facts">{verd}</dl>',
             f'<section class="box caveat" aria-labelledby="lim"><h2 id="lim">{e(t["method_limits_h"])}</h2><p>{e(t["method_limits_p"])}</p></section>',
             f'<h2>{e(t["method_repro_h"])}</h2><p>{e(t["method_repro_p"])}</p>']
        ds = self.section_of(self.b.datasheet, "Ethics rules") + "\n" + self.section_of(self.b.datasheet, "Known gaps and limits")
        if ds.strip():
            o.append(f'<h2>{e(t["method_datasheet_h"])}</h2><p>{e(t["method_datasheet_p"])}</p>')
            o.append(self.md(lang, ds, "en", t["table"], h_shift=1, id_prefix="meth-"))
        self.add("methode.html", lang, t["method_title"], "\n".join(o), "method", t["method_lede"])

    # ------------------------------------------------------------ kit
    def kit_page(self, lang: str) -> None:
        t = T[lang]
        o = [f'<h1>{e(t["kit_title"])}</h1><p class="lede">{e(t["kit_lede"])}</p>']
        kit = self.b.kit
        if not kit:
            o.append(f'<div class="box caveat"><p>{e(t["kit_missing"])}</p></div>')
        else:
            o.append(f'<p class="muted">{e(t["kit_disclaimer"])} {e(t["content_lang_note"])}'
                     f'{" " + e(t["kit_templates_note"]) if t.get("kit_templates_note") else ""}</p>')
            order = ["README.md"] + [k for k in kit if k != "README.md"]
            for k in order:
                is_fr = k.endswith("_fr.md")
                if k.startswith("vorlagen/") and is_fr != (lang == "fr"):
                    continue  # each language shows the letter templates written in it
                src = "fr" if is_fr else "de"
                body = kit[k]
                title = k
                m = re.match(r"\s*# (.+)\n", body)
                if m:
                    title, body = m.group(1).strip(), body[m.end():]
                o.append(f'<h2 id="{mdlite.slug(k)}">{self.sp(lang, title, src)}</h2>')
                o.append(self.md(lang, body, src, t["table"], h_shift=1,
                                 translate=not k.startswith("vorlagen/"), id_prefix=mdlite.slug(k) + "-"))
        self.add("kit.html", lang, t["kit_title"], "\n".join(o), "kit", t["kit_lede"])


# --------------------------------------------------------------------------------------------- build
def find_bundle(out_bundles: Path) -> Path | None:
    cands = sorted(p.parent for p in out_bundles.glob("*/MANIFEST.json"))
    return cands[-1] if cands else None


def make_bundle(root: Path, version: str, build_dir: Path | None, release: bool = False) -> Path:
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(str(root / d) for d in ("release", "rules", "measures")) + \
        os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "st_release.publish", "--version", version, "--out", str(root / "build/release")]
    if not release:  # a release build requires a clean tree and carries no development banner
        cmd.append("--allow-dirty")
    if build_dir:
        cmd += ["--build-dir", str(build_dir)]
    subprocess.run(cmd, check=True, cwd=root, env=env)
    return root / "build/release" / version


LAST_COVERAGE: tuple[int, int, list[str]] = (0, 0, [])


def build(bundle_dir: Path, out: Path, include_zip: bool = True,
          legal_cfg: dict[str, str] | None = None) -> list[Path]:
    import hashlib
    b = Bundle(bundle_dir)
    site = Site(b, legal_cfg=legal_cfg)
    global LAST_COVERAGE
    zp = bundle_dir.parent / f'{b.manifest["version"]}.zip'
    if include_zip and zp.is_file():
        h = hashlib.sha256()
        with zp.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        b.zip_sha = h.hexdigest()
    else:
        include_zip = False
    site.build_all()
    done, total = site.i18n.coverage()
    LAST_COVERAGE = (done, total, sorted(site.i18n.stale))
    for tr in (site.i18n, site.i18n_de):
        d, n = tr.coverage()
        pct = f" ({100 * d / n:.1f} %)" if n else ""
        stale = f"; {len(tr.stale)} stale entries ignored" if tr.stale else ""
        print(f"i18n {tr.lang}: {d} / {n} content strings translated{pct}{stale}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "static").mkdir()
    shutil.copy(HERE / "static/style.css", out / "static/style.css")
    written = []
    for p in site.pages:
        text = site.wrap(p)
        low = re.sub(r"<[^>]+>", " ", text).lower()
        nlow = norm_fr(html.unescape(low))
        for f in b.forbidden + (b.forbidden_fr if p.lang == "fr" else []):
            if f in low or f in nlow:
                raise SystemExit(f"retracted sentence {f!r} reached {p.path}; build stopped (rule 3)")
        dest = out / p.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        written.append(dest)
    # downloads: only bundle files
    dl = out / "download"
    (dl / "measures").mkdir(parents=True)
    for n in b.measures:
        shutil.copy(bundle_dir / f"data/measures/{n}.json", dl / "measures" / f"{n}.json")
    if include_zip:
        shutil.copy(zp, dl / zp.name)
    # fr pages reach shared files one level up
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bundle", type=Path, help="release bundle folder (default: newest in build/release)")
    ap.add_argument("--out", type=Path, default=REPO / "build/site")
    ap.add_argument("--version", default=None, help="version to build a bundle as, when none exists")
    ap.add_argument("--build-dir", type=Path, default=None, help="passed to st_release.publish")
    ap.add_argument("--rebuild-bundle", action="store_true", help="run st_release.publish first")
    ap.add_argument("--no-zip", action="store_true", help="do not copy the bundle zip into the site")
    ap.add_argument("--release", action="store_true",
                    help="build the bundle without --allow-dirty (clean git tree required; no development banner)")
    a = ap.parse_args(argv)
    bundle = a.bundle
    if a.rebuild_bundle or bundle is None and find_bundle(REPO / "build/release") is None:
        bundle = make_bundle(REPO, a.version or "v" + datetime.now(UTC).strftime("%Y-%m-%d"), a.build_dir, a.release)
    bundle = bundle or find_bundle(REPO / "build/release")
    written = build(bundle.resolve(), a.out.resolve(), include_zip=not a.no_zip)
    print(f"site: {len(written)} pages from {bundle} -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
