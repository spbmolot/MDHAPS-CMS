# SEO-Prüfung und Abhängigkeitsübersicht

## Probleme finden und beheben

Öffnen Sie `/audit` in einer persönlichen Sitzung mit `content:read`, `versions:read` und `translations:read`. Die Erstprüfung läuft nach Verlassen der Seite weiter. Abgeschlossene Berichte bleiben während der nächsten Prüfung verfügbar. Warten Sie auf den Bereitschaftsstatus, bevor Sie über eine sichere Seitenlöschung entscheiden.

1. Wählen Sie eine Sprache und suchen Sie nach Titel oder Adresse. Beziehen Sie bei Links auf unveröffentlichte Einträge Entwürfe ein. Prüfen Sie Links, Metadaten, Überschriften sowie fehlende oder veraltete Sprachfassungen separat. Die Problemzahl kann die Seitenzahl übersteigen.
2. Öffnen Sie die Quelle, korrigieren Sie Original oder Übersetzung, speichern Sie und kehren Sie zurück. Änderungen an Adresse oder Sichtbarkeit können Prüfungen verlinkender Seiten erfordern. Das Hinzufügen fehlender Ziele kann bestehende Links reparieren.
3. Prüfen Sie unter `/dependencies` eingehende und ausgehende Verweise sowie indirekt betroffene Seiten. Prüfen Sie private Versionen mit einem berechtigten Redaktionsmitglied. Ändern Sie vor dem Löschen die Verweise abhängiger Seiten und prüfen Sie das Ergebnis.

## Hintergrund-API

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

Die erste Antwort mit Status `202` enthält den Fortschritt. Fragen Sie in zunehmenden Abständen ab und stoppen Sie bei `ready` oder `failed`. Rufen Sie den Bericht ab, wenn `generation` sich ändert. Prüfen Sie bei Fehlern das Serverprotokoll und senden Sie einmal `refresh=true` für einen vollständigen neuen Versuch. Wiederholtes Abfragen mit Aktualisierung kann aufwendige Arbeiten ständig neu starten.

## Kapazität und Grenzen

Nach dem ersten Bericht prüft jeder API-Prozess alle fünf Sekunden das Transaktionsjournal. Änderungen an Sprachkonfiguration, Domain, Theme, Schema, Formularen oder Medien und sehr große Stapel können eine Vollprüfung auslösen. Der prozesslokale Cache wird nach Neustart neu aufgebaut. Die Prüfung untersucht gespeicherte Inhalte. Prüfen Sie tatsächliche HTTP-Statuscodes, kanonische URLs und externe Links separat.

Beim synthetischen Datensatz mit 100.000 Einträgen und zehn Sprachen dauerte eine Vollprüfung 234 Sekunden. Bei aktiver Abfrage erschien eine Änderung nach 457–548 ms im Bericht. Der letzte Lauf mit 32 Redaktionsmitgliedern verarbeitete 1.152 Anfragen fehlerfrei. Der Gesamtwert für p95 lag bei 2.932 ms. Nutzen Sie `tests/load/large_catalog.py` und `tests/load/editor_scale.py` nur mit einer entbehrlichen lokalen Testdatenbank mit Präfix `mdhaps_scale_`. Die Messwerte garantieren keine Produktionslatenz.
