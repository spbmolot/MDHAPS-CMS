# MDHAPS

[English](README.md) · [Русский](README.ru.md) · [MIT](LICENSE) · [GitHub](https://github.com/spbmolot/MDHAPS-CMS)

**Molotilo Digital Headless CMS** объединяет API контента на FastAPI, редакционную панель на Next.js и две темы, Default и Studio. Можно вести одно издание или управлять отдельными установками клиентов.

**Руководство** · [English](docs/en/README.md) · [Русский](docs/ru/README.md) · [العربية](docs/ar/README.md) · [Deutsch](docs/de/README.md) · [Español](docs/es/README.md) · [Français](docs/fr/README.md) · [हिन्दी](docs/hi/README.md) · [日本語](docs/ja/README.md) · [Português](docs/pt/README.md) · [中文](docs/zh/README.md)

[Руководство](docs/ru/README.md) · [Установка на сервер](docs/ru/production.md) · [Архивы выпусков](docs/ru/releases.md) · [Сторонние компоненты](THIRD_PARTY_NOTICES.md)

## Локальный запуск

Подготовьте Node.js 24.24.0, pnpm 8.15.0, Python 3.12 и Docker с Compose для Redis. На Windows откройте PowerShell в каталоге с заглавной буквой диска. Если у вас архив с исходниками, распакуйте его и пропустите первые две команды.

```sh
git clone https://github.com/spbmolot/MDHAPS-CMS.git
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

- [Опубликуйте первую страницу](docs/ru/first-site.md), соберите макет в [визуальном редакторе](docs/ru/visual-editor.md) и проверьте [переводы](docs/ru/translations.md).
- Подключите [формы](docs/ru/forms.md), [поиск](docs/ru/search.md) и [аналитику](docs/ru/analytics.md). Для поиска нужен Meilisearch, для аналитики — ClickHouse.
- Проверьте [ссылки и SEO](docs/ru/seo.md), [перенесите контент](docs/ru/transfer.md) и настройте [клиентские сайты](docs/ru/fleet.md).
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

Перед обновлением действующего сайта [создайте копию и проверьте восстановление](docs/ru/recovery.md). При обновлении MDHAPS с `1.0.0` до `1.0.1` ревизия схемы базы данных меняется с `026` на `027`. При обновлении с `1.0.1` до `1.1.0` схема не меняется и остаётся на ревизии `027`. Если изменилось только оформление блока, система больше не помечает перевод как устаревший. Локальный запуск предназначен для разработки.

## Участие и лицензия

MDHAPS можно бесплатно использовать по [лицензии MIT](LICENSE), в том числе в коммерческих проектах. При распространении копий или существенных частей сохраняйте уведомление об авторских правах и текст лицензии. У зависимостей свои условия. См. [авторов и исходные репозитории](THIRD_PARTY_NOTICES.md).

[Участие в разработке](CONTRIBUTING.ru.md) · [Конфиденциальное сообщение об уязвимости](SECURITY.ru.md) · [Перевод руководства](docs/ru/localization.md)
