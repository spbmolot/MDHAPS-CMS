# Suche und Indexierung

## Stichwortsuche aktivieren

Mit `SEARCH_ENABLED=false` liefert die API bei Suchanfragen 503. Sie überspringt Dienstprüfungen und neue Indizierungsaufträge und pausiert bereits vorhandene Aufträge. Fällt Meilisearch bei aktiver Suche aus, meldet die Überwachung den Ausfall und die Warteschlange speichert Änderungen. Starten Sie den lokalen Container im Projektstamm und prüfen Sie seinen Zustand.

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

Läuft die API auf dem Host, ergänzen Sie in `core/api/.env` diese Einstellungen und starten Sie den Prozess neu. Lokales Compose gibt nur einen Loopback-Port frei. Richten Sie auf Servern die Meilisearch-Authentifizierung ein, übergeben Sie den zugehörigen `MEILISEARCH_MASTER_KEY` nur dem Server und sperren Sie direkten Browserzugriff. Nutzen Sie für getrennte Websites eigene Suchinstanzen.

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

Indexieren Sie bestehende Inhalte in `core/api` mit aktiver Python-Umgebung vollständig neu. Verwenden Sie dieselben Datenbank- und Sucheinstellungen wie die laufende API. Prüfen Sie zuerst Zielhosts und freien Speicher für temporäre Indizes.

```sh
python scripts/reindex_search.py
```

Für einen einzelnen Inhaltstyp wie Blogbeiträge genügt `python scripts/reindex_search.py --type post` anstelle des vollständigen Befehls. Das System erstellt separate Indizes und schaltet nach erfolgreicher Verarbeitung um. Vermeiden Sie parallele Neuindexierungen derselben Website. Prüfen Sie belegte Warteschlangen in den Einstellungen und warten Sie auf den Abschluss der laufenden Aufgabe.

## Ergebnisse prüfen

Jede Kombination aus Inhaltstyp und Sprache hat einen eigenen Index. Die Standardsprache nutzt das Original. Öffentliche Ergebnisse in einer anderen Sprache setzen voraus, dass Original und Übersetzung veröffentlicht sind. Bei ausstehender Übersetzung bleibt das Original in der Standardsprache auffindbar. Anfragen ohne `locale` verwenden die aktive Standardsprache. Prüfen Sie, ob sie eingerichtet ist.

Veröffentlichen Sie zum Test einen `post` mit garden im Titel. Aktivieren Sie Englisch und veröffentlichen Sie die englische Übersetzung, falls Englisch nicht Standardsprache ist. Führen Sie die Anfragen ohne Redaktionssitzung aus. Unter Windows können Sie für diese Beispiele `curl.exe` verwenden.

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- Vergleichen Sie `hits` mit den veröffentlichten Einträgen. Die öffentliche API gleicht Treffer mit der Datenbank ab. Veraltete Treffer können vorübergehend verschwinden, bis der Index nachgezogen hat. Redaktionsmitglieder mit Entwurfszugriff sehen möglicherweise andere Ergebnisse.
- Setzen Sie `limit` auf 1 bis 100 Einträge und wählen Sie die Startposition mit `offset`. Die Anzahl `total` ist geschätzt. Wegen der Standardgrenze von 1.000 Treffern je Index eignet sich eine Suchantwort nicht zum Zählen eines ganzen Katalogs.
- Das Feld `processing_time_ms` gibt die Verarbeitungszeit der Suche an. Messen Sie für die wahrgenommene Latenz die gesamte HTTP-Anfrage. Prüfen Sie häufige Suchen ohne Treffer in den [Analysen](analytics.md).

## Hybrid- und Vektorsuche

Standard ist die Stichwortsuche. Zum Vergleich mit semantischer Suche richten Sie eine separate Testumgebung mit Meilisearch 1.13.3 aus Compose und einem lokalen Ollama-Dienst ein. Laden Sie das Modell auf dem Rechner mit Ollama herunter.

```sh
ollama pull bge-m3
```

Diese Einstellungen setzen Docker Desktop mit Ollama auf dem Host voraus. Verwenden Sie eine von Meilisearch erreichbare Adresse. Unter Linux kann das eine Adresse im privaten Containernetz sein. Prüfen Sie die Verbindung zum Modelldienst, starten Sie die API neu und indexieren Sie neu. Die Vektorgenerierung für große Archive kann lange dauern.

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

Vergleichen Sie dieselbe Abfrage für einen `content_type` und eine Sprache mit verschiedenen Werten für `semantic_ratio`. Null wählt nur Stichwörter, eins semantische Suche, Zwischenwerte mischen beide Verfahren. Ein positiver Wert erfordert genau einen Index.

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

Setzen Sie für eine kompatible Embedding-API `SEARCH_SEMANTIC_PROVIDER=openai`, `SEARCH_SEMANTIC_OPENAI_BASE_URL` und optional `SEARCH_SEMANTIC_OPENAI_API_KEY`. Wählen Sie ein dort verfügbares Modell. Setzen Sie `SEARCH_SEMANTIC_DIMENSIONS` nur bei bekannter exakter Dimension. **Der Anbieter erhält indexierte Dokumenttexte einschließlich Entwürfen sowie Suchanfragen.** Prüfen Sie vor Aktivierung, ob Sie diese Daten weitergeben dürfen. Verwenden Sie für externe Verbindungen HTTPS und beschränken Sie den Zugriff auf Schlüssel und Sicherungen des Suchdienstes.

## Pilotversuch mit zwei Websites

Legen Sie in `core/api` auf einem isolierten Rechner mit Docker und Python 3.12 eine eigene Umgebung an. Der temporäre Modelldienst ist für den Container über das Netz erreichbar. Das PowerShell-Beispiel speichert Modelle und Ergebnisse außerhalb des Repositorys. Verwenden Sie je Lauf eine neue Ausgabedatei. Die Kontrolldatensätze nutzen englische und russische Anfragen zu zwei fiktiven Websites und ein lokales CPU-Modell, `multilingual-e5-small`. Dies ist ein separater Versuch. Wiederholen Sie die Auswertung mit eigenem Modell und eigenen Daten vor Änderungen im laufenden Betrieb.

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

Bereiten Sie für eigene Daten mindestens zwei Dateien nach den Beispielen [Magazin](../../core/api/scripts/pilot/corpora/journal.json) und [Leistungskatalog](../../core/api/scripts/pilot/corpora/studio.json) vor. Entfernen Sie personenbezogene Daten, setzen Sie `source` auf `pilot`, vergeben Sie einen eindeutigen Websitecode und listen Sie pro Anfrage relevante Dokumente auf. Übergeben Sie Dateipfade mit `--data`. Vergleichen Sie den Anteil der Anfragen mit relevantem Treffer unter den ersten fünf (`hit_at_5`) und die Latenz `p95_ms` getrennt nach Website und Sprache. Prüfen Sie Anfragen ohne passende Antwort separat.

## Fehlerbehebung

- Bei 400 prüfen Sie aktive Sprache, technischen Typnamen und Aktivierung der semantischen Suche. Prüfen Sie bei 422 Parametergrenzen und übergeben Sie eine nicht leere Anfrage.
- Bei 503 prüfen Sie Meilisearch-Adresse und -Schlüssel, Modellverfügbarkeit und API-Protokolle. Nach Start des Suchdienstes hält die API mindestens 30 Sekunden Abstand zwischen erneuten Verbindungsversuchen.
- Prüfen Sie bei leeren Ergebnissen Veröffentlichungsstatus und [Übersetzung](translations.md), dann die Synchronisierung. Indexieren Sie nach Import älterer Daten neu. Dauert die Indexierung nach Modellwechsel zu lange, prüfen Sie Dienstlast und Aufgabenprotokolle, bevor Sie `MEILISEARCH_REINDEX_TIMEOUT_SECONDS` erhöhen.
