# Dépannage

Notez version installée ou commit, heure avec fuseau, adresse et langue concernées, statut HTTP, identifiant de requête et dernière opération réussie. Supprimez des journaux les cookies, jetons, URL de bases, données personnelles et secrets avant partage. Conservez la configuration d’origine et une archive vérifiée avant toute modification.

## Localiser la panne

Utilisez ces commandes depuis une copie de développement. Sur un site déployé, remplacez l’origine locale par l’origine HTTPS publique et comparez la réponse publique à celle d’une requête vers l’API interne sur le serveur. Adaptez le port si nécessaire.

```bash
node --version
pnpm --version
python3 --version
curl -i http://127.0.0.1:8020/api/health/live
curl -i http://127.0.0.1:8020/api/health/ready
curl -i http://127.0.0.1:8020/api/health/editorial
```

```powershell
node --version
pnpm --version
py -3.12 --version
curl.exe -i http://127.0.0.1:8020/api/health/live
curl.exe -i http://127.0.0.1:8020/api/health/ready
curl.exe -i http://127.0.0.1:8020/api/health/editorial
```

| Observation | Premiers contrôles |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Aucune réponse de `/api/health/live` | Vérifier port, processus API, interpréteur, dépendances installées et journal de démarrage. |
| `/api/health/ready` renvoie `503` | Vérifier base, identifiants et droits d’écriture du dossier de données SQLite ou connexions PostgreSQL disponibles. |
| `/api/health/editorial` renvoie `503` | Si la base est prête, vérifier adresse, identifiants et disponibilité de Redis. |
| Test local réussi mais échec de l’URL publique | Vérifier DNS, certificat, routes du proxy et liaisons des services. Consulter les journaux nginx ou IIS. |
| Seule l’administration échoue | Vérifier `/admin/login` en production, le chemin de base configuré, l’origine HTTPS de confiance, Redis et la gestion des cookies. |
| Seule la recherche échoue | Vérifier Meilisearch et l’index. Sa disponibilité est indépendante de celle de la base pour le public. |

## Échecs d’installation et de compilation

- Exécutez `node install.js --check` dans un dossier source propre. Si l’outil signale un fichier `core/api/.env` non géré, conservez-le. Pour une installation locale existante, utilisez `node start.js --check`. Une nouvelle installation requiert un dossier distinct.
- Utilisez Node.js `>=24.24.0 <25`, pnpm `8.15.0` et Python `3.12`. Si le lanceur Python sélectionne une autre version, faites pointer `MDHAPS_PYTHON` vers le bon exécutable. Un `.venv` existant peut encore viser une ancienne installation. Vérifiez son interpréteur avant de réparer les dépendances.
- Si la vérification du fichier de verrouillage échoue, assurez-vous que tous les fichiers `package.json` et `pnpm-lock.yaml` proviennent de la même version. Gardez `--frozen-lockfile` activé. Vérifiez l’espace libre dans le dossier temporaire système et sur les volumes du projet et du cache des dépendances.
- Si `@mdhaps/sdk` manque, installez l’espace de travail depuis la racine et compilez le SDK avant de démarrer l’une des interfaces. Si Windows signale `Missing ActionQueueContext`, arrêtez les processus de développement concernés, rouvrez le dépôt avec une lettre de lecteur majuscule et redémarrez avec webpack. Pour des fragments obsolètes, déplacez uniquement le dossier `.next` de l’application arrêtée avant recompilation.

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## Conflits de ports et Redis

Arrêtez uniquement vos propres processus ou choisissez trois autres ports dans un shell dédié. Utilisez les mêmes variables pour le contrôle et le lancement. Ces exemples modifient uniquement le lanceur local et préservent le port Redis.

```bash
export API_PORT=8040 ADMIN_PORT=3021 THEME_PORT=3020
node start.js --check && node start.js
```

```powershell
$env:API_PORT = '8040'
$env:ADMIN_PORT = '3021'
$env:THEME_PORT = '3020'
node start.js --check
if ($LASTEXITCODE -eq 0) { node start.js }
```

Pour le Redis fourni, vérifiez le conteneur et la réponse `PONG`. Pour une instance externe, confirmez le réglage `REDIS_URL` avec son exploitant. Préservez les autres sessions et données en file. Vider une base Redis entière peut affecter des sites sans rapport.

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## Connexion, publication et médias

- Après plusieurs échecs de connexion, cessez les tentatives et attendez la fin du blocage configuré. La limite par défaut est de cinq échecs par couple IP et courriel en 15 minutes. Vérifiez l’adresse administrateur initiale. Réinstaller ne réinitialise pas le mot de passe existant.
- Pour un `401` après changement de session, reconnectez-vous. Pour un `403`, contrôlez les [autorisations](roles.md) du compte, l’origine exacte du navigateur et la configuration HTTPS de production. Si seule l’interface de production échoue, vérifiez `ADMIN_BASE_PATH=/admin` à la compilation et à l’exécution. Recompilez après modification de `NEXT_PUBLIC_API_URL`.
- Le site, Studio et l’administration relisent le profil uniquement en cas de coupure réseau pendant l’envoi d’un choix. Si ce choix est déjà enregistré ou si le compte a changé, aucun nouvel envoi n’a lieu. Si les anciennes valeurs sont intactes, une seule nouvelle tentative conditionnelle est possible dans le délai initial.
- Si l’enregistrement du thème ou de la langue échoue, vérifiez le compte et la valeur actuelle. Vous pouvez réessayer manuellement, y compris dans l’en-tête de l’administration. Ce mécanisme ne répète aucune requête `POST` pour l’envoi de formulaires, les statistiques ou la publication.
- Pour une page obsolète, confirmez d’abord l’état de publication et de langue. Comparez `THEME_REVALIDATE_URL`, le secret partagé `REVALIDATE_SECRET` et le thème actif. Pour Studio sans revalidation, vérifiez `THEME_RUNTIME_URL`. Examinez les tâches en attente dans l’administration avant de relancer les opérations en échec.
- Si un fichier téléversé renvoie `404`, comparez `UPLOADS_DIR` au mappage du proxy pour `/uploads/`. Pour une ancienne arborescence, examinez `python scripts/migrate_uploads.py --dry-run` dans l’environnement de l’API. Vérifiez le plan et sauvegardez avant tout déplacement de fichiers.
- Si un hook d’extension bloque l’enregistrement, vérifiez les journaux de plugin-host, la concordance de `PLUGIN_HOST_SECRET` et la version approuvée dans `plugins/approved.json`. Après modification du code de l’extension, redémarrez le service et synchronisez le registre dans l’administration.
- Pour vérifier `SameSite=Strict` sous Windows, installez le navigateur correspondant à la version fixée de Playwright avec `pnpm exec playwright install webkit`. Exécutez ensuite `node tests/compatibility/browser_cookie_check.mjs webkit` à la racine du projet. Un serveur local vérifie les cookies reçus lors d’une navigation depuis un autre site.
- Si le navigateur ne parvient pas à lire le fichier d’export, vérifiez les droits d’accès et sélectionnez-le à nouveau. En cas de `NotFoundError`, l’administration réessaie une seule fois après 80 ms. Le fichier reste sur votre ordinateur jusqu’à la fin de la lecture et de la validation UTF-8. Quitter la page pendant la lecture annule l’aperçu.
- Si l’aperçu de Default renvoie `HTTP 500` derrière un proxy, vérifiez que le proxy termine la connexion HTTPS et utilise le protocole du serveur du thème pour la suite. Recompilez et redémarrez le thème. Masquez `preview_token` dans les journaux.
- La réponse `404` pour l’URL publique d’un brouillon ne doit pas rester en cache. Après le retrait d’un article, le texte précédemment publié peut rester visible jusqu’à l’invalidation du cache. Consultez la file du thème dans `/api/health/operations`, puis ouvrez l’URL sans vous connecter.

## Examiner les services et le schéma

Les exemples utilisent les dossiers de service par défaut. Vérifiez la révision et comparez-la à la dernière migration de la version. Les commandes lisent la révision actuelle. Avant toute migration, planifiez la [mise à jour standard](production.md) et préparez la [restauration](recovery.md). Évitez de marquer manuellement une base comme mise à niveau.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python -m alembic current
sudo venv/bin/python -m alembic heads
sudo journalctl -u mdhaps-api -u mdhaps-plugins -n 80 --no-pager
sudo systemctl status mdhaps-backup.timer --no-pager
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
.\venv\Scripts\python.exe -m alembic current
.\venv\Scripts\python.exe -m alembic heads
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\mdhaps-api.log' -Tail 80
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
```

Pour des `503` répétés sous charge, examinez `/api/health/operations/pool` avec `operations:read`. Vérifiez les connexions en attente, délais dépassés et le budget de connexions de tous les processus. Sur un grand catalogue, le premier [audit SEO](seo.md) peut prendre plusieurs minutes. Vérifiez sa progression avant de forcer l’actualisation. En cas d’erreurs de recherche, vérifiez la [configuration de la recherche](search.md) avant de reconstruire un index.
