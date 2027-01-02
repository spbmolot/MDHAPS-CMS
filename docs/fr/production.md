# Installation sur serveur, mises à jour et supervision

**`2.0.0-rc.1` est une version candidate. Utilisez uniquement une copie de test isolée. Conservez le code précédent, sauvegardez les données et vérifiez le retour en arrière avant la mise à jour.**

Utilisez les installateurs de services sur un serveur isolé où MDHAPS peut gérer le site, les noms de services, les ports choisis et la configuration du proxy. Sur un poste de travail, utilisez l’[installateur local](installation.md). Planifiez une maintenance et préparez une [sauvegarde testée](recovery.md) avant toute modification d’une installation existante.

## Préparatifs

1. Préparez Ubuntu ou Debian avec `apt-get` et `systemd`, ou Windows Server avec accès administrateur. Choisissez un système proposant Python `3.12`. La compilation requiert Node.js `>=24.24.0 <25` et pnpm `8.15.0`. Les installateurs peuvent installer des paquets système. Examinez-les avant toute exécution comme administrateur.
2. Faites pointer le domaine vers cet hôte. Autorisez le trafic sur les ports `80` et `443` et vérifiez les enregistrements IPv4 et IPv6. Réservez les ports internes aux processus locaux. Si un proxy ou répartiteur de charge assure déjà la terminaison TLS, adaptez son origine et sa configuration de transfert avant d’ouvrir le trafic.
3. Préparez un Redis dédié aux sessions du navigateur. Linux installe Redis localement. Sous Windows, le serveur existant par défaut est à `127.0.0.1:6379` ou `MDHAPS_REDIS_URL`. L’option `MDHAPS_REDIS=1` sélectionne Memurai Developer exclusivement pour le développement ou les tests, selon la [FAQ du fournisseur](https://www.memurai.com/faq).
4. Choisissez SQLite pour un petit site ou préparez une base PostgreSQL vide, son propriétaire et des outils clients compatibles. Aucun installateur serveur ne crée la base PostgreSQL. Prévoyez l’espace nécessaire aux dépendances, à la compilation, aux fichiers téléversés, aux restaurations temporaires et aux sauvegardes.
5. Vérifiez la somme de contrôle de la version et extrayez le code dans un dossier distinct de la cible. Conservez cette version à disposition. Pour un dépôt privé, utilisez une copie de confiance et passez son chemin via `MDHAPS_SOURCE_DIR`. Ne placez jamais de jeton d’accès dans l’URL d’un dépôt.

## Linux avec nginx et systemd

Lancez l’installation depuis les sources. L’installateur interactif demande la destination, le domaine, les ports, les services, la base et les identifiants administrateur. La cible par défaut est `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

Pour une installation sans intervention, injectez `MDHAPS_ADMIN_PASSWORD` depuis une variable de tâche protégée. Remplacez le domaine et l’adresse d’exemple. La commande suivante demande un certificat Let's Encrypt via Certbot, active la recherche et laisse ClickHouse désactivé. Utilisez une seule méthode d’installation par site.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Exécutez ces contrôles depuis l’hôte. Si `systemd` est indisponible, le script peut avoir écrit des fichiers sans démarrer les services. Considérez cette installation comme incomplète.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server avec IIS et NSSM

Ouvrez Windows PowerShell en tant qu’administrateur dans le répertoire source. L’installateur utilise Chocolatey, IIS URL Rewrite et ARR, NSSM et éventuellement win-acme. Préparez d’abord la connexion Redis. La cible par défaut est `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

Pour une installation sans intervention, injectez `MDHAPS_ADMIN_PASSWORD` et `MDHAPS_REDIS_URL` dans un processus de provisionnement isolé. Remplacez les valeurs d’exemple avant le démarrage. Ce profil utilise un Redis existant. L’installateur Windows n’installe pas ClickHouse.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

Examinez l’état des services, la tâche de sauvegarde et les journaux d’installation.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Paramètres d’installation

| Variable                                                                           | Signification                                                                                                                                             |
| ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Nom du site et nom d’hôte sans schéma ni chemin.                                                                                                          |
| `MDHAPS_THEME` | Pour un nouveau site Studio, définissez `MDHAPS_THEME=studio`. La valeur initiale est `default`. Les exemples nécessitent une base et un dossier de configuration vides. Les mises à jour conservent le thème choisi. Le programme vérifie le thème actif de l’API et compare la version, les langues et les blocs déployés au manifeste. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Ports internes. Les valeurs initiales par défaut sont `8020`, `3011`, `3010`, `8030`. Utilisez des ports libres distincts.                                |
| `MDHAPS_DB`                                                                        | `sqlite` ou `postgresql`. Pour PostgreSQL, renseignez aussi `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` installe Meilisearch localement, `0` ignore cette étape.                                                                                              |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Linux uniquement. `1` installe ClickHouse, `0` ignore cette étape.                                                                                        |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Indiquez `1` et une adresse de contact pour l’émission automatique du certificat.                                                                         |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | Dossier externe d’archives et fichier de clé privée séparé. Voir [Restauration](recovery.md).                                                             |

Sous Linux, passez les variables supplémentaires via l’environnement de provisionnement ou ajoutez leurs noms à `sudo --preserve-env`. Fournissez les secrets uniquement depuis une étape protégée. Vérifiez le fichier `core/api/.env` généré et ses permissions sans afficher de secrets en CI. Conservez une copie des paramètres fournis uniquement par l’environnement du service.

Sur un nouveau serveur, `MDHAPS_SEARCH=0` ignore l’installation locale de Meilisearch et inscrit `SEARCH_ENABLED=false` dans `core/api/.env`. Une nouvelle installation locale désactive aussi la recherche. En l’absence de ce paramètre, la recherche reste active. Pour un fournisseur externe, définissez `SEARCH_ENABLED=true` et configurez la [recherche](search.md). Redémarrez l’API et exécutez `python scripts/reindex_search.py` depuis `core/api`.

Au démarrage local, `node start.js` lit le thème actif. Pour Studio, il définit `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` et vide `THEME_REVALIDATE_URL`. Default utilise `/api/revalidate` sur le port `3010`. Utilisez `THEME_PORT` pour changer de port. Redémarrez les applications après un changement de thème.

## Disponibilité et supervision

Remplacez l’origine d’exemple dans ces commandes. Lancez aussi la sonde publique depuis l’extérieur du réseau du site. Vérifiez certificat TLS et redirection depuis HTTP avant connexion. En production, l’accès à l’administration exige HTTPS et l’origine exacte dans `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- Vérifiez `/api/health/live` pour le processus API, `/api/health/ready` pour la disponibilité publique et `/api/health/editorial` pour la base et le stockage des sessions. Une panne Redis peut bloquer la rédaction alors que les lecteurs voient toujours les pages.
- Connectez-vous à `/admin/login`, vérifiez un téléversement et une page traduite. Contrôlez l’index si la recherche est active. Vérifiez qu’une page absente renvoie HTTP 404. Approuvez et synchronisez uniquement les [extensions](plugins.md) vérifiées.
- Utilisez `/api/health/operations` pour les files et l’état de la base. Accordez uniquement `operations:read` à la clé de supervision. Stockez la configuration de supervision hors du site et réservez l’accès au compte de supervision. Lancez `test-alert` pour tester l’envoi et planifiez `check`. Le mode `accept` crée et supprime des contenus de test publics. Utilisez un site de préproduction isolé. La recherche est vérifiée uniquement si elle est activée.

Exemple de fichier de supervision pour Linux. Sous Windows, remplacez les chemins absolus par des chemins locaux comme `C:/Sites/mdhaps`. Configurez d’abord le marqueur de sauvegarde externe. Remplacez tous les paramètres fictifs et utilisez un véritable destinataire d’alertes.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## Mettre à jour un serveur en service

1. Vérifiez l’espace libre, les versions des outils et la dernière archive restaurable. Notez le commit actuel ou le dossier de version. Suspendez les écritures et attendez la fin des sauvegardes. Testez d’abord sur une copie de préproduction. Mesurez la durée de la migration `032` sur une copie du site. Suspendez les écritures pendant la mise à jour et prévoyez assez d’espace disque pour la sauvegarde et l’index des étiquettes.
2. Extrayez la nouvelle version dans un dossier distinct et lancez la mise à jour depuis le site installé. Faites pointer `MDHAPS_SOURCE_DIR` vers le dossier contenant les nouvelles sources. La mise à jour crée par défaut une archive `before-update`. Les scripts peuvent arrêter des services, migrer la base, recompiler les applications et actualiser l’index de recherche.
3. Répétez les contrôles de disponibilité et une vraie connexion. Confirmez la reprise des sauvegardes planifiées et de la supervision. Si la mise à jour échoue, gardez le trafic suspendu et suivez la procédure de [restauration](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Pour une installation suivant Git directement, supprimez `MDHAPS_SOURCE_DIR` et utilisez le même outil avec `--ref` sous Linux ou `-Ref` sous Windows, suivi d’un tag ou commit vérifié. Sans nouveau chemin, une copie locale réutilise son chemin source enregistré. Définissez `MDHAPS_SITE_URL` pour modifier l’URL publique utilisée par les contrôles de mise à jour.

Pour l’API autonome, construisez l’image à la racine du projet. L’exemple utilise Python 3.12. Prévoyez des volumes persistants pour les données, la configuration, les fichiers envoyés et les sauvegardes. Transmettez les paramètres de connexion et les deux clés secrètes par l’environnement. Le service Linux fourni en exemple lance `core/api/start.sh` avec `ENVIRONMENT=production`. Après redémarrage, vérifiez `GET /api/health/ready`. Si la base est inaccessible, le code attendu est HTTP 503.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```
