# Redaktionsablauf und Datenmodelle

## Inhaltstyp definieren

Öffnen Sie `/settings/content-types`. Vergeben Sie einen stabilen technischen Namen und verständliche Bezeichnungen. Definieren Sie Titel, Pflichtfelder, Validierungsregeln und optionale Metadaten. Nutzen Sie Objekte für zusammengehörige Felder, Listen für wiederkehrende Einträge und Blöcke für Abschnitte, deren Reihenfolge die Redaktion festlegt. Testen Sie einen Eintrag mit leeren optionalen Feldern und einen zweiten mit mehreren verschachtelten Elementen.

Exportieren Sie das Schema und prüfen Sie Abhängigkeiten, bevor Sie Felder umbenennen, als Pflichtfeld markieren oder einen Typ entfernen. Für Integrationen verwenden Sie `GET /api/content-types/{name}/dependencies` und anschließend bei unterstützten Importen oder Aktualisierungen die Vorschau mit `dry_run=true`. Übergeben Sie zur Absicherung den ursprünglichen Wert von `expected_updated_at`. Ein neues Schema kann eine Datenmigration, Vorlagenänderungen und die erneute Typgenerierung erfordern.

## Veröffentlichte Seite bearbeiten

1. Suchen Sie den Eintrag nach Typ, Titel oder Adresse. Öffnen Sie eine Arbeitsversion, damit die öffentliche Version verfügbar bleibt. Warten Sie vor dem Schließen des Tabs auf die gespeicherte Versionsnummer.
2. Besprechen Sie Änderungen am betreffenden Feld oder Block. Schließen Sie die Diskussion nach der Korrektur ab. Interne Diskussionen sind von öffentlichen Leserkommentaren getrennt. Prüfen Sie alle mit dieser Version geänderten [Übersetzungen](translations.md).
3. Weisen Sie die Prüfung einer Person mit Veröffentlichungsrecht zu oder lassen Sie sie für berechtigte Redaktionsmitglieder offen. Reichen Sie die Version zur Prüfung ein. Die Felder sind nun schreibgeschützt. Die prüfende Person kann die Version freigeben oder mit Anmerkungen zurückgeben.
4. Veröffentlichen Sie die freigegebene Version oder planen Sie sie in der Zeitzone des Browsers. Der Zeitplaner verarbeitet sie beim nächsten Durchlauf. Änderungen nach Freigabe erfordern eine erneute Prüfung. Ist der Zeitpunkt der Rücknahme verstrichen, prüfen Sie das Protokoll und planen Sie neu.

## Kalender, Konflikte und Verlauf

Suchen Sie unter `/calendar` den Eintrag in der Warteschlange, verschieben Sie ihn auf ein Datum, bestätigen Sie die Uhrzeit und öffnen Sie die Karte erneut. Achten Sie auf die Unterschiede zwischen Veröffentlichung, geplanter Version und Rücknahme. Für laufende Entwürfe und bereits erteilte Freigaben gibt es unterschiedliche Aktionen.

Speichert jemand zuerst, vergleichen Sie Ausgangswerte, lokale Werte und Serverwerte. Wählen Sie pro Feld einen Wert. Listen und Blöcke werden als Einheit ausgewählt. Bestätigen Sie das zusammengeführte Ergebnis, bevor Sie das automatische Speichern fortsetzen. Prüfen Sie bei einer Wiederherstellungskopie des Browsers vor der Übernahme Version und Konto. Stellen Sie einen älteren Stand als neuen Entwurf wieder her und prüfen Sie vor Veröffentlichung die Vorschau.

## Unabhängige Prüfung und Vorschau

In den Website-Einstellungen lässt sich die Prüfung durch eine zweite Person aktivieren. Standardmäßig ist sie aus. Speichern Sie den Entwurf und öffnen Sie die Arbeitsfassung. Wer daran oder an einer Übersetzung mitgearbeitet hat, darf diese Fassung nicht selbst freigeben. Die prüfende Person benötigt Zugriff auf den Inhalt und `content:publish`, bei Übersetzungen auch `translations:publish`. Fordern Sie nach Änderungen eine neue Prüfung an. Eine direkte Veröffentlichung umgeht diese Regel nicht.

Mit `settings:manage` ruft die Administration `GET /api/editorial/policy` ab und sendet `PUT /api/editorial/policy` mit der aktuellen `version`. Lesen Sie die Einstellung nach einem Konflikt erneut. Das Beispiel aktiviert die Prüfung für die ganze Website.

```json
{ "enabled": true, "version": 1 }
```

Suchen Sie im Verknüpfungsfeld nach dem Titel einer Leistung oder eines Beitrags in der gewählten Sprache. Prüfen Sie vor dem Löschen die für Sie sichtbaren Seiten, Arbeitsfassungen, Übersetzungen und Formulare. Diskussionen folgen dem Block anhand seiner festen Kennung. Fehlt der Block oder ist eine frühere Zuordnung unsicher, bleibt die Notiz im Verlauf.

Vergleichen Sie die veröffentlichte Seite mit dem Entwurf auch auf einem schmalen Bildschirm. Bei neuen Inhalten sehen Sie die künftige Seite. Das Theme definiert `previewRoutes` in `theme.json`. `/[locale]/catalog/[slug]` verwendet die Sprache im Pfad, `/services/[slug]?lang=[locale]` als Parameter. Für eigene Typen braucht das Theme eine passende Seite. Übergeben Sie `preview_token` als `draft_token` mit `require_preview=true` an die API und deaktivieren Sie das Caching. Erstellen Sie nach dem Update neue Vorschaulinks.

Erlauben Sie für den Vergleich die Einbettung der Themenseiten in die Verwaltung. Bereits geplante direkte Veröffentlichungen pausieren bei aktiver unabhängiger Prüfung. Prüfen Sie den Kalender vor dem Abschalten.

## Redaktionsliste

Wählen Sie unter `/content/work` einen Status oder „Mir zugewiesen“. Beide Filter gelten für alle zugänglichen Aufgaben. Mit den Schaltflächen unten blättern Sie durch jeweils 30 Aufgaben. Aktualisieren Sie die Liste, um wieder die neuesten zu sehen.

Ohne Parameter liefert `GET /api/editorial` weiterhin bis zu 150 Einträge. Verwenden Sie für die seitenweise Abfrage `paged=true` und `limit=30`, optional auch `state=review` und `assigned_to_me=true`. Lesen Sie `items` und übergeben Sie `next_cursor` als `cursor` mit denselben Filtern, bis der Wert `null` ist. Nutzen Sie `offset` getrennt vom Cursor.
