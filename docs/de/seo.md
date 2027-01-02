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

Beim erneuten Öffnen von `/launch` berechnet die API die Übersetzungszahlen für geänderte Beiträge neu. Die SEO-Hintergrundprüfung aktualisiert betroffene Titelgruppen und Links. Jeder Prozess hat einen eigenen Cache. Die API prüft die Berechtigungen bei jeder Anfrage erneut.

Beim synthetischen Datensatz mit 100.000 Einträgen und zehn Sprachen dauerte eine Vollprüfung 234 Sekunden. Bei aktiver Abfrage erschien eine Änderung nach 457–548 ms im Bericht. Der letzte Lauf mit 32 Redaktionsmitgliedern verarbeitete 1.152 Anfragen fehlerfrei. Der Gesamtwert für p95 lag bei 2.932 ms. Nutzen Sie `tests/load/large_catalog.py` und `tests/load/editor_scale.py` nur mit einer entbehrlichen lokalen Testdatenbank mit Präfix `mdhaps_scale_`. Die Messwerte garantieren keine Produktionslatenz.

## Gemischte Last mit 2.0.0-rc.1 testen

Verwenden Sie eine eigene Arbeitskopie ohne `.env`-Dateien. Sie brauchen Python 3.12, Node.js 24, pnpm, Docker für Redis und PostgreSQL mit `initdb`, `pg_ctl` und `createdb` im Suchpfad. Führen Sie die Befehle im Stammverzeichnis ohne Root-Rechte aus. Wählen Sie einen neuen Namen für das Ausgabeverzeichnis.

Halten Sie für `--mixed` die in der Tabelle aufgeführten aufeinanderfolgenden Ports auf `127.0.0.1` frei. Die Variable `MDHAPS_SCALE_BASE_PORT` legt den ersten Port `base` fest (Standardwert 65389). Unter Windows benötigt `--mixed --render-workers 2` acht Ports. Der erste Port muss daher im Bereich 1024–65528 liegen. In allen anderen Modi gilt der Bereich 1024–65529.

| `--render-workers` | Ports (`base=65389`) | Ports (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (Standard) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

Wenn die Standardports belegt sind, setzen Sie vor dem Build `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422` und behalten Sie die Variablen bis zum Testende in derselben Umgebung bei. Die API verwendet den ersten Port nach dem Basisport, die Website den nächsten.

Der Test startet eigene Instanzen von Meilisearch 1.13.3 und ClickHouse 24.8 in Docker. Um Meilisearch lokal zu starten, geben Sie bei `scale_run.py` mit `--meili-binary` den absoluten Pfad zu einer vertrauenswürdigen Programmdatei der Version 1.13.3 an.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

Verwenden Sie für die Freigabe `--require-mixed`. Erforderlich sind beide Themes, Suche, Analysen, zwei Zeitmessungen der Startprüfung und das Ergebnis `no_blockers_found` in `preflight-2.0.0.json`. Vor dem Erstellen der Studio-Seite registriert die Testumgebung das Seitenschema aus `examples/page-builder/content-types.json`.

Vergleichen Sie die Anzahl erfolgreicher Seitenaufrufe, Anfragen an `/api/analytics/collect`, Antworten mit Status `204` und Zeilen in ClickHouse. Der Bericht unterscheidet zwischen Übertragungsfehlern (`view delivery`) und Abweichungen in der Datenbank (`analytics reconciliation`). Prüfen Sie beide Fälle.

Das Berichtsfeld `visitor_keepalive_s` gibt die Leerlaufgrenze im Lasttest an. Der gemeinsame HTTP-Client der Besucher verwendet eine Verbindung nach 2 s Leerlauf nicht mehr. Der API-Server schließt sie nach 5 s. Das Zeitlimit von 30 s und die Poolgrenzen von 100 Verbindungen insgesamt und bis zu 20 im Leerlauf bleiben unverändert. Die Bewertungskriterien gelten weiterhin. Der Test wiederholt keine `POST`-Anfragen und zählt alle Versuche und nicht übermittelten Seitenaufrufe.

In jedem vollständigen gemischten Durchlauf muss jede Redaktionsteilnehmerin und jeder Redaktionsteilnehmer mindestens 200 Mal speichern. Jede vierte Anfrage eines Lesers geht an Studio. Jede simulierte Ansicht hat eine eigene Kennung. Der Abgleich mit ClickHouse erkennt fehlende und doppelte Einträge auch bei gleichen Gesamtzahlen. Abschließend öffnet der Test einen veröffentlichten Artikel in jeder der zehn Sprachen. Bewahren Sie für eine erneute Prüfung `preflight-2.0.0.json` und `public-read.json` im selben Verzeichnis wie `full.json` auf.

Bewahren Sie alle drei Dateien unverändert zusammen auf. Das Feld `evidence_sha256` in `full.json` ordnet die Messungen einem Testlauf zu. Die Prüfung mit `--require-mixed` lehnt unvollständige ältere Datensätze und Dateien aus verschiedenen Läufen ab. Vergleichen Sie `recovered_s` für die Website mit `search_recovered_s` für die Suche. Beide Werte geben an, wie lange die beim Neustart wartenden Aufträge brauchten. `mode_polls` zählt die SEO-Statusantworten je Prüfmodus.

Die Testumgebung umfasst 100.000 Beiträge, 820.000 Übersetzungen in zehn Sprachen und eine zusätzliche Studio-Seite mit Blöcken. Zuerst arbeiten 32 Redakteure, dann 64. Jede Gruppe durchläuft drei Tests von je 30 Minuten mit 1, 10 und 50 gleichzeitigen Lesern. Suche, Analyse, Formularübermittlung und SEO-Hintergrundprüfung laufen parallel. Nutzen Sie `--profile quick` zur Fehlersuche.

Für jeden Lauf gelten p95-Obergrenzen von 1 s für Listen und Speichern, 3 s für das Veröffentlichen und jeweils 1,5 s für HTML in beiden Themes, Suche und Formularübermittlung. Die Fehlerquote muss je Vorgangstyp unter 0,1 % liegen. Gleichen Sie die ClickHouse-Zähler und Suchindizes ab. Alle bestätigten Änderungen und Anfragen müssen erhalten bleiben, der SEO-Bericht muss aktuell sein und die Warteschlangen müssen sich vollständig leeren.

Starten Sie den Test mit drei API-Prozessen. Zwei bedienen die Redaktion, der dritte bearbeitet alle übrigen Anfragen. Wiederholen Sie den Test zum Vergleich mit zwei zusätzlichen Uvicorn-Prozessen. In unserer Windows-Testumgebung nahmen zwei Prozesse auf einem gemeinsamen Port keine neuen Verbindungen mehr an. Daher erhält unter Windows in diesem Modus jedes Theme einen eigenen Prozess und Port. Unter Linux nutzen beide Prozesse weiterhin einen gemeinsamen Port.

Nur serverseitige Next.js-Anfragen verwenden die über `MDHAPS_API_URL` festgelegte alternative API-Adresse. Die Konfiguration für Browseranfragen, die öffentliche API, Formulare, Suche, Analysen, SEO und den Hintergrundprozess bleibt unverändert. Planen Sie bis zu zehn PostgreSQL-Verbindungen pro zusätzlichem Prozess ein. Vergleichen Sie `render_listener_workers`, `render_workers` und `api_processes` in den Berichten. Die Installationsprogramme starten standardmäßig einen Uvicorn-Prozess.

GitHub führt den gemischten Lasttest für die Veröffentlichung mit `--render-workers 2` aus. Für beide Konfigurationen gelten dieselben Grenzwerte.

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## Eigener Prozess für die Warteschlange

Die API verarbeitet standardmäßig Such- und Theme-Cache-Aufträge. Zum Auslagern starten Sie zunächst in `core/api` den Befehl `python -m scripts.sync_worker` mit `SYNC_EXTERNAL_WORKER=true`, derselben Datenbank und den konfigurierten Kanälen. Aktivieren Sie danach das Flag auf allen API-Instanzen und starten Sie diese neu. SEO bleibt in der API. Für die Rückkehr deaktivieren Sie das Flag, starten die API neu und stoppen dann den separaten Prozess.

Der Test hält den Cache-Prozess in der Mitte jedes Laufs 30 Sekunden an. Messen Sie das Alter des ältesten Auftrags und die Zeit vom Neustart bis zur Erledigung des Rückstands. Vereinbaren Sie vor jedem Pilotprojekt die Wiederherstellungszeit (RTO) und den zulässigen Datenverlust (RPO).

## Ergebnis des Tests für 1.9

Der Rechner mit Windows Server 2022 hatte 36 logische CPUs und 63,8 GiB RAM. Im Einsatz waren PostgreSQL 17.6, Redis 7, Node.js 24.24.0, zwei API-Prozesse für Redakteure und einer für Lesezugriffe und SEO. Die Tabelle zeigt je Vorgang den höchsten p95 aus drei Läufen, die längste Warteschlange und die längste Erholungszeit.

| Redakteure | Liste, ms | Speichern, ms | Veröffentlichen, ms | Formular, ms | HTML, ms | Warteschlange | Erholung, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190,52 | 147,61 | 172,23 | 981,48 | 5209,05 | 219 | 9,375 |
| 64 | 280,32 | 239,98 | 248,72 | 1047,34 | 5532,20 | 444 | 13,149 |

Bei 236.280 Vorgängen traten keine Fehler auf. 97.233 Änderungen und 1.081 Anfragen wurden ohne Verluste und Duplikate geprüft. Ein einzelner Client lud HTML nacheinander ohne weitere Browserressourcen. Die Auswahl benachbarter und verwandter Beiträge muss optimiert werden. Die maximale Kapazität ist damit nicht bestimmt.

## Website vor dem Start prüfen

Öffnen Sie in Version 2.0 RC als Administrator `/launch` auf einer isolierten Kopie. Prüfen Sie den letzten nicht abgebrochenen WordPress-Import je Quelle und Typ, Medien, Links, Übersetzungen, Formularversionen, Zustellung, Freigaben, Theme, Plugins, Warteschlange und manuelle Schritte. Öffnen Sie den Bereich und prüfen Sie nach der Korrektur erneut. Testen Sie Weiterleitungen, senden Sie jede aktive Formularversion ab, prüfen Sie Empfang und Kundenrechte und stellen Sie eine Kopie wieder her.

Nur ein Superadministrator kann manuelle Prüfungen bestätigen, vom Inhaber genehmigte Ausnahmen für Warnungen erfassen oder Entscheidungen widerrufen. Bewahren Sie Nachweise getrennt auf und geben Sie eine Nummer wie `QA-123` ein. Blockaden müssen behoben werden. Prüfen Sie Entscheidungen nach Änderungen erneut. Das Protokoll erfasst die Aussage des Betreibers und prüft die Zustimmung nicht selbstständig.

Laden Sie den HTML-Kundenbericht herunter. Er enthält Zeit, Version, Status und Zahlen ohne interne Links, Anfragedaten, Protokolle oder Belegnummern. Prüfen Sie ihn vor der Weitergabe. Start, Veröffentlichung und Domainwechsel erfolgen separat.

Standardmäßig speichert `POST /api/launch/decisions` die Entscheidung und gibt `204` ohne Antwortinhalt zurück. Mit `?include_report=true` erhalten Sie den aktualisierten Bericht sofort mit Status `200`. Bei `409` öffnen Sie den Bericht erneut und prüfen den aktuellen Stand des Eintrags, bevor Sie entscheiden.

## Startprüfung wiederholen

Senden Sie nach einem Empfängerwechsel jede betroffene Formularversion probeweise ab und lassen Sie sich den Empfang bestätigen. Ein nicht eingerichteter Kanal blockiert die Prüfung. Prüfen Sie nach einer Änderung der WordPress-Seitenadresse oder des Themes die Weiterleitungen im Browser erneut. Kontrollieren Sie nach Änderungen an Rollen oder Zuweisungen den Zugriff aus Kundensicht. Meldet `/launch` beim Bestätigen `409`, aktualisieren Sie den Bericht und prüfen Sie die betroffenen Punkte.
