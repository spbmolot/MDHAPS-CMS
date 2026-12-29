# Import und Testumgebung

**`2.0.0-beta.3` wurde noch nicht veröffentlicht. Verwenden Sie ausschließlich eine isolierte Testkopie. Bewahren Sie den bisherigen Code auf, sichern Sie die Daten und testen Sie die Rückkehr zur alten Version vor dem Update.**

[MDHAPS 2.0.0-beta.3](releases.md) prüft vor dem Import über eine Domain, ob Sie die Quellwebsite kontrollieren. Während der Prüfung der Inhalte bleiben die Bilder privat. Installieren Sie API und Verwaltungsoberfläche aus derselben Version.

Sichern Sie die Website und führen Sie die Migrationen bis einschließlich `032` mit `init_db.py` aus. Öffnen Sie `/transfer` mit `content:write`. Für die Übertragung per Domain benötigen Sie zusätzlich `settings:manage` und Redis. Auch für die Zwischenablage von Bildern aus Dateien benötigen Sie Redis.

## Wer Inhalte übertragen darf

Übertragen Sie Ihre eigene Website oder handeln Sie im Auftrag des Betreibers. Vereinbaren Sie mit dem Auftraggeber Quellen, Ziel, Inhalte, Bilder und Aufbewahrungsdauer. Die Domainprüfung belegt die technische Kontrolle. Prüfen Sie die Zustimmung der Urheber und die Lizenzbedingungen gesondert. Umgehen Sie keine Anmeldungen, CAPTCHAs, Zugriffsbeschränkungen oder Verbote automatisierter Downloads.

Bestätigen Sie Ihre Befugnis nur, wenn folgende Aussage zutrifft.

> Ich darf die ausgewählten Inhalte und Bilder übertragen und die darin enthaltenen personenbezogenen Daten verarbeiten. Ich habe die Nutzungsbedingungen der Quelle und den Umfang meines Auftrags geprüft.

Die Übertragung läuft auf Ihrer MDHAPS-Installation. Speichern Sie Exporte und Berichte außerhalb von Git und öffentlichen Verzeichnissen. Entfernen Sie Passwörter, Schlüssel, Zahlungsdaten, Kundenlisten und unnötige personenbezogene Daten. Prüfen Sie auch Bildunterschriften und Metadaten. Beschränken Sie den Zugriff auf die Beteiligten. Löschen Sie Kopien, sobald sie nicht mehr benötigt werden.

## Übertragung per Domain

Geben Sie `example.org` oder die vollständige Installationsadresse wie `https://example.org/blog` ein. Bestätigen Sie Ihre Befugnis und wählen Sie eine Prüfmethode. Kopieren Sie die Werte aus dem Assistenten genau. In der Tabelle steht `<base>` für die Installationsadresse, `<host>` für den Hostnamen und `<token>` für den ausgegebenen Code. Sie haben 15 Minuten und fünf Versuche. Warten Sie vor dem nächsten Versuch, bis DNS oder der Website-Cache aktualisiert sind.

| Methode | Schritte auf der Quellseite |
| --- | --- |
| `dns` | Legen Sie für `_mdhaps.<host>` einen TXT-Eintrag mit dem Wert `mdhaps-site-verification=<token>` an. |
| `file` | Legen Sie eine Textdatei mit genau dem Namen und Inhalt aus dem Assistenten in `<base>/.well-known/` ab. |
| `meta` | Fügen Sie `<meta name="mdhaps-site-verification" content="<token>">` in den `<head>` der Startseite der Installation ein. |
| `wordpress` | Laden Sie `mdhaps-ownership.php` im Assistenten herunter, legen Sie die Datei in `wp-content/plugins/` ab und aktivieren Sie das Plugin. Geben Sie den Code unter Einstellungen → MDHAPS ein. Prüfen Sie `<base>/wp-json/mdhaps/v1/ownership`. |
| `api` | Liefern Sie unter `<base>/.well-known/mdhaps-verification.json` die Antwort `{"proof":"<token>"}` aus. |

Starten Sie die Prüfung. Bis zur Bestätigung fordert der Assistent nur den Nachweis der Kontrolle an. Fordern Sie bei Ablauf einen neuen Code an. Geben Sie weder Passwörter noch API-Schlüssel oder DNS-Zugänge weiter. Hinterlegen Sie nur einen Code, den Sie selbst für diese Installation angefordert haben.

Liefern Sie die Datei als `text/plain` und die API-Antwort als `application/json` aus. Geben Sie in MDHAPS Ownership nur den Code ein und klicken Sie auf `Publish for 15 minutes`. Zum Widerruf klicken Sie auf `Revoke` oder deaktivieren das Plugin. Starten Sie den Scan binnen 15 Minuten nach Erhalt des Codes. Vor dem Download prüft der Assistent die Kontrolle erneut. Der gesamte Feed muss auch bei kleinerer Auswahl in 8 MiB und 1.000 Einträge passen.

Prüfen Sie nach der Bestätigung die erkannte Quelle. Wählen Sie ein Limit von 1 bis 1.000 öffentlichen WordPress-Beiträgen und -Seiten oder einen einzelnen öffentlichen RSS-, Atom- oder JSON-Feed. Geben Sie für den Feed den Pfad innerhalb der Installation ab der Domainwurzel an, etwa `/blog/feed/`, ohne Abfrageparameter oder Fragment. Nur bei WordPress werden Bilder auf Wunsch automatisch geladen. Wenn die Erkennung scheitert, prüfen Sie den Pfad oder laden Sie einen autorisierten Export manuell hoch. Warten Sie, bis der Scan abgeschlossen ist, entfernen Sie den Prüfwert und deaktivieren Sie das temporäre Plugin.

Im WordPress-Assistenten wählt `wp_type` Beiträge (`posts`), Seiten (`pages`) oder beides (`both`, Standard). Bei beiden Typen wechseln sich die Einträge bis zur gemeinsamen Grenze ab. Vergleichen Sie in `wp_counts` (`total`, `included`, `skipped`, `remaining`) je Typ Gesamtzahl, übernommene, übersprungene und verbleibende Einträge. Wählen Sie für den Rest einen Typ oder exportieren Sie Zeiträume über die Befehlszeile. Lassen Sie den Parameter bei Feeds weg.

Der Assistent nutzt öffentliches HTTPS auf Port 443, prüft Adressen, sperrt interne Netze, Anmeldungen und Weiterleitungen und beachtet `robots.txt`. Pro Host ist eine Anfrage pro Sekunde erlaubt, insgesamt bis zu 240 Anfragen in fünf Minuten. Verkleinern Sie bei Überschreitung die Auswahl. Untersagt die Website Downloads, bitten Sie den Betreiber um einen Export.

## Große WordPress-Websites in Etappen übertragen

Wählen Sie im Import die Übertragung von WordPress in Etappen. Bestätigen Sie den Zugriff auf die genaue Installation einschließlich des Pfades. Wählen Sie Beiträge, Seiten oder beides. Für Bilder benötigen Sie `media:write:own`. Erstellen Sie zuerst die Bestandsliste. Der Assistent liest bis zu 100.000 öffentliche Einträge in Gruppen von 1 bis 50 ein, ohne Entwürfe anzulegen.

Prüfen Sie die Liste und bestätigen Sie das Anlegen der Entwürfe ausdrücklich. Erst jetzt gelangen Bilder in die Mediathek. Hochgeladene Dateien können schon vor der Veröffentlichung öffentlich erreichbar sein. Änderungen und Leseposition werden je Gruppe gemeinsam gespeichert. Sie können den Tab schließen.

Pro Bestätigung sind 240 Anfragen einschließlich der Zugriffsprüfung und der Website-Regeln möglich. Bestätigen Sie nach 15 Minuten oder bei ausgeschöpftem Kontingent dieselbe Adresse erneut. Eine neue Anforderung ersetzt die vorige Sitzung. Öffnen Sie nach einem Verbindungsabbruch oder Neustart den Auftrag und setzen Sie ihn ab der letzten gespeicherten Gruppe fort. Bei geänderter Quellliste starten Sie einen neuen Vergleich.

Nach einer Pause wählt der Assistent die zuletzt im Auftragsprotokoll vermerkte Prüfmethode und stellt einen neuen Code aus. Der Inhaber der Quellwebsite veröffentlicht den Code selbst und kann ihn widerrufen. Der Link zu den Einstellungen des WordPress-Plugins überträgt den Code nicht. Klicken Sie auf die Schaltfläche zur Prüfung. Nach erfolgreicher Prüfung setzt der Assistent die Bestandsaufnahme oder den Abgleich fort. Die Erstellung von Entwürfen müssen Sie weiterhin gesondert bestätigen.

Vergleichen Sie vor dem Start die Quelle, den letzten Import und den aktuellen Entwurf. Redaktionelle Änderungen bleiben erhalten. Prüfen Sie Konflikte, fehlende Einträge und nicht verfügbare Dateien. Beim Abbruch bleiben Dateien erhalten und unveränderte Entwürfe werden von bearbeiteten unterschieden. Veröffentlichung und Domainwechsel müssen getrennt freigegeben werden.

Laden Sie das Protokoll für Inhalte, Links und Bilder `report.csv`, die Adresszuordnung `redirects.csv` und die Zusammenfassung `summary.json` herunter. Prüfen Sie Schleifen, Ketten und fehlende Ziele. Die Zuordnung weist auf mögliche 404-Fehler hin. Speichern Sie die Datei unter dem angegebenen Namen, ersetzen Sie die Beispieladresse durch Ihre eigene und führen Sie nach der Veröffentlichung den folgenden Befehl in `core/api` aus, um die HTTP-Antworten zu prüfen.

```bash
python -m scripts.wp_redirects --origin https://www.example.org --input redirects.csv --output result.csv --offset 0 --limit 100
```

Der Befehl prüft bis zu 500 Zeilen je Aufruf mit höchstens einer Anfrage pro Sekunde und folgt keinen Weiterleitungen. Ändern Sie für den nächsten Teil `--offset` und den Namen der Ausgabedatei. Beim Zurückrollen der Migration `030` gehen Protokoll und Lesepositionen verloren. Erstellen Sie vorher eine Sicherung.

## Temporäre Kopien

Redis hält pro Konto einen privaten Arbeitsbereich für 30 Minuten ab der Domainprüfung oder der Erstellung beim Dateiimport vor. Ein neuer Bereich ersetzt den vorherigen. Bei Abbruch oder Ablauf wird die temporäre Kopie gelöscht. Bereits erstellte Entwürfe und Medien bleiben erhalten. Beschränken Sie den Redis-Zugriff auf Ihrem Server. Snapshots und Sicherungen können Daten länger enthalten. Legen Sie auch hierfür Aufbewahrungsfristen fest.

Der Bereich fasst bis zu 100 private Bilder mit insgesamt 32 MiB, je höchstens 8 MiB und 25 MP. Der Assistent akzeptiert statische JPEG-, PNG-, WebP- und GIF-Dateien und entfernt Metadaten.

Das Prüfprotokoll erfasst Methode, Host, Vorgangs-ID, Ereignisse und Zähler. Prüfcodes und Beitragstexte bleiben außen vor. Beschränken Sie den Zugriff auf das Protokoll und die Proxy-Protokolle.

## Export vorbereiten

Bestätigen Sie bei lokalen Dateien Ihre Berechtigung vor der Vorschau. Die API verlangt für `/api/transfer/preview` und `/api/transfer/apply` auch bei älteren Clients `rights: true`. Senden Sie `confirm: true` nur zum Speichern der geprüften Auswahl. Beispiele finden Sie in `examples/migration/README.md`.

Für den gesamten Upload in UTF-8 gelten maximal 8 MiB, 1.000 Quelldatensätze einschließlich übersprungener Zeilen und 120.000 Zeichen pro Feld. Teilen Sie größere Exporte nach Datum oder API-Seite auf. Die bisherige API ohne `migration: true` erlaubt 2 MiB und 200 Datensätze.

Die Serverinstallationsskripte setzen in Nginx und IIS eine Grenze von 12 MiB für den gesamten Anfragekörper. Beim Hochladen lokaler Dateien erhöht die Maskierung von Anführungszeichen und Zeilenumbrüchen in JSON den Umfang. Lehnt der Server die Anfrage wegen ihrer Größe ab, teilen Sie den Export in kleinere Teile, auch wenn die Datei höchstens 8 MiB groß ist.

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
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

Jeder Aufruf, auch mit `--resume`, erfordert `--confirm-rights` und `--verify`. Wählen Sie eine der fünf Methoden oben. Hinterlegen Sie den neuen Code wie angezeigt und drücken Sie innerhalb von 15 Minuten die Eingabetaste. Entfernen Sie den Code nach dem Export. Speichern Sie die Daten in einem privaten Ordner außerhalb von Git und dem Webstammverzeichnis. Bei längeren Exporten prüft das Werkzeug den Code und `robots.txt` alle fünf Minuten erneut. Für Exporte über 15 Minuten eignet sich eine Methode, bei der der Code länger verfügbar bleibt, etwa eine Datei.

Wiederholen Sie bei einer Unterbrechung den Befehl mit `--resume`. Verwenden Sie für andere Filter oder Daten einen neuen Ordner. Wählen Sie `--types posts pages`, einen UTC-Zeitraum wie `--after 2024-01-01 --before 2025-01-01` oder eine Grenze wie `--limit 500`. Weitere Optionen bietet `--help`. Wählen Sie für die Inhalte eine oder mehrere Dateien `part-*.json` aus demselben Exportlauf. Der Assistent führt sie nach Nummern zusammen. Die gesamte Auswahl darf 8 MiB und 1.000 Einträge nicht überschreiten.

Mit `--media` kann das Werkzeug JPEG-, PNG-, WebP- und GIF-Bilder aus `wp-content/uploads` derselben Website für `img src` und `featured_media` speichern. Pro Datei gelten 8 MiB und 25 MP. Mit `--media-limit` begrenzen Sie die URLs auf 1 bis 1.000. Bewahren Sie `media-map.json` und `media/` zusammen auf.

## Prüfen und importieren

1. Prüfen Sie bereinigtes HTML, Warnungen und Pflichtfelder. Titel und Inhalt dürfen nicht leer sein. Skripte, nicht unterstützte Auszeichnungen und unsichere Links werden entfernt.
2. Prüfen Sie die Umschrift kyrillischer Zeichen und reservierte Adressen. Wählen Sie bei Konflikten einen freien Namen. Der Assistent überschreibt keine vorhandenen Inhalte.
3. Bereits importierte Inhalte werden auch nach Umbenennungen übersprungen. Bei WordPress-Exporten über WXR und CLI bilden die Website-Adresse und die Datensatz-ID einen stabilen Schlüssel, sofern beide vorliegen. Andernfalls dient die alte absolute URL oder bei fehlender URL ein Fingerabdruck zum Abgleich. Vergleichen Sie mit `changed` markierte Versionen manuell.
4. Für Bilder benötigen Sie `media:write:own`. Wählen Sie beim Dateiimport den ganzen Exportordner separat aus. Prüfen Sie die zugeordneten Bilder, bevor Sie die Erstellung der Entwürfe bestätigen. Bilder in der Mediathek sind per URL öffentlich erreichbar, auch wenn der Text noch ein Entwurf ist.
5. Importieren Sie die ausgewählten Entwürfe in Gruppen von 50. Wiederholen Sie die Vorschau bei Änderungen am Ziel. Für Default werden URL-Verweise auf ausgewählte und bereits importierte Inhalte für Beiträge auf `/blog/slug` und für Seiten auf `/slug` umgestellt. Prüfen Sie andere Links manuell.
6. Laden Sie den URL-Bericht als CSV oder JSON herunter. Prüfen und veröffentlichen Sie die Entwürfe separat, bevor Sie Weiterleitungen einrichten. Prüfen Sie eigene Themes und Studio gesondert. Studio erfordert `blocks` für Seiten und hat keinen Blog.

Planen Sie die Übernahme weiterer Dateien, Konten, Themes, Plugins, Kommentare, Übersetzungsverknüpfungen und Einstellungen separat.

## Widerruf und Meldungen von Rechteinhabern

Wenden Sie sich als Rechteinhaber vertraulich an den Betreiber der Zielwebsite. Nennen Sie die URLs von Original und Kopie, die betroffenen Inhalte, Ihre Berechtigung, die gewünschte Maßnahme und einen sicheren Rückkanal. Veröffentlichen Sie keine persönlichen Dokumente oder Passwörter in öffentlichen Diskussionen.

Geben Sie als Betreiber eine Kontaktmöglichkeit an. Stoppen Sie den Import, löschen Sie die temporäre Kopie, bitten Sie die Administration der Quelle um Entfernung des Codes und entziehen Sie gegebenenfalls den Zugriff. Beschränken Sie während der Prüfung den Zugriff auf betroffene Seiten, Bilder und zwischengespeicherte Kopien. Prüfen Sie Auftrag, Lizenzen und relevante Protokolle. Dokumentieren Sie das Ergebnis, korrigieren oder entfernen Sie betroffene Kopien und antworten Sie vertraulich. Das Entfernen des Codes allein macht den Import nicht rückgängig.

## Ausgewählte Änderungen vorbereiten

Grenzen Sie unter `/sandbox` die Auswahl auf 1–1.000 Einträge ein. Erstellen Sie eine Kopie, bearbeiten Sie Felder oder Blöcke, vergleichen Sie geänderte Pfade und prüfen Sie die Vorschau. Verknüpfte Studio-Leistungen können weiterhin Live-Daten anzeigen. Die Kopie umfasst ausgewählte Inhalte und eignet sich nicht als vollständige Serversicherung.

Geben Sie Änderungen frei, prüfen Sie Zieladressen und übernehmen Sie mit `content:publish` nur die Auswahl. Veröffentlichte Einträge werden auf der Website aktualisiert, Entwürfe bleiben Entwürfe. Beheben Sie vor erneutem Versuch Konflikte mit der aktuellen Version. Entfernen der Testumgebung macht übernommene Änderungen nicht rückgängig. Nutzen Sie dafür den [Versionsverlauf](content.md).
