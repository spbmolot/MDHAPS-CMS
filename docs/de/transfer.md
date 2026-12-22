# Import und Testumgebung

## Kleinen Stapel vorbereiten

Öffnen Sie `/transfer` in einer Benutzersitzung mit `content:write`. Exportieren Sie WordPress-Beiträge oder -Seiten über Werkzeuge → Daten exportieren im WXR-Format. Das Beispiel in `examples/studio/wordpress-demo.xml` enthält zwei Einträge. Beide werden Entwürfe, auch wenn einer in WordPress veröffentlicht war. Auch UTF-8-CSV und JSON-Arrays sind möglich.

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

Geben Sie Titel und Text ein und füllen Sie zusätzliche Pflichtfelder des Zielschemas aus. Jede Datei muss unter 2 MiB bleiben, mit höchstens 200 Einträgen einschließlich übersprungener Zeilen und 120.000 Zeichen pro Feld. Teilen Sie große Exporte nach Datum auf.

## Vorschau prüfen

1. Prüfen Sie bereinigte Texte und Adressen. Der Assistent erhält Grundformatierungen und entfernt Attribute, Skripte, eingebettete Bilder und Linkziele. Stellen Sie Medien und Links manuell wieder her. Autoren, Kommentare, Zeitpläne, Zugangsdaten und Taxonomien brauchen einen eigenen Migrationsplan.
2. Lösen Sie Konflikte, wählen Sie die gewünschten Zeilen und importieren Sie. Prüfen Sie die neuen Einträge unter Inhalte sowie deren Übersetzungen und veröffentlichen Sie sie separat. Bei Zieländerungen zwischen Vorschau und Import wiederholen Sie die Vorschau.

## Ausgewählte Änderungen vorbereiten

Grenzen Sie unter `/sandbox` die Auswahl auf 1–1.000 Einträge ein. Erstellen Sie eine Kopie, bearbeiten Sie Felder oder Blöcke, vergleichen Sie geänderte Pfade und prüfen Sie die Vorschau. Verknüpfte Studio-Leistungen können weiterhin Live-Daten anzeigen. Die Kopie umfasst ausgewählte Inhalte und eignet sich nicht als vollständige Serversicherung.

Geben Sie Änderungen frei, prüfen Sie Zieladressen und übernehmen Sie mit `content:publish` nur die Auswahl. Veröffentlichte Einträge werden auf der Website aktualisiert, Entwürfe bleiben Entwürfe. Beheben Sie vor erneutem Versuch Konflikte mit der aktuellen Version. Entfernen der Testumgebung macht übernommene Änderungen nicht rückgängig. Nutzen Sie dafür den [Versionsverlauf](content.md).
