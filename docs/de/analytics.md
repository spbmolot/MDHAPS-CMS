# Analysen und redaktionelle Empfehlungen

## ClickHouse anbinden

Solange `CLICKHOUSE_HOST` leer ist, bleibt die Erfassung aus. Für eine lokale API auf dem Host und ClickHouse in Docker setzen Sie vor der Containererstellung ein eigenes Passwort in der Umgebungsvariable `CLICKHOUSE_PASSWORD` des Compose-Prozesses. ClickHouse benötigt es beim Start. Redis und Meilisearch starten auch ohne dieses Passwort. Übergeben Sie es über die Umgebung oder eine unversionierte Datei `.env` im Stammverzeichnis. Starten Sie den Dienst im Projektstamm.

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

Ergänzen Sie diese Einstellungen in `core/api/.env`. Ersetzen Sie das Beispielpasswort durch den an den Container übergebenen Wert. Anwendung und Compose lesen getrennte Konfigurationsdateien. Geben Sie jeder isolierten Website eine eigene Datenbank und ein eigenes Konto. Starten Sie die API neu.

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

Das Datenbankkonto benötigt Rechte zum Anlegen von Datenbank und Tabellen, zum Ändern des Schemas sowie zum Schreiben und Lesen. Die API bereitet beim Verbindungsaufbau `page_views`, `search_queries` und `form_events` vor. Liegt die API in einem anderen Netz, konfigurieren Sie einen vom API-Prozess erreichbaren Host. Beschränken Sie den Direktzugriff auf ClickHouse.

## Ereigniserfassung prüfen

1. Öffnen Sie einen veröffentlichten Artikel im normalen Browser. Suchen Sie in der Netzwerkansicht nach `POST /api/analytics/collect` und HTTP 204. Ereignisse gelangen stapelweise in die Datenbank. Eine Antwort mit 204 allein bestätigt keine Speicherung.
2. Melden Sie sich mit `analytics:read` an und öffnen Sie nach dem Schreibintervall die Analysen. Prüfen Sie Pfad, Sprache und Uhrzeit in der Übersicht und in der Aktivität der letzten 30 Minuten.
3. Starten Sie eine öffentliche [Suche](search.md) nach einem sicher fehlenden Ausdruck. Nur die erste Ergebnisseite zählt. Suchen mit Entwurfszugriff sind ausgeschlossen. Öffnen Sie zur Trichterprüfung ein veröffentlichtes [Formular](forms.md), fokussieren Sie ein Feld und senden Sie eine Testanfrage.

## Empfehlungen nutzen

Die Übersicht umfasst den heutigen Tag. Empfehlungen vergleichen volle UTC-Tage mit dem gleich langen Vorzeitraum. Öffnen Sie einen Vorschlag und prüfen Sie vor Inhaltsänderungen die zugrunde liegenden Zeilen. Der Server wendet Regeln ohne Sprachmodell an. Er zeigt höchstens eine Empfehlung je Bereich und veröffentlicht Änderungen nie automatisch.

| Signal                                                                  | Prüfung                                                                                                         |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| Mindestens zwei Einsendungen über einen bekannten internen Pfad         | Letzte Seite vor Öffnen des Formulars ermitteln. Einsendequote und Anzahl vergleichen. Verkäufe separat prüfen. |
| Mindestens 25 % weniger Aufrufe bei mindestens 10 im Vergleichszeitraum | Verfügbarkeit, URL-Änderungen, saisonale Effekte und Erfassungsumfang für beide Zeiträume prüfen.               |
| Mindestens drei Suchen ohne Treffer                                     | Sprache und Indexzustand prüfen. Eventuell die Formulierung der Leser in den Inhalt aufnehmen.                  |
| Mindestens fünf Aufrufe einer prüfbedürftigen Sprachfassung             | Im [Übersetzungszentrum](translations.md) nach fehlenden oder geänderten Texten suchen.                         |
| Mindestens zehn Aufrufe und 90 Tage ohne Änderung                       | Datumsangaben, Preise, Kontaktdaten und Links im Artikel prüfen.                                                |
| Dasselbe letzte Feld bei mindestens drei abgebrochenen Versuchen        | Bezeichnung, Pflichtstatus und mobile Eingabe prüfen. Der letzte Fokus erklärt keinen Abbruchgrund.             |

Ein ausgestelltes Token zählt als Formularöffnung. Das erste fokussierte Feld oder die Einsendung markiert den Start. Jeder Versuch hat ein Zeitfenster von 30 Minuten. Später gelöschte oder als Spam markierte Anfragen bleiben in der Ereignisstatistik. Zahlen können daher vom aktuellen Posteingang abweichen.

Inhaltsempfehlungen erfordern `content:read`. Für Übersetzungen sind zusätzlich `translations:read` und `versions:read` nötig. Zum Öffnen des Formularbaukastens benötigen Sie `forms:manage`. Der Katalogabgleich umfasst bis zu 500 beliebte Pfade und 500 Pfad-Sprach-Paare. Prüfen Sie bei eigenen URL-Strukturen die Regeln in `core/api/app/services/insights.py`.

## Formularbericht lesen

Vergleichen Sie Öffnungen, begonnene Eingaben, Einsendungen und Abbrüche getrennt nach Formular, Version und Sprache. Nach 30 Minuten gilt eine Öffnung ohne Einsendung als Abbruch, auch wenn kein Feld ausgewählt wurde. Der Tag der Öffnung in UTC bestimmt den Berichtszeitraum. Doppelte Ereignisse erhöhen die Zähler nicht.

Der Bericht zeigt bis zu 30 Kombinationen nach Anzahl der Öffnungen. Er kennzeichnet gekürzte Listen, fehlende Ereignisse, unbekannte Sprachen und ältere Archive mit zusammengefassten Sprachen. Versuche ohne erfasste Öffnung werden separat gezählt. Bei laufenden Versuchen oder unvollständigen Daten zeigt die Gruppe einen Strich anstelle der Abschlussrate. Bewerten Sie die Abschlussrate anhand von Anfragen echter Besucher.

Eine Empfehlung im Wochenbericht öffnet die passende Übersetzung oder das aktuelle Formular in der Sprache des Besuchers. Der Editor wählt das Feld aus, sofern es noch vorhanden ist, und weist auf Versionsänderungen hin. Für unvollständige Gruppen gibt es keine Feldempfehlungen.

## Wochenbericht und API

Öffnen Sie unter `/analytics?tab=weekly` den Tab Wochenbericht. Stellen Sie bei Installation unter `/admin` dieses Präfix voran. Wählen Sie eine Woche und speichern Sie über Drucken ein PDF. Ab Montag 01:00 UTC archiviert die API die Vorwoche von Montag bis Sonntag. Bei vorübergehenden Fehlern versucht sie es nach fünf Minuten erneut. Der Schnappschuss liegt in der Hauptdatenbank der Website. Verspätete Ereignisse ändern archivierte Berichte nicht.

Innerhalb der Aufbewahrungsfrist stehen bis zu 12 abgeschlossene Wochen bereit. Ohne Schnappschuss nutzt der Bericht verbliebene Ereignisse und den aktuellen Katalog. Die Oberfläche kennzeichnet Neuberechnungen. Der Vergleich zweier 30-Tage-Zeiträume erfordert mindestens 61 Tage einschließlich heute. Bei kürzlich gestarteter Erfassung kann die tatsächliche Abdeckung kürzer sein.

Leseanfragen erfordern Authentifizierung. Beispiele folgen. Die [Routenreferenz](routes.md) enthält die API-Übersicht.

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## Fehlende Ereignisse und Datenschutz

- Liefert die API `{"enabled": false}`, prüfen Sie die Konfiguration des laufenden Prozesses. Bei 503 prüfen Sie Port, Passwort, Rechte und API-Protokolle. Verbindungsversuche erfolgen in Abständen von mindestens 30 Sekunden. Nutzen Sie bei Ausfällen archivierte Wochenberichte.
- Arbeitsspeicherpuffer halten je bis zu 50.000 Ereignisse. Bei Überlauf entfallen ältere Einträge. Bei einem Neustart können ausstehende Ereignisse verloren gehen. Prüfen Sie die lückenlose Erfassung, bevor Sie auf Besucherrückgang schließen.
- Die Besucherkennung wechselt täglich nach UTC. Eine Person kann an mehreren Tagen zählen und ein gemeinsamer Proxy Besucher zusammenfassen. DNT- und GPC-Signale werden beachtet. Feldereignisse enthalten keine Antworten. Suchbegriffe und Seitentitel können personenbezogene Daten enthalten. Beschränken Sie den Zugriff darauf und auf Sicherungen.
