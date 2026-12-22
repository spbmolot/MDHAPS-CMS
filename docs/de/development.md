# Entwicklung und Tests

## Projektübersicht

| Pfad | Änderungsbereich |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `core/api/app` | FastAPI. Routenregistrierung in `api/routes.py`, Geschäftslogik in `services`, Modelle und Abfragen in `db` |
| `core/api/alembic/versions` | Geordnete SQLite- und PostgreSQL-Migrationen |
| `core/admin` | Redaktionsoberfläche, Next.js-Seiten, Übersetzungen und Sitzungsclient |
| `themes/default`, `themes/studio` | Zwei öffentliche Themes mit gemeinsamem Inhaltsmodell |
| `core/plugin-host`, `examples/plugins` | Erweiterungsdienst und Beispielplugins für JavaScript und Python |
| `packages` | SDK, Blöcke, Formulare, Darstellungseinstellungen, Theme-Werkzeuge, Plugins und Projektgeneratoren |
| `tests`, `core/api/tests` | End-to-End-Szenarien, Sicherheits-, Last-, Kompatibilitäts- und API-Tests |
| `deploy`, `infra` | Installation, Updates, Wiederherstellung, Überwachung und Proxy-Konfiguration |
| `tools`, `docs` | Generierte Referenzen, Handbuchübersetzungen, Urhebernachweise und Releases |

## Arbeitsplatz einrichten

Verwenden Sie für Beiträge einen Git-Klon. Installieren Sie Node.js 24 ab 24.24.0, pnpm 8.15.0 und Python 3.12. Die lokale Anmeldung benötigt Redis. Bereiten Sie Docker Compose vor oder richten Sie eine separate Redis-Instanz gemäß [Installationsanleitung](installation.md) ein. Öffnen Sie das Projekt unter Windows mit großem Laufwerksbuchstaben, etwa `D:\Projects\MDHAPS-CMS`. Unterschiedliche Schreibweisen können Next.js-Module doppelt laden.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
git switch -c feature/editor-preview
node install.js --check
node install.js
pnpm exec husky
```

Der Installer baut das SDK, erstellt `.venv` und konfiguriert die API. Aktivieren Sie die Umgebung in jedem Terminal mit Python. Führen Sie unter Linux diesen Befehl aus.

```bash
source .venv/bin/activate
```

Verwenden Sie in PowerShell den Windows-Aktivierungsbefehl.

```powershell
.\.venv\Scripts\Activate.ps1
```

Installieren Sie im Projektstamm die Testabhängigkeiten, prüfen Sie die Portverfügbarkeit und starten Sie die Anwendungen.

```sh
python -m pip install -r core/api/requirements-dev.txt
node start.js --check
node start.js
```

Prüfen Sie [Adminbereich](http://127.0.0.1:3011), [Standard-Theme](http://127.0.0.1:3010) oder [Studio](http://127.0.0.1:3012) sowie [Redaktionsbereitschaft](http://127.0.0.1:8020/api/health/editorial). Der Launcher startet die API und zwei Next.js-Anwendungen mit webpack. Das Theme richtet sich nach `config/theme-settings.json`. Starten Sie nach Python-Codeänderungen den Prozess neu. Beenden Sie Anwendungen mit `Ctrl+C`. Redis läuft separat. Zu optionalen Diensten siehe [Suche](search.md) und [Plugins](plugins.md).

## Funktion ändern

1. Beginnen Sie mit einem Test, der das Problem reproduziert. Testen Sie bei API-Änderungen erlaubte und unberechtigte Zugriffe, Fehleingaben und Wiederholungen. Berücksichtigen Sie im Editor gleichzeitiges Speichern in zwei Tabs und Sprachwechsel.
2. Registrieren Sie die FastAPI-Route mit Rechteprüfung. Verwenden Sie im Adminbereich `apiFetch` aus `core/admin/lib/api.ts`. Dieser Client sendet Cookies und erneuert die Sitzung. Stellen Sie Synchronisierungsaufgaben in derselben Transaktion wie Inhaltsänderungen in die Warteschlange.
3. Aktualisieren Sie bei gemeinsamen Modellen SDK, beide Themes und Beispiele. Rufen Sie eine fehlende Seite direkt auf und bestätigen Sie den tatsächlichen Status HTTP 404. Prüfen Sie bei neuen Bedienelementen lange Beschriftungen, Mobilansicht, Tastaturnavigation und arabische Schreibrichtung.
4. Aktualisieren Sie alle veröffentlichten Handbuchsprachen gemeinsam. Führen Sie nach Änderungen an API-Routen oder Einstellungen `pnpm docs:reference` aus. Prüfen Sie bei neuen Abhängigkeiten Nutzungsrechte und Nachweise anhand des [Lizenzleitfadens](licensing.md). Zum Hinzufügen einer Sprache siehe [Lokalisierung](localization.md).

## Migrationen

Nutzen Sie eine separate Entwicklungsdatenbank. Bereiten Sie vor Modelländerungen eine leere Datenbank auf aktuellem Revisionsstand vor. Führen Sie danach in `core/api` diese Befehle aus. Ersetzen Sie den beispielhaften Migrationstitel. Prüfen Sie generierte Datei, Datenumwandlungen und Downgrade vor der Anwendung.

```sh
alembic revision --autogenerate -m "add editorial preview"
```

Nutzen Sie `op.batch_alter_table` für Spaltenänderungen. Sichern Sie PostgreSQL-spezifische Indizes per Dialektprüfung ab. Halten Sie Upgrade und Downgrade funktionsfähig und prüfen Sie jedes Datenbanksystem mit eigener `DATABASE_URL`. Erzeugen Sie die Revision nur einmal.

```sh
alembic upgrade head
alembic check
python -m pytest tests/test_migrations.py -q
```

## Prüfungen vor einem Pull Request

Stoppen Sie vor dem Build den lokalen Launcher. Parallele Entwicklungs- und Build-Prozesse mit Schreibzugriff auf `.next` können das Ergebnis beschädigen. Führen Sie diese Prüfungen im Projektstamm aus.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm test:installer
pnpm test:docs
pnpm test:release
pnpm docs:check
pnpm docs:build
python tools/reference.py --check
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
python -m pytest tests/security -q
```

Starten Sie die API-Tests in `core/api`. Zur Diagnose einer einzelnen Änderung können Sie den Pfad einer Testdatei angeben.

```sh
python -m ruff check app scripts tests --select E9,F63,F7,F82
python -m pytest -q -rs
```

**Warnung.** Standardmäßig nutzen Tests eine temporäre SQLite-Datenbank. Setzen von `MDHAPS_TEST_DATABASE_URL` erlaubt Test-Fixtures, Tabellen der ausgewählten Datenbank zu löschen und neu zu erstellen. Tests mit `MEILISEARCH_TEST_URL` leeren Testindizes. Verwenden Sie für `CLICKHOUSE_TEST_HOST` eine separate Instanz mit Rechten zum Erstellen und Löschen von Testdatenbanken. Prüfen Sie im Testbericht übersprungene Integrationsprüfungen.

Browsertests erstellen Inhalte und ändern Einstellungen. Bereiten Sie eigene Datenbank, Uploads, Konfiguration, Redis, Meilisearch und ClickHouse gemäß dem Job `e2e` in [CI](../../.github/workflows/ci.yml) vor. Erstellen Sie einen Testadministrator und setzen Sie `E2E_ADMIN_EMAIL` und `E2E_ADMIN_PASSWORD`. Geben Sie Anwendungsports frei. Lokales Playwright kann laufende Prozesse wiederverwenden. Führen Sie im Projektstamm die folgenden Befehle aus.

```sh
pnpm exec playwright install chromium
pnpm test:e2e
```

## CI-Fehler untersuchen und Änderungen einreichen

- Bricht die Installation der Abhängigkeiten ab, prüfen Sie pnpm-Version und Übereinstimmung von `pnpm-lock.yaml` mit den Manifesten. Aktualisieren Sie nach beabsichtigten Änderungen das Lockfile mit dieser pnpm-Version und prüfen Sie den Git-Diff.
- Gelingt der Build lokal, scheitert aber in CI, prüfen Sie die Schreibweise der Importpfade und installieren Sie in einem sauberen Klon. Alte Paket-Builds können fehlende Abhängigkeiten verdecken.
- Nutzen Sie bei fehlgeschlagenem Browsertest Datei und Zeile aus dem CI-Bericht. Reproduzieren Sie den Fehler lokal und prüfen Sie die erste fehlgeschlagene Anfrage. Behandeln Sie Playwright-Traces, Screenshots und Sitzungsdaten vertraulich. Prüfen Sie bei Anmeldefehlern Redis und die genauen Admin-Origins in den API-Einstellungen.
- Prüfen Sie vor dem Einreichen `git diff --cached` und `git diff --cached --check`. Schließen Sie Geheimnisse, Sicherungen, echte Protokolle, Datenbanken und Kundenuploads aus. Verwenden Sie Conventional Commits wie `fix(admin): keep the preview language`. Scope-Regeln stehen in `.commitlintrc.json`.
- Öffnen Sie einen Pull Request gegen `master`. Beschreiben Sie Problem, Ergebnis, Prüfungen und Rollback-Schritte. Legen Sie bei Oberflächenänderungen Screenshots ohne personenbezogene Daten bei. Ergänzen Sie bei veröffentlichten Paketen eine Änderungsbeschreibung mit `pnpm changeset`. Siehe [Beitragsrichtlinien](contributing.md) und [Releases](releases.md).
