# __NAME__

English · Русский

## Run the __STARTER__ site

Use Node 24.24+ (24.x) and pnpm 8.15.0. From this project directory run `pnpm install --ignore-workspace` and `pnpm dev`. Open http://localhost:3000/en/__ROUTE__ or switch to Russian. With no API address configured, the site uses local fixtures from `starter.json`. This mode is for preview only. It cannot deliver an inquiry.

For a new, isolated MDHAPS 1.8 test site, export `MDHAPS_API_URL` with the final `/api`, for example `http://127.0.0.1:8020/api`, and temporarily set `MDHAPS_TOKEN` to the administrator's session token. Use HTTPS remotely. Run the following commands in that shell.

```sh
pnpm cms:check
pnpm cms:apply
```

Keep the receipt `.mdhaps-starter.json` private. Remove the token from the environment before building or running the theme. Set `MDHAPS_SITE_URL` to the public origin for canonical links. Keep `MDHAPS_API_URL` set when running the server. Restart after changing the environment.

```sh
pnpm lint
pnpm build
pnpm start
```

Publish an item of the generated content type and check the localized listing, its detail page, the inquiry and an unknown URL. For a custom theme keep the directory name equal to `theme.json` → `name`. Deploy the Next.js process and make its manifest available to the CMS in `themes/__NAME__/`. On the API host, save the old settings, clear THEME_REVALIDATE_URL and point THEME_RUNTIME_URL at the new process (http://127.0.0.1:3000/api/theme-runtime locally). Restart the API. These pages are rendered on demand. Activate it in the admin and route traffic to the matching process. Activating a theme does not build or start a server. In production, route /api/public/forms/ directly to the API through your trusted reverse proxy to keep per-visitor limits separate.

To remove the imported examples, set the token again and run `pnpm cms:remove` from the same directory. Review the skipped items. Models, languages, the form and actual inquiries are retained. Local fixtures are separate from site data. Do not ship real credentials or the receipt.

## Запуск проекта __STARTER__

Понадобятся Node 24.x от 24.24 и pnpm 8.15.0. В папке проекта выполните `pnpm install --ignore-workspace`, затем `pnpm dev`. Откройте http://localhost:3000/ru/__ROUTE__. Без адреса API используются примеры из `starter.json`. В этом режиме можно посмотреть страницы, отправка заявок требует подключения к CMS.

Для отдельной тестовой установки MDHAPS 1.8 задайте в окружении `MDHAPS_API_URL` с окончанием `/api` и временно укажите токен администратора `MDHAPS_TOKEN`. На удалённом сервере используйте HTTPS. Проверьте план командой `pnpm cms:check`, затем загрузите данные через `pnpm cms:apply`. Сохраните служебный файл `.mdhaps-starter.json` вне Git.

Уберите токен из окружения перед сборкой. Укажите адрес сайта в `MDHAPS_SITE_URL` для канонических ссылок, оставьте `MDHAPS_API_URL` для работы сайта. Выполните `pnpm lint`, `pnpm build` и `pnpm start`. При изменении окружения перезапустите сервер. Опубликуйте запись и проверьте список, страницу, язык, заявку и ответ 404.

Для выпуска разместите манифест в каталоге `themes/__NAME__/` на стороне CMS, разверните процесс Next.js. Сохраните старые настройки API, очистите THEME_REVALIDATE_URL и направьте THEME_RUNTIME_URL на новую сборку (локально http://127.0.0.1:3000/api/theme-runtime). Перезапустите API. Страницы формируются при запросе. Активируйте тему в админке и направьте запросы на нужный сервер. Название каталога должно совпадать с полем `name` манифеста. Переключатель темы сам приложение не запускает. На рабочем сайте направьте /api/public/forms/ через доверенный обратный прокси прямо на API, чтобы лимит запросов учитывался отдельно для каждого посетителя.

Для удаления загруженных примеров снова задайте токен и выполните `pnpm cms:remove` из той же папки. Проверьте пропущенные записи. Модели, языки, форма и реальные обращения сохраняются. Примеры в исходниках хранятся отдельно.
