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
