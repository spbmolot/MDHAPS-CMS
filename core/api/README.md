# MDHAPS API

FastAPI backend для MDHAPS CMS (Headless + Analytics + Plugins + Search).

---

## 🚀 Быстрый старт

Используйте Python 3.12. Для локального запуска подходят SQLite или PostgreSQL. Для входа в админку нужен Redis. [Установка из корня проекта](../../docs/ru/installation.md) создаёт окружение `.venv`, генерирует секреты и применяет миграции. Для запуска API отдельно активируйте это окружение в корне, затем перейдите в `core/api`.

```sh
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8020 --reload
```

Для проверки разработки откройте [страницу состояния](http://127.0.0.1:8020/api/health) или [Swagger UI](http://127.0.0.1:8020/docs). Инструкции для сервера приведены в [руководстве по эксплуатации](../../docs/ru/production.md).

## 📁 Основные файлы

```
core/api/
├── app/
│   ├── __init__.py
│   ├── main.py              # Application factory
│   ├── config.py            # Settings (Pydantic v2)
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py        # Main API router
│   │   └── health.py        # Health check endpoints
│   └── core/
│       ├── __init__.py
│       ├── dependencies.py  # FastAPI dependencies
│       └── logging.py       # Structured logging
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   └── test_health.py
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
├── gunicorn.conf.py
├── Dockerfile
└── README.md
```

---

## 🔧 Конфигурация

### Environment Variables

Список параметров содержится в [примере окружения](.env.example) и [справочнике](../../docs/ru/routes.md). Храните рабочий `.env` вне Git. Значения `SECRET_KEY` и `JWT_SECRET_KEY` должны быть независимыми и случайными. Для контейнера или службы передайте настройки через окружение процесса. Схемы подключения приведены в [руководстве по настройке](../../docs/ru/configuration.md).

### Pydantic Settings v2

Настройки загружаются через `pydantic-settings`:

```python
from app.config import get_settings

settings = get_settings()  # Cached singleton
```

---

## 📡 API Endpoints

### Health Checks

- `GET /api/health` - Basic health check
- `GET /api/health/live` - Kubernetes liveness probe
- `GET /api/health/ready` - Kubernetes readiness probe

### Documentation

- `GET /docs` - Swagger UI (dev only)
- `GET /redoc` - ReDoc (dev only)
- `GET /openapi.json` - OpenAPI schema (dev only)

---

## 🧪 Тестирование

```bash
# Запустить тесты
pytest

# С coverage
pytest --cov=app --cov-report=html

# Конкретный тест
pytest tests/test_health.py -v

# Watch mode
pytest-watch
```

---

## 🐳 Docker

Собирайте из корня репозитория. В образ входят API на Python 3.12 и манифесты двух тем.
Публичный сайт и панель запускаются отдельно. Укажите в закрытом файле окружения
`DATABASE_URL`, `REDIS_URL`, разные случайные `SECRET_KEY` и `JWT_SECRET_KEY` длиной
от 32 символов. Для PostgreSQL и Redis укажите адреса, доступные из контейнера.
Задайте разрешённые адреса панели и сайта. Создайте резервную копию базы до запуска.

```bash
docker build -f core/api/Dockerfile -t mdhaps-api:2.0.0-beta.2 .
docker run -d --name mdhaps-api -p 127.0.0.1:8000:8000 \
  --env-file /etc/mdhaps/api.env \
  -v mdhaps-config:/app/config -v mdhaps-uploads:/app/content/uploads \
  -v mdhaps-backups:/app/backups -v mdhaps-data:/app/data mdhaps-api:2.0.0-beta.2
curl -fsS http://127.0.0.1:8000/api/health/ready
```

Для SQLite используйте `sqlite+aiosqlite:////app/data/site.db`. При старте
`start.sh` обновляет схему и роли, затем запускает Gunicorn. Администратора
создают отдельно через `app/db/init_db.py`. По умолчанию запускается один процесс.
`API_WORKERS` задаёт число процессов, `API_WORKER_TIMEOUT` задаёт срок ожидания
ответа от процесса Gunicorn в секундах (по умолчанию 180). Не запускайте несколько миграций
одновременно. Если меняете `API_PORT`, поменяйте внутренний порт в параметре
`-p`. Проверка готовности использует тот же `API_PORT` и учитывает HTTP 503.

Пример `infra/systemd/mdhaps-api.service` рассчитан на установку в `/opt/mdhaps`
с окружением `core/api/venv` и файлом `/etc/mdhaps/api.env`. Подготовьте каталоги
из `ReadWritePaths` с правами для пользователя `mdhaps`. Штатный установщик
создаёт собственную службу Uvicorn. Устанавливать вторую службу рядом не нужно.

---

## 🔍 Линтинг и форматирование

```bash
# Ruff (lint + format)
ruff check .
ruff format .

# MyPy (type checking)
mypy app
```

---

## 📊 Логирование

Используется **structlog** для структурированного логирования:

```python
from app.core.logging import get_logger

logger = get_logger(__name__)

logger.info("Request completed", status_code=200)
logger.error("Database connection failed")
```

**Development:** Цветной console output<br>
**Production:** JSON logs для агрегации

---

## 🏗️ Application Factory Pattern

```python
from app.main import create_application

app = create_application()
```

**Lifespan events:**
- Startup: инициализация БД, Redis
- Shutdown: закрытие соединений

---

## 🚦 Middleware

Настроенные middleware:

1. **CORS** - Cross-Origin Resource Sharing
2. **GZip** - Compression (>1KB)
3. **TrustedHost** - Host validation (production)
4. **Security Headers** - X-Frame-Options, CSP, etc.
5. **Request ID** - Unique request tracking

---

## 📈 Production Deployment

### Gunicorn + Uvicorn Workers

```bash
gunicorn -c gunicorn.conf.py app.main:app
```

**Конфигурация:**
- Workers: CPU cores * 2 + 1
- Worker class: UvicornWorker
- Timeout: 30s
- Max requests: 10000 (с jitter)

### SystemD Service

```ini
[Unit]
Description=MDHAPS API
After=network.target

[Service]
Type=notify
User=mdhaps
WorkingDirectory=/opt/mdhaps/core/api
Environment="PATH=/opt/mdhaps/.venv/bin"
ExecStart=/opt/mdhaps/.venv/bin/gunicorn -c gunicorn.conf.py app.main:app
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### NGINX Reverse Proxy

```nginx
upstream mdhaps_api {
    server 127.0.0.1:8000 max_fails=3 fail_timeout=30s;
}

server {
    listen 443 ssl http2;
    server_name api.example.com;

    location / {
        proxy_pass http://mdhaps_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 🔐 Безопасность

Для рабочего сайта настройте HTTPS на обратном прокси, разрешённые хосты и источники браузера. Ограничьте доступ к порту приложения. Проверьте подключение к Redis для работы с сессиями и лимитами запросов. Сообщайте об уязвимостях конфиденциально согласно [политике безопасности](../../SECURITY.ru.md).

## 📚 Дополнительные ресурсы

- [FastAPI Documentation](https://fastapi.tiangolo.com)
- [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Uvicorn](https://www.uvicorn.org/)
- [Gunicorn](https://docs.gunicorn.org/)
- [Structlog](https://www.structlog.org/)

---

## 🤝 Contributing

См. [CONTRIBUTING.md](../../CONTRIBUTING.md) в корне репозитория.
