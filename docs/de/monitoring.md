# Release-Prüfungen und Bereitschaftsdienst

Führen Sie `deploy/operations/monitor.py` mit Python 3.11+ und `httpx` aus der API-Umgebung aus. Prüfen Sie die öffentliche HTTPS-Adresse von einem separaten Rechner außerhalb des Websitenetzes. Jeder Modus prüft Zertifikat und Hostnamen. Geben Sie bei interner Zertifizierungsstelle `--ca-file /path/to/ca.pem` an. Diese Datei muss auch den Alarmempfänger abdecken. Die explizite Option `--allow-loopback-http` dient lokalen Tests unter `127.0.0.1`, `::1` oder `localhost`.

## PostgreSQL-Verbindungspool

`GET /api/health/operations` enthält `database_pool`. Rufen Sie mit `GET /api/health/operations/pool` und dem Recht `operations:read` nur diesen Abschnitt ab, ohne Netzwerktests für Suche oder Cache. SQLite liefert `null`. Fragen Sie Prozesse direkt ab oder gruppieren Sie Ergebnisse nach Instanz und PID. Auch die Prüfungen greifen zur Autorisierung auf die Datenbank zu. Bei erschöpftem Pool prüfen Sie zusätzlich die Anzahl der HTTP-503-Antworten und Protokolleinträge mit `Database pool timeout`.

- `size` ist die reguläre Verbindungszahl. `in_use` und `peak_in_use` schließen zusätzliche Verbindungen ein. `waiting` zeigt die aktuell wartenden Clients. `timeouts` zählt Zeitüberschreitungen fortlaufend.
- `acquire` misst den gesamten Versuch, eine Verbindung zu erhalten, einschließlich Öffnen und Prüfen der Datenbankverfügbarkeit. `wait` misst nur blockierende Wartezeiten bei vollem Pool einschließlich Abbrüchen und Zeitüberschreitungen. Jeder Abschnitt enthält `total_ms`, `max_ms` und unter `counts` die Anzahl je Intervall. Die Obergrenzen in `bounds_ms` sind eingeschlossen. Das letzte Intervall zählt Werte oberhalb der letzten Grenze.
- Zähler gehören zu einem Prozess. Bilden Sie die Differenz zweier Messstände desselben Prozesses und addieren Sie dann die entsprechenden Intervalle prozessübergreifend. So berechnete Perzentile sind Obergrenzen. Beginnen Sie nach einem Neustart eine neue Messreihe. Siehe [Aggregationstests der Lasttestumgebung](../../tests/load/test_metrics.py).

Das Verbindungslimit ergibt sich aus `processes × (DB_POOL_SIZE + DB_POOL_MAX_OVERFLOW)`. Vorgabe sind 10 + 20 je Prozess. Halten Sie PostgreSQL-Kapazität für Migrationen, Sicherungen, Überwachung und den Parallelbetrieb zweier Releases beim Wechsel frei. Nach Ablauf von `DB_POOL_TIMEOUT_SECONDS` (standardmäßig 30 Sekunden) liefert die API 503 mit `Retry-After: 1`. Prüfen Sie vor erneutem Schreiben die aktuelle Eintragsversion.

## Abnahmeprüfungen

Starten Sie im Release-Stammverzeichnis. Bei Erfolg steht in der JSON-Antwort `status` auf `ok`. Innerhalb von `checks` bedeutet `null` Erfolg. Jeder Fehler führt zu einem von null verschiedenen Exitcode.

```sh
python deploy/operations/monitor.py public --url https://cms.example.org
python deploy/operations/monitor.py accept --url https://stage.example.org
python deploy/operations/monitor.py peak --url https://stage.example.org --rps 5 --seconds 20 --concurrency 4 --p95-ms 1000
```

- `public` prüft Startseite, Zugang über `/admin`, Formular unter `/admin/login`, lokale Skripte und Stylesheets beider Next.js-Builds sowie HTTP-Status und Abhängigkeiten unter `/api/health/ready` und `/api/health/editorial`. Alle Anfragen nutzen GET. Prüfen Sie die JavaScript-Ausführung zusätzlich im Browser mit Playwright.
- Nach erfolgreicher Prüfung mit `public` meldet sich `accept` per Cookie-Sitzung an, prüft den Benutzer vor und nach Sitzungserneuerung, veröffentlicht einen eindeutigen `post`, liest ihn anonym über API und `/blog/{slug}` und wartet bei aktiver Suche auf den genauen Slug in den Ergebnissen. Der Test löscht den Eintrag, prüft HTTP 404 über die API und meldet sich ab. `MDHAPS_MONITOR_SEARCH_TIMEOUT` bestimmt das Zeitlimit der Suche in Sekunden, standardmäßig 30. Nutzen Sie eine isolierte Umgebung mit Standard-Theme und Webhook-Testempfängern. Die Veröffentlichung ist für Leser sichtbar, löst Plugins aus und hinterlässt Prüfprotokolleinträge. Übergeben Sie `MDHAPS_MONITOR_EMAIL` und `MDHAPS_MONITOR_PASSWORD` eines eigenen Redaktionskontos nur für diesen Lauf als Prozessgeheimnisse. Bei `verify cleanup of probe-…` prüfen Sie den angegebenen Slug manuell.
- Führen Sie `peak` separat in einer freigegebenen Testumgebung aus. Verwenden Sie erwartete Gesamtrate und p95-Grenze der Website. Der Befehl sendet abwechselnd GET-Anfragen an Startseite, Anmeldeformular, `/api/content/post?limit=1` und `/api/health/live`. Die Bereiche sind 1–100 Anfragen pro Sekunde, 1–20 gleichzeitige Anfragen und 1–120 Sekunden. Der Bericht enthält tatsächlichen Durchsatz sowie p50, p95 und p99 in Millisekunden. Ein wegen ausgelastetem Client verpasster Termin, eine leere Antwort, ein HTTP-Status ungleich 200, Netzwerkfehler oder p95 über dem Grenzwert lassen die Prüfung scheitern. Das Beispiel ist ein Kontrolllauf. Dimensionieren Sie die Installation anhand echter Verkehrsdaten und eines Dauertests.

## Regelmäßige Überwachung

Die unter `MDHAPS_MONITOR_OWNER` benannte Bereitschaftskraft übernimmt die Erstreaktion. Konfigurieren Sie vor Alarmaktivierung den HTTPS-Empfänger mit funktionierendem Bereitschaftskanal. Die Bereitschaft bestätigt die Zustellung, informiert die Redaktion über Veröffentlichungseinschränkungen und eskaliert an die Dienstverantwortlichen. Vereinbaren Sie Eskalationszeiten und überwachen Sie verpasste Prüfungen unabhängig von der Website.

Speichern Sie die Konfiguration außerhalb von Repository und Release-Verzeichnissen mit Leserecht nur für das Überwachungskonto. Es folgt ein Beispiel für `/etc/mdhaps/monitor.json`. Nutzen Sie unter Windows absolute Pfade mit Schrägstrichen wie `D:/Sites/mdhaps/config/.last-offsite-backup.json`. Umgebungsvariablen überschreiben gleichnamige JSON-Felder. Die Argumente `--url`, `--ca-file` und `--config` haben Vorrang.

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

Erstellen Sie einen Schlüssel ausschließlich mit `operations:read`. Die Überwachung sendet ihn im Header `X-API-Key` nur für `GET /api/health/operations`. Routineprüfungen benötigen weder Redaktionspasswort noch Zugriff auf Sicherungsinhalte. `DISK` und `BACKUP_MARKER` beziehen sich auf das Dateisystem des Überwachungsrechners. Starten Sie `check` auf dem Websiteserver oder binden Sie Datenvolume und Markierungsdatei schreibgeschützt ein. Führen Sie `public` auf einem unabhängigen externen Host aus und lösen Sie Alarme anhand des Exitcodes aus. Lokale Prüfungen können externe Routingfehler übersehen.

```sh
export MDHAPS_MONITOR_CONFIG=/etc/mdhaps/monitor.json
python deploy/operations/monitor.py test-alert
python deploy/operations/monitor.py check
```

`test-alert` sendet zwei **echte** POST-Anfragen an den konfigurierten Empfänger mit `test: true` und den Zuständen `firing` und `resolved`. Prüfen Sie, ob die Bereitschaft sowohl die Störungsmeldung als auch die Entwarnung sieht. Für Tests ohne externen Versand starten Sie `python -m pytest tests/test_operations_monitor.py` in `core/api`. Dabei werden ein lokaler HTTPS-Empfänger mit temporärem Zertifikat verwendet sowie Zustellfehler und Wiederholung geprüft.

Planen Sie `check --config /etc/mdhaps/monitor.json` minütlich ohne überlappende Läufe ein. Verwenden Sie je Website eine eigene Zustandsdatei. Bei erstem Fehler und Wiederherstellung erhält der Empfänger JSON mit `site`, `owner`, `check`, `status`, `detail`, `runbook`, `timestamp` und `test`. HTTP 2xx bestätigt die Zustellung. Bestätigte Übergänge werden atomar gespeichert. Antwortet der Empfänger nicht und besteht der Zustand fort, wiederholt die nächste Prüfung die Zustellung. Bei fehlendem Zugriff auf Betriebsmetriken bleiben bestehende Störungen zu diesen Metriken offen.

## Zeitplanung einrichten

Betreiber können auf einem vertrauenswürdigen Rechner die Zeitplanung aktivieren. Beide Beispiele starten nur `check`, lesen mit `--config-only` eine private Konfigurationsdatei und ignorieren abweichende Umgebungswerte. Tragen Sie tatsächliche Pfade zu Interpreter, Skript und Konfiguration ein. Hinterlegen Sie Passwörter oder Schlüssel nie in Aufgabenbeschreibungen, Unit-Dateien oder Befehlszeilen. Füllen Sie eine **Kopie** des [JSON-Beispiels](../../deploy/operations/monitor.example.json) aus. Prüfen Sie vor Aktivierung des Zeitplans `test-alert` und `check`.

### Linux

Erstellen Sie ein eigenes Systemkonto und die gleichnamige Gruppe `mdhaps-monitor` ohne interaktive Anmeldung. Setzen Sie den Eigentümer von `/etc/mdhaps/monitor.json` auf `root:mdhaps-monitor` und die Rechte auf `0640`. Erlauben Sie der Gruppe das Durchqueren der Verzeichnisse. Prüfen Sie, ob der Dienst die Markierung der externen Sicherung lesen und Python aus der virtuellen Umgebung starten kann. systemd erstellt unter `/var/lib/mdhaps-monitor` ein privates Zustandsverzeichnis. Führen Sie diese Befehle im Installationsstamm des gewählten Hosts aus.

```sh
sudo install -m 0644 deploy/operations/mdhaps-monitor.service deploy/operations/mdhaps-monitor.timer /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/mdhaps-monitor.service /etc/systemd/system/mdhaps-monitor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now mdhaps-monitor.timer
systemctl list-timers mdhaps-monitor.timer
sudo journalctl -u mdhaps-monitor.service -n 10
```

Der Timer startet 30 Sekunden nach dem Hochfahren und danach jeweils eine Minute nach Ende der letzten Prüfung. Deaktivieren Sie die Zeitplanung mit `sudo systemctl disable --now mdhaps-monitor.timer`.

### Windows

Die Vorlage [mdhaps-monitor.xml](../../deploy/operations/mdhaps-monitor.xml) setzt eine Installation in `C:\Sites\mdhaps` voraus. Erstellen Sie `C:\ProgramData\MDHAPS\monitor.json` und setzen Sie `DISK` und `BACKUP_MARKER` für Ihre Website. Legen Sie `STATE` in einem separaten Verzeichnis ab, etwa `C:/ProgramData/MDHAPS/state/incidents.json`. Beschränken Sie die Konfigurations-ACL auf Administratoren und `LOCAL SERVICE` (SID `S-1-5-19`, Lesen). Gewähren Sie dem Dienst Lesezugriff auf die Markierung und Änderungsrechte nur im Zustandsverzeichnis. Prüfen Sie die Pfade vor Ausführung der Befehle in einer PowerShell mit erhöhten Rechten.

```powershell
$definition = Get-Content -Raw -Encoding UTF8 deploy/operations/mdhaps-monitor.xml
Register-ScheduledTask -TaskName 'MDHAPS-Monitor' -Xml $definition
Get-ScheduledTaskInfo -TaskName 'MDHAPS-Monitor'
```

Die Aufgabe läuft minütlich und überspringt einen Lauf, wenn die vorige Prüfung noch aktiv ist. Den letzten Exitcode zeigt `LastTaskResult`. Stoppen Sie die Zeitplanung mit `Disable-ScheduledTask -TaskName 'MDHAPS-Monitor'`.

## Störungen beheben

Die Tabelle zeigt Endungen der Variablen `MDHAPS_MONITOR_*`. Verwenden Sie für Schwellenwerte positive ganze Zahlen.

| Prüfung                          | Standardbedingung und Maßnahme der Bereitschaft                                                                                                                                                                                                                                        |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `site`                           | DNS und Zertifikat extern prüfen. Proxy, Theme-Dienst und Verfügbarkeit der Ressourcen unter `/_next/static/` des aktuellen Releases prüfen.                                                                                                                                           |
| `admin`                          | Routing zu `/admin`, Anmeldeformular und `/admin/_next/static/` prüfen. Zeigen Ressourcen-URLs auf die Wurzel, Adminbereich mit `ADMIN_BASE_PATH=/admin` neu bauen.                                                                                                                    |
| `api`                            | API, PostgreSQL und angewandte Migration prüfen. Nach fehlgeschlagenem Update Verkehr gesperrt lassen und [Rollback-Plan](recovery.md) folgen.                                                                                                                                         |
| `editorial`, `redis`             | API-Zugriff auf Redis und Datenbank prüfen. Sitzungsspeicher wiederherstellen und Redaktionsprüfung wiederholen. Öffentlichen Zugriff separat prüfen.                                                                                                                                  |
| `operations`                     | API, Schlüsselrechte und Rechte des Ausstellers prüfen. Bei 401/403 Ablauf und Widerruf des Schlüssels prüfen.                                                                                                                                                                         |
| `scheduler`                      | Veröffentlichung oder Rücknahme um `SCHEDULER_LAG` (120 Sekunden) verzögert. Uhr, Datenbankverbindung des Zeitplaners und Protokolle prüfen. Zustand überfälliger Einträge prüfen.                                                                                                     |
| `search`, `theme`, `meilisearch` | Suche ausgefallen, Warteschlange erreicht `QUEUE_LIMIT` (100 Aufgaben) oder älteste Aufgabe wartet seit `QUEUE_AGE` (300 Sekunden). Meilisearch, Revalidierungsroute und API-Protokolle prüfen, danach [Warteschlange prüfen und Aufgaben wiederholen](troubleshooting.md).            |
| `webhooks`                       | Endgültige Fehler in der letzten Stunde oder `WEBHOOK_LIMIT` (100 Zustellungen einschließlich Wiederholungen) ausstehend. Empfängerantworten im Zustellverlauf prüfen und Verarbeitung wiederherstellen. Wiederholungen mit Empfänger abstimmen, um doppelte Ausführung zu verhindern. |
| `disk`                           | Weniger als `DISK_MIN_PERCENT` (10 %) des Volumes frei. Dateiwachstum und Rotation prüfen, Volume erweitern und vor Bereinigung geprüfte Sicherung aufbewahren.                                                                                                                        |
| `backup`                         | Markierung der geprüften externen Sicherung fehlt, ist beschädigt, liegt in der Zukunft oder ist mindestens `BACKUP_MAX_HOURS` (30 Stunden) alt. Sicherungsprotokolle, Zeit und Speicherverfügbarkeit prüfen, dann [Export wiederholen und Wiederherstellung testen](recovery.md).     |
| `test`, `alerts`                 | Beide Testzustellungen bestätigen. Bei Fehlern TLS, Empfängeradresse, Schreibrechte für Zustandsdatei und Verfügbarkeit des Alarmkanals prüfen.                                                                                                                                        |
