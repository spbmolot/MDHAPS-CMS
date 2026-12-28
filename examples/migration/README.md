# Переезд в MDHAPS · Moving to MDHAPS

[Руководство](../../docs/ru/transfer.md) · [English guide](../../docs/en/transfer.md)

## Пробный перенос

1. На тестовой копии обновите схему до версии `028` через `python app/db/init_db.py` из `core/api`. Для первой проверки выберите тему Default и войдите с правом `content:write`.
2. Откройте раздел импорта в админке (`/transfer`). Загрузите [wordpress-rest.json](wordpress-rest.json). Убедитесь, что мастер распознал WordPress REST, проверьте текст, старые адреса и предлагаемые пути. На этом шаге сайт не меняется.
3. Выберите материалы и создайте черновики. Скачайте отчёт в CSV или JSON. Откройте тот же файл ещё раз. Мастер покажет ранее перенесённые материалы и их текущие адреса. При изменении текста источника запись остаётся на проверку, автоматической перезаписи нет.
4. Проверьте ссылки и фото в черновиках. Публикацию и перенаправления со старых адресов настройте отдельно. Перенос не включает аккаунты, комментарии, связи переводов, плагины и оформление сайта.

### Выгрузка WordPress по HTTPS

Выполните из `core/api` в окружении Python проекта. Укажите корневой адрес своей установки, включая подкаталог. Сохраняйте выгрузку вне Git.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media
```

- Нужен открытый REST API WordPress. Утилита читает публичные записи и страницы без пароля. Для пробного запуска добавьте `--limit 20`. Для продолжения после обрыва повторите прежнюю команду с `--resume`. При изменении сайта или фильтров используйте новую пустую папку.
- Выберите в мастере один или несколько `part-*.json` из одной выгрузки в пределах 1 000 записей и 8 МиБ суммарно. Сохраните `manifest.json` для продолжения. Для подстановки фотографий выберите всю папку выгрузки в разделе изображений и подтвердите загрузку. Нужны `media:write:own` и браузер с выбором папки. Файлы останутся в медиатеке даже при отмене импорта текстов.
- В каждом запросе создаётся до 50 черновиков. После сбоя повторите проверку той же выгрузки. Внутренние ссылки в Default учитывают текущий план и ранее созданные материалы. Для ссылок на будущие файлы оставляйте отдельную проверку. Сверьте отчёт со старым сайтом до переключения домена.

## Trial import

1. On a test copy, run `python app/db/init_db.py` from `core/api` to upgrade to revision `028`. Choose the Default theme and sign in with `content:write`.
2. Open Import in the admin panel (`/transfer`). Upload [wordpress-rest.json](wordpress-rest.json). Verify that the wizard detected WordPress REST. Inspect the text, original URLs and suggested paths. Preview makes no changes to the site.
3. Select records, create drafts and download the CSV or JSON report. Open the same file again. Previously imported entries should now display their current paths. A changed source is flagged for review and never overwrites the draft.
4. Check links and images in the drafts. Publish and configure redirects separately. Accounts, comments, translation relationships, plugins and site design are outside the import.

### Export WordPress over HTTPS

Run this from `core/api` with the project Python environment. Use your installation root, including its subdirectory. Keep the export outside Git.

```sh
python -m scripts.export_wordpress https://example.org/blog --output ../../../wp-export --media
```

- The WordPress REST API must be publicly available. The exporter reads public posts and pages without credentials. Add `--limit 20` for a trial. Repeat the same command with `--resume` after an interruption. Use a new empty folder if the site or filters change.
- Select one or more `part-*.json` files from the same export, up to 1,000 records and 8 MiB combined. Keep `manifest.json` for recovery. To map photos, choose the export folder in the images section and confirm the upload. This requires `media:write:own` and browser support for folder selection. Uploaded files remain in the library if you cancel draft creation.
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

`POST /api/transfer/preview` → `POST /api/transfer/apply`

```json
{
  "migration": true,
  "format": "auto",
  "data": "type,slug,title,body,url\npost,news,News,Hello,https://example.org/news/",
  "plan": [{"index": 0, "slug": "news"}],
  "selection": [{"index": 0, "slug": "news"}]
}
```

Для первой проверки достаточно `migration`, `format` и `data`. При записи передайте тот же файл, полный план и выбранную партию. Нумерация с нуля. Используйте сессию редактора.

For the first preview send just `migration`, `format` and `data`. For each write send the same file, the full plan and the current selection. Indices start at zero. Use an editor session.
