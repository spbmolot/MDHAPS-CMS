# Quellcode und Handbuch veröffentlichen

## Downloads auswählen

Laden Sie alle Dateien für dieselbe Version von der [MDHAPS-Release-Seite](https://github.com/spbmolot/MDHAPS-CMS/releases) herunter. Die folgenden Dateinamen gelten für Version `1.3.1`.

| Datei                          | Zweck                                                                          |
| ------------------------------ | ------------------------------------------------------------------------------ |
| `mdhaps-1.3.1.tar.gz`          | Linux-Quellpaket mit Installern und Konfigurationsbeispielen                   |
| `mdhaps-1.3.1.zip`             | Dieselben Dateien im ZIP-Format für Windows                                    |
| `manifest.json`                | Git-Revision, Werkzeugversionen, Pfade, Größen, Rechte und SHA-256 jeder Datei |
| `SHA256SUMS`                   | Prüfsummen für beide Quellarchive und das Manifest                             |
| `mdhaps-1.3.1-docs.zip`        | Offline-Handbuch in zehn Sprachen                                              |
| `mdhaps-1.3.1-docs.zip.sha256` | Prüfsumme des Handbuchs                                                        |

Nutzen Sie die projektspezifischen Dateien. Die automatisch von GitHub erzeugten Quellarchive können abweichende Inhalte und Prüfsummen haben. Die Installation lädt Abhängigkeiten über das Netz. Entpacken Sie zum Offline-Lesen das komplette Handbucharchiv und öffnen Sie `index.html` im entstandenen Ordner.

## Download prüfen

Laden Sie das Plattformarchiv und `SHA256SUMS` in denselben Ordner. Prüfen Sie vor dem Installationsstart Repository, Tag und Herkunft der Prüfsummen. Eine Prüfsumme erkennt Beschädigungen, belegt allein aber keine Herausgeberidentität. Stoppen Sie bei Abweichungen und laden Sie zusammengehörige Dateien desselben Releases erneut herunter.

Führen Sie unter Linux diese Befehle im Downloadordner aus. Für die gemeinsame Prüfung aller drei Dateien laden Sie beide Archive und das Manifest herunter und führen `sha256sum --check SHA256SUMS` aus.

```bash
grep -F '  mdhaps-1.3.1.tar.gz' SHA256SUMS | sha256sum --check --strict &&
  tar -xzf mdhaps-1.3.1.tar.gz
```

Verwenden Sie unter Windows PowerShell. Wählen Sie einen unbenutzten Entpackpfad.

```powershell
$archive = "mdhaps-1.3.1.zip"
$expected = (Get-Content SHA256SUMS | Where-Object { $_.EndsWith("  $archive") })
if (@($expected).Count -ne 1) { throw "Missing or duplicate checksum" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $expected.Split(" ")[0]) {
    throw "SHA-256 mismatch"
}
Expand-Archive -LiteralPath $archive -DestinationPath .\mdhaps-download
```

Öffnen Sie nach der Prüfung `mdhaps-1.3.1` und folgen Sie der [Installationsanleitung](installation.md). Bewahren Sie Manifest und Archiv auf, damit Sie bei einem Rollback genau diese Programmversion wiederherstellen können.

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
python tools/release/source.py build --tag v1.3.1 --output dist/candidate
python tools/release/source.py verify --tag v1.3.1 --output dist/candidate
```

Das Werkzeug vergleicht Pfade, Dateitypen, Modi und Inhalte beider Archive mit Git. Es lehnt Verknüpfungen, Namenskollisionen bei unterschiedlicher Großschreibung, lokale Umgebungsdateien und gängige Laufzeitdaten in Quellverzeichnissen ab. Prüfen Sie Änderungen vor dem Push von Hand. Ein Pfadfilter erkennt keine im Quellcode eingebetteten Geheimnisse. Prüfen Sie auch [Lizenzierung und Urhebernachweise](licensing.md).

## Prüfungen und Entwürfe auf GitHub

1. Die [CI](../../.github/workflows/ci.yml) prüft das Update mit SQLite, die [Rollback-Prüfung](../../.github/workflows/profile.yml) mit PostgreSQL und Zugriff auf die Website über nginx. Beide Tests starten mit dem Code von `v1.0.0`, aktualisieren das Schema von `026` auf `028` und prüfen, ob sich die vorherige Version samt Daten wiederherstellen lässt. Um den SQLite-Test lokal zu wiederholen, führen Sie `python deploy/installers/recovery_drill.py --require-node-build` in einem Git-Klon mit dem Release-Tag aus.
2. Testen Sie Kandidaten durch manuellen Start von [Source distribution](../../.github/workflows/distribution.yml) in Actions. Linux und Windows bauen und prüfen beide Archive, entpacken das native Format, prüfen Installationsvoraussetzungen und installieren Abhängigkeiten gemäß Lockfile.
3. Suchen Sie in den CI-Ergebnissen `mdhaps-source-Linux`, `mdhaps-source-Windows` und `mdhaps-offline-manual`. Artefakte bleiben 14 Tage erhalten. Ein manueller Lauf endet ohne Release-Erstellung.
4. Erst nach der Release-Entscheidung übertragen Sie für den geprüften Commit ein neues Tag wie `v1.3.1`. Schützen Sie `v*`-Tags durch Repository-Regeln. Die Tag-Erstellung startet CI sowie Upgrade- und Rollback-Test erneut. Bei Erfolg prüft ein separater Job mit `contents: write` die Manifeste, Prüfsummen und den markierten Commit. Er hängt Dateien aus einem Quellbuild und dem separaten Handbuchbuild an einen [unveröffentlichten Entwurf](https://cli.github.com/manual/gh_release_create).
5. Öffnen Sie den Entwurf, prüfen Sie die Anhänge und ergänzen Sie Migrations- und Rollback-Anleitungen in den Release-Hinweisen. Prüfen Sie bei unterbrochenem Upload zuerst vorhandene Teilentwürfe. Ein Projektbetreuer veröffentlicht das Release. [Veröffentlichung von npm-Paketen](../../.github/workflows/release.yml) und [Serverupdates](../../.github/workflows/deploy.yml) sind separate Vorgänge.

Beide Prüfungen decken zusätzlich `1.2.0` → `1.3.0` und das Update von `1.3.0` auf den aktuellen Stand ohne Schemaänderung ab. Testen Sie das letzte Update und die Rückkehr zur alten Version lokal mit dem folgenden Befehl. Vergleichen Sie Inhalte, Dateien und Quellzuordnungen.

```sh
python deploy/installers/recovery_drill.py --from-ref v1.3.0 --require-node-build
```
