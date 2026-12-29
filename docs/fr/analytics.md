# Analyses et recommandations éditoriales

## Connecter ClickHouse

La collecte reste désactivée tant que `CLICKHOUSE_HOST` est vide. Pour une API locale sur l’hôte et ClickHouse dans Docker, définissez un mot de passe dédié dans la variable d’environnement `CLICKHOUSE_PASSWORD` du processus Compose avant de créer le conteneur. ClickHouse l’exige au démarrage. Redis et Meilisearch peuvent démarrer sans ce mot de passe. Fournissez le secret via l’environnement ou un fichier `.env` non suivi à la racine. Lancez le service depuis la racine du projet.

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

Ajoutez ces paramètres à `core/api/.env`. Remplacez le mot de passe d’exemple par celui transmis au conteneur. L’application et Compose lisent des fichiers de configuration distincts. Attribuez une base et un compte propres à chaque site isolé. Redémarrez l’API.

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

Le compte doit pouvoir créer la base et les tables, modifier le schéma, écrire et lire. À la connexion, l’API prépare `page_views`, `search_queries` et `form_events`. Si elle tourne sur un autre réseau, configurez un hôte accessible depuis son processus. Restreignez l’accès direct à ClickHouse.

## Vérifier la collecte des événements

1. Ouvrez un article publié dans un navigateur ordinaire. Dans le panneau réseau, recherchez `POST /api/analytics/collect` et HTTP 204. Les événements arrivent par lots en base. Une réponse 204 seule ne confirme pas l’enregistrement d’une ligne.
2. Connectez-vous avec `analytics:read` et ouvrez les analyses après l’intervalle de vidage du tampon. Vérifiez chemin, langue et heure dans la vue d’ensemble et dans l’activité des 30 dernières minutes.
3. Lancez une [recherche](search.md) publique sur une expression que vous savez absente. Seule la première page de résultats compte. Les recherches avec accès aux brouillons sont exclues. Pour vérifier l’entonnoir, ouvrez un [formulaire](forms.md) publié, placez le curseur dans un champ et envoyez une demande de test.

## Exploiter les recommandations

La vue d’ensemble inclut aujourd’hui. Les recommandations comparent des jours UTC complets à la période précédente de même durée. Ouvrez une suggestion et vérifiez les lignes correspondantes avant de modifier le contenu. Le serveur applique des règles sans appeler de modèle de langage. Il affiche au plus une recommandation par section et ne publie jamais automatiquement les modifications.

| Signal                                                         | Vérification                                                                                                                        |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| Au moins deux envois attribués à un chemin interne connu       | Repérer la dernière page avant l’ouverture du formulaire. Comparer le taux et le volume des envois. Vérifier les ventes séparément. |
| Baisse des vues d’au moins 25 % à partir de 10 vues ou plus    | Vérifier disponibilité, changements d’URL, saisonnalité et couverture de la collecte sur les deux périodes.                         |
| Au moins trois recherches sans résultat                        | Vérifier la langue et l’état de l’index. Envisager d’intégrer les termes du lecteur au contenu.                                     |
| Au moins cinq vues d’une version linguistique à revoir         | Rechercher les textes manquants ou modifiés dans le [centre de traduction](translations.md).                                        |
| Au moins dix vues et 90 jours sans modification                | Vérifier dates, prix, coordonnées et liens de l’article.                                                                            |
| Même dernier champ lors d’au moins trois tentatives inachevées | Vérifier le libellé, le caractère obligatoire et la saisie mobile. Le dernier champ actif n’explique pas le départ.                 |

Émettre un jeton compte comme une ouverture de formulaire. Le premier champ activé ou l’envoi marque le début. Chaque tentative dispose de 30 minutes. Les demandes ensuite supprimées ou classées comme indésirables restent dans les statistiques. Les chiffres peuvent différer de la boîte de réception actuelle.

Les recommandations de contenu nécessitent `content:read`. Les traductions exigent aussi `translations:read` et `versions:read`. Ouvrir le concepteur nécessite `forms:manage`. La correspondance avec le catalogue couvre jusqu’à 500 chemins populaires et 500 couples chemin-langue. Pour des URL personnalisées, vérifiez les règles dans `core/api/app/services/insights.py`.

## Lire le rapport des formulaires

Comparez les ouvertures, les débuts de saisie, les envois et les abandons par formulaire, version et langue. Après 30 minutes, une ouverture sans envoi compte comme un abandon, même si le visiteur n’a sélectionné aucun champ. La date d’ouverture en UTC détermine la période du rapport. La répétition d’un événement ne gonfle pas les compteurs.

Le rapport présente jusqu’à 30 combinaisons classées par nombre d’ouvertures. Il signale une liste tronquée, l’absence d’événements, les langues inconnues et les anciennes archives regroupant plusieurs langues. Les tentatives sans ouverture enregistrée sont comptées séparément. Un tiret remplace le taux de conversion des groupes dont les tentatives sont en cours ou les données incomplètes. Évaluez la conversion à partir des demandes de visiteurs réels.

Une recommandation du rapport hebdomadaire ouvre la traduction concernée ou le formulaire actuel dans la langue du visiteur. L’éditeur sélectionne le champ s’il existe encore et signale un changement de version. Les groupes incomplets ne génèrent aucune recommandation sur les champs.

## Rapport hebdomadaire et API

Ouvrez l’onglet Rapport hebdomadaire sous `/analytics?tab=weekly`. Pour une installation sous `/admin`, ajoutez ce préfixe. Choisissez une semaine et utilisez l’impression pour enregistrer un PDF. À partir du lundi à 01:00 UTC, l’API archive la semaine précédente du lundi au dimanche. Après un échec temporaire, elle réessaie cinq minutes plus tard. L’instantané réside dans la base principale du site. Les événements tardifs ne modifient pas les rapports archivés.

Jusqu’à 12 semaines complètes sont disponibles dans la limite de conservation. Sans instantané, le rapport utilise les événements restants et le catalogue actuel. L’interface indique ces recalculs. Comparer deux périodes de 30 jours nécessite au moins 61 jours, aujourd’hui compris. La couverture réelle peut être plus courte si la collecte a démarré récemment.

Les requêtes de lecture exigent une authentification. Voici quelques exemples de chemins. La [référence des routes](routes.md) recense les opérations de l’API.

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## Événements manquants et confidentialité

- Si l’API renvoie `{"enabled": false}`, vérifiez la configuration du processus actif. Pour une erreur 503, vérifiez le port, le mot de passe, les droits et les journaux de l’API. Les tentatives de connexion sont espacées d’au moins 30 secondes. En cas de panne, utilisez les rapports hebdomadaires archivés.
- Chaque tampon en mémoire conserve jusqu’à 50 000 événements. En cas de dépassement, les plus anciens sont évincés. Un redémarrage peut entraîner la perte d’événements en attente. Vérifiez la continuité de la collecte avant de conclure à une baisse du trafic.
- L’identifiant du visiteur change chaque jour UTC. Une personne peut compter sur plusieurs jours et un proxy partagé peut regrouper des visiteurs. Les signaux DNT et GPC sont respectés. Les événements de champ excluent les réponses. Requêtes de recherche et titres de pages peuvent contenir des données personnelles. Limitez leur accès ainsi que celui des sauvegardes.
