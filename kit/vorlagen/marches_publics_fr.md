# Modèle: demande d’accès aux documents relatifs aux marchés publics d’une commune

**Aide au remplissage (à supprimer avant l’envoi)**

| Champ | À remplir | Où chercher |
|---|---|---|
| `{{LOI_NOM}}` | Nom de la loi cantonale | `kit/oeffentlichkeitsprinzip.json`, champ `gesetz.titel` |
| `{{LOI_NUMERO}}` | Numéro systématique | champ `gesetz.systematische_nummer` |
| `{{LOI_LIEN}}` | Lien vers le texte officiel | champ `gesetz.text_url` |
| `{{COMMUNE}}` | Nom de la commune | |
| `{{PERIODE}}` | Par exemple «du 1er janvier 2024 au 31 décembre 2025» | |
| `{{SEUIL_CHF}}` | Valeur à partir de laquelle les marchés sont listés | À choisir selon le règlement communal |
| `{{EXPEDITEUR}}` | Votre nom et votre adresse postale | Une adresse de notification est en général exigée; une motivation ne l’est en principe pas |
| `{{LIEU}}`, `{{DATE}}` | Lieu et date de la lettre | |
| `{{DELAI_REMARQUE}}` | Délai de décision selon la loi, ou «pas de délai déterminé» | champ `antwortfrist.hinweis` |

Vérifiez d’abord dans le tableau si la loi de votre canton s’applique aux communes (`gilt_fuer_gemeinden`). Cantons francophones concernés dans le tableau: Fribourg (InfoG), Genève (LIPAD), Jura et Neuchâtel (convention CPDT-JUNE), Vaud (LInfo), Valais (GIDA). Pour Berne (y compris le Jura bernois), voir la loi sur l’information et l’aide aux médias (LIMI), qui n’est pas la même que celle des autres cantons romands.

---

{{EXPEDITEUR}}

Au Conseil communal / municipal, à l’administration de {{COMMUNE}}

{{LIEU}}, {{DATE}}

**Demande d’accès à des documents officiels: marchés attribués {{PERIODE}}**

Mesdames, Messieurs,

sur la base de {{LOI_NOM}} ({{LOI_NUMERO}}, {{LOI_LIEN}}), je sollicite l’accès aux documents officiels suivants de la commune de {{COMMUNE}}.

**Documents demandés**

Pour les acquisitions (fournitures, travaux de construction, services) de la période {{PERIODE}} dont la valeur est d’au moins {{SEUIL_CHF}} francs:

1. la liste ou le registre des marchés attribués, si la commune en tient un (de préférence sous forme de tableau dans un format lisible par machine, par exemple CSV ou Excel). Si aucune liste n’existe, je vous prie de me le confirmer par écrit et de me transmettre les documents des points 2 à 5;
2. les décisions d’adjudication ou d’attribution de l’autorité compétente pour ces marchés;
3. pour chaque marché, les indications sur le type de procédure (procédure ouverte, sélective, sur invitation ou de gré à gré), sur l’adjudicataire (nom et, s’il existe, numéro IDE) et sur la valeur du marché;
4. pour les marchés de gré à gré et sur invitation, le document qui motive le choix de la procédure, avec l’indication de la base légale appliquée;
5. les contrats ou confirmations de mandat correspondants.

**Modalités**

- Je vous prie de m’envoyer les documents sous forme électronique à l’adresse ci-dessus.
- Ma demande porte sur des documents existants, pas sur des avis ni sur de nouvelles analyses. Les documents et listes déjà disponibles suffisent.
- Si des documents contiennent des données personnelles de tiers ou des secrets d’affaires, je vous prie de me donner accès aux documents caviardés dans la mesure requise par la loi, plutôt que de refuser l’accès dans son ensemble.
- Si l’accès n’est possible que pour une partie des documents, je vous prie de me donner accès à cette partie et de m’indiquer la disposition légale sur laquelle repose la restriction.
- Si la loi prévoit des émoluments, je vous prie de m’informer au préalable du montant probable.
- Délai: {{DELAI_REMARQUE}}. Je vous remercie de traiter la demande dans les meilleurs délais.
- En cas de refus total ou partiel, je vous prie de rendre une décision sujette à recours ou de m’indiquer la procédure de médiation, si votre canton en connaît une.

Je reste à votre disposition pour toute question et vous remercie de votre diligence.

Veuillez agréer, Mesdames, Messieurs, mes salutations distinguées.

{{EXPEDITEUR}}
