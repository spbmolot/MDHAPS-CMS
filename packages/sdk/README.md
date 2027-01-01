# @mdhaps/sdk

MDHAPS CMS SDK — API клиент для тем и приложений.

## Установка

```bash
pnpm add @mdhaps/sdk
```

## Использование

### Клиентская сторона (браузер)

```typescript
import { createClient } from '@mdhaps/sdk'

const client = createClient({
  apiUrl: 'http://localhost:8020/api',
})

// Получить список контента
const posts = await client.getContent('post', { limit: 10 })

// Получить один элемент
const post = await client.getContentBySlug('post', 'my-first-post')

// Авторизация
const { user, access_token } = await client.login({
  email: 'admin@example.com',
  password: 'password',
})

// Создать контент (требует авторизации)
const newPost = await client.createContent('post', {
  slug: 'new-post',
  fields: {
    title: 'New Post',
    body: 'Content here...',
  },
})
```

### Серверная сторона (Next.js Server Components)

```typescript
import { getContent, getContentBySlug, createServerConfig } from '@mdhaps/sdk/server'

// В Server Component
export default async function BlogPage() {
  const config = createServerConfig()
  const posts = await getContent('post', { config, limit: 10 })

  return (
    <ul>
      {posts.items.map(post => (
        <li key={post.id}>{post.fields.title}</li>
      ))}
    </ul>
  )
}

// Статическая генерация
export async function generateStaticParams() {
  const { generateContentParams } = await import('@mdhaps/sdk/server')
  return generateContentParams('post')
}
```

В серверном компоненте `getContentBySlug('post', slug, config, 'ru')` запрашивает запись и её опубликованный перевод одним запросом. Для `post` и `page` оригинал остаётся в `fields` и `meta`. Перевод на активном языке доступен в `published_translation`. Поле может отсутствовать, в том числе при работе со старым API. Предпросмотр по-прежнему использует `getContentPreview` без кеша.

## API

### `createClient(config)`

Создаёт клиент API.

```typescript
interface SDKConfig {
  apiUrl: string
  accessToken?: string
  refreshToken?: string
  onTokenRefresh?: (tokens: TokenPair) => void
}
```

### Методы клиента

#### Контент

- `getContent(contentType, options?)` — список контента
- `getContentBySlug(contentType, slug)` — один элемент
- `createContent(contentType, data)` — создать
- `updateContent(contentType, slug, data)` — обновить
- `deleteContent(contentType, slug)` — удалить
- `publishContent(contentType, slug)` — опубликовать
- `unpublishContent(contentType, slug)` — снять с публикации

#### Авторизация

- `login(credentials)` — войти
- `logout()` — выйти
- `getMe()` — текущий пользователь

#### Медиа

- `getMedia(options?)` — список медиа
- `getMediaById(id)` — один файл
- `uploadMedia(file, folder?)` — загрузить
- `deleteMedia(id)` — удалить

## Типы

```typescript
interface Content {
  id: string
  content_type_id: string
  slug: string
  status: 'draft' | 'published'
  version: number
  fields: Record<string, unknown>
  meta?: Record<string, unknown>
  published_at: string | null
  created_at: string
  updated_at: string
}

interface QueryOptions {
  page?: number
  limit?: number
  status?: 'draft' | 'published'
}
```

## Лицензия

MIT
