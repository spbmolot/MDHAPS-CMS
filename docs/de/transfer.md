# Import und Testumgebung

## Export vorbereiten

Sichern Sie die Website und führen Sie `init_db.py` für die Migration `028` aus. Öffnen Sie `/transfer` mit `content:write`. Für den gesamten Upload in UTF-8 gelten maximal 8 MiB, 1.000 Quelldatensätze einschließlich übersprungener Zeilen und 120.000 Zeichen pro Feld. Teilen Sie größere Exporte nach Datum oder API-Seite auf. Die bisherige API ohne `migration: true` erlaubt 2 MiB und 200 Datensätze.

Exportieren Sie nur Inhalte, die Sie weitergeben dürfen. Entfernen Sie vor dem Hochladen Geheimnisse und persönliche Daten. Der Assistent erkennt das Format an der Struktur und überspringt erkannte private, passwortgeschützte und systeminterne Einträge. Vermeiden Sie gemischte Formate, DTDs und Entitätsdeklarationen in XML. Neue Beispiele finden Sie in `examples/migration/`.

| Quelle | Zu speichernde Daten | Beispiel |
| --- | --- | --- |
| [WordPress WXR](https://wordpress.org/documentation/article/tools-export-screen/) | Wählen Sie unter „Werkzeuge → Daten exportieren“ Beiträge oder Seiten als XML aus. | `examples/studio/wordpress-demo.xml` |
| WordPress REST [posts](https://developer.wordpress.org/rest-api/reference/posts/) / [pages](https://developer.wordpress.org/rest-api/reference/pages/) | Speichern Sie die JSON-Antwort mit `type`, `link`, `title.rendered` und `content.rendered`. | `wordpress-rest.json` |
| [Ghost](https://ghost.org/help/exports/) · [JSON](https://docs.ghost.org/migration/custom) | Verwenden Sie `data.posts` oder `db[0].data.posts`. HTML hat Vorrang. Prüfen Sie vereinfachte Lexical-, Mobiledoc- und Textinhalte auf fehlende Karten. | `ghost.json` |
| [Drupal JSON:API](https://www.drupal.org/docs/core-modules-and-themes/core-modules/jsonapi-module/fetching-resources-get) | Speichern Sie `data` für `node--article` oder `node--page` mit `attributes.body` und `path.alias`. Bevorzugen Sie verarbeiteten Text. | `drupal.json` |
| [Joomla Web Services](https://manual.joomla.org/docs/next/web-services-api/) | Nutzen Sie `data` aus `/api/index.php/v1/content/articles` mit `attributes.text` oder `introtext` und `fulltext`. Wählen Sie nur öffentliche Artikel. | `joomla.json` |
| [JSON Feed](https://www.jsonfeed.org/version/1.1/) / [RSS 2.0](https://www.rssboard.org/rss-specification) / [Atom](https://www.rfc-editor.org/rfc/rfc4287.html) | Verwenden Sie `items` mit `content_html` oder `content_text`, RSS-Elemente `item` mit `content:encoded` oder Atom-Einträge `entry` mit `content`. Prüfen Sie automatisch ermittelte Titel und Einträge, die nur eine Zusammenfassung enthalten. | `jsonfeed.json` / `rss.xml` / `atom.xml` |
| CSV / JSON | Geben Sie `title` und `body` oder `content` an. Verwenden Sie CSV mit Kopfzeile, ein JSON-Array oder ein Objekt mit `items`. Geben Sie nach Möglichkeit die alte `url` an. | ↓ |

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

## Optionaler WordPress-Export über die Befehlszeile

Starten Sie den Befehl in `core/api` und ersetzen Sie die Beispieladresse durch die öffentliche Basisadresse der Website. Unterstützt werden öffentliche Beiträge und Seiten ohne Passwort über HTTPS auf Port 443. Anmeldungen, Proxys und Weiterleitungen werden nicht unterstützt.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ./wp-export --media
```

Wiederholen Sie bei einer Unterbrechung den Befehl mit `--resume`. Verwenden Sie für andere Filter oder Daten einen neuen Ordner. Wählen Sie `--types posts pages`, einen UTC-Zeitraum wie `--after 2024-01-01 --before 2025-01-01` oder eine Grenze wie `--limit 500`. Weitere Optionen bietet `--help`. Wählen Sie für die Inhalte eine oder mehrere Dateien `part-*.json` aus demselben Exportlauf. Der Assistent führt sie nach Nummern zusammen. Die gesamte Auswahl darf 8 MiB und 1.000 Einträge nicht überschreiten.

Mit `--media` kann das Werkzeug JPEG-, PNG-, WebP- und GIF-Bilder aus `wp-content/uploads` derselben Website für `img src` und `featured_media` speichern. Pro Datei gelten 8 MiB und 25 MP. Mit `--media-limit` begrenzen Sie die URLs auf 1 bis 1.000. Bewahren Sie `media-map.json` und `media/` zusammen auf.

## Prüfen und importieren

1. Prüfen Sie bereinigtes HTML, Warnungen und Pflichtfelder. Titel und Inhalt dürfen nicht leer sein. Skripte, nicht unterstützte Auszeichnungen und unsichere Links werden entfernt.
2. Prüfen Sie die Umschrift kyrillischer Zeichen und reservierte Adressen. Wählen Sie bei Konflikten einen freien Namen. Der Assistent überschreibt keine vorhandenen Inhalte.
3. Bereits importierte Inhalte werden auch nach Umbenennungen übersprungen. Bei WordPress-Exporten über WXR und CLI bilden die Website-Adresse und die Datensatz-ID einen stabilen Schlüssel, sofern beide vorliegen. Andernfalls dient die alte absolute URL oder bei fehlender URL ein Fingerabdruck zum Abgleich. Vergleichen Sie mit `changed` markierte Versionen manuell.
4. Um zugeordnete Bilder zu kopieren, wählen Sie den gesamten Exportordner separat aus und bestätigen Sie den Upload mit `media:write:own`. Der Server ruft keine externen URLs ab. Bei Abbruch bleiben hochgeladene Dateien in der gemeinsamen Mediathek.
5. Importieren Sie die ausgewählten Entwürfe in Gruppen von 50. Wiederholen Sie die Vorschau bei Änderungen am Ziel. Für Default werden URL-Verweise auf ausgewählte und bereits importierte Inhalte für Beiträge auf `/blog/slug` und für Seiten auf `/slug` umgestellt. Prüfen Sie andere Links manuell.
6. Laden Sie den URL-Bericht als CSV oder JSON herunter. Prüfen und veröffentlichen Sie die Entwürfe separat, bevor Sie Weiterleitungen einrichten. Prüfen Sie eigene Themes und Studio gesondert. Studio erfordert `blocks` für Seiten und hat keinen Blog.

Planen Sie Dateien, Benutzer, Themes, Kommentare, Übersetzungen und Einstellungen separat ein. Sie werden nicht automatisch übertragen.

## Ausgewählte Änderungen vorbereiten

Grenzen Sie unter `/sandbox` die Auswahl auf 1–1.000 Einträge ein. Erstellen Sie eine Kopie, bearbeiten Sie Felder oder Blöcke, vergleichen Sie geänderte Pfade und prüfen Sie die Vorschau. Verknüpfte Studio-Leistungen können weiterhin Live-Daten anzeigen. Die Kopie umfasst ausgewählte Inhalte und eignet sich nicht als vollständige Serversicherung.

Geben Sie Änderungen frei, prüfen Sie Zieladressen und übernehmen Sie mit `content:publish` nur die Auswahl. Veröffentlichte Einträge werden auf der Website aktualisiert, Entwürfe bleiben Entwürfe. Beheben Sie vor erneutem Versuch Konflikte mit der aktuellen Version. Entfernen der Testumgebung macht übernommene Änderungen nicht rückgängig. Nutzen Sie dafür den [Versionsverlauf](content.md).
