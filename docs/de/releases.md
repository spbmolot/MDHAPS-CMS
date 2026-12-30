# Quellcode und Handbuch veröffentlichen

**`2.0.0-rc.1` wurde noch nicht veröffentlicht. Verwenden Sie ausschließlich eine isolierte Testkopie. Bewahren Sie den bisherigen Code auf, sichern Sie die Daten und testen Sie die Rückkehr zur alten Version vor dem Update.**

## Umstieg auf den Release Candidate

Der Zweig `maintenance/1.9` enthält die Übergangsversion `1.9.1` mit Dateiprüfung der Sicherung und Datenbankrevision `031`. Bewahren Sie den Code zusammen mit der Sicherung auf. Bei einem Wechsel von `2.0.0-beta.3` bleibt die Revision `032` erhalten. Stellen Sie beim Zurücksetzen den passenden Code und die Daten gemeinsam wieder her.

Der Wechsel von `2.0.0-beta.2` auf `2.0.0-rc.1` erfordert die Migration `031` → `032`. Aktualisieren Sie API, Hintergrundprozesse und Verwaltung gemeinsam. Prüfen Sie anschließend [Sicherung](recovery.md), [Redaktionsliste](content.md), [Übersetzungen](translations.md) und [Startbereitschaft](seo.md).

Die Migration `032` erstellt einen Schlagwortindex für vorhandene Beiträge und veröffentlichte Übersetzungen. Damit filtert die Website nach Schlagwörtern und findet ähnliche Artikel. Änderungen an Schlagwörtern aktualisieren den Index in derselben Transaktion. Messen Sie die Dauer der Migration `032` an einer Kopie der Website. Halten Sie während des Updates die Schreibzugriffe an und reservieren Sie Speicherplatz für die Sicherung und den Schlagwortindex.

## Downloads auswählen

Die folgenden Dateien stammen aus einem gemeinsamen lokalen Build von `2.0.0-rc.1`. Veröffentlichte Versionen finden Sie auf der [MDHAPS-Release-Seite](https://github.com/spbmolot/MDHAPS-CMS/releases).

| Datei                          | Zweck                                                                          |
| ------------------------------ | ------------------------------------------------------------------------------ |
| `mdhaps-2.0.0-rc.1.tar.gz`          | Linux-Quellpaket mit Installern und Konfigurationsbeispielen                   |
| `mdhaps-2.0.0-rc.1.zip`             | Dieselben Dateien im ZIP-Format für Windows                                    |
| `manifest.json`                | Git-Revision, Werkzeugversionen, Pfade, Größen, Rechte und SHA-256 jeder Datei |
| `SHA256SUMS`                   | Prüfsummen für beide Quellarchive und das Manifest                             |
| `mdhaps-2.0.0-rc.1-docs.zip`        | Offline-Handbuch in zehn Sprachen                                              |
| `mdhaps-2.0.0-rc.1-docs.zip.sha256` | Prüfsumme des Handbuchs                                                        |

Nutzen Sie die projektspezifischen Dateien. Die automatisch von GitHub erzeugten Quellarchive können abweichende Inhalte und Prüfsummen haben. Die Installation lädt Abhängigkeiten über das Netz. Entpacken Sie zum Offline-Lesen das komplette Handbucharchiv und öffnen Sie `index.html` im entstandenen Ordner.

## Download prüfen

Laden Sie das Plattformarchiv und `SHA256SUMS` in denselben Ordner. Prüfen Sie vor dem Installationsstart Repository, Tag und Herkunft der Prüfsummen. Eine Prüfsumme erkennt Beschädigungen, belegt allein aber keine Herausgeberidentität. Stoppen Sie bei Abweichungen und laden Sie zusammengehörige Dateien desselben Releases erneut herunter.

Führen Sie unter Linux diese Befehle im Downloadordner aus. Für die gemeinsame Prüfung aller drei Dateien laden Sie beide Archive und das Manifest herunter und führen `sha256sum --check SHA256SUMS` aus.

```bash
grep -F '  mdhaps-2.0.0-rc.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-2.0.0-rc.1.tar.gz
```

Verwenden Sie unter Windows PowerShell. Wählen Sie einen unbenutzten Entpackpfad.

```powershell
$archive = "mdhaps-2.0.0-rc.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Öffnen Sie nach der Prüfung `mdhaps-2.0.0-rc.1` und folgen Sie der [Installationsanleitung](installation.md). Bewahren Sie Manifest und Archiv auf, damit Sie bei einem Rollback genau diese Programmversion wiederherstellen können.

## Lokale Builds für Projektbetreuer

Verwenden Sie einen sauberen Klon des Release-Zweigs. Prüfen Sie die Versionen in `.node-version` und `package.json`, aktivieren Sie eine Python-3.12-Umgebung und installieren Sie die Abhängigkeiten. Bietet Linux nur `python3`, verwenden Sie es anstelle von `python`.

```sh
git status --short
pnpm install --frozen-lockfile
python -m pip install -r core/api/requirements-dev.txt
python tools/reference.py --check
python tools/credits/generate.py --check
pnpm docs:check
pnpm test:release
pnpm lint
pnpm type-check
pnpm test
pnpm build
```

Websiteversion in `package.json`, Projektversion in `core/api/pyproject.toml` und `__version__` in `core/api/app/__init__.py` müssen übereinstimmen. Erstellen Sie vor dem Paketieren einen Commit. Für reproduzierbare Quellpakete liest das Werkzeug `HEAD` mit den ursprünglichen Git-Zeilenenden. Lokale Änderungen, vorgemerkte Änderungen und unversionierte Dateien bleiben außerhalb der Quellarchive. Der HTML-Generator liest den Arbeitsbaum.

```sh
pnpm release:build
pnpm release:verify
pnpm docs:build
python tools/release/manual.py
```

Quellpakete liegen in `dist/release`, das Offline-Handbuch in `dist/manual`. Verwenden Sie für neue Builds leere Ausgabeordner. Das Zielverzeichnis der Quellpakete ist wählbar. Das Beispiel prüft auch die Übereinstimmung von angefordertem Tag und Versionsnummer.

```sh
python tools/release/source.py build --tag v2.0.0-rc.1 --output dist/candidate
python tools/release/source.py verify --tag v2.0.0-rc.1 --output dist/candidate
```

Das Werkzeug vergleicht Pfade, Dateitypen, Modi und Inhalte beider Archive mit Git. Es lehnt Verknüpfungen, Namenskollisionen bei unterschiedlicher Großschreibung, lokale Umgebungsdateien und gängige Laufzeitdaten in Quellverzeichnissen ab. Prüfen Sie Änderungen vor dem Push von Hand. Ein Pfadfilter erkennt keine im Quellcode eingebetteten Geheimnisse. Prüfen Sie auch [Lizenzierung und Urhebernachweise](licensing.md).

## Prüfungen und Entwürfe auf GitHub

Testen Sie den Kandidaten auf isolierten Kopien. Für die stabile Version 2.0 sind die Zustimmung aller Betreiber und 30 Beobachtungstage je Projekt nötig. Prüfen Sie Anfragen und CRM bei einem Dienstleister, Freigabe und Veröffentlichung in einer Redaktion sowie Import und Suche in einem Katalog. Klären Sie Datenverluste und Abweichungen und beheben Sie kritische Fehler vor der Freigabe. Die Unterstützungsdauer für 1.x steht noch aus.

1. Die [CI](../../.github/workflows/ci.yml) prüft das Update mit SQLite, die [Rollback-Prüfung](../../.github/workflows/profile.yml) mit PostgreSQL und Zugriff auf die Website über nginx. Beide Tests starten mit dem Code von `v1.0.0`, aktualisieren das Schema von `026` auf `032` und prüfen, ob sich die vorherige Version samt Daten wiederherstellen lässt. Um den SQLite-Test lokal zu wiederholen, führen Sie `python deploy/installers/recovery_drill.py --require-node-build` in einem Git-Klon mit dem Release-Tag aus.
2. Testen Sie Kandidaten durch manuellen Start von [Source distribution](../../.github/workflows/distribution.yml) in Actions. Linux und Windows bauen und prüfen beide Archive, entpacken das native Format, prüfen Installationsvoraussetzungen und installieren Abhängigkeiten gemäß Lockfile.
3. Suchen Sie in den CI-Ergebnissen `mdhaps-source-Linux`, `mdhaps-source-Windows` und `mdhaps-offline-manual`. Artefakte bleiben 14 Tage erhalten. Ein manueller Lauf endet ohne Release-Erstellung.
4. Erst nach der Release-Entscheidung übertragen Sie für den geprüften Commit ein neues Tag wie `v2.0.0-rc.1`. Schützen Sie `v*`-Tags durch Repository-Regeln. Die Tag-Erstellung startet CI sowie Upgrade- und Rollback-Test erneut. Bei Erfolg prüft ein separater Job mit `contents: write` die Manifeste, Prüfsummen und den markierten Commit. Er hängt Dateien aus einem Quellbuild und dem separaten Handbuchbuild an einen [unveröffentlichten Entwurf](https://cli.github.com/manual/gh_release_create).
5. Öffnen Sie den Entwurf, prüfen Sie die Anhänge und ergänzen Sie Migrations- und Rollback-Anleitungen in den Release-Hinweisen. Prüfen Sie bei unterbrochenem Upload zuerst vorhandene Teilentwürfe. Ein Projektbetreuer veröffentlicht das Release. [Veröffentlichung von npm-Paketen](../../.github/workflows/release.yml) und [Serverupdates](../../.github/workflows/deploy.yml) sind separate Vorgänge.

Beide Prüfungen umfassen `1.2.0` → `1.3.0` ohne Schemaänderung und die Aktualisierung von `1.3.0` und `1.3.1` auf die aktuelle Version. Der folgende Befehl prüft den letzten Wechsel samt Wiederherstellung. Vergleichen Sie Einträge, Dateien und Importzuordnungen.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.1 --require-node-build
```

## Kompatibilität ohne Schreibzugriff einschätzen

Setzen Sie in `core/api` des Release-Kandidaten `DATABASE_URL` für eine Testkopie sowie `CONFIG_DIR` und `THEMES_DIR`. Verweisen Sie mit `PLUGINS_DIR` auf eine Kopie der Dateien aktiver Plugins. Die SQLite-Datenbank muss offline sein. Journal und WAL müssen leer sein oder fehlen. PostgreSQL nutzt eine einzige schreibgeschützte Transaktion. Beide Befehle geben JSON aus und rufen keine externen Dienste auf.

```sh
python -B -m scripts.upgrade_preflight --target 2.0.0-rc.1
python -B -m scripts.upgrade_preflight --target 2.0.0
```

Der erste Befehl prüft die Anforderungen für 2.0.0-rc.1. Der zweite erstellt anhand bekannter Schemas, Seitenblöcke, Themes, Plugins, Integrationen und Warteschlangen eine Prognose für 2.0.0. Die API-Version entspricht standardmäßig der Zielversion. Andere Versionen geben Sie mit `--target-api`, `--target-sdk` und `--target-plugin-api` an. In der Testinstallation 1.9.0 akzeptiert das aktive Theme Default die Version 1.9 und meldet wegen der Grenze `<2.0.0` für 2.0 den Fehler `theme_incompatible`. Verwenden Sie eine geprüfte Theme-Version. Eine geänderte Grenze allein belegt keine Kompatibilität.

Der Rückgabewert 0 bedeutet keine bekannten Hindernisse, 1 einen Prüffehler und 2 Hindernisse oder fehlende Nachweise. Beheben Sie die Probleme unter `blockers`, beschaffen Sie Nachweise für `unknowns` und prüfen Sie `warnings` und `not_checked`. Dokumentieren Sie genehmigte Ausnahmen gesondert mit Begründung, Zuständigkeit und Termin für die erneute Bewertung. Das negative Prüfergebnis bleibt bestehen. Prüfen Sie nach den Korrekturen erneut.

## Upgrade und Wiederherstellung proben

Bereiten Sie im Stammverzeichnis eines vertrauenswürdigen Klons mit dem Tag `v1.3.1` Python 3.12 mit API-Abhängigkeiten, Docker für Redis und die PostgreSQL-Werkzeuge in `PATH` (`initdb`, `pg_ctl`, `createdb`, `psql`, `pg_dump`, `pg_restore`) vor. Unter Linux verwenden Sie ein Konto ohne Root-Rechte. Das Beispiel nutzt einen gesicherten Quellstand von 1.9.1 in `../mdhaps-1.9.1` und setzt keinen veröffentlichten Tag dafür voraus. Wählen Sie einen neuen Dateinamen für den Bericht.

```sh
python tests/compatibility/upgrade_path.py --latest-1x ../mdhaps-1.9.1 --candidate . --direct --require-2 --engine both --redis-docker --report upgrade-matrix.json
```

Prüfen Sie mit SQLite und PostgreSQL je drei Wege einschließlich Wiederherstellung aus der Sicherung. Das Update von 1.3.1 auf 2.0.0-rc.1 erfolgt direkt oder über den gespeicherten Stand 1.9.1. Der dritte Weg beginnt bei 1.9.1. Wiederholen Sie `--via` für weitere Zwischenversionen vor der letzten 1.x in aufsteigender Reihenfolge.

Jeder Schritt prüft Datenbankrevision, Beitrag, Übersetzung, Blöcke, Mediendatei, Formular und Anfragen. Hinzu kommen eine neue Veröffentlichung und eine neue Anfrage. Für die [Wiederherstellung](recovery.md) wird das ursprüngliche Archiv mit dem alten Code in eine separate leere Datenbank eingespielt. Die gesicherten Daten müssen erhalten bleiben und spätere Testeinträge verschwinden. Stoppen Sie im Produktivbetrieb vorab die Schreibzugriffe oder vereinbaren Sie die Übernahme späterer Änderungen.

Vergleichen Sie `preflight_before` und `preflight_after`. Verbleibende Sperren oder ungeklärte Punkte führen zum Fehlschlag. Bei `--require-2` bestätigt `two_ready` alle sechs erfolgreichen Szenarien. GitHub benötigt ein veröffentlichtes Tag für die letzte 1.x ab 1.9.1. Für die Probe reicht eine lokale Kopie. Solange 1.3.1 das neueste Tag ist, bleibt die Veröffentlichung gesperrt. Für den Release Candidate wird ein Entwurf mit `--draft --prerelease` erstellt.

**Ergebnisse für Version 1.9.0.** Unter Windows waren alle sechs Upgrade- und Wiederherstellungstests mit SQLite 3.49.1 und PostgreSQL 17.6 erfolgreich. Bei 1.3.1 wies `schema_upgrade_required` auf Revision 028 hin. Nach der Migration auf 031 ergaben alle sechs Prüfungen `no_blockers_found`. Bei der Wiederherstellung blieben alle geprüften Beiträge und Anfragen aus den Sicherungen erhalten.

## Neuinstallation und Neustart

Vor dem Anlegen des Release-Entwurfs laufen die [Last- und Upgrade-Tests](../../.github/workflows/scale.yml) sowie die [Installationstests](../../.github/workflows/installation-rehearsal.yml). Letztere prüfen leere Verzeichnisse, Prozessneustarts, Upgrade, Wiederherstellung und Studio unter Linux und Windows. Lokal benötigen Sie die Abhängigkeiten aus dem Workflow einschließlich Chromium. Auf gehosteten Windows-Rechnern aktiviert `--tcp-fixture` einen Redis-Emulator.

Mit `--clean` werden beide Themes getrennt installiert, Studio in zehn Sprachen geöffnet und die Anwendungsprozesse neu gestartet. Unter Linux mit installiertem Redis können Sie mit `--redis-server` auf Docker verzichten.

```sh
python tests/compatibility/installation.py --clean --output clean-install.json
```

```sh
pnpm exec playwright install chromium
python tests/compatibility/installation.py --output installation-report.json
```

Prüfen Sie einen echten Neustart separat auf frisch eingerichteten Windows- und Linux-Testrechnern. Das Prüfprogramm erstellt Veröffentlichungen, Formulare und Anfragen. Installieren Sie 1.3.1 und führen Sie die Befehle auf demselben Rechner aus einer separaten Arbeitskopie des Kandidaten aus. Ersetzen Sie `https://cms.test` durch eine HTTPS-Adresse, deren Host auf die lokale IP des Rechners verweist. Für eine Testzertifizierungsstelle verwenden Sie `--ca`. Bewahren Sie dieselbe Nachweisdatei außerhalb der Installation auf. Wiederholen Sie alle Schritte für Studio auf einer eigenen Website mit einer anderen Nachweisdatei, dem Import von `examples/studio` und `--theme studio`.

Setzen Sie vorübergehend die Umgebungsvariablen `MDHAPS_ADMIN_EMAIL` und `MDHAPS_ADMIN_PASSWORD`. Prüfen Sie Anmeldung, Veröffentlichung und Eingang einer Anfrage.

Führen Sie auf jedem frisch installierten Windows- und Linux-Testserver `installed` und `rebooted` mit Version `2.0.0-rc.1` aus. Ergänzen Sie für Studio beide Befehle um `--theme studio`. Starten Sie dazwischen nur den Testserver neu. Starten Sie vor der zweiten Prüfung keine Dienste von Hand. Die Prüfung vergleicht Host- und Startkennungen, prüft den automatischen Start von API, Verwaltung, Theme und Plugin-Dienst sowie den Erhalt der Beiträge und Anfragen. Verwenden Sie pro Server eine eigene Protokolldatei.

Das Beispiel zeigt den vollständigen Ablauf ab einer älteren Version. Zum Test des Kandidaten selbst ändern Sie die Versionsnummer der ersten beiden Befehle und beenden die Prüfung nach dem Neustart.

```sh
python tests/compatibility/installation_probe.py installed --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Starten Sie das Betriebssystem manuell neu, setzen Sie die Variablen erneut und warten Sie auf die Dienste. Das Programm prüft den Neustart desselben Rechners.

```sh
python tests/compatibility/installation_probe.py rebooted --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Erstellen und prüfen Sie eine Sicherung, aktualisieren Sie die Website auf 2.0.0-rc.1 und prüfen Sie alte und neue Daten.

```sh
python tests/compatibility/installation_probe.py upgraded --origin https://cms.test --version 2.0.0-rc.1 --receipt ../machine.json --disposable-site
```

Stellen Sie den Code von 1.3.1 und die gesicherten Daten wieder her. Behalten Sie die Nachweisdatei.

```sh
python tests/compatibility/installation_probe.py restored --origin https://cms.test --version 1.3.1 --receipt ../machine.json --disposable-site
```

Prüfen Sie die ursprünglichen Veröffentlichungen und Anfragen. Daten, die erst mit dem Kandidaten angelegt wurden, müssen fehlen. Speichern Sie die Ergebnisse für jedes Betriebssystem und Theme. Der automatische Neustart von Prozessen belegt keinen Systemneustart.

Die Prüfung einer Version liefert eine Übersicht ohne Adressen, Rechner- oder Datensatzkennungen. Geben Sie je Betriebssystem eine eigene Datei für den Kandidaten an. Rückgabecode 0 setzt beide Systeme und zwei verschiedene Starts pro Rechner voraus. Prüfen Sie die Echtheit der Dateien gesondert.

```sh
python tests/compatibility/reboot_report.py --version 2.0.0-rc.1 ../windows-rc.json ../linux-rc.json
```

## Protokoll der drei Pilotprojekte

Speichern Sie die Datei außerhalb des Repositorys. Tragen Sie für Dienstleistungsseite, Redaktion und Katalog unterschiedliche anonyme Kennungen und Belegnummern für Genehmigungen und Prüfungen ein. Erfassen Sie vereinbarte RTO und RPO in Sekunden, UTC-Startdatum, 30 aufeinanderfolgende Tage und tägliche Berichtnummern. Vermerken Sie täglich offene kritische Fehler, bestätigte Datenverluste und ungeklärte Lücken. Tragen Sie erst nach Abgleich Nullen ein.

Übertragen Sie alte Einträge in die neue Vorlage. Tragen Sie die Messwerte in `actual_rto_seconds` und `actual_rpo_seconds` ein. Sie müssen die vereinbarten Grenzen einhalten. Belegen Sie für jedes Projekt alle vier Prüfungen der Vorlage.

```bash
python tests/compatibility/pilot_readiness.py --template ../pilots.json
python tests/compatibility/pilot_readiness.py --check ../pilots.json
```

Die Prüfung verlangt eine bestätigte Anfrage oder Veröffentlichung, keine Verluste oder Lücken im Zeitraum und keine offenen kritischen Fehler am Ende. Leere Vorlagen fallen durch. Das Team prüft Genehmigungen und Belege und entscheidet über die Freigabe.
