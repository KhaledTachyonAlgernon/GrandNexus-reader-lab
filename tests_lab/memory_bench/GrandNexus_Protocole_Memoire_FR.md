# Mémoire vivante : banc de développement avant implémentation

**Statut :** banc de Dot figé avant tout changement du moteur. Proposition de critères à relire par Codex et à consigner par Claude Code dans le LOGBOOK avant de coder. Ce document n'est pas une validation de la réparation ni une décision d'activation.

## Périmètre

On répare la sélection des prémisses actives pour les questions fermées de catégorie. Le moteur de déduction reste inchangé. Pas de changement à la résidence épisodique, aux questions ouvertes, aux écritures, au journal, aux conjectures ou à la révision. Les contrôles historiques couvrent aussi ces routes pour détecter les régressions. Aucun appel de modèle. Compléments avec les graines de développement 5 et 11 uniquement ; le pilote d'origine est repris sans modification ; aucune consommation de graine 89. Aucun nouvel essai contre Claude ni sur FOLIO.

- **96 cas initiaux** : mêmes octets, profondeurs 2/4/8/12, 48 cas décidables et 48 inconnus justifiés.
- **32 cas signés** : huit paires dans chacune des deux graines. Contraposée en bout de chaîne, négation en prémisse intermédiaire, cycle ancré et non ancré, preuve alternative, preuves opposées, contradiction dans une composante séparée et règle conjonctive. Deux familles sont NX seulement : la grammaire canonique ne sert pas à simuler une lecture qu'elle ne prend pas en charge.
- **6 cas de volume** : même preuve de 13 prémisses, avec 0, 64 ou 512 distractions par graine. La moitié des distracteurs est reliée au point de départ sans rejoindre la cible ; l'autre moitié concerne une autre personne. Une recherche aveugle autour du sujet est ainsi pénalisée.

Les familles et leurs variantes mesurent des propriétés de développement ; ce ne sont pas 134 observations indépendantes. Les textes NX ajoutés sont des fixtures formalisées à la main, non des entrées traduites par un LLM. Les traductions historiques du lecteur libre se vérifient séparément sur les archives d'`arch_compare`.

## Témoins et critères pour la branche candidate

**Référence :** commit `bc5b6ccdc748688727de07c5323a87193287318a`. Comparer la route actuelle (telle qu'elle est, y compris ses règles globales en NX), la candidate option activée, et le même moteur strict sur la totalité des prémisses actives. Faire aussi tourner la candidate option désactivée. Le moteur complet est la référence de comportement ; l'oracle DPLL indépendant vérifie les étiquettes et la suffisance des sources pour le fragment de ce banc. Ne pas étendre cette garantie aux autres fragments. Une différence de sémantique ou un échec de lecture est un résultat à expliquer, jamais un item à supprimer après coup.

1. **R1, verdicts.** Égalité exacte du candidat avec le moteur complet, question par question, sur les 130 cas compatibles grammaire et les 134 cas NX. Les quatre verdicts comptent. La contradiction globale est volontaire : le moteur complet la signale même lorsque la question porte sur une autre personne. Toute décision de restreindre ce périmètre serait un autre protocole, pas une exception ajoutée à celui-ci.
2. **R2, preuves et coupures.** Zéro affirmation ou réfutation erronée, zéro contradiction masquée. Les jumeaux ne doivent pas tous devenir inconnus : ils suivent leur corrigé. Les citations, résolues en prémisses actives du bon cas, doivent suffire à reproduire le verdict, sans obligation de reprendre la même preuve que le témoin. Aucun support retiré ne doit réapparaître. Ajouter au run d'intégration un contrôle à chaud sur la paire preuve alternative (retrait sur la même instance, puis sauvegarde/relecture), objectif : oui avec les seules sources qui restent ; et sur la paire contraposée, objectif : inconnu après la coupure de son seul chemin.
3. **R3, coût mesurable.** Pour chaque cas : taille du corpus, nombre de prémisses distinctes effectivement transmises au moteur (règles globales et éventuel repli compris), nombre de prémisses distinctes examinées à la requête, nombre total de visites (y compris les revisites), latence et voie/fallback. Rapporter par profondeur et par lecteur ; p50, p95 et maximum, séparément par taille de mémoire. Sur les six cas de volume, seuil de développement proposé : au plus **24 prémisses transmises** dans chaque cas et **128 prémisses distinctes examinées au total par requête** sur les cas à 512 distracteurs (prémisses pertinentes comprises). Mesurer sur un processus neuf, après construction de l'index, sans cache de résultat, sur la première demande. Rapporter séparément le coût de construction de l'index, d'ajout et de retrait ; pas de pré-calcul sur les questions du banc. Signaler toute requête qui transmet au moins 80 % des prémisses sur un corpus d'au moins 36, y compris hors série de volume. Pas de troncature silencieuse : distinguer « inconnu établi » et « budget épuisé ». La série volume ne fixe pas une promesse de coût sur tous les graphes.
4. **R4, non-régression.** Désactivée, l'option donne zéro différence sur les traces `arch_compare` et les tests existants pour les deux voies. Activée, les verdicts déjà corrects et les chemins hors périmètre ne régressent pas ; seuls les écarts annoncés, validés par le moteur complet et avec preuves suffisantes, sont admissibles. Tester les deux voies sans API (grammaire, lecture des programmes NX et replay des traductions historiques). Ne pas contourner les tests en appelant directement le solveur sur tout le corpus et en ne présentant que les citations comme prémisses « transmises ».

`arch_compare` est à exécuter sur la branche candidate quand elle existera, pas revendiqué comme déjà passé. Un parcours dirigé par la question n'est qu'une piste ; respecter les signes et les AND, terminer sur les cycles et traiter les contradictions conformément au contrat. Le choix du défaut reste à Khaled.

## Rejouer le banc de référence

Déposer les deux JSON de cas et le script dans un même dossier, hors dépôt si souhaité. Pointer le script vers un checkout déjà disponible de la référence. Dans une copie du dossier de mesure :

```text
python GrandNexus_Banc_Memoire.py baseline --repo CHEMIN_VERS_GRANDNEXUS --dir .
```

La commande vérifie l'empreinte du pilote, compare l'extension au générateur, confronte les étiquettes à DPLL et vérifie les verdicts et supports du moteur sur toutes les entrées pertinentes. Le JSON Baseline est la sortie du témoin actuel et du moteur complet, pas une intégration de la candidate. Sur la voie NX, le runner appelle la route mémoire via une question déjà formalisée ; il ne valide pas la traduction de la question. Il neutralise les connexions réseau Python.

## Gel des cas

| Fichier | SHA-256 |
| --- | --- |
| GrandNexus_Labyrinthe_Cas.json | `2f2964b9ace413eab4701b65d6489fc6ea1a9129b4690f2b358dcee72dc92e02` |
| GrandNexus_Memoire_Extension.json | `89aa1d7a21fb30c02e7eefd194395fb3235b70149e80297424c59d826225d` |

Précontrôle : une version provisoire de l'extension (`3d9aebbc7ed24362a0bfa02f9d595a05de546d97f00b52304b34f8fb5928895d`) était invalide : le lecteur grammatical singularisait certains noms de distracteurs artificiels. Suffixe stable dans la version figée ; seules les étiquettes artificielles de la série de volume changent. Aucun résultat de candidate n'a été produit ou consulté.

## Transmission

**Codex** audite le périmètre R1, la sémantique des contradictions globales, le comptage de R3 et les différences entre grammaire et NX, sans changer les cas. **Claude Code** reçoit le protocole et les fichiers figés ; consigner d'abord le protocole, puis implémenter et tester dans une branche, option éteinte. Retour à Khaled avant activation.

## Résultat de vérification avant réparation

Le moteur complet concorde avec le corrigé et l'oracle DPLL sur les **130/130** cas compatibles grammaire et les **134/134** cas NX. Les supports de ses verdicts conclusifs ont été revérifiés seuls contre l'oracle. Le mode actuel donne respectivement **72/130** et **98/134**, en comptant les inconnus justifiés. Il masque une contradiction en répondant « oui » dans **deux cas sur chacune des deux voies** : les contradictions séparées de la question. En grammaire il masque aussi deux conflits plus directs par un « inconnu ». Ce sont des résultats sur les fixtures de développement, pas une nouvelle conclusion sur les textes libres et pas un résultat de candidate.
