# Установка на сервере, обновления и мониторинг

**`2.0.0-rc.1` пока не опубликована. Работайте только на изолированной тестовой копии. Сохраните предыдущий код, создайте резервную копию данных и проверьте возврат до обновления.**

Используйте установщики служб на выделенном сервере, где MDHAPS может управлять сайтом, именами служб, выбранными портами и конфигурацией прокси. Для рабочей станции есть [локальный установщик](installation.md). До изменений действующего сайта выделите окно обслуживания и подготовьте [проверенную резервную копию](recovery.md).

## Перед началом

1. Подготовьте Ubuntu или Debian с `apt-get` и `systemd` либо Windows Server с правами администратора. Выберите систему с доступным Python `3.12`. Для сборки нужны Node.js `>=24.24.0 <25` и pnpm `8.15.0`. Установщики могут ставить системные пакеты. Просмотрите их перед запуском с правами администратора.
2. Направьте домен на сервер. Разрешите трафик на портах `80` и `443`, проверьте записи IPv4 и IPv6. Выделите внутренние порты для локальных процессов. Если TLS уже завершается на прокси или балансировщике, согласуйте адрес сайта и передачу заголовков до открытия трафика.
3. Подготовьте отдельный Redis для браузерных сессий. Linux устанавливает локальный Redis. В Windows по умолчанию используется готовый сервер на `127.0.0.1:6379` или `MDHAPS_REDIS_URL`. Опция `MDHAPS_REDIS=1` выбирает Memurai Developer только для разработки или тестов. См. [разъяснение производителя](https://www.memurai.com/faq).
4. Выберите SQLite для небольшого сайта или подготовьте пустую базу PostgreSQL, её владельца и совместимые клиентские утилиты. Базу PostgreSQL создайте заранее. Учтите место для зависимостей, сборки, загруженных файлов, временных каталогов восстановления и резервных копий.
5. Проверьте контрольную сумму релиза и распакуйте код отдельно от каталога установки. Сохраните этот релиз. Для закрытого репозитория используйте доверенный клон и передайте его путь через `MDHAPS_SOURCE_DIR`. Исключите токены доступа из адреса репозитория.

## Linux с nginx и systemd

Запускайте из каталога исходников. Мастер спросит путь установки, домен, порты, службы, параметры БД и учётные данные администратора. По умолчанию сайт располагается в `/var/www/mdhaps`.

```bash
sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
```

Для автоматической установки передайте `MDHAPS_ADMIN_PASSWORD` через защищённую переменную задания. Замените домен и почту в примере. Команда запросит сертификат Let's Encrypt через Certbot, включит поиск и оставит ClickHouse выключенным. Выберите один способ установки на сайт.

```bash
sudo --preserve-env=MDHAPS_ADMIN_PASSWORD \
  MDHAPS_NONINTERACTIVE=1 MDHAPS_SOURCE_DIR="$PWD" \
  MDHAPS_INSTALL_DIR=/var/www/mdhaps MDHAPS_DOMAIN=cms.example.org \
  MDHAPS_ADMIN_EMAIL=admin@example.org MDHAPS_DB=sqlite \
  MDHAPS_HTTPS=1 MDHAPS_LE_EMAIL=admin@example.org \
  MDHAPS_SEARCH=1 MDHAPS_ANALYTICS=0 bash deploy/installers/install.sh
```

Выполните проверки на сервере. При отсутствии `systemd` сценарий может записать файлы без запуска служб. В этом случае установка ещё не завершена.

```bash
sudo nginx -t
sudo systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins --no-pager
sudo systemctl list-timers mdhaps-backup.timer
sudo journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 60 --no-pager
```

## Windows Server с IIS и NSSM

Откройте Windows PowerShell от имени администратора в каталоге исходников. Установщик использует Chocolatey, модули IIS URL Rewrite и ARR, NSSM и при необходимости win-acme. Подготовьте подключение к Redis заранее. Путь установки по умолчанию — `C:\Sites\mdhaps`.

```powershell
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
.\deploy\installers\install.ps1
```

Для автоматической установки передайте `MDHAPS_ADMIN_PASSWORD` и `MDHAPS_REDIS_URL` отдельному процессу развёртывания. Подставьте свои значения вместо примеров до запуска. Этот профиль использует готовый Redis. Установщик Windows оставляет установку ClickHouse оператору.

```powershell
$env:MDHAPS_NONINTERACTIVE = '1'
$env:MDHAPS_SOURCE_DIR = (Get-Location).Path
$env:MDHAPS_INSTALL_DIR = 'C:\Sites\mdhaps'
$env:MDHAPS_DOMAIN = 'cms.example.org'
$env:MDHAPS_ADMIN_EMAIL = 'admin@example.org'
$env:MDHAPS_DB = 'sqlite'
$env:MDHAPS_HTTPS = '1'
$env:MDHAPS_LE_EMAIL = 'admin@example.org'
$env:MDHAPS_REDIS = '0'
$env:MDHAPS_SEARCH = '1'
.\deploy\installers\install.ps1
```

Проверьте состояние служб, задание резервирования и журналы установки.

```powershell
Get-Service -Name mdhaps-api,mdhaps-admin,mdhaps-theme,mdhaps-plugins
Get-ScheduledTaskInfo -TaskName 'MDHAPS backup'
Get-Content -LiteralPath 'C:\Sites\mdhaps\logs\install.log' -Tail 60
```

## Параметры установщика

| Переменная                                                                         | Назначение                                                                                                                                                    |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MDHAPS_SITE_NAME`, `MDHAPS_DOMAIN`                                                | Имя сайта и домен без протокола и пути.                                                                                                                       |
| `MDHAPS_THEME` | Для новой установки со Studio задайте `MDHAPS_THEME=studio`. По умолчанию используется `default`. Для демоматериалов нужны пустая база и свободный каталог настроек. Обновление сохраняет выбранную тему. Сборка и API должны совпадать по теме, версии, языкам и блокам. |
| `MDHAPS_PORT_API`, `MDHAPS_PORT_ADMIN`, `MDHAPS_PORT_THEME`, `MDHAPS_PORT_PLUGINS` | Внутренние порты. По умолчанию подбор начинается с `8020`, `3011`, `3010`, `8030`. Выбирайте разные свободные порты.                                          |
| `MDHAPS_DB`                                                                        | `sqlite` или `postgresql`. Для PostgreSQL дополнительно задайте `MDHAPS_DB_HOST`, `MDHAPS_DB_PORT`, `MDHAPS_DB_NAME`, `MDHAPS_DB_USER`, `MDHAPS_DB_PASSWORD`. |
| `MDHAPS_SEARCH`, `MDHAPS_PORT_SEARCH`                                              | `1` для установки локального Meilisearch, `0` для пропуска.                                                                                                   |
| `MDHAPS_ANALYTICS`, `MDHAPS_PORT_ANALYTICS`                                        | Только Linux. `1` для установки ClickHouse, `0` для пропуска.                                                                                                 |
| `MDHAPS_HTTPS`, `MDHAPS_LE_EMAIL`                                                  | Укажите `1` и контактную почту для автоматического выпуска сертификата.                                                                                       |
| `MDHAPS_OFFSITE_DIR`, `MDHAPS_BACKUP_KEY_FILE`                                     | Каталог внешних копий и отдельный закрытый файл ключа. См. [Восстановление](recovery.md).                                                                     |

В Linux передавайте дополнительные переменные через среду развёртывания или добавляйте имена в `sudo --preserve-env`. Передавайте секреты только из защищённого шага задания. Проверьте созданный файл `core/api/.env` и права доступа, не выводя секреты в CI. Сохраните отдельно настройки, заданные только через окружение службы.

На новом сервере `MDHAPS_SEARCH=0` пропускает установку Meilisearch и записывает `SEARCH_ENABLED=false` в `core/api/.env`. При новой локальной установке поиск тоже выключен. Если параметра нет, поиск остаётся включённым. Для внешнего сервера задайте `SEARCH_ENABLED=true` и настройте [поиск](search.md). Перезапустите API и выполните `python scripts/reindex_search.py` из `core/api`.

При локальном запуске `node start.js` читает выбранную тему. Для Studio он задаёт `THEME_RUNTIME_URL=http://127.0.0.1:3012/api/theme-runtime` и очищает `THEME_REVALIDATE_URL`. Для Default используется `/api/revalidate` на порту `3010`. Чтобы сменить порт, задайте `THEME_PORT`. После смены темы перезапустите приложения.

## Готовность и мониторинг

Замените адрес в командах на адрес своего сайта. Повторите публичную проверку извне сети сервера. До входа проверьте сертификат TLS и перенаправление с HTTP. Для входа в рабочую админку нужны HTTPS и точный адрес в `ADMIN_ORIGINS`.

```bash
cd /var/www/mdhaps
curl -fsS https://cms.example.org/api/health/ready
curl -fsS https://cms.example.org/api/health/editorial
core/api/venv/bin/python deploy/operations/monitor.py public --url https://cms.example.org
```

```powershell
Set-Location C:\Sites\mdhaps
Invoke-RestMethod https://cms.example.org/api/health/ready
Invoke-RestMethod https://cms.example.org/api/health/editorial
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py public --url https://cms.example.org
```

- Проверяйте `/api/health/live` для процесса API, `/api/health/ready` для готовности к чтению и `/api/health/editorial` для базы и хранилища сессий. Сбой Redis может помешать входу редакторов, пока сайт продолжает обслуживать читателей.
- Войдите через `/admin/login`, проверьте загрузку файла и переведённую страницу. При включённом поиске проверьте индекс. Убедитесь, что отсутствующая страница возвращает HTTP 404. Разрешайте и синхронизируйте только проверенные [плагины](plugins.md).
- Проверяйте очереди и состояние БД через `/api/health/operations`. Выдайте ключу мониторинга только `operations:read`. Храните конфигурацию вне сайта с доступом только для учётной записи мониторинга. Выполните `test-alert` для проверки доставки и запускайте `check` по расписанию. Режим `accept` создаёт и удаляет публичные тестовые материалы. Для него используйте отдельный стенд. Поиск проверяется, только если он включён.

Пример файла мониторинга для Linux. В Windows замените абсолютные пути на локальные, например `C:/Sites/mdhaps`. Предварительно настройте маркер внешней резервной копии. Замените все примеры реальными параметрами и укажите действующий приёмник оповещений.

```json
{
  "MDHAPS_MONITOR_URL": "https://cms.example.org",
  "MDHAPS_MONITOR_OWNER": "ops-on-call",
  "MDHAPS_MONITOR_ALERT_URL": "https://alerts.example.org/replace-me",
  "MDHAPS_MONITOR_API_KEY": "replace-me",
  "MDHAPS_MONITOR_DISK": "/var/www/mdhaps",
  "MDHAPS_MONITOR_BACKUP_MARKER": "/var/www/mdhaps/config/.last-offsite-backup.json",
  "MDHAPS_MONITOR_STATE": "/var/lib/mdhaps-monitor/incidents.json"
}
```

```bash
core/api/venv/bin/python deploy/operations/monitor.py test-alert --config /etc/mdhaps/monitor.json --config-only
core/api/venv/bin/python deploy/operations/monitor.py check --config /etc/mdhaps/monitor.json --config-only
```

```powershell
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py test-alert --config C:\Ops\monitor.json --config-only
.\core\api\venv\Scripts\python.exe deploy\operations\monitor.py check --config C:\Ops\monitor.json --config-only
```

## Обновление работающего сервера

1. Проверьте место на диске, версии инструментов и последнюю пригодную копию. Запишите текущий коммит или путь релиза. Приостановите запись и дождитесь окончания резервирования. Сначала проверьте обновление на тестовой копии. На копии сайта замерьте время миграции `032`. На время работ остановите запись и оставьте на диске место для резервной копии и индекса тегов.
2. Распакуйте новый выпуск в отдельный каталог и запустите сценарий обновления установленного сайта. Укажите путь к новым исходникам через `MDHAPS_SOURCE_DIR`. Обычное обновление создаст архив `before-update`. Сценарии могут остановить службы, изменить схему БД, пересобрать приложения и обновить поисковый индекс.
3. Повторите проверки готовности и вход. Убедитесь, что резервирование по расписанию и мониторинг возобновились. Если возникла ошибка, оставьте трафик закрытым и перейдите к разделу [Восстановление](recovery.md).

```bash
sudo MDHAPS_SOURCE_DIR=/srv/releases/mdhaps-2.0.0-rc.1 bash /var/www/mdhaps/deploy/installers/update.sh
```

```powershell
$env:MDHAPS_SOURCE_DIR = 'C:\Releases\mdhaps-2.0.0-rc.1'
& 'C:\Sites\mdhaps\deploy\installers\update.ps1'
```

Для установки с непосредственным обновлением из Git уберите `MDHAPS_SOURCE_DIR` и вызовите тот же сценарий с параметром `--ref` в Linux или `-Ref` в Windows, передав проверенный тег или коммит. Локальная копия без нового пути использует сохранённый каталог исходников. Для изменения публичного адреса проверок обновления задайте `MDHAPS_SITE_URL`.

Для отдельного API соберите образ из корня проекта. Пример ниже использует Python 3.12. Настройте постоянные тома для данных, конфигурации, загрузок и копий. Передайте параметры подключения и оба секретных ключа через окружение. В Linux пример службы запускает `core/api/start.sh` с `ENVIRONMENT=production`. После перезапуска проверьте `GET /api/health/ready`. При недоступной базе ожидается HTTP 503.

```sh
docker build -t mdhaps-api:2.0.0-rc.1 -f core/api/Dockerfile .
```
