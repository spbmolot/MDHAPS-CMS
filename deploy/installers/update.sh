#!/bin/bash
#
# MDHAPS CMS - обновление установленного сайта (Linux, после install.sh)
#
# Использование:
#   sudo bash /var/www/mdhaps/deploy/installers/update.sh [--ref <commit|tag>] [--no-backup]
#
# Что делает:
#   1. Проверка исходников, остановка сервисов, бэкап сайта и локальных плагинов
#   2. Новый код: git pull (или --ref — конкретная версия, например для отката)
#   3. Зависимости Python и Node.js
#   4. Применяет миграции, собирает админку и сайт, запускает сервисы
#   5. Поиск и аналитика (если установлены): новые версии Meilisearch и ClickHouse
#      при необходимости, индекс поиска заново
#   6. Проверяет, что всё отвечает
#
# Переменные: MDHAPS_INSTALL_DIR (по умолчанию — папка, где лежит этот скрипт),
#   MDHAPS_BRANCH (master), MDHAPS_SOURCE_DIR (взять код из папки, а не из git),
#   MDHAPS_SITE_URL (внешний адрес вместо siteUrl из настроек)
#

set -euo pipefail

# git pull may rewrite this very file while bash is still reading it: run from a copy
if [ -z "${MDHAPS_UPDATE_RUNNING:-}" ]; then
    export MDHAPS_INSTALL_DIR="${MDHAPS_INSTALL_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
    SELF_COPY=$(mktemp /tmp/mdhaps-update.XXXXXX)
    cp "${BASH_SOURCE[0]}" "$SELF_COPY"
    MDHAPS_UPDATE_RUNNING="$SELF_COPY" exec bash "$SELF_COPY" "$@"
fi
trap 'rm -f "$MDHAPS_UPDATE_RUNNING"' EXIT

GITHUB_BRANCH="${MDHAPS_BRANCH:-master}"
SERVICE_USER="www-data"
SERVICES=(mdhaps-api mdhaps-admin mdhaps-theme)

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; WHITE='\033[1;37m'; GRAY='\033[0;37m'; NC='\033[0m'
print_header()  { echo ""; echo -e "${CYAN}── ${WHITE}$1${NC}"; }
print_step()    { echo -e "${YELLOW}► $1${NC}"; }
print_success() { echo -e "${GREEN}✓ $1${NC}"; }
print_error()   { echo -e "${RED}✗ $1${NC}" >&2; }
print_info()    { echo -e "${GRAY}  $1${NC}"; }
die()           { print_error "$1"; exit 1; }

REF=""
DO_BACKUP=1
CRITICAL=0
while [ $# -gt 0 ]; do
    case "$1" in
        --ref) REF="${2:-}"; [ -n "$REF" ] || die "--ref: укажите коммит или тег"; shift 2 ;;
        --no-backup) DO_BACKUP=0; shift ;;
        -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
        *) die "Неизвестный параметр: $1 (см. --help)" ;;
    esac
done

[ "$EUID" -eq 0 ] || die "Нужны права root: sudo bash update.sh"

INSTALL_DIR="$MDHAPS_INSTALL_DIR"
API_DIR="$INSTALL_DIR/core/api"
ENV_FILE="$API_DIR/.env"
PYTHON="$API_DIR/venv/bin/python"
[ -f "$ENV_FILE" ] && [ -x "$PYTHON" ] || die "В $INSTALL_DIR нет установленного MDHAPS (нет core/api/.env или venv). Сначала install.sh."
"$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
    || die "Для обновления нужен Python 3.11 или новее в $API_DIR/venv (рекомендуется 3.12)."

node -e 'const [major,minor]=process.versions.node.split(".").map(Number);process.exit(major===24 && minor>=24 ? 0 : 1)' \
    || die "До остановки сервисов установите Node.js 24 LTS начиная с 24.24.0"
[ "$(pnpm -v)" = "8.15.0" ] || die "До обновления установите pnpm 8.15.0"
LOG="$INSTALL_DIR/update.log"
install -m 600 /dev/null "$LOG"
run_logged() {  # run_logged "описание" команда...
    local title=$1; shift
    "$@" >> "$LOG" 2>&1 || { tail -30 "$LOG"; die "$title: ошибка, полный лог: $LOG"; }
}

env_value() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }
unit_port() { grep -oE -- '-p [0-9]+' "/etc/systemd/system/$1.service" 2>/dev/null | awk '{print $2}' || true; }
# Репозиторий принадлежит $SERVICE_USER, а git от root отказывается с ним работать без этого
git_() { git -c safe.directory="$INSTALL_DIR" -C "$INSTALL_DIR" "$@"; }

PORT_API=$(env_value API_PORT); PORT_API=${PORT_API:-8020}
PORT_ADMIN=$(unit_port mdhaps-admin); PORT_ADMIN=${PORT_ADMIN:-3011}
PORT_THEME=$(unit_port mdhaps-theme); PORT_THEME=${PORT_THEME:-3010}
THEME=$(env_value MDHAPS_THEME); THEME=${THEME:-default}
case "$THEME" in default|studio) ;; *) die "MDHAPS_THEME: допустимы default и studio" ;; esac
[ "${MDHAPS_THEME:-$THEME}" = "$THEME" ] || die "Обновление не поддерживает смену темы."
PLUGIN_HOST_URL=$(env_value PLUGIN_HOST_URL)
# До остановки сайта проверяем адрес, который будет встроен в оба приложения.
PUBLIC_URL=$("$PYTHON" - "$INSTALL_DIR/config/site-settings.json" "$(env_value ALLOWED_HOSTS)" <<'PY'
import json, os, sys
from pathlib import Path
from urllib.parse import urlsplit

settings = Path(sys.argv[1])
url = os.getenv("MDHAPS_SITE_URL")
if not url:
    configured = json.loads(settings.read_text(encoding="utf-8")).get("siteUrl") if settings.exists() else None
    domain = sys.argv[2].split(",")[0].strip()
    url = configured or f"http://{domain}"
    if url == f"http://{domain}" and Path(f"/etc/letsencrypt/live/{domain}/fullchain.pem").is_file():
        url = f"https://{domain}"
parts = urlsplit(url)
if parts.scheme not in {"http", "https"} or not parts.hostname or parts.hostname == "*" or parts.username:
    sys.exit("Укажите адрес сайта через MDHAPS_SITE_URL")
print(f"{parts.scheme}://{parts.netloc}")
PY
)
# Установки до появления плагинов не имеют этого сервиса: install.sh добавит его
if [ -f /etc/systemd/system/mdhaps-plugins.service ]; then SERVICES+=(mdhaps-plugins); fi
HAS_SYSTEMD=0; [ -d /run/systemd/system ] && HAS_SYSTEMD=1

PREV_COMMIT=""
[ -d "$INSTALL_DIR/.git" ] && PREV_COMMIT=$(git_ rev-parse HEAD)

echo -e "${CYAN}MDHAPS: обновление $INSTALL_DIR${NC}"
print_info "В production запускаются только версии плагинов из plugins/approved.json."
[ -n "$PREV_COMMIT" ] && print_info "Текущая версия: ${PREV_COMMIT:0:12}"


# Validate the source while the old processes still serve traffic.
LOCAL_RELEASE=0
SOURCE_COPY=""
BACKUP_FILE=""
if [ -n "${MDHAPS_SOURCE_DIR:-}" ] || [ ! -d "$INSTALL_DIR/.git" ]; then
    [ -z "$REF" ] || die "Для локальной установки укажите MDHAPS_SOURCE_DIR вместо --ref."
    LOCAL_RELEASE=1
    run_logged "Проверка исходников" "$PYTHON" -I "$INSTALL_DIR/deploy/installers/local_source.py" "$INSTALL_DIR" --check
else
    run_logged "git fetch" git_ fetch --tags origin
    run_logged "Проверка версии" git_ rev-parse --verify --end-of-options "${REF:-origin/$GITHUB_BRANCH}^{commit}"
fi

# Do not roll back automatically after restarting the API. There may be new writes.
rollback_hint() {
    print_error "Обновление не завершено. Сохраните текущие данные, проверьте логи и выполните откат по docs/ru/recovery.md."
    printf '    sudo systemctl stop %s\n' "${SERVICES[*]}"
    if [ -n "$BACKUP_FILE" ]; then
        if env_value DATABASE_URL | grep -q '^postgresql'; then
            print_error "PostgreSQL: при смене схемы перед restore укажите в core/api/.env DATABASE_URL отдельной пустой БД. Сохраните исходную БД, не запускайте init_db.py до восстановления."
        fi
        printf '    cd %q && sudo %q scripts/backup.py restore %q --yes\n' "$API_DIR" "$PYTHON" "$BACKUP_FILE"
    fi
    if [ -n "$SOURCE_COPY" ] && [ -f "$SOURCE_COPY/package.json" ]; then
        printf '    sudo MDHAPS_SOURCE_DIR=%q bash %q --no-backup\n' "$SOURCE_COPY" "$INSTALL_DIR/deploy/installers/update.sh"
    elif [ "$LOCAL_RELEASE" = "0" ] && [ -n "$PREV_COMMIT" ]; then
        printf '    sudo bash %q --ref %q --no-backup\n' "$INSTALL_DIR/deploy/installers/update.sh" "$PREV_COMMIT"
    fi
}
STOPPED=0
on_exit() {
    local rc=$?
    if [ "$rc" -ne 0 ]; then
        if [ "$CRITICAL" = "1" ]; then
            rollback_hint
        elif [ "$STOPPED" = "1" ]; then
            # No code or schema changed if stopping or taking a backup failed.
            systemctl start "${SERVICES[@]}" || print_error "Не удалось запустить предыдущие сервисы"
        fi
    fi
    rm -f "$MDHAPS_UPDATE_RUNNING"
}
trap on_exit EXIT

if [ "$HAS_SYSTEMD" != "1" ] && [ "${MDHAPS_WRITERS_STOPPED:-0}" != "1" ]; then
    die "Остановите все процессы записи и установите MDHAPS_WRITERS_STOPPED=1"
fi
if [ "$HAS_SYSTEMD" = "1" ]; then
    print_step "Остановка сервисов на время резервного копирования и сборки..."
    STOPPED=1
    systemctl stop "${SERVICES[@]}"
    if systemctl is-active --quiet mdhaps-backup.service; then die "Дождитесь окончания ночной копии"; fi
fi
# ==================== 1. БЭКАП ====================
if [ "$DO_BACKUP" = "1" ]; then
    print_header "Бэкап"
    if env_value DATABASE_URL | grep -q '^postgresql' && ! command -v pg_dump >/dev/null; then
        print_step "Установка postgresql-client (нужен pg_dump)..."
        run_logged "apt-get install postgresql-client" apt-get install -y -qq postgresql-client
    fi
    print_step "Бэкап базы, загрузок и настроек..."
    OUT=$(cd "$API_DIR" && "$PYTHON" scripts/backup.py create --label before-update 2>&1) \
        || { echo "$OUT" >&2; die "Бэкап не удался — обновление остановлено (без бэкапа: --no-backup)"; }
    BACKUP_FILE=$(echo "$OUT" | sed -nE 's/^Backup created: (.*) \(.*\)$/\1/p')
    [ -s "$BACKUP_FILE" ] || die "Архив резервной копии не найден"
    print_success "$OUT"
else
    print_info "Бэкап пропущен (--no-backup)"
fi

CRITICAL=1

# ==================== 2. КОД ====================
print_header "Код"
if [ "$LOCAL_RELEASE" = "1" ]; then
    print_step "Копирование локальной версии..."
    copy_args=()
    if [ "$DO_BACKUP" = "1" ]; then
        SOURCE_COPY="$INSTALL_DIR/backups/source-$(basename "$BACKUP_FILE" .tar.gz)"
        copy_args+=(--checkpoint "$SOURCE_COPY")
    fi
    run_logged "Копирование кода" "$PYTHON" -I "$INSTALL_DIR/deploy/installers/local_source.py" "$INSTALL_DIR" "${copy_args[@]}"
elif [ -d "$INSTALL_DIR/.git" ]; then
    if [ -n "$REF" ]; then
        run_logged "git checkout $REF" git_ checkout --detach "$REF"
    else
        # после отката (--ref) HEAD отсоединён: возвращаемся на ветку
        run_logged "git checkout $GITHUB_BRANCH" git_ checkout "$GITHUB_BRANCH"
        run_logged "git pull" git_ merge --ff-only "origin/$GITHUB_BRANCH"
    fi
else
    die "$INSTALL_DIR — не git-репозиторий. Укажите MDHAPS_SOURCE_DIR с новой версией кода."
fi
NEW_COMMIT=""
[ -d "$INSTALL_DIR/.git" ] && NEW_COMMIT=$(git_ rev-parse HEAD)
if [ -n "$NEW_COMMIT" ] && [ "$NEW_COMMIT" = "$PREV_COMMIT" ]; then
    print_success "Код не изменился (${NEW_COMMIT:0:12}), пересобираю на всякий случай"
else
    print_success "Код обновлён${NEW_COMMIT:+ до ${NEW_COMMIT:0:12}}"
fi

# ==================== 3. ЗАВИСИМОСТИ ====================
print_header "Зависимости"
print_step "Python..."
run_logged "pip install" "$API_DIR/venv/bin/pip" install -q -r "$API_DIR/requirements.txt"
print_step "Node.js..."
(cd "$INSTALL_DIR" && HUSKY=0 run_logged "pnpm install" pnpm install --frozen-lockfile --reporter=silent)
print_success "Зависимости установлены"

# ==================== 4. МИГРАЦИИ И СБОРКА ====================
print_header "Миграции и сборка"

print_step "Миграции базы..."
(cd "$API_DIR" && run_logged "Миграции" env PYTHONIOENCODING=utf-8 "$PYTHON" app/db/init_db.py)

print_step "Сборка админки и сайта (несколько минут)..."
run_logged "Сборка" env ADMIN_BASE_PATH=/admin NEXT_PUBLIC_API_URL="" \
    NEXT_PUBLIC_SITE_URL="$PUBLIC_URL" NEXT_PUBLIC_ADMIN_URL="$PUBLIC_URL/admin" \
    MDHAPS_API_URL="http://127.0.0.1:$PORT_API/api" NEXT_TELEMETRY_DISABLED=1 \
    pnpm --dir "$INSTALL_DIR" exec turbo run build --filter=@mdhaps/admin "--filter=@mdhaps/theme-$THEME" --filter=@mdhaps/plugin-host
chown -R "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR/config" "$INSTALL_DIR/content" "$INSTALL_DIR/data" \
    "$INSTALL_DIR/core/admin/.next" "$INSTALL_DIR/themes/$THEME/.next"
chown "$SERVICE_USER:$SERVICE_USER" "$ENV_FILE"
[ -d "$INSTALL_DIR/backups" ] && chown -R root:root "$INSTALL_DIR/backups" && chmod 700 "$INSTALL_DIR/backups"
print_success "Готово"

ANALYTICS=0
if [ -f /etc/systemd/system/mdhaps-analytics.service ]; then
    ANALYTICS=1
    print_step "Аналитика..."
    run_logged "Аналитика" env MDHAPS_INSTALL_DIR="$INSTALL_DIR" bash "$INSTALL_DIR/deploy/installers/setup-analytics.sh"
fi

SEARCH=0
# An old local service can remain installed after an opt-out or move to a remote provider.
SEARCH_FLAG=$(env_value SEARCH_ENABLED | tr -d "'\"[:space:]" | tr '[:upper:]' '[:lower:]')
if [ -f /etc/systemd/system/mdhaps-search.service ] &&
    [[ ! "$SEARCH_FLAG" =~ ^(false|f|no|n|off|0)$ ]] &&
    [[ "$(env_value MEILISEARCH_URL)" = http://127.0.0.1:* ]]; then
    SEARCH=1
    print_step "Поиск..."
    # индекс заполняется из уже обновлённой базы
    run_logged "Поиск" env MDHAPS_INSTALL_DIR="$INSTALL_DIR" bash "$INSTALL_DIR/deploy/installers/setup-search.sh"
    grep -E 'Meilisearch [0-9]|Версия|Indexed|индекс' "$LOG" | tail -4 | sed -E 's/\x1b\[[0-9;]*m//g; s/^/  /' || true
fi

# ==================== 5. ЗАПУСК И ПРОВЕРКА ====================
print_header "Запуск"
if [ "$STOPPED" = "1" ]; then
    # Older source checkpoints used for rollback do not ship this helper.
    if [ -f "$INSTALL_DIR/deploy/installers/next-service-status.sh" ]; then
        bash "$INSTALL_DIR/deploy/installers/next-service-status.sh" /etc/systemd/system
        systemctl daemon-reload
    fi
    systemctl start "${SERVICES[@]}"
    ok=true
    check() {
        local name=$1 url=$2 attempts=${3:-30} code="" i deadline=$((SECONDS + 180))
        for ((i = 1; i <= attempts && SECONDS < deadline; i++)); do
            code=$(curl -s --max-time 8 --noproxy '*' -o /dev/null -w '%{http_code}' "$url" || true)
            [ "$code" = "200" ] && break
            if ((i < attempts && SECONDS < deadline)); then sleep 2; fi
        done
        if [ "$code" = "200" ]; then print_success "$name отвечает"; else print_error "$name: $url отвечает $code"; ok=false; fi
    }
    # First imports can take over a minute on a cold two-core VM. Still require HTTP 200.
    check "API" "http://127.0.0.1:$PORT_API/api/health/ready" 90
    check "Админка" "http://127.0.0.1:$PORT_ADMIN/admin/login"
    check "Сайт" "http://127.0.0.1:$PORT_THEME/"
    "$PYTHON" -I "$INSTALL_DIR/deploy/installers/verify_theme.py" "$THEME" "$PORT_THEME" "$PORT_API" || ok=false
    if [ -n "$PLUGIN_HOST_URL" ]; then check "Плагины" "$PLUGIN_HOST_URL/health"; fi
    if [ "$SEARCH" = "1" ]; then check "Поиск" "$(env_value MEILISEARCH_URL)/health"; fi
    if [ "$ANALYTICS" = "1" ]; then check "Аналитика" "http://127.0.0.1:$(env_value CLICKHOUSE_PORT)/ping"; fi
    if [ -f "$INSTALL_DIR/deploy/operations/monitor.py" ]; then
        check "Контроль сессий" "http://127.0.0.1:$PORT_API/api/health/editorial"
        if [[ "$PUBLIC_URL" == https://* ]]; then
            "$PYTHON" "$INSTALL_DIR/deploy/operations/monitor.py" public --url "$PUBLIC_URL" || ok=false
        fi
    fi
    if [ "$ok" = false ]; then
        echo -e "  ${YELLOW}Логи: journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -n 50${NC}"
        exit 1
    fi
else
    print_info "Файлы обновлены. Запустите сервисы вручную и проверьте $PUBLIC_URL/api/health/ready"
fi
CRITICAL=0
STOPPED=0

echo ""
if [ "$HAS_SYSTEMD" = "1" ]; then print_success "Обновление завершено${NEW_COMMIT:+: ${NEW_COMMIT:0:12}}"; fi
if [ -n "$BACKUP_FILE" ]; then print_info "Бэкап перед обновлением: $BACKUP_FILE"; fi
if [ -n "$SOURCE_COPY" ]; then print_info "Предыдущий код: $SOURCE_COPY"; fi
if [ "$SEARCH" = "0" ]; then print_info "Локальный поиск пропущен. Настроить: sudo bash $INSTALL_DIR/deploy/installers/setup-search.sh"; fi
