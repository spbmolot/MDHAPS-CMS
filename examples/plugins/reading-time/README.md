# Reading time / Время чтения

A Python example that needs only the standard library. Copy the `reading-time`
directory to `PLUGINS_DIR`, restart the [plugin host](../../../docs/en/plugins.md)
with Python 3.12, sync Plugins and enable **Reading time**.

- On every save of a `post` the plugin counts the words in `body` without HTML
  tags and writes the rounded-up estimate to `meta.reading_minutes`. Other
  `meta` values and other content types stay unchanged.
- **Words per minute** (`wordsPerMinute`, default 200, minimum 1) sets the reading speed.
- **Maximum words** (`maxWords`, default 0) rejects longer posts with a
  validation error and keeps the previous version. Zero disables the limit.
- `POST /api/ext/reading-time/estimate` with `{"text": "One two three"}` and an
  editor session returns `{"words": 3, "minutes": 1}` without saving anything.
  A body without a string `text` returns `400`.

Disable the plugin to stop the hook and the route. Values already written to
`meta.reading_minutes` remain in saved posts.

## Время чтения

Пример на Python, которому нужна только стандартная библиотека. Скопируйте
каталог `reading-time` в `PLUGINS_DIR`, перезапустите
[хост плагинов](../../../docs/ru/plugins.md) с Python 3.12, синхронизируйте
список плагинов и включите **Reading time**.

- При каждом сохранении материала типа `post` плагин считает слова в `body` без
  тегов HTML и записывает оценку с округлением вверх в `meta.reading_minutes`.
  Остальные значения `meta` и другие типы материалов не меняются.
- **Words per minute** (`wordsPerMinute`, по умолчанию 200, минимум 1) задаёт
  скорость чтения.
- **Maximum words** (`maxWords`, по умолчанию 0) отклоняет более длинные посты
  с ошибкой проверки, прежняя версия сохраняется. Ноль отключает ограничение.
- `POST /api/ext/reading-time/estimate` с телом `{"text": "One two three"}` и
  сессией редактора возвращает `{"words": 3, "minutes": 1}` и ничего не
  сохраняет. Тело без строки `text` возвращает `400`.

Отключите плагин, чтобы остановить обработчик и маршрут. Уже записанные
значения `meta.reading_minutes` остаются в сохранённых постах.
