# Übersetzungszentrum

## Sprachen einrichten

Aktivieren Sie unter `/settings/locales` Sprachen und wählen Sie die Standardsprache. Die Oberfläche unterstützt Englisch, Russisch, Arabisch, Deutsch, Spanisch, Französisch, Hindi, Japanisch, Portugiesisch und Chinesisch. Oberflächen- und Inhaltssprache sind unabhängig. Für eine angeforderte Sprache gibt es eventuell keine veröffentlichten Inhalte. Prüfen Sie Navigation, Formulare und Metadaten für jede öffentliche Sprache.

## Änderung von 12 auf 16 Wochen

1. Veröffentlichen Sie eine Leistung mit 12 Wochen Vorlauf und erstellen Sie zwei Übersetzungen. Speichern Sie das Original erneut mit 16 Wochen. Öffnen Sie `/translations`, filtern Sie nach Typ oder Titel und wählen Sie die veralteten Übersetzungen.
2. Öffnen Sie eine Zelle. Vergleichen Sie altes und neues Original mit der Übersetzung. Korrigieren Sie den Text sowie wiederholte Werte in Blöcken. Bestätigen Sie die Übersetzung für den aktuellen Ausgangstext und reichen Sie sie je nach Berechtigung ein oder veröffentlichen Sie sie.
3. Kehren Sie zum selben Filter zurück. Die zweite Sprache muss weiterhin Prüfbedarf anzeigen. Wiederholen Sie den Vorgang für diese Sprache und prüfen Sie die öffentliche Seite und den [SEO-Bericht](seo.md).

Wenn `minimum_weeks` von 12 auf 16 steigt, passt Studio die Beschriftung automatisch an. Prüfen Sie Beschreibungen mit der alten Dauer. Das Beispiel oben setzt voraus, dass beide Übersetzungen die alte Dauer nennen. Die Änderung eines gemeinsamen Feldes allein erfordert keine Überarbeitung aller Sprachen.

Beim Öffnen einer neuen Übersetzung lädt der Editor das Schema und den Beitrag gleichzeitig. Falls eine Anfrage fehlschlägt, wiederholen Sie den Ladevorgang. Der Editor wartet auf beide Antworten, damit Sie kein leeres Feld vorfinden.

## Matrix lesen

| Status      | Maßnahme                                                                |
| ----------- | ----------------------------------------------------------------------- |
| `missing`   | Übersetzung für die Zielsprache erstellen.                              |
| `unknown`   | Verlauf des Originals unvollständig. Gesamten Text manuell vergleichen. |
| `stale`     | Gespeicherte Unterschiede prüfen und Übersetzung aktualisieren.         |
| `draft`     | Bearbeitung vor der Prüfanforderung abschließen.                        |
| `review`    | Zuständige Person um Prüfentscheidung bitten.                           |
| `published` | Öffentliche URL und aktuellen Ausgangstext bestätigen.                  |

Die Matrix zählt Sprachzellen. Eine Ergebnisseite enthält unterschiedliche Originale. Bei paralleler Bearbeitung öffnen Sie die neueste Übersetzung erneut und gleichen Unterschiede vor dem Speichern ab. Der Server unterscheidet anhand von Revisionskennung und Version zwischen Ersetzung und Bearbeitung einer Übersetzung. Die erste Anfrage nach einem Neustart erstellt einen Statusindex im Arbeitsspeicher.

Führen Sie für den Übersetzungsvergleich in PostgreSQL alle ausstehenden Migrationen bis einschließlich `032` aus. Die Matrix überspringt Blockstile in `_design` und Felder der obersten Ebene mit `shared: true`. Der Versionsverlauf enthält alle Änderungen. Steht eine alte Zahl noch in der Übersetzung, korrigieren Sie sie oder bestätigen Sie die Abweichung. Senden Sie in der API `confirm_numbers` mit dem aktuellen Wert von `expected_source_version`.

Die Prozentangabe erfasst ausgefüllte übersetzbare Textfelder einschließlich verschachtelter Felder. Gemeinsame Felder und Medien zählen nicht. Leere Zeichenfolgen und unveränderte Kopien im Entwurf zählen ebenfalls nicht. Identischer Wortlaut lässt sich bei der Veröffentlichung bestätigen. Felder dürfen fehlen, übermittelte Werte müssen dem Feldtyp entsprechen. Prüfen Sie bei Abweichungen ältere Daten.

Führen Sie in `core/api` zur reinen Prüfung `python -m scripts.translation_quality` aus. Nach einer Sicherung berechnet `python -m scripts.translation_quality --apply` die gespeicherten Prozentwerte neu. Die Texte bleiben erhalten.

Die Prüfung sucht nach Ziffern neben dem Wort für Wochen. Prüfen Sie ausgeschriebene Zeitangaben von Hand. Bezieht sich die alte Zahl auf eine andere Leistung, bestätigen Sie die Abweichung nach der Prüfung.

## Bestehende Seiten prüfen

Führen Sie den ersten Befehl in `core/api` aus. Er schreibt keine Daten. Prüfen Sie Bericht und Sicherung. Pausieren Sie die Bearbeitung während des zweiten Befehls. Er ergänzt IDs in aktuellen Einträgen und bei eindeutigen Zuordnungen in Übersetzungen. Texte und Verlauf bleiben erhalten.

```sh
python -m scripts.block_identity
python -m scripts.block_identity --apply
```

Prüfen Sie `unresolved` im Editor. Korrigieren Sie Einträge unter `invalid`. Wiederholen Sie die Prüfung bei `conflicts`. Unter `examples` stehen die ersten 50 Fälle. Ein erneuter Lauf erhält die vergebenen IDs.

Falls zwei Zitate nicht eindeutig zugeordnet werden können, vergleichen Sie sie im Übersetzungseditor mit dem Original und wählen Sie das jeweilige Gegenstück. Fehlen dem Original IDs, speichern Sie es zuerst mit Bearbeitungsrechten oder bitten Sie die Administration, ältere Seiten vorzubereiten. Prüfen Sie vor der Veröffentlichung die Mobilansicht und die Rückgängig-Funktion.

## Zahlen bei der Freigabe prüfen

Ändert sich eine Frist von 12 auf 16 Wochen, prüfen Sie jedes markierte Feld in jeder betroffenen Sprache. Auch ١٢, １２ und १२ werden erkannt. Korrigieren Sie die Übersetzung oder bestätigen Sie jede beabsichtigte Abweichung einzeln. Nach Änderungen ist eine neue Prüfung nötig.

Bei `submit` enthält die Antwort `422` mit dem Code `review_numbers` alle betroffenen Felder in `detail.checks`. Reichen Sie dieselbe Fassung mit den geprüften Werten aus `numbers[].id` in `number_confirmations` erneut ein. Das allgemeine Flag `confirm_numbers` gilt nur für die direkte Änderung einer einzelnen Übersetzung. Bei `number_review_expired` brechen Sie eine geplante Veröffentlichung gegebenenfalls ab, öffnen die Fassung erneut zur Bearbeitung und reichen sie wieder ein.
