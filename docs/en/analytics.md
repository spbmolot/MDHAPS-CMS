# Analytics and editorial recommendations

## Connect ClickHouse

Collection stays off while `CLICKHOUSE_HOST` is empty. For a local API on the host and ClickHouse in Docker, set a dedicated password in the Compose process environment variable `CLICKHOUSE_PASSWORD` before creating the container. ClickHouse requires this password at startup. You can start Redis and Meilisearch without it. Supply the secret through the environment or an untracked root `.env` file. Start the service from the project root.

```sh
docker compose up -d clickhouse
docker compose ps clickhouse
curl http://127.0.0.1:8123/ping
```

Add these settings in `core/api/.env`. Replace the example password with the value passed to the container. The application and Compose read separate configuration files. Give each isolated site its own database and account. Restart the API.

```dotenv
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=mdhaps
CLICKHOUSE_PASSWORD=replace-with-the-same-secret
CLICKHOUSE_DATABASE=mdhaps_analytics
ANALYTICS_RETENTION_DAYS=365
ANALYTICS_FLUSH_SECONDS=5
```

The database account needs permission to create the database and tables, alter the schema, write and read. The API prepares `page_views`, `search_queries` and `form_events` on connection. If the API runs on another network, configure a host reachable from the API process. Restrict direct access to ClickHouse.

## Check event collection

1. Open a published article in a regular browser. In the network panel look for `POST /api/analytics/collect` and HTTP 204. Events reach the database in batches. A 204 response alone does not confirm that a row was stored.
2. Sign in with `analytics:read` and open Analytics after the flush interval. Check path, language and time in the overview and the last 30 minutes of activity.
3. Run a public [search](search.md) for a phrase known to be missing. Only the first results page counts. Searches with draft access are excluded. To check the funnel, open a published [form](forms.md), focus a field and send a test request.

## Use recommendations

The overview includes today. Recommendations compare complete UTC days with the preceding period of the same length. Open a suggestion and inspect the underlying rows before changing content. The server applies rules without calling a language model. It shows up to one recommendation per section and never publishes changes automatically.

| Signal                                                        | What to check                                                                                                  |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| At least two submissions attributed to a known internal path  | Identify the last page before the form was opened. Compare submission rate and volume. Check sales separately. |
| At least 25% fewer views from a baseline of 10 or more        | Check page availability, URL changes, seasonality and collection coverage for both periods.                    |
| At least three zero-result searches                           | Check the language and index health. Consider adding the reader’s wording to the content.                      |
| At least five views for a language version needing attention  | Open the [translation center](translations.md) and check for missing or changed text.                          |
| At least ten views and 90 days without changes                | Check dates, prices, contact details and links in the article.                                                 |
| The same field was last in at least three incomplete attempts | Check the label, required status and mobile input. Last focus does not explain why a visitor left.             |

Issuing a token counts as opening a form. The first focused field or submission marks a start. Each attempt has a 30-minute window. Submissions later deleted or marked as spam remain in event statistics. These figures can differ from the current inbox.

Content recommendations need `content:read`. Translations also require `translations:read` and `versions:read`. Opening the builder requires `forms:manage`. Catalog matching covers up to 500 popular paths and 500 path and language pairs. For custom URL structures, check the rules in `core/api/app/services/insights.py`.

## Read the form report

Compare opens, starts, submissions and abandonments separately for each form, version and language. An opening without a submission after 30 minutes counts as an abandonment even if the visitor never focused a field. The opening date in UTC determines the reporting period. Replaying an event does not increase counts.

The report shows up to 30 combinations ranked by opens. It flags a shortened list, missing events, unknown languages and older archives that combine languages. Attempts without a recorded opening are counted separately. A dash replaces the conversion rate for groups with pending attempts or incomplete data. Use requests from real visitors to assess conversion.

A weekly recommendation opens the relevant translation or the current form in the visitor’s language. The editor selects the field if it still exists and warns when the version has changed. Incomplete groups do not trigger field recommendations.

## Weekly report and API

Open the Weekly report tab at `/analytics?tab=weekly`. For an installation under `/admin`, add that prefix. Select a week and use print to save a PDF. Starting Monday at 01:00 UTC the API archives the previous Monday through Sunday. After a temporary failure it retries in five minutes. The snapshot lives in the main site database. Late events do not change an archived report.

Up to 12 completed weeks are available within retention. Without a snapshot, the report uses remaining events and the current catalog. The interface marks such recalculations. Comparing two 30-day periods needs at least 61 days including today. Actual coverage can be shorter if collection started recently.

Read requests require authentication. Example paths follow. See the [route reference](routes.md) for the API inventory.

```http
GET /api/analytics/summary?days=7
GET /api/analytics/realtime?minutes=30
GET /api/analytics/insights?days=7
GET /api/analytics/weekly?weeks_ago=0
```

## Missing events and privacy

- If the API returns `{"enabled": false}`, check the running process configuration. For 503 check the port, password, permissions and API logs. Connection attempts are spaced by at least 30 seconds. Use archived weekly reports during an outage.
- In-memory buffers hold up to 50,000 events each. Older entries are evicted on overflow. A restart can lose pending events. Check collection continuity before concluding that traffic dropped.
- The daily visitor identifier rotates on UTC dates. One person can count on multiple days, and a shared proxy can merge visitors. DNT and GPC signals are respected. Field events omit answer values. Search terms and page titles may contain personal information. Limit access to them and to backups.
