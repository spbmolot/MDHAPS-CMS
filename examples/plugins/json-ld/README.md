# JSON-LD для MDHAPS

Плагин отдаёт разметку schema.org `Article` в формате JSON-LD для одной опубликованной записи типа `post`: заголовок, анонс, изображение, даты публикации и изменения, автор, адрес страницы и, если задан, издатель. Поисковые системы используют её для расширенных результатов. Кнопок в админке у плагина нет, внешние сервисы не нужны.

## Установка

1. Скопируйте каталог `json-ld` в `plugins/`, перезапустите сервис плагинов и выберите Plugins → Sync with server.
2. В Settings укажите публичный адрес сайта (Site URL, например `https://example.com`). По желанию заполните Publisher (название организации) и Default language (язык, который сайт отдаёт без префикса в адресе, по умолчанию `en`). Сохраните и нажмите Enable.
3. Откройте `GET /api/ext/json-ld/post/{slug}` на сервере API. Disable отключает маршрут (404) без изменения записей.

## Ответ

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "mainEntityOfPage": { "@type": "WebPage", "@id": "https://example.com/blog/hello" },
  "url": "https://example.com/blog/hello",
  "headline": "Hello",
  "description": "Short summary",
  "image": ["https://example.com/uploads/cover.png"],
  "datePublished": "2026-01-02T03:04:05.000Z",
  "dateModified": "2026-02-03T04:05:06.000Z",
  "author": { "@type": "Person", "name": "Ann" },
  "publisher": { "@type": "Organization", "name": "ACME" }
}
```

- Данные берутся из полей `title`, `excerpt`, `author` и `featured_image` и из дат записи. Пустые свойства в ответ не попадают; без заголовка используется slug.
- Адрес страницы строится как в стандартной теме: `{Site URL}/blog/{slug}`. Относительный адрес изображения (`/uploads/...`) дополняется адресом сайта.
- С параметром `?locale=ru` заголовок и анонс берутся из опубликованного перевода, адрес получает префикс `/ru`, в ответ добавляется `inLanguage`. Если опубликованного перевода нет, отдаётся исходный текст, как на сайте.
- Черновики, отложенные и снятые с публикации записи отвечают 404 даже администратору; черновик перевода не используется.
- Без корректного Site URL маршрут отвечает 503 и к записям не обращается. Ответ не кешируется (`Cache-Control: no-store`).

## Вставка в тему

Символы `<`, `>` и `&` в ответе экранированы, поэтому текст можно поместить в элемент `<script>` без изменений. Пример для серверного компонента темы на Next.js:

```tsx
const response = await fetch(
  `${apiOrigin}/api/ext/json-ld/post/${encodeURIComponent(slug)}?locale=${locale}`,
  { next: { revalidate: 60 } }
);
const jsonLd = response.ok ? await response.text() : null;

return (
  <article>
    {jsonLd && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd }} />}
  </article>
);
```

Запрашивайте разметку без токена пользователя и не показывайте страницу без неё как ошибку: при выключенном плагине маршрут отвечает 404. Стандартная тема уже выводит собственный краткий блок JSON-LD; при подключении плагина замените его, чтобы на странице не было двух описаний статьи.
