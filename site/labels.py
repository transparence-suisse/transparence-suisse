"""Human labels (de, fr) for the data keys that appear as row and column names in the measure tables.

The measure envelopes name their figures with snake_case keys. A page never shows such a key: it shows the label
below. A key without a label falls back to its words (underscores removed), and a test fails for it, so a new
figure cannot ship with a raw key.
"""

from __future__ import annotations

import re

KEYS: dict[str, tuple[str, str]] = {
    "year": ("Jahr", "Année"),
    "no_year": ("ohne Jahr", "sans année"),
    "consultations": ("Vernehmlassungen", "Consultations"),
    "below_minimum": ("Frist unter dem Minimum", "Délai inférieur au minimum"),
    "pct_below_minimum": ("Anteil unter dem Minimum (%)", "Part sous le minimum (%)"),
    "vlg_2005_pct": ("Eröffnet 1. September 2005 bis 31. März 2016: Anteil unter drei Monaten",
                     "Ouvertes du 1er septembre 2005 au 31 mars 2016 : part inférieure à trois mois"),
    "vlg_2016_pct": ("Eröffnet seit 1. April 2016: Anteil unter dem geltenden Minimum",
                     "Ouvertes depuis le 1er avril 2016 : part inférieure au minimum en vigueur"),
    "median_days": ("Mittlere Dauer in Tagen (Median)", "Durée médiane en jours"),
    "dated_consultations": ("Vernehmlassungen mit datierter Frist", "Consultations avec délai daté"),
    "not_judged_before_vlg": ("Vor dem 1. September 2005 (nicht beurteilt)", "Avant le 1er septembre 2005 (non évaluées)"),
    "judged_consultations": ("Beurteilte Vernehmlassungen", "Consultations évaluées"),
    "department": ("Departement", "Département"),
    "contracts": ("Verträge", "Contrats"),
    "contracts_with_named_supplier": ("Verträge mit veröffentlichtem Lieferantennamen", "Contrats dont le nom du fournisseur est publié"),
    "suppliers_withheld_contracts": ("Verträge ohne veröffentlichten Lieferantennamen", "Contrats dont le nom du fournisseur n’est pas publié"),
    "suppliers_withheld_share_of_contracts": ("Anteil der Verträge ohne Lieferantennamen", "Part des contrats sans nom de fournisseur"),
    "suppliers_withheld_chf": ("Wert der Verträge ohne Lieferantennamen (CHF)", "Valeur des contrats sans nom de fournisseur (CHF)"),
    "suppliers_withheld_share_of_chf": ("Anteil am Gesamtwert", "Part de la valeur totale"),
    "direct_awards": ("Freihändige Vergaben", "Adjudications de gré à gré"),
    "share_count": ("Anteil nach Anzahl", "Part en nombre"),
    "share_value": ("Anteil nach Wert", "Part en valeur"),
    "total_chf": ("Gesamtwert (CHF)", "Valeur totale (CHF)"),
    "direct_chf": ("Wert freihändig (CHF)", "Valeur de gré à gré (CHF)"),
    "direct_awards_from_300k": ("Freihändige Vergaben ab CHF 300’000", "Adjudications de gré à gré dès CHF 300’000"),
    "direct_chf_from_300k": ("Wert freihändig ab CHF 300’000 (CHF)", "Valeur de gré à gré dès CHF 300’000 (CHF)"),
    "percentile_by_count": ("Perzentil nach Anzahl", "Centile en nombre"),
    "median_share_count": ("Median des Anteils nach Anzahl", "Médiane de la part en nombre"),
    "q1": ("1. Quartil", "1er quartile"),
    "q3": ("3. Quartil", "3e quartile"),
    "iqr": ("Interquartilsabstand", "Écart interquartile"),
    "federal_pooled_share_count": ("Bund gesamt, Anteil nach Anzahl", "Confédération, part en nombre"),
    "federal_pooled_share_value": ("Bund gesamt, Anteil nach Wert", "Confédération, part en valeur"),
    "seed": ("Startwert der Zufallszahlen", "Valeur initiale du générateur aléatoire"),
    "simulations": ("Simulationen", "Simulations"),
    "bootstrap_resamples": ("Bootstrap-Ziehungen", "Rééchantillonnages bootstrap"),
    "sample_modulus": ("Stichproben-Modulus", "Modulo d’échantillonnage"),
    "threshold_chf": ("Schwellenwert (CHF)", "Seuil (CHF)"),
    "applies_to": ("Gilt für", "S’applique à"),
    "windows": ("Fenster", "Fenêtres"),
    "windows_with_rise": ("Fenster mit Anstieg", "Fenêtres avec hausse"),
    "share_of_windows_below_observed": ("Anteil der Fenster unter dem beobachteten Wert", "Part des fenêtres sous la valeur observée"),
    "observed_2009_window_pp": ("Beobachtete Veränderung 2009 bis 2022 (Prozentpunkte)", "Variation observée 2009 à 2022 (points de pourcentage)"),
    "both_windows_above_trend": ("Beide Fenster über dem Trend", "Les deux fenêtres au-dessus de la tendance"),
    "contracts_in_window": ("Verträge im Fenster", "Contrats dans la fenêtre"),
    "contracts_exactly_at_threshold": ("Verträge genau am Schwellenwert", "Contrats exactement au seuil"),
    "contracts_within_1pct_below": ("Verträge bis 1 % unter dem Schwellenwert", "Contrats jusqu’à 1 % sous le seuil"),
    "contrast_below_minus_above": ("Kontrast (unterhalb minus oberhalb)", "Contraste (en dessous moins au-dessus)"),
    "contrast_exceeds_placebo_p95_and_ci_above_zero": ("Kontrast über dem 95. Perzentil der Placebos und Konfidenzintervall über null",
                                                       "Contraste au-dessus du 95e centile des placebos et intervalle de confiance au-dessus de zéro"),
    "direct_award_share_above_window": ("Anteil freihändig oberhalb des Fensters", "Part de gré à gré au-dessus de la fenêtre"),
    "direct_award_share_below_window": ("Anteil freihändig unterhalb des Fensters", "Part de gré à gré en dessous de la fenêtre"),
    "expected_above_from_trend": ("Erwartet oberhalb (aus dem Trend)", "Attendu au-dessus (selon la tendance)"),
    "expected_below_from_trend": ("Erwartet unterhalb (aus dem Trend)", "Attendu en dessous (selon la tendance)"),
    "observed_above_T_to_1_05": ("Beobachtet zwischen dem Schwellenwert und dem 1,05-Fachen", "Observé entre le seuil et 1,05 fois le seuil"),
    "observed_below_0_95_to_T": ("Beobachtet zwischen dem 0,95-Fachen und dem Schwellenwert", "Observé entre 0,95 fois le seuil et le seuil"),
    "rel_excess_above": ("Relativer Überschuss oberhalb", "Excédent relatif au-dessus"),
    "rel_excess_below": ("Relativer Überschuss unterhalb", "Excédent relatif en dessous"),
    "placebo_p95_contrast": ("Kontrast der Placebos, 95. Perzentil", "Contraste des placebos, 95e centile"),
    "placebos_with_equal_or_larger_contrast": ("Placebos mit gleich grossem oder grösserem Kontrast", "Placebos avec un contraste égal ou supérieur"),
    "all_mandates": ("Mandate insgesamt", "Mandats au total"),
    "soe_mandates": ("Mandate in staatsnahen Betrieben", "Mandats dans des entreprises proches de l’État"),
    "mps_with_a_mandate": ("Ratsmitglieder mit einem Mandat", "Parlementaires avec un mandat"),
    "mps_with_soe_mandate": ("Ratsmitglieder mit Mandat in einem staatsnahen Betrieb", "Parlementaires avec un mandat dans une entreprise proche de l’État"),
    "share_of_all_mandates_pct": ("Anteil an allen Mandaten (%)", "Part de tous les mandats (%)"),
    "federal_share_of_all_mandates_pct": ("Anteil Bundesbetriebe an allen Mandaten (%)", "Part des entreprises fédérales dans tous les mandats (%)"),
    "non_federal_share_of_all_mandates_pct": ("Anteil übrige Betriebe an allen Mandaten (%)", "Part des autres entreprises dans tous les mandats (%)"),
    "share_of_mps_with_a_mandate_pct": ("Anteil an den Ratsmitgliedern mit Mandat (%)", "Part des parlementaires avec un mandat (%)"),
    "presidency_or_management_share_of_all_mandates_pct": ("Präsidium oder Geschäftsleitung, Anteil an allen Mandaten (%)",
                                                           "Présidence ou direction, part de tous les mandats (%)"),
    "presidency_or_management_share_of_soe_mandates_pct": ("Präsidium oder Geschäftsleitung, Anteil an den Mandaten in staatsnahen Betrieben (%)",
                                                           "Présidence ou direction, part des mandats dans des entreprises proches de l’État (%)"),
    "party_min_cell": ("Mindestgrösse einer Parteizelle", "Taille minimale d’une cellule de parti"),
    "archive_pooled_share_count": ("Archiv gesamt, Anteil nach Anzahl", "Archives, part en nombre"),
    "cantons_above_federal_share": ("Kantone über dem Anteil des Bundes", "Cantons au-dessus de la part de la Confédération"),
    "cantons_below_federal_share": ("Kantone unter dem Anteil des Bundes", "Cantons en dessous de la part de la Confédération"),
    "cantons_mean_share": ("Mittelwert der Kantone", "Moyenne des cantons"),
    "cantons_median_share": ("Median der Kantone", "Médiane des cantons"),
    "difference_pooled_vs_federal_pp": ("Differenz gesamt zu Bund (Prozentpunkte)", "Écart global avec la Confédération (points de pourcentage)"),
    "legal_form_stated": ("Rechtsform angegeben", "Forme juridique indiquée"),
    "legal_form_unverified": ("Rechtsform nicht überprüft", "Forme juridique non vérifiée"),
    "n_conferences": ("Konferenzen", "Conférences"),
    "conferences_with_at_least_one_exact_match": ("Konferenzen mit mindestens einem genauen Treffer", "Conférences avec au moins une correspondance exacte"),
    "own_access_principles_found": ("Eigene Zugangsgrundsätze gefunden", "Principes d’accès propres trouvés"),
    "consultations_parsed": ("Ausgewertete Vernehmlassungen", "Consultations analysées"),
    "distinct_respondent_names": ("Verschiedene Namen von Antwortenden", "Noms distincts de répondants"),
    "median_consultations_per_name": ("Median der Vernehmlassungen pro Name", "Médiane des consultations par nom"),
    "share_of_names_in_one_consultation": ("Anteil der Namen in nur einer Vernehmlassung", "Part des noms dans une seule consultation"),
    "unit_share_by_count_quantiles": ("Anteil der Einheiten nach Anzahl", "Part des unités en nombre"),
    "unit_share_by_value_quantiles": ("Anteil der Einheiten nach Wert", "Part des unités en valeur"),
    "hhi_value_quantiles": ("Konzentrationsindex HHI nach Wert", "Indice de concentration HHI en valeur"),
    "top_direct_supplier_share_quantiles": ("Anteil des grössten freihändigen Lieferanten", "Part du principal fournisseur de gré à gré"),
    "canton_share_by_count_quantiles": ("Anteil der Kantone nach Anzahl", "Part des cantons en nombre"),
    "placebo_contrast_quantiles": ("Kontrast der Placebos", "Contraste des placebos"),
    "placebo_rel_excess_above_quantiles": ("Relativer Überschuss oberhalb bei Placebos", "Excédent relatif au-dessus des placebos"),
    "placebo_rel_excess_below_quantiles": ("Relativer Überschuss unterhalb bei Placebos", "Excédent relatif en dessous des placebos"),
}

# Human names of the source ids (sl_provenance.sources.SOURCES), per language.
SOURCES: dict[str, tuple[str, str]] = {
    "parliament_odata": ("Parlament, OData-Webdienst", "Parlement, service web OData"),
    "curia_vista": ("Curia Vista (Geschäftsdatenbank des Parlaments)", "Curia Vista (base de données des objets du Parlement)"),
    "parl_access_register": ("Register der Zutrittsberechtigungen (Art. 69 ParlG)", "Registre des badges d’accès (art. 69 LParl)"),
    "parl_groups_register": ("Register der parlamentarischen Gruppen (Art. 63 ParlG)", "Registre des groupes parlementaires (art. 63 LParl)"),
    "lobbywatch": ("Lobbywatch.ch", "Lobbywatch.ch"),
    "fedlex": ("Fedlex", "Fedlex"),
    "bkb_procurement": ("Beschaffungen des Bundes (BKB, Jahreslisten)", "Marchés de la Confédération (OFCL/CA, listes annuelles)"),
    "simap": ("simap.ch (Zuschläge von Kantonen und Gemeinden)", "simap.ch (adjudications des cantons et communes)"),
    "cantonal_interest_registers": ("Interessenregister kantonaler Parlamente", "Registres des intérêts de parlements cantonaux"),
    "internet_archive": ("Internet Archive (Wayback-Aufnahmen)", "Internet Archive (captures Wayback)"),
    "soe_registry": ("Liste staatsnaher Betriebe (kuratiert)", "Liste des entreprises proches de l’État (curatée)"),
    "efv_subsidies": ("Eidgenössische Finanzverwaltung: Bundessubventionen", "Administration fédérale des finances: subventions fédérales"),
    "intercantonal_conferences": ("Websites der interkantonalen Konferenzen", "Sites des conférences intercantonales"),
    "efk_political_finance": ("EFK, Register der Politikfinanzierung", "CDF, registre du financement de la politique"),
    "federal_archives_consultations": ("Bundesarchiv, Vernehmlassungen 1960 bis 1991", "Archives fédérales, consultations de 1960 à 1991"),
    "zefix_rest": ("Zefix (Zentraler Firmenindex)", "Zefix (Index central des raisons de commerce)"),
    "sogc": ("Schweizerisches Handelsamtsblatt (SHAB)", "Feuille officielle suisse du commerce (FOSC)"),
    "wikidata": ("Wikidata", "Wikidata"),
    "uid_register": ("UID-Register des BFS", "Registre IDE de l’OFS"),
    "opendata_swiss": ("opendata.swiss", "opendata.swiss"),
}


TIERS: dict[str, tuple[str, str]] = {
    "primary_official": ("amtliche Primärquelle", "source officielle primaire"),
    "official_gazette": ("amtliches Publikationsorgan", "organe de publication officiel"),
    "curated_secondary": ("kuratierte Sekundärquelle", "source secondaire curatée"),
    "aggregator": ("Sammelstelle", "agrégateur"),
}


def source_name(sid: str, lang: str) -> str:
    return SOURCES[sid][0 if lang == "de" else 1] if sid in SOURCES else sid


QUANTILE = re.compile(r"^p(\d+)$")


def label(key: str, lang: str) -> str:
    """Label of a data key; a percentile key `p95` reads `95 %`/`P95`; unknown keys lose their underscores."""
    k = str(key)
    if k in KEYS:
        return KEYS[k][0 if lang == "de" else 1]
    m = QUANTILE.match(k)
    if m:
        return f"P{m.group(1)}"
    if re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)+", k):
        return k.replace("_", " ")
    return k


def source_short(sid: str, lang: str) -> str:
    """Short human name for running text: the name without its parenthesis or qualifier."""
    return source_name(sid, lang).split(" (")[0].split(",")[0]
