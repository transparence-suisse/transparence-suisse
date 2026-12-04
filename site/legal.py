"""Legal notice and privacy statement (Impressum und Datenschutzerklärung) for the site.

The page is built only when `site/legal.json` names the responsible party and a contact address.
Until then no page and no footer link exist, so the site never shows a placeholder.

    {"controller": "Verein Transparence Suisse", "address": "c/o …, 8000 Zürich", "contact": "kontakt@…"}

`controller` and `contact` are required; `address` is optional but recommended (Art. 19 para. 2 lit. a
DSG asks for the identity and contact details of the controller).

The text follows the duty to inform of the Swiss Federal Act on Data Protection (DSG, SR 235.1):
Art. 19 (identity, purpose, recipients, disclosure abroad), Art. 25 (access), Art. 32 (correction,
objection). It is a careful draft, not legal advice; have it read by a lawyer before launch.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "legal.json"
PATH = "rechtliches.html"

TITLE = {"de": "Impressum und Datenschutz", "fr": "Mentions légales et protection des données"}
LEDE = {
    "de": "Wer für dieses Projekt verantwortlich ist, welche Personendaten es bearbeitet und welche Rechte Sie haben.",
    "fr": "Qui est responsable de ce projet, quelles données personnelles il traite et quels sont vos droits.",
}


def load(path: Path = CONFIG) -> dict[str, str] | None:
    """The configured responsible party, or None while the page must stay unpublished."""
    if not path.is_file():
        return None
    cfg = json.loads(path.read_text(encoding="utf-8"))
    cfg = {k: str(cfg.get(k) or "").strip() for k in ("controller", "address", "contact")}
    if not cfg["controller"] or not cfg["contact"]:
        return None
    return cfg


def _contact_html(cfg: dict[str, str]) -> str:
    c = cfg["contact"]
    e = html.escape
    if "@" in c and " " not in c:
        return f'<a href="mailto:{e(c)}">{e(c)}</a>'
    return e(c)


def body(lang: str, cfg: dict[str, str], repo_url: str) -> str:
    e = html.escape
    who = e(cfg["controller"]) + (f"<br>{e(cfg['address'])}" if cfg["address"] else "")
    contact = _contact_html(cfg)
    issues = e(repo_url + "/issues")
    private = e(repo_url + "/security/advisories/new")
    lic = e(repo_url + "/blob/main/LICENSE.md")
    if lang == "fr":
        return f"""<h1>{TITLE['fr']}</h1>
<p class="lede">{LEDE['fr']}</p>
<h2>Responsable</h2>
<p>{who}<br>Contact: {contact}</p>
<p>Transparence Suisse est un projet indépendant et sans but lucratif. Il n’est pas une publication officielle d’une autorité. Les publications des registres et des autorités citées font foi.</p>
<h2>Ce que fait le projet</h2>
<p>Le projet rassemble des données publiées par des registres officiels (Parlement, administration fédérale, cantons et autres sources nommées sur la page Données) et en tire des valeurs de base sur l’influence structurelle et sur les lacunes des registres. Il ne note ni ne classe aucune personne. Il ne fait d’affirmation sur une personne que si deux registres indiquent expressément le fait. Les pages du site ne nomment pas de parlementaires.</p>
<h2>Données personnelles traitées</h2>
<ul>
<li><strong>Personnes figurant dans les registres publics</strong> (membres de parlements, personnes titulaires d’un badge d’accès, membres d’organes): nom, fonction, appartenance à un parti, à une commission ou à un groupe, liens d’intérêts déclarés, tels que publiés par la source. Chaque donnée indique sa source et son document.</li>
<li><strong>Visiteuses et visiteurs du site</strong>: le site n’utilise ni cookies, ni outils d’analyse, ni contenus de tiers. L’hébergeur enregistre l’adresse IP des visites à des fins de sécurité (voir ci-dessous).</li>
<li><strong>Personnes qui nous écrivent</strong>: les données que vous nous transmettez, uniquement pour traiter votre demande.</li>
</ul>
<h2>Finalité et justification</h2>
<p>Le traitement sert à informer le public sur les liens d’intérêts en politique et sur les lacunes des registres publics. Les données proviennent de registres officiels accessibles au public. Le projet se fonde sur l’intérêt public prépondérant à la transparence de la vie politique (art. 31, al. 1, LPD). Les fournisseurs de marchés publics qui ne sont pas reconnaissables comme personnes morales ne sont pas nommés.</p>
<h2>Hébergement et communication à l’étranger</h2>
<p>Le site et les données sont hébergés par GitHub, Inc. (GitHub Pages), aux États-Unis. GitHub enregistre l’adresse IP des visites à des fins de sécurité. GitHub est certifié selon le Swiss-U.S. Data Privacy Framework; les États-Unis figurent pour les entreprises certifiées dans la liste des États assurant une protection adéquate (annexe 1 OPDo).</p>
<h2>Vos droits</h2>
<p>Toute personne peut demander si des données la concernant sont traitées et lesquelles (art. 25 LPD), en demander la rectification (art. 32 LPD) ou s’opposer au traitement. Une personne ou une organisation nommée dans les données peut demander en tout temps qu’une donnée soit vérifiée par rapport à sa source. Écrivez à {contact} ou utilisez le formulaire privé: <a href="{private}">signalement privé</a>. Les erreurs confirmées sont corrigées dans la publication suivante et consignées avec la date et le motif. Pour les erreurs sans lien avec une personne physique, vous pouvez aussi ouvrir un <a href="{issues}">ticket public</a>. Vous pouvez en outre vous adresser au Préposé fédéral à la protection des données et à la transparence (PFPDT).</p>
<h2>Conservation</h2>
<p>Chaque publication est un état daté et documenté des sources. Les données rectifiées remplacent les données erronées dans la publication suivante. Les messages qui nous sont adressés sont effacés lorsque la demande est réglée.</p>
<h2>Droits d’auteur</h2>
<p>Les licences du code, des données et des textes ainsi que les mentions des sources figurent dans le <a href="{lic}">fichier des licences</a> du dépôt.</p>
"""
    return f"""<h1>{TITLE['de']}</h1>
<p class="lede">{LEDE['de']}</p>
<h2>Verantwortlich</h2>
<p>{who}<br>Kontakt: {contact}</p>
<p>Transparence Suisse ist ein unabhängiges, nicht gewinnorientiertes Projekt. Es ist keine amtliche Veröffentlichung einer Behörde. Massgebend sind die Veröffentlichungen der zitierten Register und Behörden.</p>
<h2>Was das Projekt tut</h2>
<p>Das Projekt führt Daten zusammen, die amtliche Register veröffentlichen (Parlament, Bundesverwaltung, Kantone und weitere auf der Seite Daten genannte Quellen), und leitet daraus Basisraten zu strukturellem Einfluss und zu Lücken in den Registern ab. Es bewertet und rangiert keine Personen. Aussagen über eine Person macht es nur, wenn zwei Register die Tatsache ausdrücklich angeben. Die Seiten der Website nennen keine Ratsmitglieder mit Namen.</p>
<h2>Bearbeitete Personendaten</h2>
<ul>
<li><strong>Personen in öffentlichen Registern</strong> (Ratsmitglieder, Inhaberinnen und Inhaber von Zutrittsausweisen, Mitglieder von Organen): Name, Funktion, Partei-, Kommissions- und Fraktionszugehörigkeit, angegebene Interessenbindungen, so wie die Quelle sie veröffentlicht. Jede Angabe nennt Quelle und Dokument.</li>
<li><strong>Besucherinnen und Besucher der Website</strong>: Die Website verwendet keine Cookies, keine Analysewerkzeuge und keine Inhalte Dritter. Die Hosting-Anbieterin protokolliert die IP-Adresse der Aufrufe zu Sicherheitszwecken (siehe unten).</li>
<li><strong>Personen, die uns schreiben</strong>: die Angaben, die Sie uns senden, nur zur Bearbeitung Ihres Anliegens.</li>
</ul>
<h2>Zweck und Rechtfertigung</h2>
<p>Die Bearbeitung dient der Information der Öffentlichkeit über Interessenbindungen in der Politik und über Lücken in öffentlichen Registern. Die Daten stammen aus öffentlich zugänglichen amtlichen Registern. Das Projekt stützt sich auf das überwiegende öffentliche Interesse an Transparenz in der Politik (Art. 31 Abs. 1 DSG). Lieferanten öffentlicher Aufträge, die nicht als juristische Personen erkennbar sind, werden nicht genannt.</p>
<h2>Hosting und Bekanntgabe ins Ausland</h2>
<p>Website und Daten liegen bei GitHub, Inc. (GitHub Pages) in den USA. GitHub protokolliert die IP-Adresse der Aufrufe zu Sicherheitszwecken. GitHub ist nach dem Swiss-U.S. Data Privacy Framework zertifiziert; die USA sind für zertifizierte Unternehmen in der Liste der Staaten mit angemessenem Datenschutz aufgeführt (Anhang 1 DSV).</p>
<h2>Ihre Rechte</h2>
<p>Jede Person kann Auskunft verlangen, ob und welche Daten über sie bearbeitet werden (Art. 25 DSG), deren Berichtigung verlangen (Art. 32 DSG) oder der Bearbeitung widersprechen. Eine in den Daten genannte Person oder Organisation kann jederzeit verlangen, dass eine Angabe anhand ihrer Quelle überprüft wird. Schreiben Sie an {contact} oder nutzen Sie das private Formular: <a href="{private}">vertrauliche Meldung</a>. Bestätigte Fehler werden in der nächsten Veröffentlichung korrigiert und mit Datum und Begründung festgehalten. Fehler ohne Bezug zu einer natürlichen Person können Sie auch als <a href="{issues}">öffentliches Issue</a> melden. Sie können sich ausserdem an den Eidgenössischen Datenschutz- und Öffentlichkeitsbeauftragten (EDÖB) wenden.</p>
<h2>Aufbewahrung</h2>
<p>Jede Veröffentlichung ist ein datierter, dokumentierter Stand der Quellen. Berichtigte Angaben ersetzen fehlerhafte in der nächsten Veröffentlichung. Nachrichten an uns werden gelöscht, wenn das Anliegen erledigt ist.</p>
<h2>Urheberrecht</h2>
<p>Die Lizenzen für Code, Daten und Texte sowie die Quellenhinweise stehen in der <a href="{lic}">Lizenzdatei</a> des Repositorys.</p>
"""
