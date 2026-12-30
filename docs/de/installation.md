# MDHAPS installieren und aktualisieren

**`2.0.0-rc.1` wurde noch nicht veröffentlicht. Verwenden Sie ausschließlich eine isolierte Testkopie. Bewahren Sie den bisherigen Code auf, sichern Sie die Daten und testen Sie die Rückkehr zur alten Version vor dem Update.**

Nutzen Sie zur Entwicklung auf Ihrem Rechner den lokalen Launcher. Er bindet sich an die Loopback-Schnittstelle und startet Next.js im Entwicklungsmodus. Nutzen Sie für öffentliche Websites den Linux- oder Windows-Server-Installer auf einem dedizierten Server. Die Skripte installieren Pakete, ändern Dienst- und Proxy-Einstellungen und können ein Zertifikat ausstellen lassen.

## Quellstand auswählen

Prüfen Sie die Prüfsumme des lokalen Archivs und entpacken Sie es in ein neues Verzeichnis. Beginnen Sie im übergeordneten Verzeichnis. Prüfen Sie, ob `package.json` die Version `2.0.0-rc.1` angibt.

Beim Wechsel von 1.9.1 oder `2.0.0-beta.2` aktualisieren Sie die Datenbank von `031` auf `032`. Messen Sie die Dauer der Migration `032` an einer Kopie der Website. Halten Sie während des Updates die Schreibzugriffe an und reservieren Sie Speicherplatz für die Sicherung und den Schlagwortindex.

```sh
cd mdhaps-2.0.0-rc.1
node -p "require('./package.json').version"
```

## Lokale Voraussetzungen

- Node.js `>=24.24.0 <25`, pnpm `8.15.0`, Python `3.12` mit `venv` und `pip`.
- Docker mit Compose v2 und Unterstützung für `up --wait` oder eine bestehende Redis-Instanz. Bei separater Instanz setzen Sie vor der Prüfung `MDHAPS_REDIS_URL`. Admin-Sitzungen erfordern Redis.
- Netzzugriff auf die Paketverzeichnisse und ein beschreibbares Arbeitsverzeichnis. Starten Sie unter Windows mit großem Laufwerksbuchstaben, etwa `D:\Projects\MDHAPS-CMS`.
- SQLite ist enthalten. PostgreSQL erfordert eine bestehende Datenbank und ein Konto mit Rechten zum Erstellen und Migrieren des Schemas.

Installieren Sie bei Bedarf die festgelegte pnpm-Version. Dieser globale npm-Befehl ändert den Paketmanager des Rechners. Wählt die Automatik den falschen Interpreter, geben Sie über `MDHAPS_PYTHON` den Pfad zur ausführbaren Python-Datei an.

```sh
npm install -g pnpm@8.15.0
node install.js --check
```

Die Vorprüfung liest den Quellbaum und prüft die Werkzeugversionen. Sie installiert keine Pakete, erstellt keine Datenbank, startet keine Container und verbindet sich mit keiner externen Datenbank. Prüfen Sie vor der eigentlichen Installation, ob der Docker-Daemon läuft.

## Erster lokaler Start

```sh
node install.js
node start.js --check
node start.js
```

Geben Sie auf Aufforderung die E-Mail-Adresse des Administrators und ein nur hier verwendetes Passwort mit mindestens 8 Zeichen und höchstens 72 UTF-8-Bytes an. Der Installer verlangt eine Bestätigung und verbirgt die interaktive Passworteingabe.

1. Die Installation erstellt `.venv`, installiert Abhängigkeiten aus `core/api/requirements.txt` und `pnpm-lock.yaml` und baut das SDK.
2. Ohne externe Redis-URL startet Compose nur Redis unter `127.0.0.1:6381`. Die Installation erstellt `core/api/.env` mit zufälligen Geheimnissen für Anwendung, Sitzungen und Revalidierung. Schützen Sie diese Datei vor fremdem Zugriff.
3. Der Installer prüft Redis und führt dieselben Migrationen sowie dieselbe Rollen- und Administratorerstellung wie `core/api/app/db/init_db.py` durch. Die lokale Standarddatenbank ist `data/mdhaps.db`.
4. `node start.js --check` prüft installierte Dateien, freie Ports, API-Einstellungen und Redis. Der Launcher wartet auf `/api/health/editorial` und startet dann beide Frontends. Die erste Seitenanfrage kann wegen der Kompilierung durch Next.js länger dauern.

| Komponente | Standard-URL | Abweichender Port |
| --------- | -------------------------------------------------------- | ------------- |
| Website | [http://127.0.0.1:3010](http://127.0.0.1:3010) | `THEME_PORT` |
| Admin     | [http://127.0.0.1:3011](http://127.0.0.1:3011)           | `ADMIN_PORT`  |
| API       | [http://127.0.0.1:8020/docs](http://127.0.0.1:8020/docs) | `API_PORT`    |

Verwenden Sie immer denselben Hostnamen für Admin und API. Der Launcher liest beim Start das aktive Theme aus `config/theme-settings.json`. Das Standard-Theme verwendet Port `3010`, Studio `3012`. Beenden Sie den Launcher mit `Ctrl+C`. Compose-Dienste laufen weiter. Um nach Beenden der API nur das mitgelieferte Redis zu stoppen, verwenden Sie `docker compose stop redis`. Starten Sie es mit `docker compose up -d --wait redis` erneut.

## Studio mit Beispieldaten installieren

Wählen Sie Studio vor der ersten Installation einer neuen Website. Die Datenbank und das Konfigurationsverzeichnis müssen leer sein. Das Installationsprogramm legt sechs Beiträge und 54 Übersetzungen an. Prüfen Sie unter [Studio](http://127.0.0.1:3012/services/house?lang=ar) die Leserichtung von rechts nach links. Bei einer erneuten Installation bleiben Änderungen erhalten. Überspringen Sie diese Variante für die Standardwebsite.

```sh
node install.js --check --theme studio
node install.js --theme studio
node start.js --check
node start.js
```

## Lokale Automatisierung

Übergeben Sie `MDHAPS_ADMIN_EMAIL` und `MDHAPS_ADMIN_PASSWORD` über die Umgebung des Installationsschritts. Schützen Sie das Passwort vor Einträgen in Shell-Verlauf, Protokollen und Repository-Dateien. Im interaktiven Terminal lässt es sich verdeckt nur für diesen Schritt abfragen. In CI übergeben Sie beide Werte aus dem Geheimnisspeicher und führen `node install.js --yes` direkt aus. Fehlen Zugangsdaten, bricht die Installation vor dem Einrichten der Abhängigkeiten ab.

```bash
(
  export MDHAPS_ADMIN_EMAIL=admin@example.com
  read -rsp 'Administrator password: ' MDHAPS_ADMIN_PASSWORD
  export MDHAPS_ADMIN_PASSWORD
  node install.js --yes
)
```

```powershell
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.com'
$secret = Read-Host 'Administrator password' -AsSecureString
try {
    $env:MDHAPS_ADMIN_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
    node install.js --yes
    if ($LASTEXITCODE) { throw 'Installation failed' }
} finally {
    Remove-Item Env:\MDHAPS_ADMIN_PASSWORD -ErrorAction SilentlyContinue
    $secret.Dispose()
}
```

| Optionale Einstellung | Beispiel | Wirkung |
| --------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------ |
| `MDHAPS_DATABASE_URL` | `postgresql+asyncpg://user:password@127.0.0.1:5432/mdhaps` | PostgreSQL für die lokale Installation. Zugangsdaten in der URL prozentkodieren. |
| `MDHAPS_REDIS_URL` | `redis://127.0.0.1:6379/2` | Dieses Redis ohne Docker verwenden. Bestehende Instanzen können auch `rediss://` nutzen. |
| `MDHAPS_PYTHON` | `C:\Python312\python.exe` | Interpreter zum Erstellen der virtuellen Umgebung. |

Wiederholen Sie die Installation mit derselben Administratoradresse, um Abhängigkeiten zu reparieren oder nach Quellcode-Updates eine lokale Entwicklungskopie zu migrieren. Passwort und erzeugte Geheimnisse bleiben erhalten. Der Installer lehnt ein manuell erstelltes `core/api/.env`, eine nicht zugeordnete SQLite-Datenbank oder eine veränderte Verbindungs-URL einer verwalteten Installation ab. Verwenden Sie für eine neue Website ein leeres Verzeichnis. Sichern Sie Daten und Zugangsdaten vor dem Versionswechsel separat.

## Nächste Schritte

Melden Sie sich an der Admin-URL an und folgen Sie [Erste Website erstellen](first-site.md). Optionale Dienste behandeln [Suche](search.md), [Analysen](analytics.md) und [Plugins](plugins.md). Automatische Installation und Updates beschreibt [Serverinstallation](production.md), den Schutz Ihrer Daten [Datensicherung und Wiederherstellung](recovery.md). Bei fehlgeschlagenen Prüfungen hilft [Fehlerbehebung](troubleshooting.md).
