# Themes erstellen und wechseln

## Frontend wählen

Ein Theme besteht aus einer Next.js-Anwendung und einem Manifest `theme.json`. Der Websiteprozess liefert Seiten aus. Die API prüft Funktionen anhand des aktiven Manifests. Die Theme-Auswahl im Adminbereich ändert die Konfiguration. Stellen Sie das passende Frontend separat bereit und leiten Sie den Verkehr dorthin. Der Standardinstaller startet das Standard-Theme.

| Theme   | Ort              | Lokaler Port | Seitenblöcke                                                                                           |
| ------- | ---------------- | ------------ | ------------------------------------------------------------------------------------------------------ |
| Default | `themes/default` | `3010`       | `hero`, `features`, `text`, `gallery`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`, `cta` |
| Studio  | `themes/studio`  | `3012`       | `hero`, `service_grid`, `stats`, `faq`, `quote`, `steps`, `pricing`, `container`                       |

Ein `container` enthält 1–12 Abschnitte in der Liste `blocks`. Eine weitere Ebene von Containern ist möglich. `hero` und `service_grid` bleiben auf der obersten Ebene. Für Übersetzungen gelten dieselben Regeln.

Default enthält Blog, Inhaltsseiten und Suche. Studio bietet einen Leistungskatalog mit Fachprofilen und Beratungen. Beide unterstützen zehn Oberflächensprachen. Wörterbücher liefern die Beschriftungen, das CMS die übersetzten Inhalte. Prüfen Sie den [Übersetzungsablauf](translations.md), wenn die Oberfläche die Sprache wechselt, ein Artikel jedoch im Original bleibt.

## Default lokal starten

Initialisieren Sie die API auf `8020`. Führen Sie nach Installation der Abhängigkeiten im Projektstamm diese Befehle aus. Nutzen Sie unter Windows einen großen Laufwerksbuchstaben. Die Paketskripte wählen webpack.

```bash
pnpm --filter @mdhaps/sdk build
pnpm --filter @mdhaps/theme-default dev
```

Veröffentlichen Sie eine Standardseite, öffnen Sie ihre lokalisierte URL und prüfen Sie Titel, Links und Medien. Rufen Sie beim Theme-Prozess `/api/theme-runtime` ab. Die Werte `theme`, `version`, `locales`, `reservedSlugs` und `pageBlocks` beschreiben den tatsächlichen Build.

- Setzen Sie vor dem Build `NEXT_PUBLIC_API_URL` auf die vom Browser erreichbare Origin ohne `/api`. Der kompilierte Browsercode behält diesen Wert. Bauen Sie das Theme nach Änderungen neu.
- Setzen Sie beim Start `MDHAPS_API_URL` auf die serverseitige Adresse einschließlich `/api`. Halten Sie private Adressen und Zugangsdaten aus den Browsereinstellungen heraus.
- Für sofortige Aktualisierungen in Default setzen Sie `THEME_REVALIDATE_URL` in der API auf den Theme-Endpunkt `/api/revalidate`. Verwenden Sie dasselbe private `REVALIDATE_SECRET` in beiden Diensten. Beim Veröffentlichen prüft die API den benachbarten Laufzeit-Endpunkt. Siehe [Konfiguration](configuration.md).

## Studio isoliert testen

Für eine schnelle wiederholbare Demo eignen sich temporäre API-Installationen. Aktivieren Sie die Python-Umgebung, installieren Sie die Projektabhängigkeiten und führen Sie diese Befehle im Projektstamm aus. Der Test importiert das Beispiel, startet ein gebautes Theme und prüft echte Seiten in Chromium. Profilantworten werden simuliert.

```bash
pnpm --filter @mdhaps/codegen build
node examples/studio/types.mjs --check
pnpm --filter @mdhaps/theme-studio build
pnpm exec playwright install chromium
python examples/studio/smoke.py
```

Für eine dauerhafte Demo nutzen Sie eine leere API-Installation auf `8021` mit eigener Datenbank, Konfiguration, Uploads und Geheimnissen. Erlauben Sie die Browser-Origin in den API-Einstellungen. Starten Sie Studio im Projektstamm in einem separaten Terminal.

```powershell
$env:NEXT_PUBLIC_API_URL = 'http://127.0.0.1:8021'
pnpm --filter @mdhaps/theme-studio build
$env:MDHAPS_API_URL = 'http://127.0.0.1:8021/api'
pnpm --filter @mdhaps/theme-studio start
```

Studio ruft Inhalte bei jeder Anfrage ab. Setzen Sie `THEME_RUNTIME_URL` in der API auf `http://127.0.0.1:3012/api/theme-runtime`. Lassen Sie `THEME_REVALIDATE_URL` für diese Installation ungesetzt. Prüfen Sie, ob die Laufzeitantwort Studio ausweist. Hinterlegen Sie das Zugriffstoken des Zieladministrators in `MDHAPS_TOKEN`. Führen Sie in `core/api` jeden Vorschaubefehl aus, prüfen Sie den Plan und führen Sie erst dann den zugehörigen Befehl mit `--apply` aus. Auf einem leeren Ziel werden sechs Beispieleinträge und 54 Übersetzungen veröffentlicht.

```bash
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json
python -m scripts.site_bundle import ../../examples/studio/site.json --url http://127.0.0.1:8021 --content ../../examples/studio/content.json --apply
python ../../examples/studio/translations.py --url http://127.0.0.1:8021
python ../../examples/studio/translations.py --url http://127.0.0.1:8021 --apply --set-source-ru
```

Die Option `--set-source-ru` ändert die Standardsprache der gesamten Website. Verwenden Sie sie nur für die Demo mit russischen Originalen. Die gemeinsame Mindestdauer steht in `minimum_weeks`, die Fachkraft in `specialist`. Für Angaben ohne Wochenzahl nutzen Sie das übersetzbare Feld `duration`.

Prüfen Sie `/services/house` und `/specialists/vera`, wechseln Sie auf Arabisch und testen Sie das Beratungsformular in einer isolierten Versandumgebung. Lassen Sie bei weiteren Profilimporten `--content` weg, um Adresskonflikte zu vermeiden.

## Variante entwickeln und bereitstellen

1. Kopieren Sie ein bestehendes Theme ohne Builds, Abhängigkeiten und Umgebungsdateien in ein neues Verzeichnis unter `themes/`. Verwenden Sie eindeutige Paketnamen und Verzeichniskennungen. Passen Sie Manifest, Laufzeit-Endpunkt, Skripte und Port an. Die API muss das Verzeichnis über `THEMES_DIR` sehen können.
2. Implementieren Sie jeden deklarierten Block im Renderer, reservieren Sie feste Anwendungsrouten und aktualisieren Sie die Wörterbücher. Vergleichen Sie das Ergebnis mit dem [visuellen Editor](visual-editor.md). Generieren Sie Typen gemäß [API-Leitfaden](api.md). Testen Sie eine lange Übersetzung auf dem Smartphone, eine fehlende Übersetzung und einen verlinkten unveröffentlichten Eintrag.
3. Prüfen Sie, ob ein fehlender Slug HTTP 404 liefert. Vermeiden Sie `loading.tsx` oberhalb von Routen mit `notFound()`, da Streaming bereits HTTP 200 gesendet haben kann. Halten Sie Entwurfsvorschauen aus öffentlichen Caches heraus.
4. Sichern Sie die Website. Stellen Sie den neuen Renderer zuerst auf einem freien Port bereit, prüfen Sie seine Funktionen und stellen Sie dann Einstellungen und Proxy-Routing gemeinsam um. Bewahren Sie alten Build und Konfiguration für die Rückkehr auf. Eine abgelehnte Veröffentlichung kann bedeuten, dass der bereitgestellte Renderer einen gewünschten Seitenblock nicht unterstützt.

Beide Themes berücksichtigen die aktiven Sprachen aus den zehn integrierten Sprachen. Prüfen Sie die URL ohne Präfix für die Hauptsprache. Fehlt eine Übersetzung, prüfen Sie Original und `canonical`. In `hreflang` gehören nur verfügbare veröffentlichte Fassungen. Setzen Sie `NEXT_PUBLIC_SITE_URL` auf die öffentliche Adresse. Vergleichen Sie Titel und Links vor der Veröffentlichung und nach dem Zurückziehen der Übersetzung.
