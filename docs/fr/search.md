# Recherche et indexation

## Activer la recherche par mots-clés

Avec `SEARCH_ENABLED=false`, les requêtes de recherche renvoient 503. L’API cesse de vérifier le service, suspend les tâches d’indexation en attente et n’en ajoute plus. Si Meilisearch tombe en panne alors que la recherche est active, la supervision signale l’incident et les mises à jour s’accumulent dans la file. Lancez le conteneur local depuis la racine du projet et vérifiez son état.

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

Pour une API sur l’hôte, ajoutez ces paramètres à `core/api/.env` et redémarrez le processus. Compose en local expose uniquement un port de bouclage. Sur un serveur, configurez l’authentification Meilisearch, fournissez la clé `MEILISEARCH_MASTER_KEY` correspondante au seul serveur et bloquez l’accès direct du navigateur. Utilisez des instances de recherche distinctes par site.

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

Pour les contenus existants, lancez une réindexation complète depuis `core/api` dans l’environnement Python actif. Utilisez les mêmes paramètres de base de données et de recherche que l’API en service. Vérifiez d’abord les hôtes cibles et l’espace disponible pour les index temporaires.

```sh
python scripts/reindex_search.py
```

Pour un seul type comme les articles de blog, utilisez `python scripts/reindex_search.py --type post` à la place de la commande complète. Le système construit des index séparés et bascule après traitement réussi. Évitez les réindexations simultanées du même site. Si la file est occupée, consultez-la dans les paramètres et laissez la tâche active se terminer.

## Vérifier les résultats

Chaque couple type de contenu et langue possède un index. La langue par défaut utilise l’original. Pour des résultats publics dans une autre langue, l’original et sa traduction doivent être publiés. L’original reste accessible aux visiteurs dans la langue par défaut pendant la traduction. Les requêtes sans `locale` utilisent la langue active par défaut. Vérifiez qu’elle est configurée.

Pour tester, publiez un `post` avec garden dans le titre. Activez l’anglais et publiez la traduction anglaise si cette langue n’est pas la langue par défaut. Lancez les requêtes sans session de rédacteur. Sous Windows, vous pouvez utiliser `curl.exe` pour ces exemples.

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- Comparez `hits` aux fiches publiées. L’API publique vérifie les résultats en base. Un résultat obsolète peut disparaître temporairement pendant le rattrapage de l’index. Les rédacteurs ayant accès aux brouillons peuvent voir des résultats différents.
- Réglez `limit` entre 1 et 100 fiches et choisissez la position de départ avec `offset`. Le nombre `total` est une estimation. La limite par défaut de 1 000 résultats par index rend une réponse de recherche impropre au décompte d’un catalogue entier.
- Le champ `processing_time_ms` indique le temps de traitement de la recherche. Mesurez la requête HTTP complète pour la latence perçue. Examinez les recherches fréquentes sans résultat dans les [analyses](analytics.md).

## Recherche hybride et vectorielle

La recherche par mots-clés est active par défaut. Pour la comparer à la recherche sémantique, préparez un environnement distinct avec Meilisearch 1.13.3 fourni par Compose et un service Ollama local. Téléchargez le modèle sur la machine qui exécute Ollama.

```sh
ollama pull bge-m3
```

Ces paramètres supposent Docker Desktop avec Ollama sur l’hôte. Utilisez une adresse joignable depuis Meilisearch. Sous Linux, elle peut appartenir à un réseau privé de conteneurs. Vérifiez la connexion au service de modèle, puis redémarrez l’API et réindexez. La génération de vecteurs pour de vastes archives peut être longue.

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

Comparez la même requête pour un seul `content_type` et une langue avec différentes valeurs de `semantic_ratio`. La valeur zéro limite la recherche aux mots-clés. La valeur un active la recherche sémantique. Les valeurs intermédiaires combinent les deux méthodes. Une valeur positive exige un seul index.

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

Pour une API de vectorisation compatible, définissez `SEARCH_SEMANTIC_PROVIDER=openai`, `SEARCH_SEMANTIC_OPENAI_BASE_URL` et éventuellement `SEARCH_SEMANTIC_OPENAI_API_KEY`. Choisissez un modèle proposé par le fournisseur. Ne renseignez `SEARCH_SEMANTIC_DIMENSIONS` que si vous connaissez la dimension exacte. **Le fournisseur reçoit le texte des documents indexés, y compris les brouillons, ainsi que les requêtes de recherche.** Vérifiez votre droit de partager ces données avant de l’activer. Utilisez HTTPS pour les connexions externes et limitez l’accès aux clés et sauvegardes du service de recherche.

## Essai pilote sur deux sites

Depuis `core/api` sur une machine isolée avec Docker et Python 3.12, créez un environnement distinct. Le conteneur accède au service temporaire du modèle via le réseau. Cet exemple PowerShell conserve modèles et résultats hors du dépôt. Utilisez un nouveau fichier de sortie par exécution. Les jeux témoins utilisent des requêtes anglaises et russes pour deux sites fictifs et un modèle CPU local, `multilingual-e5-small`. Cette expérience est indépendante. Répétez l’évaluation avec vos données et votre modèle avant de modifier un site en ligne.

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

Pour vos données, préparez au moins deux fichiers sur les modèles du [magazine](../../core/api/scripts/pilot/corpora/journal.json) et du [catalogue de services](../../core/api/scripts/pilot/corpora/studio.json). Supprimez les données personnelles, définissez `source` sur `pilot`, précisez un code unique de site et listez les documents pertinents par requête. Passez les chemins avec `--data`. Comparez par site et par langue la proportion de requêtes avec un résultat pertinent parmi les cinq premiers (`hit_at_5`) et la latence `p95_ms`. Examinez à part les requêtes sans réponse adaptée.

## Dépannage

- Pour 400, vérifiez la langue active, l’identifiant technique du type et l’activation de la recherche sémantique. Pour 422, vérifiez les plages des paramètres et fournissez une requête non vide.
- Pour 503, vérifiez l’adresse et la clé Meilisearch, la disponibilité du modèle et les journaux de l’API. Après démarrage de la recherche, l’API espace les tentatives de reconnexion d’au moins 30 secondes.
- En l’absence de résultats, vérifiez l’état de publication et la [traduction](translations.md), puis la synchronisation. Réindexez après importation d’anciennes données. Si l’indexation prend trop de temps après changement de modèle, vérifiez la charge du service et les journaux de tâches avant d’augmenter `MEILISEARCH_REINDEX_TIMEOUT_SECONDS`.
