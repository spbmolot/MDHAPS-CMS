# Резервное копирование, восстановление и откат

Архив сайта содержит БД, загрузки с вариантами WebP, конфигурацию, локальные плагины с `approved.json` и копию `core/api/.env` под именем `api.env`, если файл был на месте. Ограничьте доступ к архиву. Отдельно храните исходный выпуск или точный коммит Git, настройки служб, сертификаты и секреты, переданные вне файла. Для Redis, ClickHouse и внешнего хранилища нужен отдельный план восстановления. Индекс поиска можно собрать из контента.

## Создание и проверка архива

Выполняйте команды от имени оператора резервирования. Примеры используют стандартные пути серверных установщиков. В рабочей копии для разработки запускайте команды из `core/api` интерпретатором корневого окружения `.venv`. Для согласованного снимка перед переносом остановите запись, в том числе API, фоновые задания и хост плагинов. При резервировании работающего сайта файлы и строки БД могут соответствовать немного разным моментам времени.

Замените путь к архиву точным именем из журнала создания. Команда `verify` проверяет архив без замены данных сайта. Параметр `--match-release` требует совпадения файлов API и миграций. При необходимости передайте через `--expected-revision` номер ревизии, записанный для этого архива.

```bash
cd /var/www/mdhaps/core/api
sudo venv/bin/python scripts/backup.py create --label manual --keep 14
sudo venv/bin/python scripts/backup.py list
ARCHIVE=/var/www/mdhaps/backups/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz
sudo venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py create --label manual --keep 14
if ($LASTEXITCODE) { throw 'Backup failed' }
& $py scripts\backup.py list
$archive = 'C:\Sites\mdhaps\backups\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
```

- Параметр `--keep` действует отдельно для каждой метки. Ночное задание хранит 14 архивов без метки, обновления — 10 копий `before-update`. Параметр `--keep 0` отключает удаление при данном запуске. Следите за местом, которое занимают копии `pre-restore` и снимки исходников.
- Проверяйте таймер `mdhaps-backup.timer` в Linux и задание `MDHAPS backup` в Windows. Смотрите результат последнего запуска и остаток места. Одно наличие расписания не подтверждает, что копия создана.
- При отдельном каталоге плагинов укажите `--plugins-dir` перед подкомандой. Используйте этот параметр в расписании, командах создания и восстановления. Старый формат 1 сохраняет текущие файлы плагинов без изменений. Храните их копию отдельно.

## Внешнее хранилище

1. Подключите отдельное хранилище для этого сайта. Убедитесь, что служба резервирования видит нужный том. Только после этого создайте в подключённом каталоге пустой файл `.mdhaps-offsite`. Маркер помогает обнаружить отсутствие тома.
2. Подготовьте закрытую папку для ключа вне установки, каталогов данных и обоих хранилищ копий. Один раз выполните `keygen`. Сохраните независимую защищённую копию ключа и не удаляйте старые ключи, пока нужны связанные архивы.
3. Добавьте оба абсолютных пути в `core/api/.env`. В Windows выбирайте путь, доступный заданию планировщика, при необходимости UNC. Если обе переменные пусты, остаются локальные копии. При отсутствии ключа, неполных настройках или отсутствии маркера задание завершится ошибкой.

```bash
cd /var/www/mdhaps/core/api
sudo touch /mnt/remote/mdhaps-site/.mdhaps-offsite
sudo venv/bin/python scripts/backup.py keygen /etc/mdhaps/keys/site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=/mnt/remote/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
New-Item -ItemType File -Path 'X:\mdhaps-site\.mdhaps-offsite'
.\venv\Scripts\python.exe scripts\backup.py keygen C:\Ops\keys\site.key
```

```dotenv
MDHAPS_OFFSITE_DIR=X:/mdhaps-site
MDHAPS_BACKUP_KEY_FILE=C:/Ops/keys/site.key
```

Повторите создание копии. Убедитесь, что во внешнем хранилище есть зашифрованный файл `.tar.gz.enc`, и проверьте `config/.last-offsite-backup.json`. Локальный `.tar.gz` по-прежнему содержит закрытые данные. Проверьте восстановление из внешней копии с ключом из отдельного хранения. Наличие точки монтирования само по себе не подтверждает, что копия находится на другой машине.

## Восстановление на отдельной площадке

1. Используйте доверенные исходники версии из архива, готовое окружение Python, пустые каталоги данных и ту же СУБД. Сохраните исходный сайт и базу. Для PostgreSQL подготовьте отдельную пустую БД и доступ к `pg_dump`, `pg_restore` и `psql`. Не запускайте `init_db.py` до восстановления. Заложите место для распакованного архива и копий каталогов данных.
2. Закройте доступ к площадке восстановления. Остановите API и хост плагинов, отключите запись по расписанию, отправку уведомлений и интеграции. Подготовьте отдельные Redis и поиск для теста. Исключите подключение тестового сайта к рабочей базе.
3. Проверьте архив на новой площадке. Для зашифрованного файла передайте подходящий ключ через `MDHAPS_BACKUP_KEY_FILE`. Если понадобились сохранённые настройки, используйте `verify --extract-env` с новым закрытым файлом вне сайта. Перед записью целевого `core/api/.env` проверьте и исправьте учётные данные, пути и адреса. Восстановление оставляет этот файл без изменений.
4. Следующие команды заменят целевую базу и управляемые каталоги данных. До запуска проверьте пути и архив. Сохраните автоматическую страховочную копию. При отличии схемы PostgreSQL от архивной ревизии восстанавливайте в пустую базу. Если архив от другого выпуска, сначала подготовьте соответствующие исходники.

```bash
cd /srv/recovered/core/api
ARCHIVE=/mnt/remote/mdhaps-site/mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc
export MDHAPS_BACKUP_KEY_FILE=/etc/mdhaps/keys/site.key
venv/bin/python scripts/backup.py verify "$ARCHIVE" --match-release && \
  venv/bin/python scripts/backup.py restore "$ARCHIVE" --match-release --yes
```

```powershell
Set-Location C:\Recovered\core\api
$py = '.\venv\Scripts\python.exe'
$archive = 'X:\mdhaps-site\mdhaps-YYYYMMDD-HHMMSS-fff-manual.tar.gz.enc'
$env:MDHAPS_BACKUP_KEY_FILE = 'C:\Ops\keys\site.key'
& $py scripts\backup.py verify $archive --match-release
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --match-release --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
```

## Откат неудачного обновления

Оставьте трафик закрытым. Остановите запись и дождитесь окончания резервирования. На затронутом сервере используйте проверенный архив `before-update` и снимок прежних исходников из журнала обновления. В примерах предполагаются установка из локальных исходников, выбранный и проверенный архив, правильные настройки назначения и дополнительная проверенная копия. Для отката между версиями схемы PostgreSQL до восстановления выберите отдельную пустую БД. Текущий код может отличаться от прежнего выпуска, поэтому до замены отдельно сверьте архив с соответствующей версией кода.

```bash
set -e
cd /var/www/mdhaps/core/api
sudo systemctl stop mdhaps-admin mdhaps-theme mdhaps-api mdhaps-plugins
name=mdhaps-YYYYMMDD-HHMMSS-fff-before-update
archive="/var/www/mdhaps/backups/$name.tar.gz"
source_dir="/var/www/mdhaps/backups/source-$name"
sudo test -f "$source_dir/package.json"
sudo venv/bin/python scripts/backup.py verify "$archive"
sudo venv/bin/python scripts/backup.py restore "$archive" --yes
sudo MDHAPS_SOURCE_DIR="$source_dir" bash /var/www/mdhaps/deploy/installers/update.sh --no-backup
```

```powershell
Set-Location C:\Sites\mdhaps\core\api
Stop-Service -Name mdhaps-admin,mdhaps-theme,mdhaps-api,mdhaps-plugins -ErrorAction Stop
$name = 'mdhaps-YYYYMMDD-HHMMSS-fff-before-update'
$archive = "C:\Sites\mdhaps\backups\$name.tar.gz"
$env:MDHAPS_SOURCE_DIR = "C:\Sites\mdhaps\backups\source-$name"
if (!(Test-Path "$env:MDHAPS_SOURCE_DIR\package.json")) { throw 'Release missing' }
$py = '.\venv\Scripts\python.exe'
& $py scripts\backup.py verify $archive
if ($LASTEXITCODE) { throw 'Verification failed' }
& $py scripts\backup.py restore $archive --yes
if ($LASTEXITCODE) { throw 'Restore failed' }
& 'C:\Sites\mdhaps\deploy\installers\update.ps1' -NoBackup
```

Установка из Git использует предыдущий коммит вместо каталога релиза. В этом случае пропустите проверки каталога исходников выше. После восстановления соответствующих данных уберите `MDHAPS_SOURCE_DIR` и запустите установленный сценарий обновления с `--ref COMMIT --no-backup` или `-Ref COMMIT -NoBackup`. Замените `COMMIT` записанным идентификатором. Эти параметры пропускают резервное копирование обновляющего сценария. Используйте их только с проверенной копией для восстановления.

## Проверка восстановления

Проверьте доступ служб к каталогам данных и защиту секретов. Проверьте [готовность сервера](production.md), вход администратора, переводы публикаций, адреса медиа, разрешения плагинов, поиск и создание следующей копии. Если поиск включён и обновление не пересобрало индекс, выполните `python scripts/reindex_search.py` из `core/api` в окружении новой площадки. Сопоставьте данные с последней известной публикацией. Запишите время снимка и длительность восстановления перед открытием доступа.

## Проверка оригиналов

При создании, проверке и восстановлении архива система сверяет файлы с записями медиатеки в снимке SQLite или PostgreSQL. Она проверяет наличие, размер и, если сохранена, сумму `SHA-256`. Если оригинал не совпадает, новая копия отклоняется до ротации. Остановите запись, повторите копирование и проверьте восстановление отдельно.

При первом восстановлении SQLite в штатной папке плагинов можно оставить неизменённый `plugins/README.md` и пустые файлы `.gitkeep`. Если есть другие данные, выберите пустые каталоги назначения. Сохраните прежние файлы.
