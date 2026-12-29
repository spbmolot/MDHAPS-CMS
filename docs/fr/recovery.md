# Sauvegarde, restauration et retour arrière

Une sauvegarde du site inclut la base, les fichiers téléversés avec variantes WebP, la configuration, les extensions locales avec `approved.json` et une copie de `core/api/.env` nommée `api.env` si le fichier existe. Gardez-la confidentielle. Conservez séparément la version des sources ou le commit Git exact, les paramètres de services, les certificats et les secrets fournis hors fichier. Prévoyez une restauration distincte de Redis, ClickHouse et du stockage externe. L’index de recherche est reconstruit à partir des contenus.

## Créer et vérifier une archive

Utilisez le compte de sauvegarde. Les commandes partent des emplacements par défaut des installateurs de services. Pour une copie de développement, exécutez-les depuis `core/api` avec l’interpréteur de `.venv` à la racine. Pour un instantané de migration cohérent, suspendez les écritures, y compris l’API, les tâches de fond et l’hôte des extensions. Une sauvegarde planifiée en service peut capturer fichiers et lignes de base à des instants légèrement différents.

Remplacez le chemin d’exemple par le nom exact de l’archive du journal de création. `verify` lit l’archive sans remplacer les données du site. `--match-release` exige des fichiers d’API et de migration correspondants. Utilisez au besoin `--expected-revision` avec la révision consignée pour cette archive précise.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- `--keep` s’applique séparément à chaque étiquette. La tâche nocturne conserve 14 archives sans étiquette. Les mises à jour gardent 10 copies `before-update`. `--keep 0` désactive la purge pour cette commande. Surveillez l’espace occupé par les copies `pre-restore` et les instantanés des versions.
- Vérifiez `mdhaps-backup.timer` sous Linux et la tâche planifiée `MDHAPS backup` sous Windows. Contrôlez la dernière exécution et l’espace disponible. Une planification seule ne prouve pas la réussite d’une sauvegarde.
- Pour un emplacement personnalisé des extensions, spécifiez `--plugins-dir` avant la sous-commande et utilisez le même réglage pour la planification, la création et la restauration. L’ancien format 1 laisse les fichiers des extensions locales intacts. Conservez-en une copie séparée.

## Stockage externe

1. Montez une destination distincte pour ce site. Vérifiez que le service de sauvegarde accède au volume prévu. Créez alors seulement le marqueur vide `.mdhaps-offsite` dans le dossier monté. Il permet de détecter un montage absent.
2. Préparez un dossier privé de clés hors de l’installation, des dossiers de données et des deux emplacements de sauvegarde. Exécutez `keygen` une fois. Conservez une copie protégée indépendante de la clé et gardez les anciennes clés tant que les archives correspondantes restent utiles.
3. Ajoutez les deux chemins absolus à `core/api/.env`. Sous Windows, choisissez un chemin accessible à la tâche planifiée, éventuellement UNC. Si les deux valeurs sont vides, les sauvegardes restent locales. Une clé ou un marqueur absent ou une configuration incomplète fait échouer la sauvegarde.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

Renouvelez la création. Vérifiez le fichier chiffré `.tar.gz.enc` sur le stockage externe et examinez `config/.last-offsite-backup.json`. Le fichier local `.tar.gz` reste sensible. Testez la restauration depuis la copie externe avec la clé conservée séparément. Un point de montage local seul ne garantit pas qu’une autre machine détienne une copie.

## Restaurer vers une cible distincte

1. Utilisez des sources de confiance correspondant à l’archive, un environnement Python préparé, des dossiers de données vides et le même moteur de base. Préservez le site et la base d’origine. Pour PostgreSQL, préparez une base vide distincte avec `pg_dump`, `pg_restore` et `psql` disponibles. N’exécutez pas `init_db.py` avant restauration. Réservez de l’espace temporaire pour l’archive extraite et les copies des dossiers de données.
2. Gardez la cible hors ligne. Arrêtez l’API et l’hôte des extensions, désactivez écritures planifiées, notifications sortantes et intégrations. Configurez des instances Redis et de recherche distinctes pour le test. Ne connectez jamais l’installation de test à une base de production.
3. Vérifiez l’archive sur la cible. Pour les archives chiffrées, fournissez la bonne clé via `MDHAPS_BACKUP_KEY_FILE`. Si vous avez besoin des paramètres archivés, utilisez `verify --extract-env` avec un nouveau fichier privé hors du site. Vérifiez et adaptez identifiants, chemins et URL avant d’écrire `core/api/.env` sur la cible. La restauration préserve ce fichier.
4. Les commandes suivantes remplacent la base cible et les dossiers de données gérés. Vérifiez d’abord les chemins et l’archive. Gardez la sauvegarde automatique de précaution activée. Si le schéma PostgreSQL diffère de la révision archivée, restaurez dans une base vide. Si l’archive provient d’une autre version, préparez d’abord les sources correspondantes.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## Annuler une mise à jour échouée

Maintenez le trafic suspendu. Arrêtez toutes les écritures et attendez la fin des sauvegardes. Sur le serveur concerné, utilisez l’archive `before-update` vérifiée et l’instantané précédent des sources indiqué dans le journal de mise à jour. Ces exemples supposent une installation depuis des sources locales, une archive explicitement choisie et contrôlée, des paramètres cibles corrects et une sauvegarde supplémentaire vérifiée. Pour PostgreSQL, choisissez une base vide distincte avant de restaurer entre versions de schéma. Le code actuel peut différer de la version précédente. Vérifiez séparément avec le code correspondant avant toute opération sur place.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

Une installation Git utilise un commit précédent au lieu d’un dossier de version. Ignorez alors les contrôles du répertoire source ci-dessus. Une fois les données correspondantes restaurées, supprimez `MDHAPS_SOURCE_DIR` et lancez l’outil de mise à jour installé avec `--ref COMMIT --no-backup` ou `-Ref COMMIT -NoBackup`. Remplacez `COMMIT` par l’identifiant relevé. Ces options sautent la sauvegarde de l’outil. Utilisez-les uniquement avec une copie de restauration vérifiée.

## Confirmer la restauration

Contrôlez l’accès des services aux dossiers de données et protégez les secrets de configuration. Vérifiez la [disponibilité du serveur](production.md), la connexion administrateur, les publications traduites, les URL des médias, les approbations des extensions, la recherche et la prochaine sauvegarde. Si la recherche est active et que l’outil de mise à jour n’a pas reconstruit l’index, exécutez `python scripts/reindex_search.py` depuis `core/api` dans l’environnement cible. Comparez les données à la dernière publication connue. Notez l’heure de l’instantané et la durée de restauration avant de rétablir le trafic.

## Vérification des originaux

À la création, à la vérification et à la restauration de l’archive, le système compare les fichiers aux entrées de la médiathèque dans l’instantané SQLite ou PostgreSQL. Il vérifie leur présence, leur taille et, si elle a été enregistrée, leur empreinte `SHA-256`. Tout écart entraîne le rejet de la sauvegarde avant la rotation. Suspendez les écritures, relancez la sauvegarde et testez la restauration séparément.

Pour une première restauration SQLite, le répertoire par défaut des extensions peut contenir le fichier `plugins/README.md` intact et des fichiers `.gitkeep` vides. En présence d’autres données, conservez les originaux et choisissez des répertoires de destination vides.
