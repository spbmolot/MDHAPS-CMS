# API и интеграции

## Получение первой страницы

Запустите API и опубликуйте запись в админке. В командах используются Bash, curl и локальный порт разработки. На рабочем сайте укажите публичный адрес HTTPS. Методы, пути и параметры запросов собраны в [справочнике HTTP](routes.md). В режиме разработки откройте `/docs` для просмотра моделей запросов и ответов.

```bash
API=http://127.0.0.1:8020/api
curl -fsS "$API/health/ready"
curl -fsS "$API/content/post?page=1&limit=10"
```

Прочитайте массив `items` и перебирайте страницы от `page` до `pages`. Передайте `slug` из записи в `GET /api/content/{content_type}/{slug}`. Структура `fields` зависит от типа материала. Публично доступны опубликованные записи. Пустой список возможен, если существуют только черновики. Для локализованной выдачи после активации языка передайте `locale=ru`.

В ответе `GET /api/content/{content_type}/{slug}` поле `published_locales` содержит языки опубликованных переводов из активного списка. Для черновика не полагайтесь на это поле. Чтобы построить `hreflang`, добавьте основной язык и проверьте доступность каждой страницы.

Для `post` и `page` можно получить оригинал и один перевод за один запрос. Добавьте `?include_translation=ru` к адресу материала. Поле `published_translation` содержит `fields` и `meta` только для опубликованного перевода на активном языке. Исходные поля сохраняются. Если перевода нет, он ещё в работе или используется `draft_token`, дополнительное поле отсутствует.

## Выбор учётных данных

- Для сервиса администратор с правом `api_keys:manage` создаёт ключ в «Настройки → Ключи API». Сразу сохраните секрет в серверном хранилище, задайте срок и выдайте только нужные [права](roles.md). Передайте `X-API-Key` или `Authorization: Bearer`. Сервисный ключ не может управлять пользователями или выпускать другие ключи.
- Для пользовательской интеграции передайте почту и пароль в JSON через `POST /api/auth/login` по HTTPS. Отправляйте токен доступа как Bearer. По истечении срока один раз вызовите `POST /api/auth/refresh` с `refresh_token`, одновременно замените оба токена и исключите параллельное обновление. Завершите сеанс через `POST /api/auth/logout`.
- Админка использует `apiFetch` из `core/admin/lib/api.ts`, cookie сеанса, Redis и `X-MDHAPS-Session`. Задайте `ADMIN_ORIGINS` по [инструкции](configuration.md). Не помещайте ключи сервисов в код браузера или публичные переменные окружения.

## Запись черновика с защитой от перезаписи

Возьмите тестовый сайт со стандартной схемой `post`. Загрузите ключ с правами `content:read` и `content:write` в `MDHAPS_API_KEY`. Выберите уникальный адрес. Выполните запрос создания один раз.

```bash
curl -fsS "$API/content/post" \
  -H "X-API-Key: $MDHAPS_API_KEY" -H "Content-Type: application/json" \
  -d '{"slug":"integration-demo","status":"draft","fields":{"title":"First draft","body":"<p>Hello</p>"}}'
curl -fsS "$API/content/post/integration-demo" -H "X-API-Key: $MDHAPS_API_KEY"
```

1. Прочитайте `version`. Передайте её в `expected_version` в теле JSON запроса `PUT /api/content/post/integration-demo`. В примере ниже замените номер версии на фактически прочитанный.

```json
{ "expected_version": 1, "fields": { "title": "Revised draft" } }
```

2. При `409` сохраните локальные правки, загрузите последнюю запись и разрешите конфликт перед повторной отправкой. При `422` проверьте обязательные поля, ограничения схемы и проверки плагинов. При `401` или `403` проверьте действительность учётных данных и права.
3. Для публикации необходимо право `content:publish`. Для `POST /api/content/post/integration-demo/publish` передайте `expected_version` в строке запроса. Если нужно согласование, используйте редакционный процесс в админке. Проверьте публичный результат без авторизации.

## GraphQL и TypeScript

Схема GraphQL для чтения формируется из активных типов материалов. Для одной записи используйте поле в единственном числе с `slug`, для коллекции — `postList`. Проверьте массив `errors` даже при HTTP 200. Для записи используйте REST. В production интроспекция отключена.

```bash
curl -fsS "$API/graphql" -H "Content-Type: application/json" \
  -d '{"query":"{ postList(page: 1, limit: 10, sort: \"slug\") { total pages items { slug status } } }"}'
```

В TypeScript-проекте рабочего пространства с `@mdhaps/sdk` базовый адрес включает `/api`. Создавайте клиент отдельно на каждый пользовательский сеанс, чтобы изолировать учётные данные.

```ts
import { createClient } from '@mdhaps/sdk';

const client = createClient({ apiUrl: 'http://127.0.0.1:8020/api' });
const page = await client.getContent('post', { page: 1, limit: 10 });
console.log(page.items.map((post) => post.slug));
```

Из корня проекта создайте типы полей, предварительно задав `MDHAPS_API_KEY` с правом `content_types:read`. После изменения схемы или плагинов повторите генерацию и проверку типов приложения.

```bash
pnpm --filter @mdhaps/codegen build
node packages/codegen/dist/index.js --api-url "$API" --out mdhaps-types.d.ts
```

## Проверка и обработка вебхуков

1. Зарегистрируйте приёмник HTTPS, выберите события из `GET /api/webhooks/events`, например `content.published`, и сохраните секрет подписки в защищённом месте. До подключения бизнес-операций проверьте `POST /api/webhooks/{webhook_id}/test`.
2. Проверьте `X-Webhook-Signature` по разобранному JSON, сериализованному средствами Python с сортировкой ключей и стандартным форматированием. Отправитель подписывает это представление. Точно воспроизведите алгоритм из `core/api/app/core/webhooks.py`, включая экранирование и пробелы. Отклоняйте запросы без подписи или с неверной подписью.

```python
import hashlib
import hmac
import json

def valid(body: bytes, secret: str, signature: str) -> bool:
    payload = json.dumps(json.loads(body), sort_keys=True).encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
```

3. Отсекайте дубли по подписке и `X-Webhook-Event-ID`, сохраняйте событие до ответа `2xx`, а долгие операции выполняйте асинхронно. Проверяйте попытки доставки через `GET /api/webhooks/{webhook_id}/deliveries`. Повторная доставка одного события не должна повторять действие.

У секции в поле `blocks` может быть `_block_id` из 32 строчных шестнадцатеричных знаков. Сохраняйте его при изменении, переносе, экспорте и импорте. Для связанного перевода передайте тот же идентификатор. Новым копиям дайте уникальные идентификаторы. Повторы внутри одной записи или одного перевода недопустимы.
