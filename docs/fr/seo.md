# Audit SEO et carte des dépendances

## Repérer et corriger un problème

Ouvrez `/audit` dans une session utilisateur avec `content:read`, `versions:read` et `translations:read`. L’analyse initiale continue après votre départ. Le rapport terminé reste disponible pendant la prochaine analyse. Attendez l’état prêt pour décider si vous pouvez supprimer une page sans risque.

1. Choisissez une langue et recherchez par titre ou adresse. Incluez les brouillons pour examiner les liens vers des fiches non publiées. Vérifiez séparément liens, métadonnées, titres et versions linguistiques absentes ou obsolètes. Le décompte porte sur les problèmes et peut dépasser le nombre de pages.
2. Ouvrez la source, corrigez l’original ou la traduction, enregistrez et revenez au rapport. Un changement d’adresse ou de visibilité peut nécessiter de vérifier les pages qui pointent vers celle-ci. Ajouter une cible auparavant absente peut réparer des liens existants.
3. Dans `/dependencies`, examinez les références entrantes, sortantes et les pages touchées indirectement. Vérifiez les versions privées avec un rédacteur habilité. Corrigez les liens des pages dépendantes avant suppression et contrôlez le résultat.

## API en arrière-plan

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

La première réponse de statut `202` indique la progression. Interrogez à intervalles croissants jusqu’à `ready` ou `failed`. Récupérez le rapport au changement de `generation`. En cas d’échec, consultez le journal du serveur et envoyez `refresh=true` une fois pour tout relancer. Interroger en demandant l’actualisation risque de relancer sans cesse des tâches coûteuses.

## Capacité et limites

Après le premier rapport, chaque processus API consulte le journal transactionnel toutes les cinq secondes. Modifier la configuration des langues, le domaine, le thème, le schéma, les formulaires ou les médias, ou traiter de très gros lots peut déclencher une analyse complète. Le cache propre à chaque processus se reconstruit après redémarrage. L’audit examine le contenu enregistré. Vérifiez séparément les codes HTTP réels, les URL canoniques et les liens externes.

Lorsque vous rouvrez `/launch`, l’API recalcule les totaux de traduction des contenus modifiés. L’audit SEO en arrière-plan met à jour les groupes de titres et les liens concernés. Chaque processus dispose de son propre cache. L’API vérifie les droits à chaque requête.

Sur le jeu synthétique de 100 000 fiches en dix langues, une analyse complète a pris 234 secondes. Avec interrogation active, une modification est apparue dans le rapport en 457 à 548 ms. Le dernier test à 32 rédacteurs a traité 1 152 requêtes sans erreur, avec un p95 global de 2 932 ms. Utilisez `tests/load/large_catalog.py` et `tests/load/editor_scale.py` uniquement sur une base locale jetable préfixée par `mdhaps_scale_`. Ces mesures ne garantissent pas la latence en production.

## Tester une charge mixte avec 2.0.0-rc.1

Utilisez une copie distincte sans fichiers `.env`. Prévoyez Python 3.12, Node.js 24, pnpm, Docker pour Redis et PostgreSQL avec `initdb`, `pg_ctl` et `createdb` dans le chemin de recherche. Lancez les commandes à la racine sans privilèges élevés. Choisissez un nouveau nom de dossier de sortie.

Pour `--mixed`, libérez les ports consécutifs indiqués dans le tableau sur `127.0.0.1`. La variable `MDHAPS_SCALE_BASE_PORT` définit le premier port `base` (65389 par défaut). Sous Windows, `--mixed --render-workers 2` nécessite huit ports. Le premier doit donc se situer dans la plage 1024–65528. Tous les autres modes acceptent la plage 1024–65529.

| `--render-workers` | Ports (`base=65389`) | Ports (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (par défaut) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

Si les ports par défaut sont occupés, définissez `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422` avant la compilation et conservez ces variables dans le même environnement jusqu’à la fin du test. L’API utilise le premier port après le port de base et le site utilise le suivant.

Le banc d’essai démarre des instances dédiées de Meilisearch 1.13.3 et ClickHouse 24.8 dans Docker. Pour exécuter Meilisearch en local, ajoutez à `scale_run.py` l’option `--meili-binary` suivie du chemin absolu d’un exécutable de confiance en version 1.13.3.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

Pour valider la version, utilisez `--require-mixed`. Il faut tester les deux thèmes, la recherche et les statistiques, mesurer deux fois la durée du contrôle avant lancement et obtenir `no_blockers_found` dans `preflight-2.0.0.json`. Le banc de test enregistre le schéma de `examples/page-builder/content-types.json` avant de créer la page Studio.

Comparez le nombre de chargements de page réussis, de requêtes vers `/api/analytics/collect`, de réponses `204` et de lignes dans ClickHouse. Le rapport distingue les échecs de transmission (`view delivery`) des écarts en base de données (`analytics reconciliation`). Examinez les deux cas.

Le champ `visitor_keepalive_s` du rapport indique la durée maximale d’inactivité pendant le test de charge. Le client HTTP commun aux visiteurs cesse de réutiliser une connexion après 2 s d’inactivité, avant que le serveur API ne la ferme au bout de 5 s. Le délai d’attente reste de 30 s et le pool conserve sa limite de 100 connexions, dont 20 au maximum peuvent être inactives. Les critères d’évaluation restent inchangés. Le test ne renvoie pas les requêtes `POST` et comptabilise toutes les tentatives et les pages vues non transmises.

Lors de chaque série mixte complète, chaque membre de la rédaction doit effectuer au moins 200 enregistrements. Chaque lecteur envoie une requête sur quatre à Studio. Chaque vue simulée a son propre identifiant. La comparaison avec ClickHouse révèle les omissions et les doublons même si les totaux concordent. Le test ouvre ensuite un article publié dans chacune des dix langues. Pour une nouvelle vérification, conservez `preflight-2.0.0.json` et `public-read.json` dans le même répertoire que `full.json`.

Conservez les trois fichiers ensemble, sans les modifier. Le champ `evidence_sha256` de `full.json` rattache les mesures à un seul essai. Le contrôle `--require-mixed` rejette les anciens jeux incomplets et les fichiers issus de plusieurs essais. Comparez `recovered_s` pour la file du site et `search_recovered_s` pour celle de la recherche. Ces durées correspondent au traitement des tâches en attente au redémarrage. `mode_polls` compte les réponses de suivi par mode d’audit SEO.

Le jeu de données comprend 100 000 articles, 820 000 traductions en dix langues et une page Studio supplémentaire avec des blocs. Les essais font intervenir 32 rédacteurs, puis 64. Chaque groupe effectue trois essais de 30 minutes avec respectivement 1, 10 et 50 lecteurs simultanés. Recherche, statistiques, envoi de formulaires et audit SEO en arrière-plan fonctionnent en parallèle. Utilisez `--profile quick` pour le diagnostic.

À chaque essai, le p95 doit rester inférieur ou égal à 1 s pour les listes et l’enregistrement, à 3 s pour la publication et à 1,5 s pour le chargement HTML de chaque thème, la recherche et l’envoi de formulaires. Le taux d’erreur doit rester inférieur à 0,1 % par type d’opération. Vérifiez les compteurs ClickHouse et les index de recherche. Tous les changements et envois confirmés doivent être conservés, le rapport SEO doit être à jour et les files d’attente doivent se vider entièrement.

Commencez avec trois processus API. Deux servent la rédaction, le troisième traite les autres requêtes. Pour comparer les résultats, relancez le test avec deux processus Uvicorn supplémentaires. Sur notre banc de test Windows, deux processus partageant un même port ont cessé d’accepter de nouvelles connexions. Dans ce mode, chaque thème dispose donc de son propre processus et de son propre port sous Windows. Sous Linux, les deux processus partagent toujours un seul port.

Seules les requêtes de Next.js côté serveur utilisent l’autre adresse de l’API via `MDHAPS_API_URL`. La configuration des requêtes du navigateur, de l’API publique, des formulaires, de la recherche, des statistiques, du SEO et du processus en arrière-plan reste inchangée. Prévoyez jusqu’à dix connexions PostgreSQL par processus supplémentaire. Comparez `render_listener_workers`, `render_workers` et `api_processes` dans les rapports. Par défaut, les programmes d’installation lancent un seul processus Uvicorn.

Pour préparer la publication, GitHub exécute le test de charge mixte avec `--render-workers 2`. Les seuils sont identiques pour les deux configurations.

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## Processus distinct pour la file

Par défaut, l’API traite les tâches de recherche et de cache du thème. Pour les isoler, lancez d’abord depuis `core/api` la commande `python -m scripts.sync_worker` avec `SYNC_EXTERNAL_WORKER=true`, la même base et les mêmes canaux configurés. Activez ensuite cette option sur chaque instance de l’API et redémarrez-les. L’audit SEO reste dans l’API. Pour revenir en arrière, désactivez l’option et redémarrez l’API avant d’arrêter le processus distinct.

Le banc d’essai arrête le processus de cache pendant 30 secondes à mi-parcours. Mesurez l’âge de la tâche la plus ancienne et le délai entre le redémarrage et la fin des tâches accumulées. Convenez du délai de reprise (RTO) et de la perte de données acceptable (RPO) avant chaque pilote.

## Résultats des essais de la version 1.9

Le serveur Windows Server 2022 disposait de 36 processeurs logiques et de 63,8 Gio de mémoire. Les essais utilisaient PostgreSQL 17.6, Redis 7, Node.js 24.24.0, deux processus API pour les rédacteurs et un pour la lecture et le SEO. Le tableau indique le p95 le plus élevé par opération sur trois essais, le pic de la file et le délai de reprise maximal.

| Rédacteurs | Liste, ms | Enregistrement, ms | Publication, ms | Formulaire, ms | HTML, ms | File | Reprise, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

Aucune erreur sur 236 280 opérations. Les 97 233 modifications et les 1 081 demandes ont été vérifiées sans perte ni doublon. Un seul client a chargé le HTML en série sans les ressources du navigateur. La sélection des articles voisins et similaires reste à optimiser. Ces mesures ne déterminent pas la capacité maximale.

## Contrôle avant la mise en ligne

Dans la version candidate 2.0, ouvrez `/launch` comme administrateur sur une copie isolée. Vérifiez le dernier import WordPress non annulé par source et type, les médias, liens, traductions, versions des formulaires, livraisons, validations, thème, extensions, file et contrôles manuels. Corrigez dans la rubrique indiquée puis relancez. Testez les redirections, envoyez chaque version active de formulaire, confirmez la réception, contrôlez les droits du client et restaurez une sauvegarde.

Seul le superadministrateur peut confirmer un contrôle manuel, consigner une exception autorisée par le propriétaire pour un avertissement ou révoquer une décision. Conservez la preuve séparément et saisissez une référence comme `QA-123`. Corrigez les blocages. Réexaminez les décisions après modification. Le journal consigne la déclaration de l’opérateur sans vérifier le consentement de manière indépendante.

Téléchargez le rapport HTML client. Il contient date, version, états et quantités sans liens internes, données de demandes, journaux ni références. Relisez-le avant transmission. Lancement, publication et changement de domaine se font séparément.

Par défaut, `POST /api/launch/decisions` enregistre la décision et renvoie le code `204` sans corps de réponse. Ajoutez `?include_report=true` pour recevoir immédiatement le rapport à jour avec le code `200`. Si le serveur renvoie `409`, rouvrez le rapport et vérifiez l’état actuel du point concerné avant de vous prononcer.

## Quand répéter les contrôles de mise en ligne

Après un changement de destinataire, envoyez un essai pour chaque version concernée du formulaire et confirmez sa réception. Un canal déconnecté bloque la validation. Après une modification de l’adresse d’une page WordPress ou du thème, testez les redirections dans le navigateur. Si les rôles ou les affectations changent, vérifiez les accès du point de vue du client. Si la confirmation dans `/launch` renvoie `409`, actualisez le rapport et revoyez les points concernés.
