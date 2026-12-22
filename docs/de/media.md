# Medien und Kommentare

## Dateien vorbereiten und organisieren

1. Öffnen Sie `/media` und laden Sie ein Bild hoch, das Sie weitergeben dürfen. Bearbeiten Sie in der Vorschau Alternativtext und Fokuspunkt. Beschreiben Sie den Informationsgehalt des Bildes und prüfen Sie den Ausschnitt im Theme.
2. Legen Sie einen Ordner zur Ablage und Sammlungen zur Wiederverwendung an. Jede Datei gehört höchstens einem Ordner an und kann in mehreren Sammlungen erscheinen. Beim Hochladen mit ausgewählter Gruppe wird die Datei dort hinzugefügt. Beim Entfernen der Gruppe bleiben Dateien erhalten.
3. Filtern Sie nach Name, Alternativtext oder Bildunterschrift. Wählen Sie bis zu 20 bearbeitbare Dateien für eine Sammelaktion. Seiten- oder Filterwechsel setzen die Auswahl zurück. Ordneränderungen erhalten öffentliche URLs.

## Duplikate und Varianten

Der Duplikatfilter vergleicht die Originalbytes. Neu kodierte Bilder können gleich aussehen, aber unterschiedliche Fingerabdrücke haben. Prüfen Sie vor dem Löschen einer Kopie die Seitenverweise. WebP-Varianten entstehen im Hintergrund. Sichern Sie das Upload-Verzeichnis und führen Sie für ältere Bilder in `core/api` Folgendes aus.

```sh
python scripts/generate_media_variants.py
```

Liefert ein altes Bild 404, prüfen Sie `UPLOADS_DIR` und den Proxy-Pfad `/uploads/`. Prüfen Sie den geplanten Transfer mit `python scripts/migrate_uploads.py --dry-run`, bevor Sie Altdateien verschieben.

## Leserkommentare moderieren

Aktivieren Sie `commentsEnabled` in den Websiteeinstellungen und öffnen Sie in Default einen veröffentlichten Beitrag. Senden Sie aus einem privaten Fenster einen Testkommentar. Ein Moderator mit `comments:moderate` prüft ihn vor Veröffentlichung. Prüfen Sie, ob ausstehende Kommentare verborgen bleiben. Nutzen Sie für interne Felddiskussionen den [Redaktionsablauf](content.md).
