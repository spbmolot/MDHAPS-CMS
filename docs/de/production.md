# Serverinstallation, Updates und Überwachung

**`2.0.0-rc.1` wurde noch nicht veröffentlicht. Verwenden Sie ausschließlich eine isolierte Testkopie. Bewahren Sie den bisherigen Code auf, sichern Sie die Daten und testen Sie die Rückkehr zur alten Version vor dem Update.**

Verwenden Sie die Dienstinstaller auf einem isolierten Server, auf dem MDHAPS Website, Dienstnamen, ausgewählte Ports und Proxy-Konfiguration verwalten darf. Für Arbeitsplätze verwenden Sie den [lokalen Installer](installation.md). Planen Sie vor Änderungen ein Wartungsfenster und bereiten Sie eine [getestete Sicherung](recovery.md) vor.

## Vorbereitungen

1. Bereiten Sie Ubuntu oder Debian mit `apt-get` und `systemd` oder Windows Server mit Administratorzugriff vor. Wählen Sie ein System mit Python `3.12`. Für den Build benötigen Sie Node.js `>=24.24.0 <25` und pnpm `8.15.0`. Prüfen Sie die Installer vor Ausführung als Administrator, da sie Systempakete installieren können.
2. Richten Sie die Domain auf diesen Host. Erlauben Sie Verkehr auf Ports `80` und `443` und prüfen Sie IPv4- und IPv6-Einträge. Reservieren Sie interne Ports für lokale Prozesse. Terminiert bereits ein Proxy oder Lastverteiler TLS, passen Sie dessen Origin- und Weiterleitungskonfiguration vor der Freigabe an.
3. Bereiten Sie ein eigenes Redis für Browsersitzungen vor. Linux installiert Redis lokal. Windows nutzt standardmäßig einen vorhandenen Server unter `127.0.0.1:6379` oder `MDHAPS_REDIS_URL`. Die Option `MDHAPS_REDIS=1` wählt Memurai Developer nur für Entwicklung oder Tests, siehe [Hersteller-FAQ](https://www.memurai.com/faq).
4. Wählen Sie für kleine Websites SQLite oder bereiten Sie eine leere PostgreSQL-Datenbank, ihren Eigentümer und kompatible Clientwerkzeuge vor. Kein Serverinstaller stellt eine PostgreSQL-Datenbank bereit. Planen Sie Platz für Abhängigkeiten, Build, Uploads, temporäre Wiederherstellungen und Sicherungen ein.
5. Prüfen Sie die Release-Prüfsumme und entpacken Sie den Code getrennt vom Ziel. Halten Sie dieses Release verfügbar. Verwenden Sie für private Repositorys eine vertrauenswürdige Arbeitskopie und übergeben Sie ihren Pfad über `MDHAPS_SOURCE_DIR`. Schreiben Sie nie Zugriffstokens in Repository-URLs.

## Linux mit nginx und systemd

Starten Sie im Quellverzeichnis. Der interaktive Installer fragt nach Ziel, Domain, Ports, Diensten, Datenbank und Administratorzugang. Standardziel ist `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

Für unbeaufsichtigte Installationen übergeben Sie `MDHAPS_ADMIN_PASSWORD` über eine geschützte Jobvariable. Ersetzen Sie Domain und Adresse im Beispiel. Der folgende Befehl beantragt über Certbot ein Zertifikat von Let's Encrypt, aktiviert die Suche und lässt ClickHouse deaktiviert. Verwenden Sie je Website nur eine Installationsmethode.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Führen Sie diese Prüfungen auf dem Host aus. Fehlt `systemd`, hat das Skript möglicherweise Dateien geschrieben, ohne Dienste zu starten. Die Installation ist dann unvollständig.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server mit IIS und NSSM

Öffnen Sie Windows PowerShell als Administrator im Quellverzeichnis. Der Installer nutzt Chocolatey, IIS URL Rewrite und ARR, NSSM sowie optional win-acme. Bereiten Sie zuerst die Redis-Verbindung vor. Standardziel ist `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

Für unbeaufsichtigte Installationen übergeben Sie `MDHAPS_ADMIN_PASSWORD` und `MDHAPS_REDIS_URL` an einen isolierten Bereitstellungsprozess. Ersetzen Sie die Beispielwerte vor dem Start. Dieses Profil nutzt ein bestehendes Redis. Der Windows-Installer installiert kein ClickHouse.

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

Prüfen Sie Dienststatus, Sicherungsaufgabe und Installationsprotokolle.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Installationsparameter

| Variable                                                                           | Bedeutung                                                                                                                                                      |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Websitename und Hostname ohne Schema oder Pfad.                                                                                                                |
| `MDHAPS_THEME` | Setzen Sie für eine neue Studio-Website `MDHAPS_THEME=studio`. Die Voreinstellung ist `default`. Für die Beispieldaten müssen Datenbank und Konfigurationsverzeichnis leer sein. Updates behalten das gewählte Theme bei. Die Installation prüft das aktive Theme der API und gleicht Version, Sprachen und Blöcke des laufenden Builds mit dem Manifest ab. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Interne Ports. Vorgaben beginnen bei `8020`, `3011`, `3010`, `8030`. Wählen Sie unterschiedliche freie Ports.                                                  |
| `MDHAPS_DB`                                                                        | `sqlite` oder `postgresql`. Setzen Sie für PostgreSQL zusätzlich `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` installiert Meilisearch lokal, `0` überspringt die Installation.                                                                                           |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Nur Linux. `1` installiert ClickHouse, `0` überspringt die Installation.                                                                                       |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Setzen Sie `1` und eine Kontaktadresse zur automatischen Zertifikatsausstellung.                                                                               |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | Externes Archivverzeichnis und separate private Schlüsseldatei. Siehe [Wiederherstellung](recovery.md).                                                        |

Unter Linux übergeben Sie weitere Variablen über die Bereitstellungsumgebung oder ergänzen deren Namen in `sudo --preserve-env`. Übergeben Sie Geheimnisse nur in einem geschützten Jobschritt. Prüfen Sie die erzeugte `core/api/.env` und Dateirechte, ohne Geheimnisse in CI auszugeben. Sichern Sie auch Einstellungen, die nur die Dienstumgebung bereitstellt.

Bei einer neuen Serverinstallation überspringt `MDHAPS_SEARCH=0` die lokale Installation von Meilisearch und schreibt `SEARCH_ENABLED=false` in `core/api/.env`. Auch bei einer neuen lokalen Installation ist die Suche deaktiviert. Fehlt die Einstellung, bleibt die Suche aktiv. Für einen externen Dienst setzen Sie `SEARCH_ENABLED=true` und konfigurieren die [Suche](search.md). Starten Sie die API neu und führen Sie in `core/api` den Befehl `python scripts/reindex_search.py` aus.

Beim lokalen Start liest `node start.js` das aktive Theme. Für Studio setzt es `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` und leert `THEME_REVALIDATE_URL`. Default nutzt `/api/revalidate` auf Port `3010`. Mit `THEME_PORT` ändern Sie den Port. Starten Sie die Anwendungen nach einem Themewechsel neu.

## Bereitschaft und Überwachung

Ersetzen Sie die Beispiel-Origin in diesen Befehlen. Prüfen Sie die öffentliche Erreichbarkeit auch von außerhalb des Websitenetzes. Prüfen Sie TLS-Zertifikat und HTTP-Weiterleitung vor der Anmeldung. Die Admin-Anmeldung in Produktion benötigt HTTPS und die exakte Origin in `ADMIN_ORIGINS`.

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

- Prüfen Sie `/api/health/live` für den API-Prozess, `/api/health/ready` für öffentliche Bereitschaft und `/api/health/editorial` für Datenbank und Sitzungsspeicher. Ein Redis-Ausfall kann die Redaktion blockieren, während Leser weiter Seiten sehen.
- Melden Sie sich unter `/admin/login` an und prüfen Sie einen Upload und eine übersetzte Seite. Prüfen Sie bei aktiver Suche den Index. Fehlende Seiten müssen HTTP 404 liefern. Genehmigen und synchronisieren Sie nur geprüfte [Plugins](plugins.md).
- Verwenden Sie `/api/health/operations` für Warteschlangen und Datenbankzustand. Gewähren Sie einem Überwachungsschlüssel nur `operations:read`. Speichern Sie die Überwachungskonfiguration außerhalb der Website mit Zugriff nur für das Überwachungskonto. Testen Sie die Zustellung mit `test-alert` und planen Sie `check` regelmäßig ein. Der Modus `accept` erstellt und löscht öffentliche Testinhalte. Verwenden Sie dafür eine isolierte Staging-Website. Die Suche wird nur geprüft, wenn sie aktiv ist.

Beispiel einer Überwachungsdatei für Linux. Ersetzen Sie unter Windows absolute Pfade durch lokale Pfade wie `C:/Sites/mdhaps`. Richten Sie zuerst die Markierung für externe Sicherungen ein. Ersetzen Sie alle Platzhalter und verwenden Sie einen echten Alarmempfänger.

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

## Laufenden Server aktualisieren

1. Prüfen Sie freien Speicher, Werkzeugversionen und das letzte wiederherstellbare Archiv. Notieren Sie den aktuellen Commit oder das Release-Verzeichnis. Pausieren Sie Schreibzugriffe und warten Sie laufende Sicherungen ab. Testen Sie zuerst auf einer Staging-Kopie. Messen Sie die Dauer der Migration `032` an einer Kopie der Website. Halten Sie während des Updates die Schreibzugriffe an und reservieren Sie Speicherplatz für die Sicherung und den Schlagwortindex.
2. Entpacken Sie das neue Release in ein separates Verzeichnis und starten Sie das Update von der installierten Website aus. Setzen Sie `MDHAPS_SOURCE_DIR` auf das Verzeichnis mit dem neuen Quellbaum. Standardmäßig entsteht ein Archiv `before-update`. Die Skripte können Dienste stoppen, die Datenbank migrieren, Anwendungen neu bauen und den Suchindex aktualisieren.
3. Wiederholen Sie die Bereitschaftsprüfungen und eine echte Anmeldung. Prüfen Sie, ob geplante Sicherungen und Überwachung wieder laufen. Lassen Sie bei Fehlschlag den Verkehr gesperrt und folgen Sie der [Wiederherstellung](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Bei direkter Git-Anbindung entfernen Sie `MDHAPS_SOURCE_DIR` und verwenden denselben Updater mit `--ref` unter Linux oder `-Ref` unter Windows, gefolgt von einem geprüften Tag oder Commit. Eine lokale Kopie verwendet ohne neue Pfadangabe ihren gespeicherten Quellpfad. Die öffentliche URL für Updateprüfungen ändern Sie mit `MDHAPS_SITE_URL`.

Erstellen Sie das separate API-Image im Projektstamm. Das Beispiel nutzt Python 3.12. Verwenden Sie dauerhafte Volumes für Daten, Konfiguration, Uploads und Sicherungen. Übergeben Sie Verbindungsdaten und beide geheimen Schlüssel als Umgebungsvariablen. Der Linux-Beispieldienst startet `core/api/start.sh` mit `ENVIRONMENT=production`. Prüfen Sie nach dem Neustart `GET /api/health/ready`. Ist die Datenbank nicht erreichbar, wird HTTP 503 erwartet.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```
