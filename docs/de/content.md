# Redaktionsablauf und Datenmodelle

## Inhaltstyp definieren

Öffnen Sie `/settings/content-types`. Vergeben Sie einen stabilen technischen Namen und verständliche Bezeichnungen. Definieren Sie Titel, Pflichtfelder, Validierungsregeln und optionale Metadaten. Nutzen Sie Objekte für zusammengehörige Felder, Listen für wiederkehrende Einträge und Blöcke für Abschnitte, deren Reihenfolge die Redaktion festlegt. Testen Sie einen Eintrag mit leeren optionalen Feldern und einen zweiten mit mehreren verschachtelten Elementen.

Exportieren Sie das Schema und prüfen Sie Abhängigkeiten, bevor Sie Felder umbenennen, als Pflichtfeld markieren oder einen Typ entfernen. Für Integrationen verwenden Sie `GET /api/content-types/{name}/dependencies` und anschließend bei unterstützten Importen oder Aktualisierungen die Vorschau mit `dry_run=true`. Übergeben Sie zur Absicherung den ursprünglichen Wert von `expected_updated_at`. Ein neues Schema kann eine Datenmigration, Vorlagenänderungen und die erneute Typgenerierung erfordern.

## Veröffentlichte Seite bearbeiten

1. Suchen Sie den Eintrag nach Typ, Titel oder Adresse. Öffnen Sie eine Arbeitsversion, damit die öffentliche Version verfügbar bleibt. Warten Sie vor dem Schließen des Tabs auf die gespeicherte Versionsnummer.
2. Besprechen Sie Änderungen am betreffenden Feld oder Block. Schließen Sie die Diskussion nach der Korrektur ab. Interne Diskussionen sind von öffentlichen Leserkommentaren getrennt. Prüfen Sie alle mit dieser Version geänderten [Übersetzungen](translations.md).
3. Weisen Sie die Prüfung einer Person mit Veröffentlichungsrecht zu oder lassen Sie sie für berechtigte Redaktionsmitglieder offen. Reichen Sie die Version zur Prüfung ein. Die Felder sind nun schreibgeschützt. Die prüfende Person kann die Version freigeben oder mit Anmerkungen zurückgeben. Selbstfreigabe ist möglich. Vereinbaren Sie bei Bedarf eine zweite Prüfung.
4. Veröffentlichen Sie die freigegebene Version oder planen Sie sie in der Zeitzone des Browsers. Der Zeitplaner verarbeitet sie beim nächsten Durchlauf. Änderungen nach Freigabe erfordern eine erneute Prüfung. Ist der Zeitpunkt der Rücknahme verstrichen, prüfen Sie das Protokoll und planen Sie neu.

## Kalender, Konflikte und Verlauf

Suchen Sie unter `/calendar` den Eintrag in der Warteschlange, verschieben Sie ihn auf ein Datum, bestätigen Sie die Uhrzeit und öffnen Sie die Karte erneut. Achten Sie auf die Unterschiede zwischen Veröffentlichung, geplanter Version und Rücknahme. Für laufende Entwürfe und bereits erteilte Freigaben gibt es unterschiedliche Aktionen.

Speichert jemand zuerst, vergleichen Sie Ausgangswerte, lokale Werte und Serverwerte. Wählen Sie pro Feld einen Wert. Listen und Blöcke werden als Einheit ausgewählt. Bestätigen Sie das zusammengeführte Ergebnis, bevor Sie das automatische Speichern fortsetzen. Prüfen Sie bei einer Wiederherstellungskopie des Browsers vor der Übernahme Version und Konto. Stellen Sie einen älteren Stand als neuen Entwurf wieder her und prüfen Sie vor Veröffentlichung die Vorschau.
