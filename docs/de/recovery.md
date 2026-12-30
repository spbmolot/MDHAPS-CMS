# Sicherung, Wiederherstellung und Rollback

Eine Websitesicherung enthält Datenbank, Uploads einschließlich WebP-Varianten, Konfiguration, lokale Plugins mit `approved.json` und, sofern vorhanden, eine Kopie von `core/api/.env` namens `api.env`. Halten Sie die Sicherung vertraulich. Sichern Sie Quellrelease oder exakten Git-Commit, Diensteinstellungen, Zertifikate und außerhalb der Datei bereitgestellte Geheimnisse separat. Planen Sie die Wiederherstellung von Redis, ClickHouse und externem Speicher getrennt. Der Suchindex wird aus Inhalten neu aufgebaut.

## Archiv erstellen und prüfen

Arbeiten Sie als Sicherungsverantwortlicher. Die Befehle verwenden die Standardpfade der Dienstinstaller. Bei Entwicklungsarbeitskopien führen Sie sie in `core/api` mit dem Interpreter aus `.venv` im Projektstamm aus. Pausieren Sie für einen konsistenten Migrationsstand alle Schreibvorgänge einschließlich API, Hintergrundaufgaben und Plugin-Host. Eine planmäßige Sicherung im Betrieb kann Dateien und Datenbankzeilen zu leicht unterschiedlichen Zeitpunkten erfassen.

Ersetzen Sie den Beispielpfad durch den exakten Archivnamen aus dem Erstellungsprotokoll. `verify` liest das Archiv, ohne Websitedaten zu ersetzen. `--match-release` verlangt passende API- und Migrationsdateien. Nutzen Sie bei Bedarf `--expected-revision` mit der eigens für dieses Archiv dokumentierten Revision.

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

- `--keep` gilt je Kennzeichnung getrennt. Die Nachtaufgabe behält 14 unmarkierte Archive. Updates behalten 10 Kopien mit `before-update`. `--keep 0` deaktiviert die Bereinigung für diesen Befehl. Überwachen Sie den Platzbedarf von `pre-restore`-Kopien und Release-Schnappschüssen.
- Prüfen Sie unter Linux `mdhaps-backup.timer` und unter Windows die geplante Aufgabe `MDHAPS backup`. Kontrollieren Sie letzten Lauf und freien Speicher. Der Zeitplan allein belegt keine erfolgreiche Sicherung.
- Geben Sie bei abweichendem Plugin-Pfad `--plugins-dir` vor dem Unterbefehl an und nutzen Sie diese Angabe einheitlich in Zeitplan, Erstellung und Wiederherstellung. Das alte Format 1 lässt lokale Plugin-Dateien unverändert. Sichern Sie diese separat.

## Externer Speicher

1. Binden Sie für diese Website ein eigenes Ziel ein. Prüfen Sie, ob der Sicherungsdienst auf das vorgesehene Volume zugreifen kann. Erstellen Sie erst dann die leere Markierungsdatei `.mdhaps-offsite` im eingebundenen Verzeichnis. Damit lässt sich ein fehlender Einhängepunkt erkennen.
2. Erstellen Sie ein privates Schlüsselverzeichnis außerhalb von Installation, Datenordnern und beiden Sicherungszielen. Führen Sie `keygen` einmal aus. Bewahren Sie eine unabhängige geschützte Schlüsselkopie auf und behalten Sie alte Schlüssel, solange zugehörige Archive benötigt werden.
3. Tragen Sie beide absoluten Pfade in `core/api/.env` ein. Wählen Sie unter Windows einen für die geplante Aufgabe zugänglichen Pfad, bei Bedarf einen UNC-Pfad. Bleiben beide Werte leer, bleiben Sicherungen lokal. Fehlen Schlüssel oder Markierung oder ist die Konfiguration unvollständig, schlägt die Sicherung fehl.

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

Erstellen Sie erneut eine Sicherung. Prüfen Sie die verschlüsselte Datei `.tar.gz.enc` im externen Speicher sowie `config/.last-offsite-backup.json`. Das lokale `.tar.gz` bleibt schutzbedürftig. Testen Sie die Wiederherstellung aus der externen Kopie mit separat gespeichertem Schlüssel. Ein lokaler Einhängepunkt allein belegt keine Kopie auf einem anderen Rechner.

## Auf separatem Ziel wiederherstellen

1. Verwenden Sie zum Archiv passenden vertrauenswürdigen Quellcode, eine vorbereitete Python-Umgebung, leere Datenverzeichnisse und dasselbe Datenbanksystem. Lassen Sie ursprüngliche Website und Datenbank unangetastet. Bereiten Sie für PostgreSQL eine separate leere Datenbank mit verfügbarem `pg_dump`, `pg_restore` und `psql` vor. Führen Sie vor der Wiederherstellung kein `init_db.py` aus. Planen Sie temporären Speicher für entpacktes Archiv und Kopien der Datenordner ein.
2. Halten Sie das Ziel offline. Stoppen Sie API und Plugin-Host, deaktivieren Sie geplante Schreibvorgänge, ausgehende Benachrichtigungen und Integrationen. Richten Sie für den Test separate Redis- und Suchinstanzen ein. Verbinden Sie die Testinstallation nie mit einer produktiven Datenbank.
3. Prüfen Sie das Archiv auf dem Ziel. Geben Sie bei verschlüsselten Archiven den passenden Schlüssel über `MDHAPS_BACKUP_KEY_FILE` an. Benötigen Sie archivierte Einstellungen, verwenden Sie `verify --extract-env` mit einer neuen privaten Datei außerhalb der Website. Prüfen Sie Zugangsdaten, Pfade und URLs und passen Sie sie an, bevor Sie auf dem Ziel `core/api/.env` schreiben. Die Wiederherstellung erhält diese Datei.
4. Die folgenden Befehle ersetzen die Zieldatenbank und verwaltete Datenordner. Prüfen Sie zuerst Pfade und Archiv. Lassen Sie die automatische Vorsicherung aktiviert. Weicht ein PostgreSQL-Schema von der archivierten Revision ab, stellen Sie in einer leeren Datenbank wieder her. Bei Archiven anderer Releases bereiten Sie zuerst passenden Quellcode vor.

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

## Fehlgeschlagenes Update zurücknehmen

Halten Sie den Verkehr gesperrt. Stoppen Sie alle Schreibprozesse und warten Sie auf Sicherungsaufgaben. Verwenden Sie auf dem betroffenen Server das geprüfte Archiv `before-update` und den im Updateprotokoll angegebenen früheren Quellstand. Die Beispiele setzen eine lokale Quellinstallation, ein ausdrücklich ausgewähltes geprüftes Archiv, korrekte Zieleinstellungen und eine weitere geprüfte Sicherung voraus. Wählen Sie bei PostgreSQL vor Wiederherstellung über Schemaversionen hinweg eine separate leere Datenbank. Der aktuelle Code kann vom vorherigen Release abweichen. Prüfen Sie vor der Wiederherstellung am selben Ort separat mit dem passenden Code.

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

Eine Git-Installation verwendet einen früheren Commit anstelle eines Release-Verzeichnisses. Überspringen Sie in diesem Fall die obigen Quellverzeichnisprüfungen. Entfernen Sie nach Wiederherstellung der passenden Daten `MDHAPS_SOURCE_DIR` und starten Sie den installierten Updater mit `--ref COMMIT --no-backup` oder `-Ref COMMIT -NoBackup`. Ersetzen Sie `COMMIT` durch die aufgezeichnete Kennung. Beide Optionen überspringen die Sicherung des Updaters. Verwenden Sie sie nur mit einer geprüften Wiederherstellungskopie.

## Wiederherstellung bestätigen

Prüfen Sie den Dienstzugriff auf Datenverzeichnisse und schützen Sie Konfigurationsgeheimnisse. Prüfen Sie [Serverbereitschaft](production.md), Administratoranmeldung, übersetzte Veröffentlichungen, Medien-URLs, Plugin-Freigaben, Suche und nächste Sicherung. Ist die Suche aktiv und wurde vom Updater nicht neu aufgebaut, führen Sie `python scripts/reindex_search.py` in `core/api` mit der Zielumgebung aus. Vergleichen Sie die Daten mit der letzten bekannten Veröffentlichung. Protokollieren Sie Sicherungszeitpunkt und Wiederherstellungsdauer vor erneuter Verkehrsfreigabe.

## Originaldateien prüfen

Beim Erstellen, Prüfen und Wiederherstellen eines Archivs werden die Originale mit den Medieneinträgen im SQLite- oder PostgreSQL-Abbild abgeglichen. Geprüft werden Existenz, Größe und, falls gespeichert, die `SHA-256`-Prüfsumme. Bei Abweichungen wird die neue Sicherung vor der Rotation abgelehnt. Stoppen Sie Schreibzugriffe, sichern Sie erneut und testen Sie die Wiederherstellung separat.

Bei der ersten SQLite-Wiederherstellung dürfen die unveränderte Datei `plugins/README.md` und leere `.gitkeep`-Dateien im Standardverzeichnis für Plugins bleiben. Sind weitere Daten vorhanden, wählen Sie leere Zielverzeichnisse und bewahren die Originale auf.
