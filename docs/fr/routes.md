# Référence HTTP

Opérations issues d’OpenAPI. Un astérisque indique les paramètres de requête obligatoires.

En développement, ouvrez `/docs` pour examiner le corps des requêtes, les réponses et les erreurs. Consultez le [guide de l’API](api.md) pour les règles d’accès.

## Opérations et paramètres

| Méthode | Chemin | Paramètres de requête |
| --- | --- | --- |
| `GET` | `/api/admin/activity` | `boundary` |
| `GET` | `/api/admin/roles` | `—` |
| `POST` | `/api/admin/roles` | `—` |
| `DELETE` | `/api/admin/roles/{role_id}` | `—` |
| `PATCH` | `/api/admin/roles/{role_id}` | `—` |
| `GET` | `/api/admin/settings` | `—` |
| `POST` | `/api/admin/settings` | `—` |
| `GET` | `/api/admin/stats` | `—` |
| `GET` | `/api/admin/users` | `page, limit` |
| `POST` | `/api/admin/users` | `—` |
| `DELETE` | `/api/admin/users/{user_id}` | `—` |
| `PATCH` | `/api/admin/users/{user_id}` | `—` |
| `POST` | `/api/analytics/collect` | `—` |
| `GET` | `/api/analytics/insights` | `days` |
| `GET` | `/api/analytics/realtime` | `minutes` |
| `GET` | `/api/analytics/summary` | `days` |
| `GET` | `/api/analytics/weekly` | `weeks_ago` |
| `GET` | `/api/api-keys` | `—` |
| `POST` | `/api/api-keys` | `—` |
| `DELETE` | `/api/api-keys/{key_id}` | `—` |
| `PATCH` | `/api/api-keys/{key_id}` | `—` |
| `GET` | `/api/audit-log` | `user_id, action, entity_type, entity_id, page, limit` |
| `POST` | `/api/auth/change-password` | `—` |
| `POST` | `/api/auth/login` | `—` |
| `POST` | `/api/auth/logout` | `—` |
| `GET` | `/api/auth/me` | `—` |
| `POST` | `/api/auth/refresh` | `—` |
| `GET` | `/api/auth/session/accent` | `—` |
| `PUT` | `/api/auth/session/accent` | `—` |
| `GET` | `/api/auth/session/appearance` | `—` |
| `PATCH` | `/api/auth/session/appearance` | `—` |
| `POST` | `/api/auth/session/change-password` | `—` |
| `POST` | `/api/auth/session/login` | `—` |
| `POST` | `/api/auth/session/logout` | `—` |
| `POST` | `/api/auth/session/refresh` | `—` |
| `GET` | `/api/calendar` | `start*, end*, queue, page, q, limit, planned` |
| `POST` | `/api/calendar/{content_id}` | `—` |
| `GET` | `/api/comments` | `status, offset, limit` |
| `DELETE` | `/api/comments/{comment_id}` | `expected_status*` |
| `PATCH` | `/api/comments/{comment_id}` | `—` |
| `GET` | `/api/comments/{content_type}/{slug}` | `offset, limit` |
| `POST` | `/api/comments/{content_type}/{slug}` | `—` |
| `GET` | `/api/content-types` | `—` |
| `POST` | `/api/content-types` | `—` |
| `GET` | `/api/content-types/export` | `—` |
| `POST` | `/api/content-types/import` | `dry_run` |
| `DELETE` | `/api/content-types/{name}` | `expected_updated_at` |
| `GET` | `/api/content-types/{name}` | `—` |
| `PUT` | `/api/content-types/{name}` | `dry_run, expected_updated_at` |
| `GET` | `/api/content-types/{name}/dependencies` | `—` |
| `POST` | `/api/content/page/batch-drafts` | `—` |
| `GET` | `/api/content/post/{slug}/navigation` | `locale` |
| `GET` | `/api/content/{content_type}` | `page, limit, status, tag, locale` |
| `POST` | `/api/content/{content_type}` | `—` |
| `DELETE` | `/api/content/{content_type}/{slug}` | `expected_version` |
| `GET` | `/api/content/{content_type}/{slug}` | `draft_token, studio_locale, include_translation, require_preview` |
| `PUT` | `/api/content/{content_type}/{slug}` | `—` |
| `POST` | `/api/content/{content_type}/{slug}/preview-token` | `—` |
| `POST` | `/api/content/{content_type}/{slug}/publish` | `expected_version` |
| `POST` | `/api/content/{content_type}/{slug}/unpublish` | `expected_version` |
| `GET` | `/api/content/{content_type}/{slug}/versions` | `page, limit` |
| `GET` | `/api/content/{content_type}/{slug}/versions/compare` | `version_a*, version_b*` |
| `GET` | `/api/content/{content_type}/{slug}/versions/{version_num}` | `—` |
| `POST` | `/api/content/{content_type}/{slug}/versions/{version_num}/restore` | `expected_version` |
| `GET` | `/api/editor-content/{content_type}` | `q, status, page, limit` |
| `GET` | `/api/editor-discussions/{content_id}` | `revision, locale, page` |
| `POST` | `/api/editor-discussions/{content_id}` | `—` |
| `POST` | `/api/editor-discussions/{thread_id}/reply` | `—` |
| `POST` | `/api/editor-discussions/{thread_id}/resolve` | `—` |
| `GET` | `/api/editorial` | `state, assigned_to_me, limit, offset, paged, cursor` |
| `GET` | `/api/editorial/policy` | `—` |
| `PUT` | `/api/editorial/policy` | `—` |
| `GET` | `/api/editorial/{kind}/{slug}` | `revision` |
| `POST` | `/api/editorial/{kind}/{slug}` | `—` |
| `POST` | `/api/editorial/{kind}/{slug}/{revision}/preview` | `—` |
| `DELETE` | `/api/ext/{slug}/{path}` | `—` |
| `GET` | `/api/ext/{slug}/{path}` | `—` |
| `PATCH` | `/api/ext/{slug}/{path}` | `—` |
| `POST` | `/api/ext/{slug}/{path}` | `—` |
| `PUT` | `/api/ext/{slug}/{path}` | `—` |
| `GET` | `/api/fleet` | `—` |
| `GET` | `/api/fleet/brand` | `—` |
| `PUT` | `/api/fleet/brand` | `—` |
| `POST` | `/api/fleet/clients` | `—` |
| `GET` | `/api/fleet/rollouts` | `—` |
| `POST` | `/api/fleet/rollouts` | `—` |
| `POST` | `/api/fleet/rollouts/{rollout_id}/advance` | `—` |
| `POST` | `/api/fleet/rollouts/{rollout_id}/cancel` | `—` |
| `POST` | `/api/fleet/sites` | `—` |
| `PUT` | `/api/fleet/sites/{site_id}/access` | `—` |
| `POST` | `/api/fleet/sites/{site_id}/actions` | `—` |
| `GET` | `/api/fleet/sites/{site_id}/backups` | `—` |
| `POST` | `/api/fleet/sites/{site_id}/reconcile` | `—` |
| `GET` | `/api/forms` | `—` |
| `POST` | `/api/forms` | `—` |
| `GET` | `/api/forms/catalog-impact` | `content_id*` |
| `GET` | `/api/forms/options` | `locale` |
| `PUT` | `/api/forms/{form_id}` | `—` |
| `GET` | `/api/geo/locale` | `—` |
| `GET` | `/api/graphql` | `—` |
| `POST` | `/api/graphql` | `—` |
| `GET` | `/api/health` | `—` |
| `GET` | `/api/health/editorial` | `—` |
| `GET` | `/api/health/live` | `—` |
| `GET` | `/api/health/operations` | `—` |
| `GET` | `/api/health/operations/pool` | `—` |
| `POST` | `/api/health/operations/reindex` | `—` |
| `POST` | `/api/health/operations/retry` | `—` |
| `GET` | `/api/health/ready` | `—` |
| `GET` | `/api/i18n/center` | `q, content_type, content_id, locale, state, page, page_size` |
| `GET` | `/api/i18n/center/{content_type}/{slug}/{locale}` | `—` |
| `GET` | `/api/i18n/content/{content_type}/{slug}/translations` | `—` |
| `POST` | `/api/i18n/content/{content_type}/{slug}/translations` | `—` |
| `DELETE` | `/api/i18n/content/{content_type}/{slug}/translations/{locale_code}` | `expected_version, expected_id` |
| `GET` | `/api/i18n/content/{content_type}/{slug}/translations/{locale_code}` | `draft_token` |
| `PUT` | `/api/i18n/content/{content_type}/{slug}/translations/{locale_code}` | `—` |
| `GET` | `/api/i18n/locales` | `active_only` |
| `POST` | `/api/i18n/locales` | `—` |
| `DELETE` | `/api/i18n/locales/{code}` | `—` |
| `PUT` | `/api/i18n/locales/{code}` | `—` |
| `GET` | `/api/i18n/stats/translations` | `—` |
| `GET` | `/api/launch` | `—` |
| `POST` | `/api/launch/decisions` | `include_report` |
| `GET` | `/api/leads` | `form_id, status, limit, offset` |
| `DELETE` | `/api/leads/{lead_id}` | `version*` |
| `GET` | `/api/leads/{lead_id}` | `—` |
| `PATCH` | `/api/leads/{lead_id}` | `—` |
| `GET` | `/api/leads/{lead_id}/files/{file_id}` | `—` |
| `POST` | `/api/leads/{lead_id}/reconcile` | `—` |
| `POST` | `/api/leads/{lead_id}/retry` | `—` |
| `GET` | `/api/media` | `page, limit, folder, collection, q, duplicates, mime_type` |
| `GET` | `/api/media/folders/list` | `—` |
| `POST` | `/api/media/library/batch` | `—` |
| `GET` | `/api/media/library/groups` | `—` |
| `POST` | `/api/media/library/groups` | `—` |
| `PUT` | `/api/media/library/groups` | `—` |
| `POST` | `/api/media/library/scan` | `after` |
| `POST` | `/api/media/upload` | `—` |
| `GET` | `/api/media/variants` | `url*` |
| `DELETE` | `/api/media/{media_id}` | `—` |
| `GET` | `/api/media/{media_id}` | `—` |
| `PUT` | `/api/media/{media_id}` | `—` |
| `GET` | `/api/plugins` | `—` |
| `GET` | `/api/plugins/capabilities` | `—` |
| `POST` | `/api/plugins/check-compatibility` | `—` |
| `GET` | `/api/plugins/hooks/available` | `—` |
| `POST` | `/api/plugins/sync` | `—` |
| `DELETE` | `/api/plugins/{slug}` | `—` |
| `GET` | `/api/plugins/{slug}` | `—` |
| `POST` | `/api/plugins/{slug}/disable` | `—` |
| `POST` | `/api/plugins/{slug}/enable` | `—` |
| `GET` | `/api/plugins/{slug}/settings` | `—` |
| `PUT` | `/api/plugins/{slug}/settings` | `—` |
| `GET` | `/api/public/forms/{slug}` | `locale, offer, service, specialist, link_service` |
| `POST` | `/api/public/forms/{slug}/field` | `—` |
| `GET` | `/api/public/forms/{slug}/options` | `kind*, version*, locale, q, cursor, selected` |
| `POST` | `/api/public/forms/{slug}/submit` | `—` |
| `POST` | `/api/public/forms/{slug}/view` | `—` |
| `POST` | `/api/public/studio/services` | `—` |
| `GET` | `/api/relations/options` | `content_type, locale, q, page, limit` |
| `POST` | `/api/revalidate/all` | `—` |
| `POST` | `/api/revalidate/content` | `—` |
| `POST` | `/api/revalidate/path` | `—` |
| `POST` | `/api/revalidate/tag` | `—` |
| `GET` | `/api/sandbox` | `—` |
| `POST` | `/api/sandbox` | `—` |
| `GET` | `/api/sandbox/count` | `q` |
| `DELETE` | `/api/sandbox/{box_id}` | `—` |
| `GET` | `/api/sandbox/{box_id}` | `—` |
| `POST` | `/api/sandbox/{box_id}/apply` | `—` |
| `GET` | `/api/sandbox/{box_id}/entries/{entry_id}` | `—` |
| `PUT` | `/api/sandbox/{box_id}/entries/{entry_id}` | `—` |
| `POST` | `/api/sandbox/{box_id}/entries/{entry_id}/approve` | `—` |
| `GET` | `/api/search` | `q*, content_type, locale, status, author, tags, sort, semantic_ratio, limit, offset` |
| `GET` | `/api/search/stats` | `—` |
| `GET` | `/api/search/suggest` | `q*, locale, limit` |
| `GET` | `/api/sections` | `—` |
| `POST` | `/api/sections` | `—` |
| `DELETE` | `/api/sections/{section_id}` | `—` |
| `GET` | `/api/settings/theme` | `—` |
| `PUT` | `/api/settings/theme` | `—` |
| `GET` | `/api/site-audit` | `group, q, locale, published, page, refresh, background` |
| `GET` | `/api/site-audit/catalog` | `q, page` |
| `GET` | `/api/site-audit/impact/{content_id}` | `limit, forms_page, incoming_page, outgoing_page, refresh, background` |
| `GET` | `/api/site-audit/status` | `—` |
| `POST` | `/api/starters/remove-demo` | `—` |
| `GET` | `/api/themes` | `—` |
| `PUT` | `/api/themes/active` | `dry_run` |
| `GET` | `/api/themes/blocks` | `—` |
| `POST` | `/api/themes/check-compatibility` | `—` |
| `GET` | `/api/themes/preview-routes` | `—` |
| `POST` | `/api/transfer/apply` | `—` |
| `POST` | `/api/transfer/domain/challenge` | `—` |
| `POST` | `/api/transfer/domain/{identifier}/scan` | `—` |
| `POST` | `/api/transfer/domain/{identifier}/verify` | `—` |
| `POST` | `/api/transfer/media-lookup` | `—` |
| `POST` | `/api/transfer/preview` | `—` |
| `POST` | `/api/transfer/stage` | `—` |
| `DELETE` | `/api/transfer/stage/{identifier}` | `—` |
| `GET` | `/api/transfer/stage/{identifier}` | `—` |
| `POST` | `/api/transfer/stage/{identifier}/media` | `—` |
| `GET` | `/api/transfer/stage/{identifier}/media/{digest}` | `—` |
| `GET` | `/api/transfer/wordpress-plugin` | `—` |
| `GET` | `/api/transfer/wordpress/jobs` | `—` |
| `POST` | `/api/transfer/wordpress/jobs` | `—` |
| `GET` | `/api/transfer/wordpress/jobs/{identifier}` | `—` |
| `GET` | `/api/transfer/wordpress/jobs/{identifier}/redirects.csv` | `—` |
| `GET` | `/api/transfer/wordpress/jobs/{identifier}/report` | `kind, state, offset, limit` |
| `GET` | `/api/transfer/wordpress/jobs/{identifier}/report.csv` | `—` |
| `GET` | `/api/transfer/wordpress/jobs/{identifier}/summary.json` | `—` |
| `POST` | `/api/transfer/wordpress/jobs/{identifier}/{action}` | `—` |
| `GET` | `/api/webhooks` | `page, limit` |
| `POST` | `/api/webhooks` | `—` |
| `GET` | `/api/webhooks/events` | `—` |
| `DELETE` | `/api/webhooks/{webhook_id}` | `—` |
| `GET` | `/api/webhooks/{webhook_id}` | `—` |
| `PUT` | `/api/webhooks/{webhook_id}` | `—` |
| `GET` | `/api/webhooks/{webhook_id}/deliveries` | `page, limit, status` |
| `POST` | `/api/webhooks/{webhook_id}/regenerate-secret` | `—` |
| `POST` | `/api/webhooks/{webhook_id}/test` | `—` |

## Variables d’environnement de l’API

La [configuration](configuration.md) présente des exemples et les groupes de services.

| Nom | Type |
| --- | --- |
| `ENVIRONMENT` | `Literal['development', 'staging', 'production']` |
| `DEBUG` | `bool` |
| `API_HOST` | `str` |
| `API_PORT` | `int` |
| `API_WORKERS` | `int` |
| `API_RELOAD` | `bool` |
| `API_TITLE` | `str` |
| `API_VERSION` | `str` |
| `API_DESCRIPTION` | `str` |
| `CORS_ORIGINS` | `list[str] / str` |
| `CORS_CREDENTIALS` | `bool` |
| `CORS_METHODS` | `list[str] / str` |
| `CORS_HEADERS` | `list[str] / str` |
| `ADMIN_ORIGINS` | `list[str] / str` |
| `APPEARANCE_ORIGINS` | `list[str] / str` |
| `ALLOWED_HOSTS` | `list[str] / str` |
| `SECRET_KEY` | `str` |
| `JWT_SECRET_KEY` | `str` |
| `JWT_ALGORITHM` | `str` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `int` |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | `int` |
| `DATABASE_URL` | `str` |
| `DB_POOL_SIZE` | `int` |
| `DB_POOL_MAX_OVERFLOW` | `int` |
| `DB_POOL_TIMEOUT_SECONDS` | `float` |
| `REDIS_URL` | `str` |
| `SEARCH_ENABLED` | `bool` |
| `MEILISEARCH_URL` | `str` |
| `MEILISEARCH_MASTER_KEY` | `str / None` |
| `MEILISEARCH_REINDEX_TIMEOUT_SECONDS` | `int` |
| `SEARCH_SEMANTIC_ENABLED` | `bool` |
| `SEARCH_SEMANTIC_PROVIDER` | `Literal['ollama', 'openai']` |
| `SEARCH_SEMANTIC_OLLAMA_URL` | `str` |
| `SEARCH_SEMANTIC_OPENAI_BASE_URL` | `str` |
| `SEARCH_SEMANTIC_OPENAI_API_KEY` | `SecretStr / None` |
| `SEARCH_SEMANTIC_MODEL` | `str` |
| `SEARCH_SEMANTIC_EMBEDDER` | `str` |
| `SEARCH_SEMANTIC_DIMENSIONS` | `int / None` |
| `CLICKHOUSE_HOST` | `str` |
| `CLICKHOUSE_PORT` | `int` |
| `CLICKHOUSE_USER` | `str` |
| `CLICKHOUSE_PASSWORD` | `str` |
| `CLICKHOUSE_DATABASE` | `str` |
| `CLICKHOUSE_SECURE` | `bool` |
| `ANALYTICS_RETENTION_DAYS` | `int` |
| `ANALYTICS_FLUSH_SECONDS` | `float` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `str / None` |
| `OTEL_EXPORTER_OTLP_HEADERS` | `str / None` |
| `OTEL_SERVICE_NAME` | `str` |
| `OTEL_TRACES_SAMPLER_RATIO` | `float` |
| `FLEET_DIR` | `Path / None` |
| `CONFIG_DIR` | `Path` |
| `UPLOADS_DIR` | `Path` |
| `BACKUPS_DIR` | `Path` |
| `THEME_REVALIDATE_URL` | `str / None` |
| `REVALIDATE_SECRET` | `str / None` |
| `THEME_RUNTIME_URL` | `str / None` |
| `SYNC_LEASE_SECONDS` | `int` |
| `SYNC_EXTERNAL_WORKER` | `bool` |
| `SCHEDULER_INTERVAL_SECONDS` | `float` |
| `PLUGIN_HOST_URL` | `str / None` |
| `PLUGIN_HOST_SECRET` | `str / None` |
| `PLUGIN_HOST_TIMEOUT` | `float` |
| `PLUGIN_ROUTE_TIMEOUT` | `float` |
| `RATE_LIMIT_ENABLED` | `bool` |
| `RATE_LIMIT_REQUESTS` | `int` |
| `RATE_LIMIT_WINDOW_SECONDS` | `int` |
| `RATE_LIMIT_EXEMPT_IPS` | `list[str] / str` |
| `WEBHOOKS_ALLOW_PRIVATE_NETWORKS` | `bool / None` |
| `FORM_ADMIN_URL` | `str` |
| `FORM_SMTP_HOST` | `str` |
| `FORM_SMTP_PORT` | `int` |
| `FORM_SMTP_SECURITY` | `Literal['starttls', 'ssl']` |
| `FORM_SMTP_USERNAME` | `str` |
| `FORM_SMTP_PASSWORD` | `SecretStr / None` |
| `FORM_EMAIL_FROM` | `str` |
| `FORM_EMAIL_TO` | `str` |
| `FORM_TELEGRAM_BOT_TOKEN` | `SecretStr / None` |
| `FORM_TELEGRAM_CHAT_ID` | `str` |
| `FORM_CRM_URL` | `SecretStr / None` |
| `FORM_CRM_TOKEN` | `SecretStr / None` |
| `FORM_CRM_EVENT_VERSION` | `Literal['v1', 'v2']` |
| `FORM_CRM_FIELDS` | `list[str] / str` |
| `FORM_CRM_IDEMPOTENT` | `bool` |
| `GEOIP_DB_PATH` | `str / None` |
| `LOG_LEVEL` | `Literal['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']` |
