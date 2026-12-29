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

On the synthetic 100,000-record, ten-language dataset, one full scan took 234 seconds. With active polling, one edit reached the report in 457–548 ms. The final 32-editor run completed 1,152 requests with no errors. Its overall p95 was 2,932 ms. Use `tests/load/large_catalog.py` and `tests/load/editor_scale.py` only against a disposable local database with the `mdhaps_scale_` prefix. These measurements do not guarantee production latency.

## Reproduce the 1.9 rehearsal

Use a separate checkout without `.env` files. You need Python 3.12, Node.js 24, pnpm, Docker for Redis and local PostgreSQL with `initdb`, `pg_ctl` and `createdb` on your path. Free ports 65389–65393. Run these commands from the root as a regular user. Pick a new output directory name.

```bash
pnpm install --frozen-lockfile
pnpm turbo run build --filter=@mdhaps/theme-default
python -m pip install -r tests/load/requirements.txt
python tests/load/scale_run.py --profile full --output measurements
python tests/load/scale_gate.py measurements/full.json
```

The temporary stack contains 100,000 items and 820,000 language versions across ten languages. Run 32 editors first, then 64. Each group runs three 30-minute trials with site reads, form submissions and background SEO checks. Use `--profile quick` for diagnostics. The older combined p95 above is not directly comparable to per-operation percentiles.

For each 32-editor trial the p95 limits are 1 s for lists, 1.5 s for saves and 3 s for publishing. At 64 editors measure delays and queue growth. Both groups require under 0.1% errors, preservation of all acknowledged edits and submissions, an up-to-date SEO report and an empty queue after draining.

## Separate queue worker

By default the API handles search and theme cache jobs. To move them out, first run `python -m scripts.sync_worker` from `core/api` with `SYNC_EXTERNAL_WORKER=true`, the same database and the configured channel settings. Then enable this flag on every API instance and restart them. SEO stays in the API. To revert, first disable the flag and restart the API, then stop the separate worker.

The lab stops the cache worker for 30 seconds midway through each trial. Track the oldest job’s age and time from restart until the accumulated jobs finish. Search and analytics are off. Agree on recovery time (RTO) and acceptable data loss (RPO) separately before each pilot.

## 1.9 rehearsal results

The Windows Server 2022 host had 36 logical CPUs and 63.8 GiB of RAM. The stack used PostgreSQL 17.6, Redis 7, Node.js 24.24.0, two editorial API processes and one for reads and SEO. The table shows the worst p95 for each operation across three trials, the peak queue depth and the longest recovery.

| Editors | List, ms | Save, ms | Publish, ms | Form, ms | HTML, ms | Queue | Recovery, s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 32 | 190.52 | 147.61 | 172.23 | 981.48 | 5209.05 | 219 | 9.375 |
| 64 | 280.32 | 239.98 | 248.72 | 1047.34 | 5532.20 | 444 | 13.149 |

No errors occurred in 236,280 operations. We verified 97,233 changes and 1,081 submissions with no losses or duplicates. A single sequential client loaded HTML without browser assets. Selecting adjacent and related posts needs optimization. These measurements do not establish maximum capacity.

## Review a site before launch

In the 2.0 beta open `/launch` as an administrator on an isolated copy. Review the latest non-cancelled WordPress import per source and type, media and link issues, translations, form versions, deliveries, editorial review, theme and plugin compatibility, the queue and manual checks. Open a section, fix issues and check again. Manually test live redirects, submit each active form version and confirm receipt, verify client permissions and restore a backup.

Only a super administrator can attest a manual check, record an owner-approved exception to a warning or revoke a decision. Keep proof separately and enter a record ID such as `QA-123`. Blockers must be fixed. Revisit decisions after changes. The audit trail records an operator’s statement and cannot independently establish consent.

Download the client HTML report. It includes time, version, statuses and counts without internal links, lead details, logs or ticket IDs. Review the file before sharing it. Launch, publishing and domain changes are separate actions.

## When to repeat launch checks

After a recipient changes, send a fresh test submission for each affected form version and confirm receipt. A disconnected channel blocks the check. After a WordPress page address or theme changes, test redirects again in a browser. When roles or assignments change, check access as the client. If confirming in `/launch` returns `409`, refresh the report and review the affected items.
