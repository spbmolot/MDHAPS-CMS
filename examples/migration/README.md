# Переезд в MDHAPS · Moving to MDHAPS

[Руководство](../../docs/ru/transfer.md) · [English guide](../../docs/en/transfer.md)

## Пробный перенос

Примеры рассчитаны на [MDHAPS 1.9.0](https://github.com/spbmolot/MDHAPS-CMS/tree/v1.9.0/docs/ru/transfer.md). Убедитесь, что версии API и админки совпадают.

1. На тестовой копии обновите схему до версии `031` через `python app/db/init_db.py` из `core/api`. Для первой проверки выберите тему Default и войдите с правом `content:write`. Заранее проверьте разрешение на перенос текста, изображений и обработку персональных данных.
2. Откройте раздел импорта в админке (`/transfer`). Подтвердите полномочия и загрузите [wordpress-rest.json](wordpress-rest.json). Убедитесь, что мастер распознал WordPress REST, проверьте текст, старые адреса и предлагаемые пути. На этом шаге сайт не меняется.
3. Выберите материалы и подтвердите создание черновиков. Скачайте отчёт в CSV или JSON. Откройте тот же файл ещё раз. Мастер покажет ранее перенесённые материалы и их текущие адреса. При изменении текста источника запись остаётся на проверку, автоматической перезаписи нет.
4. Проверьте ссылки и фото в черновиках. Публикацию и перенаправления со старых адресов настройте отдельно. Перенос не включает аккаунты, комментарии, связи переводов, плагины и оформление сайта.

### Проверка собственного домена

Нужны также `settings:manage` и Redis. В мастере введите адрес своей установки, подтвердите полномочия и выберите один из пяти способов проверки. Для первой пробы разместите выданный проверочный файл. Дождитесь подтверждения, выберите до 20 записей WordPress без изображений или одну публичную ленту и начните сканирование. Удалите файл после завершения сканирования. Проверьте результат и отмените перенос, чтобы очистить закрытую копию без создания черновиков.

### Выгрузка WordPress по HTTPS

Выполните из `core/api` в окружении Python проекта. Укажите корневой адрес своей установки, включая подкаталог. Сохраняйте выгрузку вне Git.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

- Разместите указанный файл с точным содержимым на исходном сайте. Нажмите Enter в течение 15 минут. При каждом запуске, даже с `--resume`, нужен свежий код. Удалите файл по завершении.
- Нужен открытый REST API WordPress. Утилита читает публичные записи и страницы без пароля. Для пробного запуска добавьте `--limit 20`. Для продолжения после обрыва повторите прежнюю команду с `--resume`. При изменении сайта или фильтров используйте новую пустую папку.
- Выберите в мастере один или несколько `part-*.json` из одной выгрузки в пределах 1 000 записей и 8 МиБ суммарно. Сохраните `manifest.json` для продолжения. Для подстановки фотографий выберите всю папку выгрузки в разделе изображений и подтвердите загрузку. Нужны `media:write:own` и браузер с выбором папки. Сначала изображения доступны вам в закрытой копии в Redis. При подтверждении переноса использованные в черновиках изображения становятся доступны всем по ссылке.
- В каждом запросе создаётся до 50 черновиков. После сбоя повторите проверку той же выгрузки. Внутренние ссылки в Default учитывают текущий план и ранее созданные материалы. Для ссылок на будущие файлы оставляйте отдельную проверку. Сверьте отчёт со старым сайтом до переключения домена.

## Trial import

These examples use [MDHAPS 1.9.0](https://github.com/spbmolot/MDHAPS-CMS/tree/v1.9.0/docs/en/transfer.md). Check that the API and admin panel versions match.

1. On a test copy, run `python app/db/init_db.py` from `core/api` to upgrade to revision `030`. Choose the Default theme and sign in with `content:write`. Verify that you have authority to transfer the text and pictures and to process any personal data.
2. Open Import in the admin panel (`/transfer`). Confirm your rights and upload [wordpress-rest.json](wordpress-rest.json). Verify that the wizard detected WordPress REST. Inspect the text, original URLs and suggested paths. Preview makes no changes to the site.
3. Select records, confirm draft creation and download the CSV or JSON report. Open the same file again. Previously imported entries should now display their current paths. A changed source is flagged for review and never overwrites the draft.
4. Check links and images in the drafts. Publish and configure redirects separately. Accounts, comments, translation relationships, plugins and site design are outside the import.

### Test your own domain

You also need `settings:manage` and Redis. Enter your installation URL, confirm your rights and choose one of five verification methods. For a first trial, place the verification file as instructed. After verification, select up to 20 WordPress entries without images or a single public feed and start scanning. Remove the proof file once the scan completes. Review the result and cancel the transfer to clear the private copy without creating drafts.

### Export WordPress over HTTPS

Run this from `core/api` with the project Python environment. Use your installation root, including its subdirectory. Keep the export outside Git.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media --confirm-rights --verify file
```

- Place the exact file and contents shown on the source site. Press Enter within 15 minutes. Every run requires a new code, including `--resume`. Remove the file once the export finishes.
- The WordPress REST API must be publicly available. The exporter reads public posts and pages without credentials. Add `--limit 20` for a trial. Repeat the same command with `--resume` after an interruption. Use a new empty folder if the site or filters change.
- Select one or more `part-*.json` files from the same export, up to 1,000 records and 8 MiB combined. Keep `manifest.json` for recovery. To map photos, choose the export folder in the images section and confirm the upload. This requires `media:write:own` and browser support for folder selection. At first, images are private to your account in Redis. Once you confirm the import, images used in the drafts become publicly accessible by URL.
- Each request creates up to 50 drafts. Recheck the same export after an interruption. Default rewrites internal links within the plan and to previously created records. Review links to later files by hand. Compare the report against the source site before switching domains.

## Примеры файлов · Sample files

| Источник · Source | Файл · File |
| --- | --- |
| WordPress WXR | [wordpress-demo.xml](../studio/wordpress-demo.xml) |
| WordPress REST | [wordpress-rest.json](wordpress-rest.json) |
| Ghost | [ghost.json](ghost.json) |
| Drupal JSON:API | [drupal.json](drupal.json) |
| Joomla Web Services | [joomla.json](joomla.json) |
| JSON Feed | [jsonfeed.json](jsonfeed.json) |
| RSS 2.0 | [rss.xml](rss.xml) |
| Atom | [atom.xml](atom.xml) |
| CSV, JSON | [Примеры](../../docs/ru/transfer.md) · [Examples](../../docs/en/transfer.md) |

## API

Все пути ниже относительны к `/api/transfer`. Используйте сессию редактора с правом `content:write`. Сначала получите явное подтверждение полномочий пользователя. Запрашивайте согласие на создание черновиков после предпросмотра. Изображения в созданных черновиках могут стать доступны по прямой ссылке.

All paths below are relative to `/api/transfer`. Use an editor session with `content:write`. First obtain the user's explicit declaration of rights. Ask for confirmation to create drafts after preview. Images in created drafts may become publicly accessible by direct URL.

### Файл · File

`POST /preview`

```json
{
  "migration": true,
  "rights": true,
  "format": "auto",
  "data": "type,slug,title,body,url\npost,news,News,Hello,https://example.org/news/"
}
```

`POST /apply`

```json
{
  "migration": true,
  "rights": true,
  "confirm": true,
  "format": "auto",
  "data": "type,slug,title,body,url\npost,news,News,Hello,https://example.org/news/",
  "plan": [{"index": 0, "slug": "news"}],
  "selection": [{"index": 0, "slug": "news"}]
}
```

Передавайте тот же файл, полный план и выбранную партию до 50 записей. Нумерация с нуля. Для загрузки изображений с правом `media:write:own` создайте закрытую копию через `POST /stage` с `{"rights":true}`. В `POST /stage/{id}/media` отправляйте байты одного статичного изображения с верным `Content-Type`, например `image/jpeg`. В оба запроса импорта добавьте `stage` с идентификатором копии и словарь `media`, где ключ — исходный URL, значение — закрытый путь `url` из ответа. Путь доступен только в рамках этой копии. Для импорта без фотографий эти поля не нужны.

Send the same file, the full plan and the selected batch of up to 50 records. Indices start at zero. To upload images with `media:write:own`, create a private workspace via `POST /stage` with `{"rights":true}`. Send the raw bytes of one static image to `POST /stage/{id}/media` with the matching `Content-Type`, such as `image/jpeg`. Add the workspace ID as `stage` and a `media` dictionary to both import requests. Map each original URL to the private `url` returned by the upload. This path is valid only in that workspace. Omit these fields for imports without images.

### Домен · Domain

#### Запросы на русском

1. `POST /domain/challenge` с `{"site":"https://example.org/blog","method":"file","rights":true}` требует `settings:manage`. Сохраните `id` и опубликуйте `value` по адресу `target` на исходном сайте. Поддерживаются `dns`, `file`, `meta`, `wordpress` и `api`. Для WordPress скачайте плагин через `GET /wordpress-plugin`, установите его и вставьте выданный код.
2. В течение 15 минут с момента выдачи кода отправьте `POST /domain/{id}/verify` без тела, проверьте `detected` и `feed_path`, затем начните сканирование в те же 15 минут. Доступно пять попыток проверки. Срок `expires_in` после успешной проверки относится к закрытой копии, которая хранится до 30 минут.
3. Отправьте `POST /domain/{id}/scan` с `{"kind":"wordpress","media":false,"limit":20}` или `{"kind":"feed","feed_path":"/blog/feed/","media":false,"limit":20}`. Ответ `202` означает запуск задания. Для WordPress можно включить `media` с правом `media:write:own`. Держите код на источнике до окончания сканирования.
4. Проверяйте `GET /stage/{id}` с паузами. Дождитесь `state: ready` или проверьте `error` при `state: failed`. Уберите код с сайта. Отправьте `POST /preview` с `{"migration":true,"rights":true,"stage":"<id>"}`. Подставьте полученный на шаге 1 идентификатор. Для домена не передавайте `data`, `format` и `media`. Если нужно ограничить список фотографий, укажите в `include_media` массив исходных URL из ответа предпросмотра. Пустой массив исключает все фотографии. Проверьте обновлённый план.
5. В `POST /apply` передайте те же параметры и добавьте `confirm: true`, `plan` и `selection`, как в примере файла. Чтобы удалить временные данные на любом этапе, отправьте `DELETE /stage/{id}`. Уже сохранённые черновики и файлы в медиатеке останутся.

#### Requests in English

1. `POST /domain/challenge` with `{"site":"https://example.org/blog","method":"file","rights":true}` requires `settings:manage`. Save the `id` and publish the `value` at `target` on the source. The methods are `dns`, `file`, `meta`, `wordpress` and `api`. For WordPress, download the plugin via `GET /wordpress-plugin`, install it and enter the supplied code.
2. Within 15 minutes of receiving the code, send `POST /domain/{id}/verify` with no body, check `detected` and `feed_path` and start the scan within the same 15 minutes. You have five verification attempts. After successful verification, `expires_in` refers to the private workspace, which lasts up to 30 minutes.
3. Send `POST /domain/{id}/scan` with `{"kind":"wordpress","media":false,"limit":20}` or `{"kind":"feed","feed_path":"/blog/feed/","media":false,"limit":20}`. A `202` response means the job has started. For WordPress you can enable `media` with `media:write:own`. Keep the code in place until the scan finishes.
4. Poll `GET /stage/{id}` at intervals. Wait for `state: ready` or inspect `error` on `state: failed`. Remove the code from the site. Send `POST /preview` with `{"migration":true,"rights":true,"stage":"<id>"}`. Use the identifier from step 1. Omit `data`, `format` and `media` for domain imports. To restrict photos, pass `include_media` as a list of original URLs from the preview response. An empty list excludes all photos. Check the revised plan.
5. Send the same parameters to `POST /apply`, adding `confirm: true`, `plan` and `selection` as in the file example. To remove temporary data at any point, send `DELETE /stage/{id}`. Drafts and library assets already saved remain in place.

### Ошибки · Errors

| Код · Code | Действие | Action |
| --- | --- | --- |
| `rights_required`, `confirmation_required` | Запросите недостающее подтверждение у редактора. | Ask the editor for the missing confirmation. |
| `forbidden` | Проверьте роль и права пользователя. | Check the user's role and permissions. |
| `invalid_site`, `source_unavailable` | Проверьте публичный HTTPS, адрес установки, путь, доступность и `robots.txt`. | Check public HTTPS, the installation address, path, availability and `robots.txt`. |
| `proof_failed`, `proof_expired` | Сверьте код, путь и тип ответа. По истечении срока запросите новый код. | Check the code, location and response type. Request a fresh code after expiry. |
| `transfer_busy`, `transfer_limit` | Дождитесь окончания операции, проверьте Redis, уменьшите объём и частоту запросов. | Wait for the operation to finish, check Redis and reduce the size and rate of requests. |
| `stage_missing`, `invalid_stage` | Проверьте аккаунт, идентификатор и состояние копии. Если срок истёк, начните заново. | Check the account, workspace ID and status. Start again after expiry. |
| `invalid_media`, `too_large`, `too_many`, `invalid_export` | Сверьте формат, кодировку и ограничения в руководстве. При необходимости разделите выгрузку. | Check format, encoding and limits in the guide. Split the export as needed. |


## WordPress по частям · WordPress in batches

Для проверки большого переноса используйте [изолированный стенд](../../tests/load/wordpress.md). Понадобятся Docker и зависимости тестов API. Стенд сам создаёт временный WordPress. Для клиентского сайта используйте [инструкцию оператора](../../docs/ru/transfer.md). Сводку для владельца храните вне репозитория.

Use the [isolated drill](../../tests/load/wordpress.md) to check a large transfer. You need Docker and the API test dependencies. The drill creates a temporary WordPress installation. For a client site, follow the [operator guide](../../docs/en/transfer.md). Keep the owner's summary outside the repository.
