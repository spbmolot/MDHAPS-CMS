# Fehlerbehebung

Notieren Sie installierte Version oder Commit, Zeit mit Zeitzone, betroffene Adresse und Sprache, HTTP-Status, Anfrage-ID und letzten erfolgreichen Vorgang. Entfernen Sie vor Weitergabe von Protokollen Cookies, Tokens, Datenbank-URLs, personenbezogene Daten und Geheimnisse. Sichern Sie vor Änderungen die ursprüngliche Konfiguration und ein geprüftes Archiv.

## Fehlerquelle eingrenzen

Führen Sie diese Befehle in einer Entwicklungsarbeitskopie aus. Ersetzen Sie bei einer bereitgestellten Website die lokale Origin durch die öffentliche HTTPS-Origin und vergleichen Sie die öffentliche Antwort mit einer Anfrage an die interne API auf dem Server. Setzen Sie bei Abweichung den gewählten Port ein.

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

| Beobachtung | Erste Prüfungen |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Keine Antwort von `/api/health/live` | Port, API-Prozess, Interpreter, installierte Abhängigkeiten und Startprotokoll prüfen. |
| `/api/health/ready` liefert `503` | Datenbank und Zugangsdaten, Schreibzugriff auf das SQLite-Datenverzeichnis oder verfügbare PostgreSQL-Verbindungen prüfen. |
| `/api/health/editorial` liefert `503` | Bei bereiter Datenbank Redis-Adresse, Zugangsdaten und Verfügbarkeit prüfen. |
| Lokaler Test erfolgreich, öffentliche URL fehlerhaft | DNS, Zertifikat, Proxy-Routen und Dienstbindungen prüfen. nginx- oder IIS-Protokolle ansehen. |
| Nur Adminbereich betroffen | In Produktion `/admin/login`, konfigurierten Basispfad, vertrauenswürdige HTTPS-Origin, Redis und Cookie-Verarbeitung prüfen. |
| Nur Suche betroffen | Meilisearch und Index prüfen. Die Verfügbarkeit ist unabhängig von der öffentlichen Datenbankbereitschaft. |

## Installations- und Build-Fehler

- Führen Sie `node install.js --check` in einem sauberen Quellverzeichnis aus. Meldet das Werkzeug eine nicht verwaltete Datei `core/api/.env`, bewahren Sie sie auf. Nutzen Sie bei bestehenden lokalen Installationen `node start.js --check`. Eine Neuinstallation benötigt ein eigenes Verzeichnis.
- Nutzen Sie Node.js `>=24.24.0 <25`, pnpm `8.15.0` und Python `3.12`. Wählt der Python-Launcher eine andere Version, setzen Sie `MDHAPS_PYTHON` auf die richtige ausführbare Datei. Eine vorhandene `.venv` kann noch auf eine ältere Installation verweisen. Prüfen Sie vor Reparatur der Abhängigkeiten den Interpreter.
- Scheitert die Lockfile-Prüfung, vergewissern Sie sich, dass alle `package.json` und `pnpm-lock.yaml` aus demselben Release stammen. Lassen Sie `--frozen-lockfile` aktiviert. Prüfen Sie den freien Platz im temporären Systemverzeichnis und auf den Datenträgern für Projekt und Abhängigkeitscache.
- Fehlt `@mdhaps/sdk`, installieren Sie den Workspace im Projektstamm und bauen Sie das SDK vor dem Start eines Frontends. Meldet Windows `Missing ActionQueueContext`, stoppen Sie die betroffenen Entwicklungsprozesse, öffnen Sie das Repository mit großem Laufwerksbuchstaben und starten Sie mit webpack neu. Bei veralteten Chunks verschieben Sie vor dem neuen Build nur das Verzeichnis `.next` der gestoppten Anwendung.

```sh
pnpm install --frozen-lockfile
pnpm --filter @mdhaps/sdk build
node start.js --check
```

## Portkonflikte und Redis

Stoppen Sie nur eigene Prozesse oder wählen Sie drei andere Ports in einer separaten Shell. Verwenden Sie für Prüfung und Start dieselben Variablen. Die Beispiele ändern nur den lokalen Launcher. Der Redis-Port bleibt unverändert.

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

Prüfen Sie bei mitgeliefertem Redis den Container und die Antwort `PONG`. Klären Sie bei externer Instanz den konfigurierten Wert `REDIS_URL` mit dem Betreiber. Erhalten Sie andere Sitzungen und Warteschlangendaten. Das Leeren einer gesamten Redis-Datenbank kann fremde Websites beeinträchtigen.

```sh
docker compose ps redis
docker compose up -d --wait redis
docker compose exec -T redis redis-cli ping
```

## Anmeldung, Veröffentlichung und Medien

- Warten Sie nach wiederholten Anmeldefehlern ohne weitere Versuche das Ende der konfigurierten Sperre ab. Standardgrenze sind fünf Fehlversuche pro IP- und E-Mail-Paar in 15 Minuten. Prüfen Sie die ursprüngliche Administratoradresse. Erneutes Installieren setzt bestehende Passwörter nicht zurück.
- Melden Sie sich bei `401` nach Sitzungswechsel neu an. Prüfen Sie bei `403` die [Berechtigungen](roles.md) des Kontos, exakte Browser-Origin und HTTPS-Produktionskonfiguration. Scheitert nur die Produktionsoberfläche, prüfen Sie `ADMIN_BASE_PATH=/admin` bei Build und Laufzeit. Bauen Sie nach Änderungen an `NEXT_PUBLIC_API_URL` neu.
- Nur wenn beim Übermitteln einer Auswahl die Netzwerkverbindung abbricht, lesen Website, Studio und Adminbereich das Profil erneut. Ist die Auswahl bereits gespeichert oder hat das Konto gewechselt, wird sie nicht erneut gesendet. Sind die bisherigen Werte unverändert, ist innerhalb der ursprünglichen Wartezeit ein einziger bedingter Wiederholungsversuch möglich.
- Prüfen Sie bei einem Speicherfehler für Farbschema oder Sprache das Konto und die aktuelle Einstellung. Sie können den Vorgang auch in der Kopfzeile des Adminbereichs manuell wiederholen. Dieser Mechanismus wiederholt keine `POST`-Anfragen für Formulare, Analysedaten oder Veröffentlichungen.
- Prüfen Sie bei veralteten Seiten zuerst Veröffentlichungs- und Sprachstatus. Vergleichen Sie `THEME_REVALIDATE_URL`, gemeinsames `REVALIDATE_SECRET` und aktives Theme. Prüfen Sie bei Studio ohne Revalidierung `THEME_RUNTIME_URL`. Sehen Sie vor Wiederholung fehlgeschlagener Vorgänge ausstehende Aufgaben im Adminbereich durch.
- Liefert ein Upload `404`, vergleichen Sie `UPLOADS_DIR` mit der Proxy-Zuordnung für `/uploads/`. Prüfen Sie bei alter Struktur `python scripts/migrate_uploads.py --dry-run` in der API-Umgebung. Prüfen Sie den Plan und sichern Sie die Daten, bevor Sie Dateien verschieben.
- Blockiert ein Plugin-Hook das Speichern, prüfen Sie Plugin-Host-Protokolle, Übereinstimmung von `PLUGIN_HOST_SECRET` und die freigegebene Version in `plugins/approved.json`. Starten Sie nach Plugin-Codeänderungen den Dienst neu und synchronisieren Sie das Register im Adminbereich.
- Installieren Sie für die Prüfung von `SameSite=Strict` unter Windows mit `pnpm exec playwright install webkit` den Browser für die festgelegte Playwright-Version. Führen Sie danach `node tests/compatibility/browser_cookie_check.mjs webkit` im Projektstamm aus. Ein lokaler Server prüft, welche Cookies beim Wechsel von einer anderen Website eintreffen.
- Falls der Browser die Exportdatei nicht lesen kann, prüfen Sie den Zugriff und wählen Sie die Datei erneut aus. Bei `NotFoundError` versucht die Verwaltung nach 80 ms noch einmal, die Datei lokal zu lesen. Sie bleibt auf Ihrem Computer, bis das Lesen und die UTF-8-Prüfung erfolgreich sind. Verlassen Sie die Seite während des Lesens, wird die Vorschau abgebrochen.
- Falls die Vorschau von Default hinter einem Proxy `HTTP 500` liefert, prüfen Sie, ob HTTPS am Proxy endet und die Verbindung zum Theme-Server dessen Protokoll verwendet. Bauen Sie das Theme neu und starten Sie es erneut. Blenden Sie `preview_token` in Protokollen aus.
- Für die öffentliche Adresse eines Entwurfs darf die Antwort `404` nicht im Cache bleiben. Nach dem Zurückziehen kann der zuvor öffentliche Text bis zur Cache-Aktualisierung sichtbar bleiben. Prüfen Sie die Theme-Warteschlange unter `/api/health/operations` und rufen Sie die Adresse abgemeldet auf.

## Dienste und Schema prüfen

Die Beispiele verwenden die Standarddienstverzeichnisse. Prüfen Sie die Revision und vergleichen Sie sie mit dem Migrationsstand des Releases. Die Befehle lesen die aktuelle Revision. Planen Sie vor einer Migration das [Standardupdate](production.md) und bereiten Sie die [Wiederherstellung](recovery.md) vor. Markieren Sie Datenbanken nicht manuell als aktualisiert.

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

Prüfen Sie bei wiederholtem `503` unter Last `/api/health/operations/pool` mit `operations:read`. Prüfen Sie wartende Verbindungen, Zeitüberschreitungen und das prozessübergreifende Verbindungslimit. Bei großen Katalogen kann die erste [SEO-Prüfung](seo.md) Minuten dauern. Prüfen Sie den Fortschritt, bevor Sie eine Aktualisierung erzwingen. Prüfen Sie bei Suchfehlern vor der Neuindexierung die [Sucheinrichtung](search.md).
