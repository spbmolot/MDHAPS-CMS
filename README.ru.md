# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** объединяет API контента на FastAPI, редакционную панель на Next.js и две темы, Default и Studio. Можно вести одно издание или управлять отдельными установками клиентов.

**Руководство** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Руководство](docs/ru/README.md) · [Установка на сервер](docs/ru/production.md) · [Архивы выпусков](docs/ru/releases.md) · [Сторонние компоненты](THIRD_PARTY_NOTICES.md)

**Новое в 1.9.0.** [Проверка нагрузки](docs/ru/seo.md) измеряет работу 32 и 64 редакторов, публикации и восстановление очереди. [Проверка перед обновлением](docs/ru/releases.md) находит несовместимые расширения без изменения данных.

**Новое в 1.8.0.** [Генератор тем](docs/ru/themes.md) создаёт три стартовых проекта. Выберите бюро услуг, издание или каталог с заявками. Система проверяет совместимость расширений до установки.

## Скачать MDHAPS 1.9.0

[Windows ZIP](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0.zip) · [Linux tar.gz](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0.tar.gz) · [Автономное руководство на десяти языках](https://github.com/spbmolot/MDHAPS-CMS/releases/download/v1.9.0/mdhaps-1.9.0-docs.zip) · [Контрольные суммы и описание выпуска](https://github.com/spbmolot/MDHAPS-CMS/releases/tag/v1.9.0)

В архивах для Windows и Linux одинаковые исходники и сценарии установки. Перед распаковкой [проверьте скачанный архив](docs/ru/releases.md). Для установки нужен интернет. Чтобы читать руководство без подключения к сети, распакуйте весь архив документации и откройте `index.html`.

## Локальный запуск

Для локальной разработки подготовьте Node.js 24.24.0, pnpm 8.15.0, Python 3.12 и Docker с Compose для Redis. На Windows откройте PowerShell в каталоге с заглавной буквой диска. Если у вас архив с исходниками, распакуйте его, перейдите в каталог `mdhaps-1.9.0` и пропустите первые две команды.

```sh
git clone --branch v1.9.0 https://github.com/spbmolot/MDHAPS-CMS.git
cd MDHAPS-CMS
node install.js --check
node install.js
node start.js --check
node start.js
```

Введите свой адрес почты и пароль администратора. Установщик создаёт окружение Python, устанавливает зависимости по фиксированному списку, записывает локальные настройки и применяет миграции базы. В [руководстве по автоматизации](docs/ru/installation.md) описаны `node install.js --yes`, подключение существующего Redis и PostgreSQL. Секреты храните вне Git.

| Сервис                         | Локальный адрес                                |
| ------------------------------ | ---------------------------------------------- |
| Админка                        | [http://127.0.0.1:3011](http://127.0.0.1:3011) |
| Тема Default                   | [http://127.0.0.1:3010](http://127.0.0.1:3010) |
| Состояние API                  | [Проверка](http://127.0.0.1:8020/api/health)   |
| Интерактивный API в разработке | [OpenAPI](http://127.0.0.1:8020/docs)          |

## С чего начать

- [Опубликуйте первую страницу](docs/ru/first-site.md) или выберите готовый комплект в [визуальном редакторе](docs/ru/visual-editor.md). Каждый комплект создаёт три черновика. Вложите секции в контейнеры, настройте колонки для телефонов и планшетов и посмотрите, как будут выглядеть общие стили, прежде чем применять их ко всему сайту.
- [Перенесите записи и страницы](docs/ru/transfer.md) с сайта WordPress или из открытой ленты RSS, Atom или JSON Feed после подтверждения доступа к сайту. Также можно загрузить [файлы экспорта](examples/migration/README.md) из WordPress, Ghost, Drupal и Joomla. Проверьте изображения в закрытом предпросмотре, устраните конфликты адресов и создайте черновики для публикации.
- Подключите [формы](docs/ru/forms.md), [поиск](docs/ru/search.md) и [аналитику](docs/ru/analytics.md). Для поиска нужен Meilisearch, для аналитики — ClickHouse.
- Проверьте [переводы](docs/ru/translations.md), [ссылки и SEO](docs/ru/seo.md) и настройте [клиентские сайты](docs/ru/fleet.md).
- Подключите [клиент через API](docs/ru/api.md), создайте [тему](docs/ru/themes.md) и добавьте [плагины](docs/ru/plugins.md).

## Сборка и проверка

Выполните из репозитория с установленными зависимостями и Python 3.12 в PATH. Команда `pnpm docs:build` создаёт автономное руководство с поиском в `dist/docs/index.html`. В архив исходников попадают зафиксированные файлы из `HEAD`.

```sh
pnpm lint
pnpm type-check
pnpm test
pnpm build
pnpm docs:build
pnpm credits:check
pnpm release:build
pnpm release:verify
```

Перед обновлением [создайте копию и проверьте восстановление](docs/ru/recovery.md). Обновите API, админку и активную тему вместе, примените миграции до `031` через `init_db.py`. Старые страницы можно читать без перезаписи. Из каталога `core/api` выполните `python -m scripts.block_identity` для просмотра отчёта без записи. [Проверьте соответствие блоков](docs/ru/translations.md) перед применением изменений.

## Участие и лицензия

MDHAPS можно бесплатно использовать по [лицензии MIT](LICENSE), в том числе в коммерческих проектах. При распространении копий или существенных частей сохраняйте уведомление об авторских правах и текст лицензии. У зависимостей свои условия. См. [авторов и исходные репозитории](THIRD_PARTY_NOTICES.md).

[Участие в разработке](CONTRIBUTING.ru.md) · [Конфиденциальное сообщение об уязвимости](SECURITY.ru.md) · [Перевод руководства](docs/ru/localization.md)
