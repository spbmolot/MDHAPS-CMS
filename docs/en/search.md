# Search and indexing

## Enable keyword search

With `SEARCH_ENABLED=false` the API returns 503 for search. It skips probes and new indexing jobs and pauses existing jobs. If search is enabled but Meilisearch fails, monitoring still reports the outage and the queue retains changes. Start the local container from the project root and check its health.

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

For an API on the host, add these settings to `core/api/.env` and restart the process. Local Compose exposes only a loopback port. On a server, configure Meilisearch authentication, provide the corresponding `MEILISEARCH_MASTER_KEY` only to the server and block direct browser access. Use separate search instances for separate sites.

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

For existing content, run a full reindex from `core/api` using the active Python environment. Use the same database and search settings as the running API. Confirm the target hosts and free space for temporary indexes first.

```sh
python scripts/reindex_search.py
```

For a single content type such as blog posts, use `python scripts/reindex_search.py --type post` instead of the full command. The system builds separate indexes and switches them after successful processing. Avoid simultaneous reindex operations for the same site. If the queue is busy, inspect it in settings and let the active task finish.

## Check results

Each content type and language pair has its own index. The default language uses the original. For public results in another language, both the original and its translation must be published. Visitors can still find the original in the default language while a translation is pending. Requests without `locale` use the active default language. Confirm one is configured.

For a test, publish a `post` with garden in the title. Enable English and publish the English translation if it is not the default language. Run the requests without an editor session. On Windows you can use `curl.exe` for these examples.

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- Compare `hits` with published records. The public API checks matches against the database. A stale match may temporarily disappear while indexing catches up. Editors with draft access may see different results.
- Set `limit` to 1 through 100 records and choose the starting position with `offset`. The `total` count is an estimate. The default limit of 1,000 matches per index makes a search response unsuitable for counting an entire catalog.
- The `processing_time_ms` field reports search processing time. Measure the complete HTTP request for user-facing latency. Check frequent zero-result searches in [analytics](analytics.md).

## Hybrid and vector search

Keyword search is the default. To compare it with semantic search, prepare a separate lab using Meilisearch 1.13.3 from Compose and a local Ollama service. Download the model on the machine running Ollama.

```sh
ollama pull bge-m3
```

These settings assume Docker Desktop with Ollama on the host. Use an address reachable from Meilisearch. On Linux this could be an address on a private container network. Check connectivity to the model service, then restart the API and reindex. Generating vectors for a large archive can take substantial time.

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

Compare the same query for one `content_type` and language using different `semantic_ratio` values. Zero selects keywords only, one selects semantic search and intermediate values mix both approaches. A positive value requires a single index.

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

To use a compatible embedding API set `SEARCH_SEMANTIC_PROVIDER=openai`, `SEARCH_SEMANTIC_OPENAI_BASE_URL` and optionally `SEARCH_SEMANTIC_OPENAI_API_KEY`. Choose a model available from that provider. Only set `SEARCH_SEMANTIC_DIMENSIONS` when you know the exact dimension. **The provider receives indexed document text, including drafts, and search queries.** Check that you can share these data before enabling the provider. Use HTTPS for external connections and restrict access to keys and search service backups.

## Pilot on two sites

From `core/api` on an isolated machine with Docker and Python 3.12, create a separate environment. The temporary model handler is accessible to the container over the network. This PowerShell example keeps models and results outside the repository. Use a new output file per run. The control datasets use English and Russian queries for two fictional sites and a local CPU model, `multilingual-e5-small`. This is a separate experiment. Repeat the evaluation with your own model and data before changing a live site.

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

For your own data, prepare at least two files following the [journal](../../core/api/scripts/pilot/corpora/journal.json) and [service catalog](../../core/api/scripts/pilot/corpora/studio.json) examples. Remove personal data, set `source` to `pilot`, specify a unique site code and list relevant documents for every query. Pass file paths with `--data`. Compare the share of queries with a relevant top-five result (`hit_at_5`) and `p95_ms` latency separately for each site and language. Review queries without a suitable answer separately.

## Troubleshooting

- For 400 check the active language, type machine name and whether semantic search is enabled. For 422 check parameter ranges and supply a nonempty query.
- For 503 check the Meilisearch address and key, model availability and API logs. The API spaces reconnection attempts at least 30 seconds apart after search service startup.
- For empty results check publication status and the [translation](translations.md), then inspect synchronization. Reindex after importing older data. If indexing takes too long after a model change, check service load and task logs before increasing `MEILISEARCH_REINDEX_TIMEOUT_SECONDS`.
