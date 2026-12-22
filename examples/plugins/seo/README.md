# SEO — пример плагина MDHAPS

- Добавляет к постам поля «SEO title» и «SEO description».
- При сохранении заполняет их сам, если редактор оставил поля пустыми: заголовок берётся
  из названия поста, описание — из анонса или начала текста.
- Отдаёт карту сайта по адресу `/api/ext/seo/sitemap.xml`.

Установка:

1. Скопировать папку `seo` в `plugins/` установки.
2. Перезапустить сервис `mdhaps-plugins`.
3. В админке открыть Plugins → «Sync with server», указать Site URL в настройках → Enable.

Чтобы карта сайта открывалась по адресу `/sitemap.xml`, добавьте в nginx:
`location = /sitemap.xml { proxy_pass http://127.0.0.1:8020/api/ext/seo/sitemap.xml; }`
