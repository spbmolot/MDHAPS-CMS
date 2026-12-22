# `@mdhaps/mcp-server` — read-only MCP-сервер для MDHAPS

Пакет предоставляет executable `mdhaps-mcp-server`: MCP-сервер на Node.js/TypeScript с основным транспортом **stdio**. Он работает только через публичный REST API MDHAPS, не подключается к базе данных и не обходит проверки API. HTTP/SSE transport в версии 1 не реализован.

В версии 1 сервер намеренно read-only: здесь нет create/update/publish/unpublish/delete tools и нет media tools.

## Tools

| Tool                 | Входные поля                                          | REST endpoint                    |
| -------------------- | ----------------------------------------------------- | -------------------------------- |
| `list_content_types` | нет                                                   | `GET /api/content-types`         |
| `list_content`       | `type`, optional `status`, `page`, `limit`            | `GET /api/content/{type}`        |
| `get_content`        | `type`, `slug`                                        | `GET /api/content/{type}/{slug}` |
| `search`             | `query`, optional `locale`, `type`, `limit`, `offset` | `GET /api/search`                |

Input schemas строгие: неизвестные поля отклоняются. `search` не принимает произвольные фильтры; поддерживаются только перечисленные поля. `locale` передаётся в REST как query-параметр `locale`; актуальный backend использует его для выбора per-locale search index. Для совместимости со старыми установками MDHAPS, которые ещё не поддерживают `locale`, не передавайте это поле: старые версии FastAPI могут игнорировать неизвестные query-параметры.

## Требования

- Node.js 18 или новее;
- запущенный MDHAPS REST API;
- отдельный read-only API key.

Сборка из корня репозитория:

```bash
pnpm -C packages/mcp-server build
```

Проверка запуска без MCP client:

```bash
MDHAPS_API_URL=http://localhost:8020 MDHAPS_API_KEY=<key> node packages/mcp-server/dist/index.js
```

PowerShell/Windows:

```powershell
$env:MDHAPS_API_URL="http://localhost:8020"
$env:MDHAPS_API_KEY="<key>"
node packages/mcp-server/dist/index.js
```

Процесс будет ждать MCP protocol messages в stdin. Пустой stdout вручную — нормально: stdout зарезервирован для JSON-RPC/MCP protocol. Диагностика и startup errors выводятся только в stderr. Проверить конфигурацию можно и без настоящего API key: при отсутствии переменных процесс должен сразу завершиться с понятной ошибкой и ненулевым кодом.

## Конфигурация

| Переменная                      | Обязательная | Значение                                                                                                                                                                         |
| ------------------------------- | -----------: | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_API_URL`                |           да | Origin API (`http://localhost:8020`) или полный base URL (`http://localhost:8020/api`). Если suffix `/api` отсутствует, он добавляется автоматически.                            |
| `MDHAPS_API_KEY`                |           да | Полный API key, показанный админкой один раз.                                                                                                                                    |
| `MDHAPS_API_TIMEOUT_MS`         |          нет | Timeout каждого HTTP-запроса в миллисекундах. По умолчанию `10000`; допустимый диапазон `1`–`600000` (максимум 10 минут).                                                        |
| `MDHAPS_API_MAX_RESPONSE_BYTES` |          нет | Максимальный размер decoded REST response body в байтах. По умолчанию `5242880` (5 MiB). Лимит применяется во время streaming-чтения и не зависит от заголовка `Content-Length`. |

Аутентификация: ключ отправляется только в заголовке `X-API-Key`. Bearer-вариант backend тоже поддерживает, но этот MCP-сервер использует и документирует именно `X-API-Key`.

## Создание read-only API key

1. Войдите в админку MDHAPS под администратором.
2. Откройте **Settings → API Keys**.
3. Создайте ключ с понятным именем, например `mcp-readonly-local`.
4. Выберите минимальные scopes:
   - `read:content` — чтение draft/published контента через `list_content` и `get_content`, а также определений типов контента через `list_content_types`;
   - `read:search` — поиск с возможностью видеть drafts по правилам backend.
5. Не выдавайте `write:content`, `write:media` или `*` для этого MCP-сервера: write/media tools в нём отсутствуют.
6. Скопируйте полный ключ сразу — он показывается только один раз.

Для `list_content_types` машинному ключу нужен scope `read:content` (или `*`): backend проверяет тот же content scope, что и для записей контента. Поэтому `read:content` и `read:search` достаточно для всего read-only набора; валидный ключ нужен всегда, даже если опубликованный контент частично доступен анонимно.

## Настройка MCP clients

Пути в примерах замените на фактический путь репозитория/установки. Перед настройкой выполните `pnpm -C packages/mcp-server build`.

### Claude Desktop

Пример для Windows в конфигурации Claude Desktop:

```json
{
  "mcpServers": {
    "mdhaps": {
      "command": "node",
      "args": ["D:\\Projects\\MDHAPS-CMS\\packages\\mcp-server\\dist\\index.js"],
      "env": {
        "MDHAPS_API_URL": "http://localhost:8020",
        "MDHAPS_API_KEY": "<paste-full-read-only-key>"
      }
    }
  }
}
```

На macOS/Linux используйте обычные slash-пути, например `/home/user/MDHAPS/packages/mcp-server/dist/index.js`.

### Cursor

Эквивалентная конфигурация для MCP settings Cursor:

```json
{
  "mcpServers": {
    "mdhaps": {
      "command": "node",
      "args": ["D:\\Projects\\MDHAPS-CMS\\packages\\mcp-server\\dist\\index.js"],
      "env": {
        "MDHAPS_API_URL": "http://localhost:8020",
        "MDHAPS_API_KEY": "<paste-full-read-only-key>"
      }
    }
  }
}
```

### Generic MCP client

Нужны три условия:

1. transport — stdio;
2. команда запуска — `node <path-to>/packages/mcp-server/dist/index.js` или установленный bin `mdhaps-mcp-server`;
3. переменные `MDHAPS_API_URL` и `MDHAPS_API_KEY` переданы именно в environment процесса сервера, а не в shell пользователя после запуска.

Если client поддерживает только однострочную команду, используйте абсолютный путь к `node` и абсолютный путь к `dist/index.js`.

## Security notes

- Сервер ходит только в HTTP REST API и ничего не знает о базе данных.
- Ключ передаётся только в `X-API-Key`; request headers нигде не логируются.
- HTTP redirects не выполняются автоматически (`redirect: error`), чтобы ключ не ушёл на неожиданный host. Указывайте уже конечный URL API.
- Сообщения об ошибках 401/403 объясняют проблему и нужный read scope, но не раскрывают ключ. Если backend или сеть случайно вернут текст с точным значением ключа, оно заменяется на `[redacted-api-key]`; такая же редакция применяется к JSON tool responses.
- Response bodies читаются потоково с лимитом `MDHAPS_API_MAX_RESPONSE_BYTES`, поэтому ошибочный или слишком большой REST response не загружается в память без ограничения. Лимит считается по decoded bytes после HTTP decompression.
- Используйте least privilege scopes и отдельный ключ для каждой интеграции/машины.
- Для production используйте HTTPS; при обычном HTTP ключ и данные идут открытым текстом.
- При компрометации отзовите ключ в админке и создайте новый. Старый ключ нельзя восстановить по prefix.
- Не вставляйте реальный ключ в README, issue, логи, shell history или публичную конфигурацию. По возможности храните конфигурацию MCP client локально.

## Troubleshooting

- `Missing required environment variable` — задайте `MDHAPS_API_URL` и `MDHAPS_API_KEY` в env процесса MCP client. Сервер завершается с ненулевым кодом, потому что без них работать не может.
- `MDHAPS_API_URL must be...` — укажите absolute `http(s)` URL без credentials, query string и fragment.
- `Authentication failed (401)` — ключ отсутствует, отозван, истёк или скопирован не полностью. Создайте новый ключ.
- `Permission denied (403)` — у ключа нет нужного read scope. Проверьте `read:content` и/или `read:search` в Settings → API Keys.
- `Could not connect to the MDHAPS API` — проверьте, что API запущен и порт/host правильные. Для локальной разработки это обычно `http://localhost:8020`.
- Ошибка redirect — укажите конечный URL без перенаправления. MCP-сервер намеренно не следует redirects с ключом.
- `timed out` — увеличьте `MDHAPS_API_TIMEOUT_MS` в пределах максимума `600000` ms или проверьте сеть/нагрузку.
- `response exceeded the configured maximum size` — уменьшите `limit`/объём запрашиваемых данных либо осознанно увеличьте `MDHAPS_API_MAX_RESPONSE_BYTES`.
- `Search service unavailable` от backend — запустите/настройте Meilisearch и при необходимости выполните reindex по документации MDHAPS.
- Поиск по `locale` не фильтрует результат на старой установке — вероятно, backend ещё не обновлён до версии с per-locale indexes. Не передавайте `locale` до обновления backend.
- Пустой stdout при запуске — это нормально: stdout занят MCP protocol. Диагностика идёт в stderr.

## Разработка

```bash
pnpm -C packages/mcp-server lint
pnpm -C packages/mcp-server type-check
pnpm -C packages/mcp-server build
pnpm -C packages/mcp-server test
```

Unit/smoke-тесты не требуют внешний backend: HTTP слой замокан, а initialize/list_tools/call_tool проверяются через in-memory transport официального MCP SDK.
