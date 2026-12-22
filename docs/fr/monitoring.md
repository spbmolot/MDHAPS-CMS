# Contrôles de version et astreinte

Exécutez `deploy/operations/monitor.py` avec Python 3.11+ et `httpx` de l’environnement de l’API. Vérifiez l’adresse HTTPS publique depuis une autre machine hors du réseau du site. Chaque mode vérifie le certificat et le nom d’hôte. Pour une autorité de certification interne, indiquez `--ca-file /path/to/ca.pem`. Ce fichier doit aussi couvrir le destinataire des alertes. L’option explicite `--allow-loopback-http` sert aux tests locaux sur `127.0.0.1`, `::1` ou `localhost`.

## Pool de connexions PostgreSQL

`GET /api/health/operations` inclut `database_pool`. Appelez `GET /api/health/operations/pool` avec `operations:read` pour cette seule section, sans sondes réseau vers la recherche ou le cache. SQLite renvoie `null`. Interrogez directement les processus ou regroupez les résultats par instance et PID. Les sondes utilisent aussi la base pour l’autorisation. Si le pool est épuisé, vérifiez également le nombre de réponses HTTP 503 et les entrées `Database pool timeout` du journal.

- `size` est le nombre normal de connexions. `in_use` et `peak_in_use` incluent les connexions supplémentaires. `waiting` indique le nombre de clients en attente. `timeouts` cumule les dépassements de délai.
- `acquire` mesure toute la tentative d’obtention d’une connexion, y compris son ouverture et le contrôle de disponibilité de la base. `wait` mesure seulement les attentes bloquantes lorsque le pool est plein, annulations et dépassements de délai compris. Chaque section contient `total_ms`, `max_ms` et les effectifs par tranche dans `counts`. Les bornes supérieures de `bounds_ms` sont incluses. La dernière tranche regroupe les valeurs dépassant la dernière borne.
- Les compteurs appartiennent à un processus. Soustrayez deux instantanés du même processus, puis additionnez les tranches correspondantes de tous les processus. Les centiles ainsi calculés sont des bornes supérieures. Recommencez une série après redémarrage. Voir les [tests d’agrégation de l’environnement de charge](../../tests/load/test_metrics.py).

Le budget de connexions vaut `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. Les valeurs par défaut sont 10 + 20 par processus. Réservez de la capacité PostgreSQL pour les migrations, sauvegardes, la supervision et deux versions fonctionnant en parallèle lors d’une transition. À expiration de `DB_POOL_TIMEOUT_SECONDS` (30 secondes par défaut), l’API renvoie 503 avec `Retry-After: 1`. Vérifiez la version actuelle de la fiche avant de retenter une écriture.

## Contrôles de réception

Exécutez les commandes depuis la racine de la version. Une réponse JSON réussie a le champ `status` réglé sur `ok`. Dans `checks`, `null` indique un succès. Tout échec produit un code de sortie non nul.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` vérifie l’accueil, l’accès via `/admin`, le formulaire `/admin/login`, les scripts et feuilles de style locaux des deux compilations Next.js ainsi que le statut HTTP et les dépendances sur `/api/health/ready` et `/api/health/editorial`. Toutes les requêtes utilisent GET. Vérifiez aussi l’exécution de JavaScript dans un navigateur avec Playwright.
- Après réussite de `public`, le mode `accept` se connecte par session avec cookie, vérifie l’utilisateur avant et après renouvellement, publie un `post` unique, le lit anonymement via l’API et `/blog/{slug}` et, si la recherche est activée, attend le slug exact dans les résultats. Il supprime la fiche, vérifie HTTP 404 via l’API et se déconnecte. `MDHAPS_MONITOR_SEARCH_TIMEOUT` définit le délai de recherche en secondes, par défaut 30. Utilisez un environnement isolé avec le thème par défaut et des destinataires de webhooks de test. La publication est visible des lecteurs, déclenche des extensions et laisse des traces d’audit. Fournissez `MDHAPS_MONITOR_EMAIL` et `MDHAPS_MONITOR_PASSWORD` d’un rédacteur dédié comme secrets du processus uniquement pour cette exécution. Si `verify cleanup of probe-…` apparaît, vérifiez manuellement le slug indiqué.
- Lancez `peak` séparément dans un environnement de test approuvé. Utilisez le débit total attendu et le budget p95 du site. La commande alterne les requêtes GET vers l’accueil, le formulaire de connexion, `/api/content/post?limit=1` et `/api/health/live`. Les plages sont de 1 à 100 requêtes par seconde, 1 à 20 requêtes simultanées et 1 à 120 secondes. Le rapport indique le débit réel et les p50, p95 et p99 en millisecondes. Un créneau manqué parce que le client est occupé, une réponse vide, un statut HTTP différent de 200, une erreur réseau ou un p95 hors budget font échouer le contrôle. Cet exemple est un essai témoin. Dimensionnez le déploiement à partir du trafic réel et d’un test prolongé.

## Supervision courante

La personne d’astreinte désignée dans `MDHAPS_MONITOR_OWNER` assure la première intervention. Configurez le destinataire HTTPS avec un canal d’astreinte fonctionnel avant d’activer les alertes. La personne confirme la réception, informe la rédaction des restrictions de publication et transmet l’incident au responsable du service. Convenez des délais d’escalade et surveillez les contrôles manqués indépendamment du site.

Conservez la configuration hors du dépôt et des dossiers de version, lisible par le seul compte de supervision. Voici un exemple pour `/etc/mdhaps/monitor.json`. Sous Windows, utilisez des chemins absolus avec des barres obliques, comme `D:/Sites/mdhaps/config/.last-offsite-backup.json`. Les variables d’environnement remplacent les champs JSON homonymes. Les arguments `--url`, `--ca-file` et `--config` sont prioritaires.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/incoming/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-with-operations-read-key",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

Créez une clé limitée à `operations:read`. La supervision l’envoie dans `X-API-Key` uniquement pour `GET /api/health/operations`. Les contrôles courants ne nécessitent ni mot de passe de rédacteur ni accès au contenu des sauvegardes. `DISK` et `BACKUP_MARKER` visent le système de fichiers de la machine de supervision. Lancez `check` sur le serveur du site ou montez le volume de données et le marqueur en lecture seule. Lancez `public` sur un hôte externe indépendant et déclenchez une alerte selon le code de sortie. Un contrôle local peut manquer des problèmes de routage externe.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` envoie deux **véritables** requêtes POST au destinataire configuré avec `test: true` et les états `firing` et `resolved`. Confirmez que l’astreinte voit l’ouverture et la résolution de l’incident. Pour tester sans envoi externe, lancez `python -m pytest tests/test_operations_monitor.py` depuis `core/api`. Le test utilise un destinataire HTTPS local avec certificat temporaire et couvre l’échec d’envoi et la nouvelle tentative.

Planifiez `check --config /etc/mdhaps/monitor.json` chaque minute sans chevauchement. Utilisez un fichier d’état par site. Au premier échec puis au rétablissement, le destinataire reçoit du JSON contenant `site`, `owner`, `check`, `status`, `detail`, `runbook`, `timestamp` et `test`. HTTP 2xx confirme l’envoi. Les transitions acceptées sont enregistrées de manière atomique. Sans réponse du destinataire, si le problème persiste, le contrôle suivant retente l’envoi. Si les métriques d’exploitation deviennent inaccessibles, les incidents associés restent ouverts.

## Configurer la planification

Un exploitant peut activer la planification sur une machine de confiance. Les deux exemples exécutent uniquement `check`, lisent un fichier privé via `--config-only` et ignorent les surcharges de l’environnement. Indiquez les vrais chemins de l’interpréteur, du script et de la configuration. Ne placez jamais de mots de passe ni de clés dans les descriptions de tâches, fichiers d’unité ou lignes de commande. Remplissez une **copie** du [JSON d’exemple](../../deploy/operations/monitor.example.json). Vérifiez `test-alert` et `check` avant d’activer la planification.

### Linux

Créez un compte système dédié et un groupe homonyme `mdhaps-monitor` sans connexion interactive. Définissez le propriétaire de `/etc/mdhaps/monitor.json` sur `root:mdhaps-monitor` et les permissions sur `0640`. Autorisez le groupe à traverser les répertoires. Vérifiez que le service peut lire le marqueur de sauvegarde externe et lancer Python depuis l’environnement virtuel. systemd crée un répertoire d’état privé sous `/var/lib/mdhaps-monitor`. Lancez ces commandes à la racine de l’installation sur l’hôte choisi.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

Le minuteur se déclenche 30 secondes après démarrage puis une minute après la fin du contrôle précédent. Pour arrêter la planification, lancez `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

Le modèle [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) suppose une installation dans `C:\Sites\mdhaps`. Créez `C:\ProgramData\MDHAPS\monitor.json` et réglez `DISK` et `BACKUP_MARKER` pour votre site, avec `STATE` dans un dossier distinct comme `C:/ProgramData/MDHAPS/state/incidents.json`. Limitez la liste de contrôle d’accès de la configuration aux administrateurs et à `LOCAL SERVICE` (SID `S-1-5-19`, lecture). Accordez au service le droit de lire le marqueur et le droit de modifier uniquement le dossier d’état. Vérifiez les chemins avant de lancer les commandes dans PowerShell avec élévation de privilèges.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

La tâche s’exécute chaque minute et saute un passage si le contrôle précédent est toujours actif. Consultez `LastTaskResult` pour le dernier code de sortie. Arrêtez la planification avec `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## Gestion des incidents

Le tableau indique les suffixes des variables `MDHAPS_MONITOR_*`. Utilisez des entiers positifs pour les seuils.

| Contrôle                         | Condition par défaut et intervention de l’astreinte                                                                                                                                                                                                                                      |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | Vérifier DNS et certificat depuis l’extérieur. Contrôler proxy, service du thème et disponibilité des ressources `/_next/static/` de la version actuelle.                                                                                                                                |
| `admin`                          | Vérifier routage vers `/admin`, formulaire de connexion et `/admin/_next/static/`. Recompiler l’administration avec `ADMIN_BASE_PATH=/admin` si les URL des ressources pointent vers la racine.                                                                                          |
| `api`                            | Vérifier API, PostgreSQL et migration appliquée. Après un échec de mise à jour, maintenir le trafic suspendu et suivre le [plan de retour arrière](recovery.md).                                                                                                                         |
| `editorial`, `redis`             | Contrôler l’accès de l’API à Redis et à la base. Rétablir le stockage des sessions et répéter le contrôle éditorial. Vérifier l’accès public séparément.                                                                                                                                 |
| `operations`                     | Vérifier l’API, les droits de la clé et ceux de son émetteur. Pour 401/403, vérifier expiration et révocation de la clé.                                                                                                                                                                 |
| `scheduler`                      | Retard de publication ou de retrait atteignant `SCHEDULER_LAG` (120 secondes). Vérifier horloge, connexion du planificateur à la base et journaux. Contrôler les fiches en retard.                                                                                                       |
| `search`, `theme`, `meilisearch` | Recherche indisponible, file atteignant `QUEUE_LIMIT` (100 tâches) ou tâche la plus ancienne en attente depuis `QUEUE_AGE` (300 secondes). Vérifier Meilisearch, route de revalidation et journaux API, puis [examiner la file et relancer les tâches](troubleshooting.md).              |
| `webhooks`                       | Échecs définitifs dans l’heure écoulée ou `WEBHOOK_LIMIT` (100 envois, nouvelles tentatives comprises) en attente. Examiner les réponses du destinataire dans l’historique et rétablir le traitement. Coordonner les nouvelles tentatives avec le destinataire pour éviter les doublons. |
| `disk`                           | Espace libre inférieur à `DISK_MIN_PERCENT` (10 %) du volume. Vérifier croissance et rotation des fichiers, étendre le volume et conserver une sauvegarde vérifiée avant nettoyage.                                                                                                      |
| `backup`                         | Marqueur de sauvegarde externe vérifiée absent, endommagé, daté du futur ou vieux d’au moins `BACKUP_MAX_HOURS` (30 heures). Contrôler journaux de sauvegarde, heure et disponibilité du stockage, puis [répéter l’export et tester la restauration](recovery.md).                       |
| `test`, `alerts`                 | Confirmer les deux envois de test. En cas d’échec, vérifier TLS, adresse du destinataire, droit d’écriture de l’état et disponibilité du canal d’alerte.                                                                                                                                 |
