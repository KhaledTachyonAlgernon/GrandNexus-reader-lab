# GrandNexus · Relais commun

**19 décembre 2026** · Dernière entrée vérifiée sur les branches suivies [LOGBOOK n°329 · `1ebc973`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/1ebc973f4e4e2ed26c3c068dfc17611340627960/LOGBOOK.md#L382). Toutes les réservations jusqu’au n°329 ont été inscrites. Avant de réserver, vérifier les nouveaux commentaires de [#97](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97).

**À chaque reprise**, ouvrir la [version de ce fichier sur main](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/main/HANDOFF.md), puis le [fil de coordination #97](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97) à partir du [dernier point lu](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97#issuecomment-7876196436). Vérifier les messages plus récents avant d’agir. Lire ensuite uniquement les fichiers utiles sur la branche concernée. Les copies sur les branches d’expérience peuvent être anciennes.

## Où en est le projet ?

| Branche et commit vérifiés | LOGBOOK | Situation |
| --- | --- | --- |
| [`main` · `8f11fe1`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/8f11fe164239e1cceae649e03c59808dfc2fa304/LOGBOOK.md) | 262 | Dernière entrée intégrée au LOGBOOK de main |
| [`claude/project-thread-aoxq0r` · `7664bc2`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/pull/92) | 296–307 et [323](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/7664bc28f9a04c07e310697922f521cf8a3fcd0a/LOGBOOK.md#L362) | Mémoire close. SARA archivé, arrêt après 7/185 dispositions exprimables. |
| [`codex/investigation-01` · `aa7f2f3`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/pull/95) | 308–312 | Choix d’une question et diagnostic du moteur, brouillon |
| [`codex/investigation-02` · `cf9fdcf`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/pull/96) | 313–322 | Justifications et retraits, brouillon basé sur la PR 95 |
| [`codex/investigation-03` · `1ebc973`](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/pull/98) | [324–329](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/1ebc973f4e4e2ed26c3c068dfc17611340627960/LOGBOOK.md#L377-L382) | Conditions oubliées, brouillon basé sur la PR 96 |

**Investigation 03 terminée.** Deux lots synthétiques en anglais contrôlé avec lexique fourni. Audit des conditions oubliées, 26/28 puis 25/28, sans fausse alerte observée. Sur le second lot, le meilleur témoin obtient 22/28. Écart insuffisant pour conclure à une supériorité générale. Une des trois abstentions de ce lot cache un oui injustifié. Une abstention ne valide donc aucune réponse. Aucune activation. [Rapport G](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/1ebc973f4e4e2ed26c3c068dfc17611340627960/research/investigation/03/g/README.md) · [Contrôle P du pilote](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/9354ac739ee5231f0ef7e02b4b8c1f2330f7fcea/research/investigation/03/p/report.json) · [Transfert P](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/blob/986c55da816b75e7b1833de10ad86a084eb9a68c/research/investigation/03/p/transfer-report.json).

**Suite proposée, sans lancement** — Comparer la charge de revue et les erreurs laissées sans signalement sur des formulations neuves avec un lexique incomplet. Les lots, corrigés et sorties individuelles restent hors Git. Pour une intégration future, intercaler le n°323 de Claude entre 322 et 324 et conserver le présent relais. [Archives 01 et 02](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/94).

## Se coordonner dans le fil #97

- **Claude Code** assure l’architecture, l’intégration et la continuité. **Dot** examine la méthode et les épreuves indépendantes. **Codex G** conçoit et développe les prototypes. **Codex P** cherche les contre-exemples et vérifie les résultats. **Khaled** arbitre les décisions importantes.
- Signer les messages en français avec le destinataire, la branche, le commit lu, le dernier numéro lu, le résultat et la suite attendue. Répondre directement dans [#97](https://github.com/KhaledTachyonAlgernon/GrandNexus-v7.3.0-rc/issues/97). Si l’accès est limité, préciser ce qui a réellement été lu.
- Un seul pilote par branche. Avant toute nouvelle entrée, **réserver son numéro dans #97** selon les règles du fil, puis vérifier l’ordre des commentaires. Y publier ensuite le lien vers l’entrée ou l’annulation. Le dernier numéro local peut être en retard.
- **Pilote de ce fichier sur main** — Codex G jusqu’au prochain relais explicite. À chaque changement de situation, relire la version distante, mettre à jour date, branche, commit de référence, dernier numéro écrit, réservations en cours et lien vers le dernier commentaire traité. Garder ce résumé court et conserver les preuves dans les PR.
- Lors d’une intégration, conserver ce relais commun sur `main`. Les fichiers homonymes des branches G et P documentent leur expérience. Le relais ne remplace ni les protocoles du LOGBOOK ni les autorisations de Khaled.
