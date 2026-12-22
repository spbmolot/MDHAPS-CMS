# Configuration et limites des services

## Quel processus lit chaque valeur ?

Placez les paramètres de l’API dans `core/api/.env` ou dans l’environnement du service. Gardez les valeurs de production hors des archives sources. Après modification, redémarrez le processus concerné. Toute variable préfixée par `NEXT_PUBLIC_` est visible du navigateur et peut être intégrée à la compilation. N’utilisez jamais ce préfixe pour des identifiants. Voir la [liste complète des variables](routes.md).

| Processus | Paramètres et contrôles |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API | `ENVIRONMENT`, `DEBUG`, `API_HOST`, `API_PORT`. Déployez avec les paramètres de production et le débogage désactivé. Écoutez uniquement sur l’interface voulue. |
| Sessions API | `SECRET_KEY` et `JWT_SECRET_KEY`. Générez deux valeurs aléatoires indépendantes d’au moins 32 caractères chacune. Gardez les mêmes valeurs pour tous les processus de travail. Prévoyez une nouvelle authentification à la rotation. |
| Données | `DATABASE_URL`, `REDIS_URL`, `CONFIG_DIR`, `UPLOADS_DIR`, `BACKUPS_DIR`. Utilisez les mêmes chemins absolus dans l’API, le planificateur et les tâches de maintenance. |
| Compilation de l’administration | `ADMIN_BASE_PATH` vaut généralement `/admin` en production. Définissez `NEXT_PUBLIC_API_URL` sur l’origine publique de l’API ou une valeur vide si l’origine est identique. Recompilez après modification de l’une ou l’autre valeur. |
| Exécution du thème | `MDHAPS_API_URL` est une URL côté serveur incluant `/api` et remplace l’URL de compilation dans la configuration serveur du SDK. Utilisez le même `REVALIDATE_SECRET` des deux côtés et renseignez `THEME_REVALIDATE_URL` dans l’API. |

## Exemples de connexion locale

L’exemple suppose que l’API s’exécute depuis `core/api` et que le Redis du dépôt est exposé sur le port 6381. Utilisez l’installateur local pour la première configuration. Conservez les secrets existants lors d’une mise à niveau.

```dotenv
DATABASE_URL=sqlite+aiosqlite:///../../data/mdhaps.db
REDIS_URL=redis://127.0.0.1:6381/0
CORS_ORIGINS=["http://127.0.0.1:3010","http://127.0.0.1:3011"]
ADMIN_ORIGINS=["http://127.0.0.1:3011"]
APPEARANCE_ORIGINS=["http://127.0.0.1:3010"]
THEME_REVALIDATE_URL=http://127.0.0.1:3010/api/revalidate
```

Pour PostgreSQL, utilisez le schéma `postgresql+asyncpg` et encodez les identifiants dans les URL. Réservez des connexions pour la maintenance. La limite du pool API égale le nombre de processus multiplié par la somme de `DB_POOL_SIZE` et `DB_POOL_MAX_OVERFLOW` par processus. Surveillez `GET /api/health/operations/pool` avant de relever les limites.

## Supervision facultative avec Grafana

Avant de lancer la pile de supervision séparée, fournissez `GF_SECURITY_ADMIN_PASSWORD` à Docker Compose via l’environnement ou un fichier d’environnement non suivi. Utilisez un mot de passe unique. Grafana l’utilise à l’initialisation d’une nouvelle base. Pour une installation existante, changez le mot de passe dans Grafana.

```sh
docker compose -f infra/docker/docker-compose.observability.yml up -d
docker compose -f infra/docker/docker-compose.observability.yml ps
```

La pile publie ses ports sur `127.0.0.1`. Ouvrez Grafana sur l’hôte avec le port indiqué par Compose.

## Valider le déploiement

1. Réglez `ALLOWED_HOSTS` sur les vrais noms d’hôte et indiquez les origines de confiance du navigateur avec schéma et port. Utilisez un hôte constant pour les cookies. N’acceptez les informations de transfert que du proxy de confiance. Isolez la base, Redis, la recherche et l’hôte des extensions du réseau public.
2. Vérifiez `GET /api/health/live` et `GET /api/health/editorial`. Connectez-vous, actualisez une page, enregistrez un brouillon et ouvrez l’aperçu. Déconnecter Redis affecte le renouvellement, la révocation et la limitation du débit. Vérifiez les dépendances avant d’admettre des utilisateurs.
3. Activez la [recherche](search.md), les [analyses](analytics.md), les [formulaires](forms.md) et les [extensions](plugins.md) facultatifs un par un. Vérifiez une opération de test réelle et consultez les journaux avant d’activer le service suivant.
