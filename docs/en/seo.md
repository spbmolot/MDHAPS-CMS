# SEO audit and dependency map

## Find and correct an issue

Open `/audit` with `content:read`, `versions:read` and `translations:read` in a human session. The initial scan continues after you leave. A completed report remains available while the next one is running. Wait for the ready state when deciding whether a page can safely be removed.

1. Select a language and search by title or address. Include drafts when investigating links to unpublished records. Inspect links, metadata, headings and missing or outdated languages separately. Counts refer to issues and may exceed the number of pages.
2. Open the source, correct the original or translation, save and return. An address or visibility change can require checking other pages with inbound links. Adding a previously missing target can repair existing links.
3. On `/dependencies` inspect incoming references, outgoing references and indirectly affected pages. Review private revisions with an authorized editor. Repoint dependent pages before deletion and verify the result.

## Background API

```http
GET /api/site-audit?background=true
GET /api/site-audit/status
GET /api/site-audit?background=true&group=links&page=1
GET /api/site-audit/impact/{content_id}?background=true
```

A first response with status `202` contains progress. Poll with increasing intervals and stop on `ready` or `failed`. Fetch the report when `generation` changes. On failure inspect the server log and send `refresh=true` once for a full retry. Polling with refresh can repeatedly restart expensive work.

## Capacity and limitations

After the first report, each API process checks the transaction journal every five seconds. Changes to language configuration, site domain, theme, schema, forms or media, and very large batches, can cause a full scan. Cache contents are process-local and rebuilt after restart. The audit examines stored content. Validate actual HTTP status codes, canonical URLs and external links separately.

When you reopen `/launch`, the API recalculates translation counts for changed entries. The background SEO audit updates affected title groups and links. Each process keeps a local cache. The API checks permissions on every request.

On the synthetic 100,000-record, ten-language dataset, one full scan took 234 seconds. With active polling, one edit reached the report in 457–548 ms. The final 32-editor run completed 1,152 requests with no errors. Its overall p95 was 2,932 ms. Use `tests/load/large_catalog.py` and `tests/load/editor_scale.py` only against a disposable local database with the `mdhaps_scale_` prefix. These measurements do not guarantee production latency.

## Test mixed traffic in 2.0.0-rc.1

Use a separate checkout without `.env` files. You need Python 3.12, Node.js 24, pnpm, Docker for Redis and local PostgreSQL with `initdb`, `pg_ctl` and `createdb` on your path. Run these commands from the root as a regular user. Pick a new output directory name.

For `--mixed`, reserve consecutive ports on `127.0.0.1` as shown below. The starting port `base` comes from `MDHAPS_SCALE_BASE_PORT` (default 65389). On Windows, `--mixed --render-workers 2` needs eight ports, so the allowed range for the starting port is 1024–65528. All other modes accept 1024–65529.

| `--render-workers` | Ports (`base=65389`) | Ports (`base=41420`) | Default → API | Studio → API |
| --- | --- | --- | --- | --- |
| `0` (default) | 65389–65394 | 41420–41425 | `base+1` | `base+1` |
| `1` | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Linux) | 65389–65395 | 41420–41426 | `base+6` | `base+6` |
| `2` (Windows) | 65389–65396 | 41420–41427 | `base+6` | `base+7` |

If the default ports are busy, choose another free range. For this example, set `MDHAPS_SCALE_BASE_PORT=41420`, `NEXT_PUBLIC_API_URL=http://127.0.0.1:41421`, `NEXT_PUBLIC_SITE_URL=http://127.0.0.1:41422` before building and keep the variables in the same environment throughout the run. The API uses the first port after the base port and the site uses the next one.

The lab starts dedicated Meilisearch 1.13.3 and ClickHouse 24.8 instances in Docker. To run Meilisearch locally, run `scale_run.py` and pass `--meili-binary` with the absolute path to a trusted 1.13.3 executable.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default --filter=@mdhaps/theme-studio
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --mixed --profile full --output measurements
python tests/load/scale_gate.py --require-mixed measurements/full.json
```

Use `--require-mixed` for release checks. The report must cover both themes, search, analytics and two launch review timings. The result in `preflight-2.0.0.json` must be `no_blockers_found`. The fixture registers the page schema from `examples/page-builder/content-types.json` before creating the Studio page.

Compare successful page loads, `/api/analytics/collect` requests, `204` responses and ClickHouse rows. The report distinguishes a delivery failure (`view delivery`) from a database discrepancy (`analytics reconciliation`). Investigate both.

The `visitor_keepalive_s` report field shows the idle limit in the load test. The shared visitor HTTP client stops reusing a connection after 2 s of inactivity, below the API server’s 5 s idle limit. The timeout remains 30 s and the pool still allows up to 100 connections, including up to 20 idle ones. Scoring is unchanged. The test never retries `POST` requests and counts all attempts and undelivered views.

Each editor must save at least 200 times per full mixed trial. Each reader requests Studio every fourth time. Each synthetic view has a unique ID. Matching IDs against ClickHouse reveals omissions and duplicates even when totals agree. The lab then opens a published article in each of the ten languages. For a separate check, keep `preflight-2.0.0.json` and `public-read.json` alongside `full.json`.

Keep all three files together and unchanged. The `evidence_sha256` field in `full.json` ties the measurements to one run. The `--require-mixed` check rejects incomplete older bundles and files from different runs. Compare `recovered_s` for the site queue with `search_recovered_s` for the search queue. Both measure the time to clear jobs waiting at restart. The `mode_polls` field counts SEO status responses for each audit mode.

The lab contains 100,000 posts, 820,000 translations across ten languages and one additional Studio page with blocks. Run 32 editors first, then 64. Each group runs three 30-minute trials with 1, 10 and 50 concurrent readers respectively. Search, analytics, form submissions and background SEO checks run concurrently. Use `--profile quick` for diagnostics.

In each trial, p95 must be at most 1 s for lists and saves, 3 s for publishing and 1.5 s each for HTML on both themes, search and form submissions. Errors must stay below 0.1% for each operation type. Reconcile the ClickHouse counters and search indexes. Preserve all acknowledged changes and submissions, keep the SEO report current and check that queues drain completely.

Start with three API processes. Two serve editors and the third handles all other requests. For comparison, run the test with two additional Uvicorn processes. In our Windows test, two processes sharing a port stopped accepting new connections. The lab therefore gives each theme its own process and port on Windows in this mode. On Linux the two processes still share a port.

Only server-side Next.js requests use the alternate API address via `MDHAPS_API_URL`. Browser and public API requests, forms, search, analytics, SEO and the background worker keep their existing configuration. Allow up to ten PostgreSQL connections per additional process. Compare `render_listener_workers`, `render_workers` and `api_processes` across reports. The installers start one Uvicorn process by default.

The release workflow uses `--render-workers 2` for this mixed load test. The performance thresholds are the same for both configurations.

```bash
python tests/load/scale_run.py --mixed --render-workers 2 --profile full --output measurements-split
python tests/load/scale_gate.py --require-mixed measurements-split/full.json
```

## Separate queue worker

By default the API handles search and theme cache jobs. To move them out, first run `python -m scripts.sync_worker` from `core/api` with `SYNC_EXTERNAL_WORKER=true`, the same database and the configured channel settings. Then enable this flag on every API instance and restart them. SEO stays in the API. To revert, first disable the flag and restart the API, then stop the separate worker.

The lab stops the cache worker for 30 seconds midway through each trial. Track the oldest job’s age and time from restart until the accumulated jobs finish. Agree on recovery time (RTO) and acceptable data loss (RPO) separately before each pilot.

## 1.9 rehearsal results

The Windows Server 2022 host had 36 logical CPUs and 63.8 GiB of RAM. The stack used PostgreSQL 17.6, Redis 7, Node.js 24.24.0, two editorial API processes and one for reads and SEO. The table shows the worst p95 for each operation across three trials, the peak queue depth and the longest recovery.

| Editors | List, ms | Save, ms | Publish, ms | Form, ms | HTML, ms | Queue | Recovery, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190.52 | 147.61 | 172.23 | 981.48 | 5209.05 | 219 | 9.375 |
| 64 | 280.32 | 239.98 | 248.72 | 1047.34 | 5532.20 | 444 | 13.149 |

No errors occurred in 236,280 operations. We verified 97,233 changes and 1,081 submissions with no losses or duplicates. A single sequential client loaded HTML without browser assets. Selecting adjacent and related posts needs optimization. These measurements do not establish maximum capacity.

## Review a site before launch

In the 2.0 release candidate open `/launch` as an administrator on an isolated copy. Review the latest non-cancelled WordPress import per source and type, media and link issues, translations, form versions, deliveries, editorial review, theme and plugin compatibility, the queue and manual checks. Open a section, fix issues and check again. Manually test live redirects, submit each active form version and confirm receipt, verify client permissions and restore a backup.

Only a super administrator can attest a manual check, record an owner-approved exception to a warning or revoke a decision. Keep proof separately and enter a record ID such as `QA-123`. Blockers must be fixed. Revisit decisions after changes. The audit trail records an operator’s statement and cannot independently establish consent.

Download the client HTML report. It includes time, version, statuses and counts without internal links, lead details, logs or ticket IDs. Review the file before sharing it. Launch, publishing and domain changes are separate actions.

By default, `POST /api/launch/decisions` saves the decision and returns `204` with no response body. Add `?include_report=true` to get the updated report immediately with status `200`. If the server returns `409`, reopen the report and review the current state of the item before deciding.

## When to repeat launch checks

After a recipient changes, send a fresh test submission for each affected form version and confirm receipt. A disconnected channel blocks the check. After a WordPress page address or theme changes, test redirects again in a browser. When roles or assignments change, check access as the client. If confirming in `/launch` returns `409`, refresh the report and review the affected items.
