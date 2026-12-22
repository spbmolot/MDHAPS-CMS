# Nginx Reverse Proxy Cache для MDHAPS

Nginx конфигурация с продвинутым кешированием для максимальной производительности.

## 🚀 Возможности

- ✅ **Proxy cache** для статического и динамического контента
- ✅ **Stale-while-revalidate** - отдача устаревшего контента во время обновления
- ✅ **Cache lock** - защита от cache stampede
- ✅ **Background update** - фоновое обновление кеша
- ✅ **Purge endpoint** - очистка кеша по требованию
- ✅ **Bypass rules** - обход кеша для приватного контента
- ✅ **Rate limiting** - защита от DDoS
- ✅ **SSL/TLS** с HTTP/2

## 📁 Структура

```
infra/nginx/
├── nginx.conf              # Главный конфиг
├── conf.d/
│   ├── site.conf          # Публичная витрина (с кешем)
│   ├── admin.conf         # Админ-панель (без кеша)
│   └── api.conf           # API backend (выборочный кеш)
├── ssl/                   # SSL сертификаты
├── cache/                 # Директория кеша
└── scripts/
    ├── purge-cache.sh     # Очистка кеша
    └── test-cache.sh      # Тестирование кеша
```

## 🎯 Cache Zones

### 1. `proxy_cache` (Site Frontend)
- **Размер:** 10GB
- **TTL:** 10 минут для HTML, 30 дней для статики
- **Stale:** Используется при ошибках backend
- **Цель:** Публичные страницы сайта

### 2. `api_cache` (API Backend)
- **Размер:** 5GB
- **TTL:** 5 минут для контента, 1 минута для поиска
- **Цель:** Public API endpoints

### 3. `fastcgi_cache` (Optional)
- **Размер:** 10GB
- **TTL:** 60 минут
- **Цель:** PHP/FastCGI приложения (если есть)

## 🔧 Конфигурация

### Основные директивы

```nginx
# Cache path
proxy_cache_path /var/cache/nginx/proxy
                 levels=1:2
                 keys_zone=proxy_cache:100m
                 max_size=10g
                 inactive=60m
                 use_temp_path=off;

# Cache key
proxy_cache_key "$scheme$request_method$host$request_uri";

# Cache settings
proxy_cache proxy_cache;
proxy_cache_valid 200 10m;
proxy_cache_use_stale error timeout updating;
proxy_cache_background_update on;
proxy_cache_lock on;
```

## 🚫 Cache Bypass Rules

### Site (example.com)

**Bypass cache если:**
- Cookie `session=` присутствует (авторизованные пользователи)
- URI начинается с `/admin`, `/dashboard`, `/login`
- Метод не GET/HEAD
- Query string (кроме `?page=`)

```nginx
set $skip_cache 0;

if ($http_cookie ~* "session=") {
    set $skip_cache 1;
}

if ($request_uri ~* "^/(admin|dashboard|login)") {
    set $skip_cache 1;
}
```

### Admin Panel (admin.example.com)

**Всегда bypass cache:**
- Все страницы админки (кроме статики `_next/static`)
- API endpoints
- Добавлены заголовки `Cache-Control: no-store`

### API (api.example.com)

**Bypass cache если:**
- Header `Authorization` присутствует
- Метод не GET/HEAD
- URI `/admin`, `/auth`, `/users`, `/webhooks`

**Кешируется:**
- Public content (`/content`, `/posts`, `/pages`)
- Search results (1 минута)
- Media metadata

## 🧹 Cache Purge

### Purge Endpoint

```bash
# Очистка конкретного URL
curl -X PURGE https://example.com/purge/blog/post-1

# Очистка через API
curl -X PURGE https://api.example.com/cache/purge/content/123
```

### Ограничения доступа

Purge доступен только с:
- `127.0.0.1` (localhost)
- `10.0.0.0/8` (приватная сеть)
- `172.16.0.0/12` (Docker networks)
- `192.168.0.0/16` (локальная сеть)

### Скрипт очистки

```bash
# Очистка всего кеша
./scripts/purge-cache.sh all

# Очистка конкретного пути
./scripts/purge-cache.sh /blog/post-1

# Очистка по паттерну
./scripts/purge-cache.sh "/blog/*"
```

## 📊 Cache Headers

### X-Cache-Status

```
HIT         - Отдано из кеша
MISS        - Не найдено в кеше, запрошено у backend
BYPASS      - Кеш намеренно обойден
EXPIRED     - Кеш устарел, обновляется
STALE       - Отдан устаревший контент (backend недоступен)
UPDATING    - Кеш обновляется в фоне
REVALIDATED - Контент revalidated с backend
```

### Проверка кеширования

```bash
# Проверить статус кеша
curl -I https://example.com/blog

# Ожидаемые заголовки:
# X-Cache-Status: HIT
# X-Cache-Key: https...
# Cache-Control: public, max-age=600
```

## ⚡ Stale-While-Revalidate

```nginx
proxy_cache_use_stale error timeout updating http_500 http_502 http_503 http_504;
proxy_cache_background_update on;
```

**Поведение:**
1. Запрос к закешированной странице
2. Если кеш expired → отдать stale content
3. В фоне запросить fresh content у backend
4. Следующий запрос получит fresh content

**Преимущества:**
- Пользователь всегда получает мгновенный ответ
- Backend не перегружается одновременными запросами
- Graceful degradation при недоступности backend

## 🔒 Cache Lock (Stampede Prevention)

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

**Защита от cache stampede:**
- Только первый запрос идет к backend
- Остальные ждут результата первого (max 5s)
- Если lock > 10s → делают свой запрос

## 🔐 Security

### Rate Limiting

```nginx
# General: 10 req/s
limit_req zone=general burst=20 nodelay;

# API: 30 req/s
limit_req zone=api burst=50 nodelay;

# Admin: 5 req/s
limit_req zone=admin burst=10 nodelay;
```

### Connection Limiting

```nginx
limit_conn addr 10;  # Site
limit_conn addr 5;   # Admin
limit_conn addr 20;  # API
```

### Security Headers

```nginx
Strict-Transport-Security: max-age=31536000
X-Frame-Options: SAMEORIGIN / DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Content-Security-Policy: ...
```

## 📈 Мониторинг

### Cache Stats

```bash
# Cache hit rate
grep "X-Cache-Status: HIT" /var/log/nginx/access.log | wc -l

# Cache size
du -sh /var/cache/nginx/proxy
```

### Nginx Status (если ngx_http_stub_status_module)

```nginx
location /nginx_status {
    stub_status on;
    access_log off;
    allow 127.0.0.1;
    deny all;
}
```

## 🛠️ Установка и запуск

### Docker

```bash
cd infra/nginx
docker-compose up -d
```

### Нативная установка

```bash
# Ubuntu/Debian
sudo apt install nginx

# Копировать конфиги
sudo cp nginx.conf /etc/nginx/
sudo cp conf.d/*.conf /etc/nginx/conf.d/

# Создать директории кеша
sudo mkdir -p /var/cache/nginx/{proxy,api,fastcgi}
sudo chown -R nginx:nginx /var/cache/nginx

# Тест конфигурации
sudo nginx -t

# Перезапуск
sudo systemctl restart nginx
```

### SSL сертификаты

```bash
# Let's Encrypt
sudo certbot --nginx -d example.com -d www.example.com
sudo certbot --nginx -d admin.example.com
sudo certbot --nginx -d api.example.com

# Или самоподписанные (для dev)
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /etc/nginx/ssl/key.pem \
  -out /etc/nginx/ssl/cert.pem
```

## 🧪 Тестирование

### Cache Test Script

```bash
./scripts/test-cache.sh https://example.com/blog
```

**Проверяет:**
1. Первый запрос (MISS)
2. Второй запрос (HIT)
3. Cache headers
4. Response time

### Load Testing

```bash
# Apache Bench
ab -n 10000 -c 100 https://example.com/

# wrk
wrk -t12 -c400 -d30s https://example.com/

# Проверить cache hit rate после теста
```

## 📝 Best Practices

1. **Cache-Control headers** - устанавливайте правильные TTL в приложении
2. **Vary header** - используйте для варианта контента (Accept-Encoding, etc)
3. **Cache warming** - прогрев кеша после деплоя
4. **Monitoring** - отслеживайте hit rate и cache size
5. **Purge strategy** - очищайте кеш при публикации контента
6. **Graceful degradation** - используйте stale content при ошибках

## 🔄 Интеграция с Next.js

Next.js ISR уже работает с Nginx cache:

```typescript
// app/blog/[slug]/page.tsx
export const revalidate = 600 // 10 минут

// Nginx cache будет соблюдать Cache-Control headers от Next.js
```

### Cache Invalidation из Next.js

```typescript
// app/actions.ts
import { revalidatePath } from 'next/cache'

export async function invalidateCache(path: string) {
  // Next.js internal cache
  revalidatePath(path)

  // Nginx cache purge
  await fetch(`http://127.0.0.1/purge${path}`, {
    method: 'PURGE'
  })
}
```

## 📚 Ресурсы

- [Nginx Caching Guide](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache)
- [Cache Purge Module](https://github.com/nginx-modules/ngx_cache_purge)
- [Best Practices](https://www.nginx.com/blog/nginx-caching-guide/)

---

**Версия:** 1.0.0<br>
**Last Updated:** 2025-01-03
