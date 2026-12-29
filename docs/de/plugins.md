# Plugins entwickeln und bereitstellen

## Zwei Einstiegsbeispiele

Der separate Prozess `core/plugin-host` lädt JavaScript- und Python-Module und bedient API-Anfragen. Geladene Module laufen mit den Rechten des Dienstkontos. Prüfen Sie vor dem Dienststart Quellcode und Abhängigkeiten. Nutzen Sie eine Testwebsite mit Standardinhaltstyp `post`.

1. Installieren Sie im Projektstamm die Abhängigkeiten und aktivieren Sie die Python-Umgebung. Erzeugen Sie im privaten Terminal für den Test ein zufälliges `PLUGIN_HOST_SECRET`, etwa mit folgendem Befehl. Übergeben Sie den Wert beiden Prozessen über deren Umgebung. Speichern Sie ihn weder in Git noch in Protokollen.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Setzen Sie `PLUGIN_HOST_URL=http://127.0.0.1:8030` in der API-Umgebung. Starten Sie nach Konfiguration beider Werte die API neu. Läuft die Website ohne Plugins, lassen Sie beide Plugin-Variablen ungesetzt. Siehe [Konfiguration](configuration.md).
3. Nutzen Sie für die beiden geprüften Beispiele ein neues Verzeichnis. Führen Sie die folgenden PowerShell-Befehle im Projektstamm aus, nachdem Sie `PLUGIN_HOST_SECRET` in diesem Terminal gesetzt haben. Verwenden Sie bei jedem weiteren Lauf ein unbenutztes Verzeichnis.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. Prüfen Sie in einem zweiten Terminal `GET http://127.0.0.1:8030/health`. Öffnen Sie als Administrator Plugins, wählen Sie Mit Server synchronisieren und aktivieren Sie `seo` und `reading-time`. Laden Sie den Adminbereich neu, um die Funktionen zu aktualisieren. Wiederholen Sie Dienstneustart und Synchronisierung bei jeder Plugin-Dateiänderung.

## Ergebnis prüfen

- Speichern Sie einen Entwurf mit Titel und einem Absatz in `body`. Lassen Sie `meta_title` und `meta_description` leer. Das SEO-Plugin füllt leere Felder und bewahrt manuelle Eingaben. Konfigurieren Sie `siteUrl` und rufen Sie über die CMS-API `GET /api/ext/seo/sitemap.xml` ab. Prüfen Sie, dass keine Entwurfsadresse erscheint.
- Das Python-Beispiel schreibt `meta.reading_minutes`. Setzen Sie `maxWords` auf einen kleinen positiven Wert und versuchen Sie, einen längeren Beitrag zu speichern. Erwarten Sie einen Validierungsfehler und eine unveränderte Vorversion. Setzen Sie das Limit auf null zurück.
- Der Schätz-Endpunkt benötigt eine Redaktionssitzung. Setzen Sie in Bash `MDHAPS_TOKEN` auf das gemäß [API-Leitfaden](api.md) erhaltene Benutzerzugriffstoken. Bei Standardgeschwindigkeit enthält das Ergebnis drei Wörter und eine Minute.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Katalog der Beispiele

Das Verzeichnis `examples/plugins` enthält die geprüften Beispiele aus der folgenden Tabelle. Jeder Ordner enthält eine `README.md` mit Installationsschritten, Einstellungen und Grenzen. Kopieren Sie die benötigten Ordner nach `PLUGINS_DIR`, starten Sie anschließend den Dienst neu, synchronisieren und aktivieren Sie die Plugins wie oben beschrieben. Schaltflächen in den Editoren und in der Medienbibliothek erscheinen nach dem Neuladen der Verwaltungsoberfläche und erfordern Redakteursrechte. Python-Beispiele laufen mit dem Interpreter aus `PLUGIN_PYTHON`.

| Plugin              | Laufzeit   | Einsatzort                                            | Funktion                                                                                                                                                                                  |
| ------------------- | ---------- | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ai-assistant`      | JavaScript | Inhaltseditor, Übersetzungseditor, Medienbibliothek   | Schlägt Übersetzungen, Umformulierungen, SEO- und Open-Graph-Texte sowie Bildbeschreibungen über Ollama oder eine OpenAI-kompatible API vor. Ein Mensch prüft und speichert das Ergebnis. |
| `atom`              | JavaScript | `GET /api/ext/atom/feed.xml`                          | Liefert einen Atom-1.0-Feed mit den 20 neuesten veröffentlichten Beiträgen.                                                                                                               |
| `brand-dictionary`  | JavaScript | Inhaltseditor                                         | Prüft den Text gegen bevorzugte Markenbegriffe, ohne den Entwurf zu ändern.                                                                                                               |
| `image-palette`     | JavaScript | Medienbibliothek                                      | Ermittelt die zwei häufigsten Farben eines Bildes und kopiert sie als HEX-Codes.                                                                                                          |
| `indexnow`          | JavaScript | Nach dem Veröffentlichen, Ändern und Zurückziehen     | Meldet Suchmaschinen über IndexNow die Adresse eines geänderten Beitrags.                                                                                                                 |
| `json-feed`         | JavaScript | `GET /api/ext/json-feed/feed.json`                    | Liefert einen JSON-Feed-1.1-Feed mit den 20 neuesten veröffentlichten Beiträgen.                                                                                                          |
| `json-ld`           | JavaScript | `GET /api/ext/json-ld/post/:slug`                     | Liefert das schema.org-Markup Article als JSON-LD für einen veröffentlichten Beitrag: Überschrift, Daten, Autor und Bild.                                                                 |
| `markdown-export`   | Python     | Inhaltseditor                                         | Lädt den aktuellen Artikel als Markdown herunter, ohne Änderungen zu speichern.                                                                                                           |
| `photo-redaction`   | JavaScript | Medienbibliothek                                      | Verdeckt ausgewählte Bereiche mit deckenden schwarzen Rechtecken auf einer neuen PNG-Kopie.                                                                                               |
| `photo-studio`      | JavaScript | Medienbibliothek                                      | Erstellt ein 16:9-Titelbild, eine quadratische Miniatur und eine WebP-Kopie in der Medienbibliothek.                                                                                      |
| `reading-time`      | Python     | Beim Speichern, `POST /api/ext/reading-time/estimate` | Schreibt `meta.reading_minutes` für Beiträge und kann eine Wortgrenze durchsetzen.                                                                                                        |
| `rss`               | JavaScript | `GET /api/ext/rss/feed.xml`                           | Liefert einen RSS-2.0-Feed mit den 20 neuesten veröffentlichten Beiträgen.                                                                                                                |
| `seo`               | JavaScript | Beim Speichern, `GET /api/ext/seo/sitemap.xml`        | Füllt leere Felder `meta_title` und `meta_description` von Beiträgen und liefert die Sitemap.                                                                                             |
| `text-stats`        | JavaScript | Inhaltseditor                                         | Zählt Wörter oder Zeichen in jedem Textfeld, ohne den Entwurf zu ändern.                                                                                                                  |
| `translation-check` | Python     | Übersetzungseditor                                    | Findet Zahlen und Platzhalter, die in einem übersetzten Feld fehlen.                                                                                                                      |
| `typographer`       | Python     | Inhaltseditor                                         | Zeigt eine Vorschau russischer Anführungszeichen und Gedankenstriche, ohne die Quelle zu ändern.                                                                                          |
| `utm-builder`       | JavaScript | Inhaltseditor                                         | Erstellt Kampagnenlinks mit UTM-Parametern, ohne den Entwurf zu ändern.                                                                                                                   |
| `watermark`         | JavaScript | Medienbibliothek                                      | Speichert eine signierte WebP-Kopie in der Medienbibliothek und lässt das Original unverändert.                                                                                           |

## Plugin schreiben

Starten Sie für ein JavaScript-Grundgerüst den interaktiven Generator. Er erstellt im Arbeitsverzeichnis ein neues Verzeichnis. Kopieren Sie das geprüfte Verzeichnis nach `PLUGINS_DIR`. Typen finden Sie in `packages/plugin-api`, eine Implementierung in `examples/plugins/seo`.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Für Python erstellen Sie einen Ordner `title-check` mit diesen beiden Dateien. Sein Name muss `slug` entsprechen. Wählen Sie einen Interpreter, in dem die Plugin-Abhängigkeiten bereits installiert sind.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

Testen Sie einen Titel mit zwei Buchstaben und einen längeren. Der erste Speicherversuch sollte mit `422` fehlschlagen. Ein Hook vor dem Speichern kann Ersatzwerte für `fields` und `meta` liefern. Erhalten Sie dabei alle nicht betroffenen Werte. Die API verwaltet `slug` und `status`. Halten Sie die Laufzeit des Hooks kurz, da er innerhalb der Speichertransaktion läuft. Nutzen Sie für unabhängige Integrationen nach dem Commit [Webhooks](api.md).

## Version paketieren und freigeben

1. Prüfen Sie den Quellcode vor dem Paketieren. Die Validierung führt das Modul aus. Standardmäßig nutzt das Werkzeug `examples/plugins`. Ein anderes übergeordnetes Verzeichnis geben Sie mit `--source` an. Führen Sie zusätzliche Skripte und Daten explizit in `releaseFiles` auf. Lassen Sie Zugangsdaten außerhalb des Archivs.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. Prüfen Sie bei signierten GitHub-Releases vor dem Entpacken Prüfsumme, Aussteller und Workflow-Identität. Setzen Sie das vertrauenswürdige Repository und die Version ein. Arbeiten Sie im Verzeichnis der drei heruntergeladenen Dateien.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Stoppen Sie den Dienst und kopieren Sie den geprüften Ordner. Bei `NODE_ENV=production` listen Sie die exakt freigegebenen Versionen in `PLUGINS_DIR/approved.json` auf. Nehmen Sie nur geprüfte Plugins auf. Ein leeres Array deaktiviert alle Plugins. Die Liste prüft Identität und Version. Beschränken Sie Schreibzugriffe auf das Bereitstellungskonto.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. Starten Sie neu, synchronisieren und aktivieren Sie das Plugin und testen Sie vor Veröffentlichung einen Entwurf. Ist eine konfigurierte Pflichtprüfung nicht ausführbar, kann das Speichern `503` liefern. Prüfen Sie Dienstprotokoll, freigegebene Version, gemeinsames Geheimnis und Interpreter. Stellen Sie für den Rollback das alte Plugin-Verzeichnis und die Freigaben gemeinsam wieder her, starten Sie neu und synchronisieren Sie erneut.

## Kompatibilität von Themes und Erweiterungen

Senden Sie vor der Bereitstellung das vollständige Manifest an `POST /api/themes/check-compatibility` oder `POST /api/plugins/check-compatibility`. Die Prüfung liefert Versionen und Fähigkeiten. Bei `409 extension_incompatible` korrigieren Sie die Anforderungen oder wählen eine kompatible Version. Es folgen Beispiele für Theme und Plugin.

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "sdk": ">=1.0.0 <2.0.0",
    "capabilities": ["content", "i18n", "forms", "previewRoutes"]
  }
}
```

```json
{
  "requires": {
    "cms": ">=1.8.0 <2.0.0",
    "api": ">=1.8.0 <2.0.0",
    "pluginApi": ">=1.2.0 <2.0.0",
    "capabilities": ["hooks", "python"]
  }
}
```

Verwenden Sie stabile Versionen `x.y.z`. Unterstützt werden `=`, `>`, `>=`, `<`, `<=`, `^` und `~`. Alle durch Leerzeichen getrennten Bedingungen müssen gelten. Geben Sie nur benötigte Funktionen aus der Liste für Ihren Typ an.

```text
theme   content i18n pageBlocks forms previewRoutes menus
plugin  hooks routes adminActions contentTypes fields python settings
```

Ältere Manifeste ohne `requires` und die Schlüssel `mdhapsVersion` und `requires.mdhaps` werden noch akzeptiert. Übertragen Sie beim Update die Bedingung nach `requires.cms`, ergänzen Sie getestete Bereiche, erhöhen Sie die Plugin-Version und aktualisieren Sie `approved.json`. Prüfen Sie Synchronisierung und Speichern eines Entwurfs vorab auf dem Testsystem.
