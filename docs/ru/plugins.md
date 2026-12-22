# Разработка и установка плагинов

## Запуск двух примеров

Отдельный процесс `core/plugin-host` загружает модули JavaScript и Python и принимает запросы от API. Код работает с правами учётной записи службы. До запуска проверьте исходники и зависимости. Используйте тестовый сайт со стандартным типом материалов `post`.

1. Установите зависимости в корне репозитория и активируйте окружение Python. В закрытом терминале создайте случайный `PLUGIN_HOST_SECRET` для стенда, например командой ниже. Передайте одно значение обоим процессам через переменные окружения. Не сохраняйте секрет в Git или журнале.

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

2. Задайте `PLUGIN_HOST_URL=http://127.0.0.1:8030` в окружении API. Перезапустите API после настройки обоих значений. Если сайт работает без плагинов, оставьте обе переменные плагинов пустыми. См. [настройки](configuration.md).
3. Для двух проверенных примеров подготовьте новый каталог. Выполните следующие команды PowerShell из корня проекта в терминале с заданным `PLUGIN_HOST_SECRET`. При повторном запуске выберите свободный каталог.

```powershell
pnpm turbo run build --filter=@mdhaps/plugin-host
$lab = New-Item -ItemType Directory -Path ./plugin-lab
Copy-Item -Recurse examples/plugins/seo,examples/plugins/reading-time -Destination $lab.FullName
$env:PLUGINS_DIR = $lab.FullName
$env:PLUGIN_PYTHON = (Get-Command python).Source
$env:MDHAPS_API_URL = 'http://127.0.0.1:8020/api'
$env:NODE_ENV = 'development'
node core/plugin-host/dist/index.js
```

4. В другом терминале проверьте `GET http://127.0.0.1:8030/health`. Под администратором откройте раздел плагинов, нажмите «Sync with server», затем включите `seo` и `reading-time`. Перезагрузите админку для обновления списка возможностей. При каждом изменении файлов перезапускайте службу и повторяйте синхронизацию.

## Проверка результата

- Сохраните черновик с заголовком и абзацем в `body`. Оставьте `meta_title` и `meta_description` пустыми. Плагин SEO заполнит пустые поля и сохранит вручную введённый текст. Настройте `siteUrl` и запросите `GET /api/ext/seo/sitemap.xml` через API сайта. Убедитесь, что адрес черновика не попал в карту.
- Пример на Python записывает `meta.reading_minutes`. Укажите небольшое положительное значение `maxWords` и попробуйте сохранить более длинную запись. Проверьте сообщение об ошибке и сохранность предыдущей версии. Верните нулевой лимит.
- Для маршрута оценки нужен сеанс редактора. В Bash задайте `MDHAPS_TOKEN` с пользовательским токеном доступа по [руководству API](api.md). При стандартной скорости ответ содержит три слова и одну минуту.

```bash
curl -fsS http://127.0.0.1:8020/api/ext/reading-time/estimate \
  -H "Authorization: Bearer $MDHAPS_TOKEN" \
  -H "Content-Type: application/json" -d '{"text":"One two three"}'
```

## Создание плагина

Для заготовки JavaScript запустите интерактивный генератор. Он создаст новый каталог в текущей папке. После проверки перенесите каталог в `PLUGINS_DIR`. Типы находятся в `packages/plugin-api`, пример реализации — в `examples/plugins/seo`.

```bash
pnpm --filter create-cms-plugin build
node packages/create-cms-plugin/dist/index.js
```

Для Python создайте папку `title-check` с двумя файлами ниже. Имя папки должно совпадать с `slug`. Выберите интерпретатор, в окружении которого уже установлены зависимости плагина.

`plugin.json`

```json
{
  "name": "Title check",
  "slug": "title-check",
  "version": "1.0.0",
  "runtime": "python",
  "main": "index.py"
}
```

`index.py`

```python
def check(draft, ctx):
    title = draft["fields"].get("title") or ""
    if draft["contentType"] == "post" and len(title.strip()) < 3:
        ctx.reject("A longer title is required.")

hooks = {"content.beforeSave": check}
```

Проверьте заголовок из двух букв и более длинный. Первое сохранение должно вернуть `422`. Обработчик перед сохранением может заменить `fields` и `meta`. При замене сохраните остальные значения. Полями `slug` и `status` управляет API. Ограничьте время обработчика, поскольку он выполняется внутри транзакции сохранения. Для независимых интеграций после фиксации данных используйте [вебхуки](api.md).

## Упаковка и допуск версии

1. Проверьте код перед упаковкой. Проверка исполняет модуль. По умолчанию используется `examples/plugins`. Другой родительский каталог укажите через `--source`. Явно перечислите дополнительные скрипты и данные в `releaseFiles`. Оставьте секреты за пределами архива.

```bash
python core/plugin-host/package_plugin.py plugin-reading-time-v1.0.0
python core/plugin-host/test_package.py
```

2. Для подписанных выпусков GitHub до распаковки проверьте контрольную сумму, издателя и идентификатор процесса сборки. Подставьте доверенный репозиторий и версию. Выполните команды в каталоге с тремя скачанными файлами.

```bash
repo=spbmolot/MDHAPS-CMS
tag=plugin-reading-time-v1.0.0
sha256sum -c "$tag.zip.sha256"
cosign verify-blob --bundle "$tag.zip.bundle" \
  --certificate-identity "https://github.com/$repo/.github/workflows/plugin-release.yml@refs/tags/$tag" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com "$tag.zip"
```

3. Остановите службу и скопируйте проверенную папку. При `NODE_ENV=production` перечислите точные разрешённые версии в `PLUGINS_DIR/approved.json`. Включайте только проверенные плагины. Пустой массив отключает все плагины. Список проверяет идентификатор и версию, поэтому разрешите запись только учётной записи развёртывания.

```json
[{ "slug": "reading-time", "version": "1.0.0" }]
```

4. После запуска выполните синхронизацию, включите плагин и проверьте сохранение черновика до публикации. Если настроенная обязательная проверка недоступна, сохранение может вернуть `503`. Проверьте журнал службы, разрешённую версию, общий секрет и интерпретатор. Для отката восстановите предыдущие файлы вместе со списком допусков, перезапустите службу и повторите синхронизацию.
