#!/bin/bash
#
# MDHAPS CMS - Linux Installer (Ubuntu/Debian)
#
# Использование:
#   sudo MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
#
# Без вопросов (автоматизация): задайте переменные и MDHAPS_NONINTERACTIVE=1, например
#   sudo --preserve-env=MDHAPS_ADMIN_PASSWORD MDHAPS_NONINTERACTIVE=1 MDHAPS_DOMAIN=example.com \
#        MDHAPS_ADMIN_EMAIL=me@example.com MDHAPS_SOURCE_DIR="$PWD" bash deploy/installers/install.sh
# Переменные: MDHAPS_INSTALL_DIR, MDHAPS_DOMAIN, MDHAPS_SITE_NAME, MDHAPS_PORT_API,
#   MDHAPS_PORT_ADMIN, MDHAPS_PORT_THEME, MDHAPS_THEME (default|studio), MDHAPS_DB (sqlite|postgresql), MDHAPS_DB_HOST,
#   MDHAPS_DB_PORT, MDHAPS_DB_NAME, MDHAPS_DB_USER, MDHAPS_DB_PASSWORD,
#   MDHAPS_ADMIN_EMAIL, MDHAPS_ADMIN_PASSWORD, MDHAPS_SOURCE_DIR (взять код из папки, а не git),
#   MDHAPS_SEARCH (1 — поставить Meilisearch для поиска по сайту, 0 — без поиска), MDHAPS_PORT_SEARCH,
#   MDHAPS_HTTPS (1 — сертификат Let's Encrypt, 0 — только http), MDHAPS_LE_EMAIL,
#   MDHAPS_ANALYTICS (1 — аналитика посещений в ClickHouse, 0 — без неё), MDHAPS_PORT_ANALYTICS
#

set -euo pipefail

# ==================== КОНФИГУРАЦИЯ ====================
GITHUB_REPO="spbmolot/MDHAPS-CMS"
GITHUB_BRANCH="master"
DEFAULT_INSTALL_DIR="/var/www/mdhaps"
DEFAULT_PORT_API=8020
DEFAULT_PORT_ADMIN=3011
DEFAULT_PORT_THEME=3010
DEFAULT_PORT_PLUGINS=8030
DEFAULT_PORT_SEARCH=7700
SERVICE_USER="www-data"
# Plugins run as their own user: no access to .env, the database or backups
PLUGINS_USER="mdhaps-plugins"
NONINTERACTIVE="${MDHAPS_NONINTERACTIVE:-0}"

# ==================== ЦВЕТА И ВЫВОД ====================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
WHITE='\033[1;37m'
GRAY='\033[0;37m'
NC='\033[0m'

print_header() {
    echo ""
    echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${WHITE}  $1${NC}"
    echo -e "${CYAN}═══════════════════════════════════════════════════════════${NC}"
    echo ""
}
print_step()    { echo -e "${YELLOW}► $1${NC}"; }
print_success() { echo -e "${GREEN}✓ $1${NC}"; }
print_error()   { echo -e "${RED}✗ $1${NC}" >&2; }
print_info()    { echo -e "${GRAY}  $1${NC}"; }
die()           { print_error "$1"; exit 1; }

trap 'print_error "Установка прервана на строке $LINENO. Команда: $BASH_COMMAND"' ERR

# ==================== ВВОД ====================
# При запуске через "curl ... | sudo bash" stdin занят самим скриптом,
# поэтому ответы читаются из терминала (/dev/tty).

# ask "Вопрос" "значение по умолчанию" "значение из переменной окружения"
ask() {
    local prompt=$1 default=${2:-} preset=${3:-} answer=""
    if [ -n "$preset" ]; then echo "$preset"; return; fi
    if [ "$NONINTERACTIVE" = "1" ]; then echo "$default"; return; fi
    read -r -p "  $prompt${default:+ [$default]}: " answer </dev/tty
    echo "${answer:-$default}"
}

ask_secret() {
    local prompt=$1 preset=${2:-} answer=""
    if [ -n "$preset" ]; then echo "$preset"; return; fi
    [ "$NONINTERACTIVE" = "1" ] && die "$prompt: задайте значение в переменной окружения"
    read -r -s -p "  $prompt: " answer </dev/tty
    echo "" >&2
    echo "$answer"
}

command_exists() { command -v "$1" >/dev/null 2>&1; }

is_port_free() { ! ss -tuln 2>/dev/null | grep -q ":$1 "; }

# Свободный порт, начиная с $1, кроме уже выбранных для других сервисов ($TAKEN_PORTS)
TAKEN_PORTS=" "
find_free_port() {
    local port=$1
    while { ! is_port_free "$port" || [[ "$TAKEN_PORTS" == *" $port "* ]]; } && [ "$port" -lt 65535 ]; do
        port=$((port + 1))
    done
    echo "$port"
}

# ==================== ПРОВЕРКИ ====================
[ "$EUID" -eq 0 ] || die "Нужны права root: sudo bash install.sh"
command_exists apt-get || die "Поддерживаются Ubuntu и Debian (нужен apt-get)"

echo -e "${CYAN}"
cat << "EOF"

    ███╗   ███╗██████╗ ██╗  ██╗ █████╗ ██████╗ ███████╗
    ████╗ ████║██╔══██╗██║  ██║██╔══██╗██╔══██╗██╔════╝
    ██╔████╔██║██║  ██║███████║███████║██████╔╝███████╗
    ██║╚██╔╝██║██║  ██║██╔══██║██╔══██║██╔═══╝ ╚════██║
    ██║ ╚═╝ ██║██████╔╝██║  ██║██║  ██║██║     ███████║
    ╚═╝     ╚═╝╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚══════╝

    Linux Installer v2

EOF
echo -e "${NC}"

# ==================== ШАГ 1: НАСТРОЙКИ ====================
print_header "Шаг 1: Настройки"

INSTALL_DIR=$(ask "Директория установки" "$DEFAULT_INSTALL_DIR" "${MDHAPS_INSTALL_DIR:-}")
DOMAIN=$(ask "Домен сайта (без http://)" "localhost" "${MDHAPS_DOMAIN:-}")

echo ""
echo -e "${WHITE}Порты (слушают только 127.0.0.1, снаружи всё идёт через nginx)${NC}"
# Переустановка: порты прежние (их сейчас слушают сами сервисы MDHAPS, поэтому они «заняты»)
OLD_ENV="$INSTALL_DIR/core/api/.env"
old_env() { grep -E "^$1=" "$OLD_ENV" 2>/dev/null | tail -1 | cut -d= -f2- || true; }
old_unit_port() { grep -oE -- '-p [0-9]+' "/etc/systemd/system/$1.service" 2>/dev/null | awk '{print $2}' || true; }
OLD_API="" OLD_ADMIN="" OLD_THEME="" OLD_PLUGINS=""
if [ -f "$OLD_ENV" ]; then
    OLD_API=$(old_env API_PORT)
    OLD_ADMIN=$(old_unit_port mdhaps-admin)
    OLD_THEME=$(old_unit_port mdhaps-theme)
    OLD_PLUGINS=$(old_env PLUGIN_HOST_URL | grep -oE '[0-9]+$' || true)
fi
if [ -f "$OLD_ENV" ]; then
    THEME=$(old_env MDHAPS_THEME); THEME=${THEME:-default}
    [ "${MDHAPS_THEME:-$THEME}" = "$THEME" ] || die "Переустановка не поддерживает смену темы."
else
    THEME=$(ask "Тема сайта (default или studio с демоматериалами)" default "${MDHAPS_THEME:-}")
fi
case "$THEME" in
    default) SAMPLE_NAME="MDHAPS CMS" ;;
    studio) SAMPLE_NAME="Форма" ;;
    *) die "MDHAPS_THEME: допустимы default и studio" ;;
esac
SITE_NAME=$(ask "Название сайта" "$SAMPLE_NAME" "${MDHAPS_SITE_NAME:-}")
pick_port() {  # pick_port "Вопрос" порт_по_умолчанию прежний_порт переменная_окружения
    local port
    port=$(ask "$1" "${3:-$(find_free_port "$2")}" "$4")
    [[ "$port" =~ ^[1-9][0-9]{0,4}$ && "$port" -le 65535 ]] || die "$1: нужен порт от 1 до 65535"
    [[ "$TAKEN_PORTS" == *" $port "* ]] && die "$1: порт $port уже выбран для другого сервиса"
    echo "$port"
}
PORT_API=$(pick_port "API" $DEFAULT_PORT_API "$OLD_API" "${MDHAPS_PORT_API:-}"); TAKEN_PORTS+="$PORT_API "
PORT_ADMIN=$(pick_port "Админка" $DEFAULT_PORT_ADMIN "$OLD_ADMIN" "${MDHAPS_PORT_ADMIN:-}"); TAKEN_PORTS+="$PORT_ADMIN "
PORT_THEME=$(pick_port "Сайт" $DEFAULT_PORT_THEME "$OLD_THEME" "${MDHAPS_PORT_THEME:-}"); TAKEN_PORTS+="$PORT_THEME "
PORT_PLUGINS=$(pick_port "Плагины" $DEFAULT_PORT_PLUGINS "$OLD_PLUGINS" "${MDHAPS_PORT_PLUGINS:-}"); TAKEN_PORTS+="$PORT_PLUGINS "

echo ""
echo -e "${WHITE}Поиск по сайту${NC} ${GRAY}(Meilisearch, ~120 МБ; без него сайт работает, но поиска нет)${NC}"
case "${MDHAPS_SEARCH:-}" in
    0|no) SEARCH=0 ;;
    1|yes) SEARCH=1 ;;
    *) [[ "$(ask "Установить поиск? (y/n)" "y")" =~ ^[YyДд] ]] && SEARCH=1 || SEARCH=0 ;;
esac
if [ "$SEARCH" = "1" ]; then
    # при повторной установке служба уже слушает свой порт: он и остаётся
    PORT_SEARCH=$(grep -oE -- '--http-addr 127\.0\.0\.1:[0-9]+' /etc/systemd/system/mdhaps-search.service 2>/dev/null | cut -d: -f2 || true)
    [ -n "$PORT_SEARCH" ] || PORT_SEARCH=$(pick_port "Порт поиска" $DEFAULT_PORT_SEARCH "" "${MDHAPS_PORT_SEARCH:-}")
    TAKEN_PORTS+="$PORT_SEARCH "
fi

echo ""
echo -e "${WHITE}База данных${NC}"
echo -e "${GRAY}  1. SQLite — файл на этом сервере, ничего настраивать не нужно${NC}"
echo -e "${GRAY}  2. PostgreSQL — для рабочих сайтов (сервер PostgreSQL уже должен быть)${NC}"
case "${MDHAPS_DB:-}" in
    sqlite) DB_CHOICE=1 ;;
    postgresql) DB_CHOICE=2 ;;
    "") DB_CHOICE=$(ask "Выберите" "1") ;;
    *) die "MDHAPS_DB: допустимы sqlite и postgresql" ;;
esac

if [ "$DB_CHOICE" = "2" ]; then
    DB_TYPE="postgresql"
    DB_HOST=$(ask "Хост БД" "localhost" "${MDHAPS_DB_HOST:-}")
    DB_PORT=$(ask "Порт БД" "5432" "${MDHAPS_DB_PORT:-}")
    DB_NAME=$(ask "Имя БД" "mdhaps" "${MDHAPS_DB_NAME:-}")
    DB_USER=$(ask "Пользователь БД" "mdhaps" "${MDHAPS_DB_USER:-}")
    DB_PASS=$(ask_secret "Пароль БД" "${MDHAPS_DB_PASSWORD:-}")
else
    DB_TYPE="sqlite"
fi

echo ""
echo -e "${WHITE}Администратор${NC}"
ADMIN_EMAIL=$(ask "Email администратора" "" "${MDHAPS_ADMIN_EMAIL:-}")
[[ "$ADMIN_EMAIL" == *@*.* ]] || die "Некорректный email: '$ADMIN_EMAIL'"

ADMIN_PASS="${MDHAPS_ADMIN_PASSWORD:-}"
while true; do
    [ -n "$ADMIN_PASS" ] || ADMIN_PASS=$(ask_secret "Пароль администратора (минимум 8 символов)")
    if [ ${#ADMIN_PASS} -lt 8 ]; then
        if [ "$NONINTERACTIVE" = "1" ] || [ -n "${MDHAPS_ADMIN_PASSWORD:-}" ]; then die "Пароль администратора короче 8 символов"; fi
        print_error "Пароль короче 8 символов"; ADMIN_PASS=""; continue
    fi
    if [ -z "${MDHAPS_ADMIN_PASSWORD:-}" ]; then
        [ "$(ask_secret "Повторите пароль")" = "$ADMIN_PASS" ] || { print_error "Пароли не совпадают"; ADMIN_PASS=""; continue; }
    fi
    break
done

echo ""
MEM_MB=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
echo -e "${WHITE}Аналитика посещений${NC} ${GRAY}(ClickHouse, ~140 МБ и ~1 ГБ памяти; на сервере ${MEM_MB} МБ)${NC}"
case "${MDHAPS_ANALYTICS:-}" in
    0|no) ANALYTICS=0 ;;
    1|yes) ANALYTICS=1 ;;
    *)
        if [ -f /etc/systemd/system/mdhaps-analytics.service ]; then ANALYTICS_DEFAULT=y
        elif [ "$MEM_MB" -ge 3500 ]; then ANALYTICS_DEFAULT=y
        else ANALYTICS_DEFAULT=n; fi
        [[ "$(ask "Установить аналитику? (y/n)" "$ANALYTICS_DEFAULT")" =~ ^[YyДд] ]] && ANALYTICS=1 || ANALYTICS=0
        ;;
esac
if [ "$ANALYTICS" = "1" ]; then
    PORT_ANALYTICS=$(grep -oE '<http_port>[0-9]+' /etc/mdhaps-analytics/config.xml 2>/dev/null | grep -oE '[0-9]+' || true)
    [ -n "$PORT_ANALYTICS" ] || PORT_ANALYTICS=$(pick_port "Порт аналитики" 8123 "" "${MDHAPS_PORT_ANALYTICS:-}")
fi

# HTTPS: сертификат Let's Encrypt (certbot). Нужен настоящий домен, уже указывающий на сервер.
HTTPS=0
LE_EMAIL=""
if [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    HTTPS=1  # сертификат уже есть (переустановка): https сохраняется
elif [[ "$DOMAIN" == "localhost" || "$DOMAIN" =~ ^[0-9.]+$ || "$DOMAIN" != *.* ]]; then
    if [ "${MDHAPS_HTTPS:-}" = "1" ]; then print_info "HTTPS пропущен: для $DOMAIN Let's Encrypt сертификат не выдаёт"; fi
else
    echo ""
    echo -e "${WHITE}HTTPS${NC} ${GRAY}(Let's Encrypt; DNS домена $DOMAIN уже должен указывать на этот сервер, порт 80 открыт)${NC}"
    case "${MDHAPS_HTTPS:-}" in
        0|no) HTTPS=0 ;;
        1|yes) HTTPS=1 ;;
        *) [[ "$(ask "Получить сертификат? (y/n)" "y")" =~ ^[YyДд] ]] && HTTPS=1 ;;
    esac
    if [ "$HTTPS" = "1" ]; then LE_EMAIL=$(ask "Email для уведомлений Let's Encrypt" "$ADMIN_EMAIL" "${MDHAPS_LE_EMAIL:-}"); fi
fi

unset MDHAPS_ADMIN_PASSWORD MDHAPS_DB_PASSWORD
print_success "Сайт: http://$DOMAIN, админка: http://$DOMAIN/admin, БД: $DB_TYPE, поиск: $([ "$SEARCH" = 1 ] && echo да || echo нет), аналитика: $([ "$ANALYTICS" = 1 ] && echo да || echo нет)"

# ==================== ШАГ 2: ЗАВИСИМОСТИ ====================
print_header "Шаг 2: Системные зависимости"

export DEBIAN_FRONTEND=noninteractive
print_step "apt-get update..."
apt-get update -qq

PACKAGES=(git curl ca-certificates openssl nginx redis-server python3 python3-venv python3-pip)
# pg_dump, pg_restore и psql для ежедневных бэкапов
[ "$DB_TYPE" = "postgresql" ] && PACKAGES+=(postgresql-client)
# certbot ставит и таймер продления сертификатов
[ "$HTTPS" = "1" ] && PACKAGES+=(certbot)
print_step "Установка: ${PACKAGES[*]}"
apt-get install -y -qq "${PACKAGES[@]}" >/dev/null
print_success "Пакеты установлены"

if ! command_exists node || ! node -e 'const [major,minor]=process.versions.node.split(".").map(Number);process.exit(major===24 && minor>=24 ? 0 : 1)'; then
    print_step "Установка Node.js 24 LTS..."
    curl -fsSL https://deb.nodesource.com/setup_24.x | bash - >/dev/null
    apt-get install -y -qq nodejs >/dev/null
fi
node -e 'const [major,minor]=process.versions.node.split(".").map(Number);process.exit(major===24 && minor>=24 ? 0 : 1)' \
    || die "Нужен Node.js 24 LTS начиная с 24.24.0"
if ! command_exists pnpm || [ "$(pnpm -v)" != "8.15.0" ]; then
    npm install -g pnpm@8.15.0 >/dev/null
fi
[ "$(pnpm -v)" = "8.15.0" ] || die "Нужен pnpm 8.15.0"
print_success "Node.js $(node -v), pnpm $(pnpm -v)"

python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
    || die "Нужен Python 3.11 или новее (рекомендуется 3.12), установлен $(python3 --version)"
print_success "$(python3 --version)"

if [ -d /run/systemd/system ]; then
    HAS_SYSTEMD=1
    systemctl enable --now redis-server >/dev/null 2>&1 || true
else
    HAS_SYSTEMD=0
    print_info "systemd не запущен (контейнер?) — сервисы будут созданы, но не запущены"
fi

# ==================== ШАГ 3: КОД ====================
print_header "Шаг 3: Загрузка MDHAPS"

mkdir -p "$INSTALL_DIR"
# An unpacked release contains the installer but no .git. A pipe or a standalone
# script still follows the Git installation path.
LOCAL_COPIER=""
if [ -n "${MDHAPS_SOURCE_DIR:-}" ]; then
    LOCAL_COPIER="$MDHAPS_SOURCE_DIR/deploy/installers/local_source.py"
elif [ -f "$INSTALL_DIR/backups/local-release.json" ] && [ ! -d "$INSTALL_DIR/.git" ]; then
    LOCAL_COPIER="$INSTALL_DIR/deploy/installers/local_source.py"
elif [ -f "${BASH_SOURCE[0]:-}" ]; then
    SCRIPT_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
    if [ ! -e "$SCRIPT_ROOT/.git" ] && [ -f "$SCRIPT_ROOT/package.json" ] &&
       [ -f "$SCRIPT_ROOT/deploy/installers/local_source.py" ] && [ ! -d "$INSTALL_DIR/.git" ]; then
        export MDHAPS_SOURCE_DIR="$SCRIPT_ROOT"
        LOCAL_COPIER="$SCRIPT_ROOT/deploy/installers/local_source.py"
    fi
fi
if [ -n "$LOCAL_COPIER" ]; then
    print_step "Копирование локальной версии..."
    python3 -I "$LOCAL_COPIER" "$INSTALL_DIR" --initial
elif [ -d "$INSTALL_DIR/.git" ]; then
    print_step "Обновление репозитория..."
    # репозиторий принадлежит $SERVICE_USER: без safe.directory git от root откажется работать
    git -c safe.directory="$INSTALL_DIR" -C "$INSTALL_DIR" pull --ff-only origin "$GITHUB_BRANCH"
elif [ -z "$(ls -A "$INSTALL_DIR")" ]; then
    print_step "Клонирование репозитория..."
    git clone --branch "$GITHUB_BRANCH" "https://github.com/$GITHUB_REPO.git" "$INSTALL_DIR"
else
    die "Папка $INSTALL_DIR не пуста и не является репозиторием MDHAPS. Укажите пустую папку."
fi
print_success "Код в $INSTALL_DIR"

API_DIR="$INSTALL_DIR/core/api"
mkdir -p "$INSTALL_DIR/content/uploads" "$INSTALL_DIR/config" "$INSTALL_DIR/data" "$INSTALL_DIR/plugins"

# ==================== ШАГ 4: API ====================
print_header "Шаг 4: API (Python)"

print_step "Виртуальное окружение и зависимости..."
python3 -m venv "$API_DIR/venv"
"$API_DIR/venv/bin/pip" install -q --upgrade pip
"$API_DIR/venv/bin/pip" install -q -r "$API_DIR/requirements.txt"
print_success "Зависимости API установлены"

if [ "$DB_TYPE" = "postgresql" ]; then
    # Пароль может содержать @, : и т.п. — кодируем для URL
    encode_field() {
        printf '%s' "$1" | "$API_DIR/venv/bin/python" -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.stdin.read(), safe=""))'
    }
    DATABASE_URL="postgresql+asyncpg://$(encode_field "$DB_USER"):$(encode_field "$DB_PASS")@$DB_HOST:$DB_PORT/$(encode_field "$DB_NAME")"
else
    DATABASE_URL="sqlite+aiosqlite:///$INSTALL_DIR/data/mdhaps.db"
fi

ENV_FILE="$API_DIR/.env"
REDIS_CONNECTION="${MDHAPS_REDIS_URL:-}"
if [ -z "$REDIS_CONNECTION" ] && [ -f "$ENV_FILE" ]; then
    REDIS_CONNECTION=$(grep '^REDIS_URL=' "$ENV_FILE" | cut -d= -f2- || true)
fi
REDIS_CONNECTION=${REDIS_CONNECTION:-redis://127.0.0.1:6379/0}
if [ -f "$ENV_FILE" ]; then
    # Повторная установка: сохраняем секреты, иначе все сессии и подписи станут недействительны
    SECRET_KEY=$(grep -E '^SECRET_KEY=' "$ENV_FILE" | cut -d= -f2- || true)
    JWT_SECRET_KEY=$(grep -E '^JWT_SECRET_KEY=' "$ENV_FILE" | cut -d= -f2- || true)
    REVALIDATE_SECRET=$(grep -E '^REVALIDATE_SECRET=' "$ENV_FILE" | cut -d= -f2- || true)
    PLUGIN_HOST_SECRET=$(grep -E '^PLUGIN_HOST_SECRET=' "$ENV_FILE" | cut -d= -f2- || true)
    MEILISEARCH_MASTER_KEY=$(grep -E '^MEILISEARCH_MASTER_KEY=' "$ENV_FILE" | cut -d= -f2- || true)
    PREV_SEARCH_URL=$(grep -E '^MEILISEARCH_URL=' "$ENV_FILE" | tail -1 | cut -d= -f2- || true)
    PREV_SEARCH_ENABLED=$(grep -E '^SEARCH_ENABLED=' "$ENV_FILE" | tail -1 | cut -d= -f2- || true)
    # подключение к ClickHouse (своему или внешнему) при переустановке сохраняется
    ANALYTICS_ENV=$(grep -E '^(CLICKHOUSE_[A-Z_]+|ANALYTICS_[A-Z_]+)=' "$ENV_FILE" || true)
    # трассировка OpenTelemetry — тоже
    OTEL_ENV=$(grep -E '^OTEL_[A-Z_]+=' "$ENV_FILE" || true)
    PREV_OPS=$(grep -E '^MDHAPS_(OFFSITE_DIR|BACKUP_KEY_FILE)=' "$ENV_FILE" || true)
    cp -p "$ENV_FILE" "$ENV_FILE.backup.$(date +%Y%m%d-%H%M%S)"
fi
SECRET_KEY=${SECRET_KEY:-$(openssl rand -hex 32)}
JWT_SECRET_KEY=${JWT_SECRET_KEY:-$(openssl rand -hex 32)}
REVALIDATE_SECRET=${REVALIDATE_SECRET:-$(openssl rand -hex 32)}
PLUGIN_HOST_SECRET=${PLUGIN_HOST_SECRET:-$(openssl rand -hex 32)}
if [ -n "${ANALYTICS_ENV:-}" ]; then
    ANALYTICS_ENV="# Аналитика посещений (ClickHouse)
$ANALYTICS_ENV"
else
    ANALYTICS_ENV="# Аналитика выключена. Включить: sudo bash $INSTALL_DIR/deploy/installers/setup-analytics.sh
CLICKHOUSE_HOST="
fi
if [ "$SEARCH" = "1" ]; then
    MEILISEARCH_MASTER_KEY=${MEILISEARCH_MASTER_KEY:-$(openssl rand -hex 32)}
    SEARCH_ENV="# Поиск: служба mdhaps-search (deploy/installers/setup-search.sh)
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:$PORT_SEARCH
MEILISEARCH_MASTER_KEY=$MEILISEARCH_MASTER_KEY"
elif [ -n "${PREV_SEARCH_URL:-}" ] && [[ "$PREV_SEARCH_URL" != http://127.0.0.1:* ]]; then
    # Пропуск локальной службы не меняет конфигурацию внешнего сервера.
    SEARCH_ENV="SEARCH_ENABLED=${PREV_SEARCH_ENABLED:-true}
MEILISEARCH_URL=$PREV_SEARCH_URL
MEILISEARCH_MASTER_KEY=${MEILISEARCH_MASTER_KEY:-}"
else
    SEARCH_ENV="# Поиск выключен (/api/search отвечает 503). Включить: sudo bash $INSTALL_DIR/deploy/installers/setup-search.sh
SEARCH_ENABLED=false
MEILISEARCH_URL=${PREV_SEARCH_URL:-http://127.0.0.1:$DEFAULT_PORT_SEARCH}
MEILISEARCH_MASTER_KEY=${MEILISEARCH_MASTER_KEY:-}"
fi

if [ "$THEME" = studio ]; then
    THEME_ENDPOINT="THEME_RUNTIME_URL=http://127.0.0.1:$PORT_THEME/api/theme-runtime"
else
    THEME_ENDPOINT="THEME_REVALIDATE_URL=http://127.0.0.1:$PORT_THEME/api/revalidate"
fi
install -m 600 /dev/null "$ENV_FILE"
cat > "$ENV_FILE" << EOF
# Создано установщиком MDHAPS $(date -Iseconds)
ENVIRONMENT=production
API_HOST=127.0.0.1
API_PORT=$PORT_API

SECRET_KEY=$SECRET_KEY
JWT_SECRET_KEY=$JWT_SECRET_KEY

DATABASE_URL=$DATABASE_URL
REDIS_URL=${REDIS_CONNECTION}
${PREV_OPS:-}
$SEARCH_ENV
$ANALYTICS_ENV

# Трассировка OpenTelemetry (OTLP/HTTP), выключена без адреса; см. core/api/.env.example
${OTEL_ENV:-# OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318}

CORS_ORIGINS=https://$DOMAIN
ADMIN_ORIGINS=https://$DOMAIN
ALLOWED_HOSTS=$DOMAIN,localhost,127.0.0.1

UPLOADS_DIR=$INSTALL_DIR/content/uploads
CONFIG_DIR=$INSTALL_DIR/config

MDHAPS_THEME=$THEME
$THEME_ENDPOINT
REVALIDATE_SECRET=$REVALIDATE_SECRET

# Плагины (Node.js) работают в сервисе mdhaps-plugins; сами плагины — в $INSTALL_DIR/plugins
PLUGIN_HOST_URL=http://127.0.0.1:$PORT_PLUGINS
PLUGIN_HOST_SECRET=$PLUGIN_HOST_SECRET
EOF
if [ -n "${MDHAPS_OFFSITE_DIR:-}" ] || [ -n "${MDHAPS_BACKUP_KEY_FILE:-}" ]; then
    sed -i -E '/^MDHAPS_(OFFSITE_DIR|BACKUP_KEY_FILE)=/d' "$ENV_FILE"
    printf 'MDHAPS_OFFSITE_DIR=%s\nMDHAPS_BACKUP_KEY_FILE=%s\n' "${MDHAPS_OFFSITE_DIR:-}" "${MDHAPS_BACKUP_KEY_FILE:-}" >> "$ENV_FILE"
fi
chmod 600 "$ENV_FILE"
print_success ".env создан: $ENV_FILE"

print_step "Создание таблиц и администратора..."
INIT_LOG="$INSTALL_DIR/init_db.log"
install -m 600 /dev/null "$INIT_LOG"
(cd "$API_DIR" && MDHAPS_SITE_NAME="$SITE_NAME" MDHAPS_ADMIN_EMAIL="$ADMIN_EMAIL" MDHAPS_ADMIN_PASSWORD="$ADMIN_PASS" \
    "$API_DIR/venv/bin/python" -I "$INSTALL_DIR/deploy/installers/local.py" --initialize-server \
    > "$INIT_LOG" 2>&1) || { tail -20 "$INIT_LOG"; die "Не удалось создать базу, лог: $INIT_LOG"; }
grep -E '✓|already exists' "$INIT_LOG" | sed 's/^ */  /' || true

print_success "База данных готова"

# ==================== ШАГ 5: ЗАВИСИМОСТИ NODE.JS ====================
print_header "Шаг 5: Зависимости Node.js"

cd "$INSTALL_DIR"
print_step "pnpm install..."
HUSKY=0 pnpm install --frozen-lockfile --reporter=silent

# Сервисы работают от $SERVICE_USER и пишут в uploads, config, data и кеш Next.js
chown -R "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR/config" "$INSTALL_DIR/content" "$INSTALL_DIR/data"
chown "$SERVICE_USER:$SERVICE_USER" "$ENV_FILE"
chmod 600 "$INIT_LOG"
mkdir -p "$INSTALL_DIR/backups" && chown -R root:root "$INSTALL_DIR/backups" && chmod 700 "$INSTALL_DIR/backups"
# База (SQLite) — только для API; плагины и другие пользователи её не читают
chmod 700 "$INSTALL_DIR/data"
id -u "$PLUGINS_USER" >/dev/null 2>&1 \
    || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$PLUGINS_USER"

# ==================== ШАГ 6: СЕРВИСЫ ====================
print_header "Шаг 6: Сервисы systemd"

# Next.js runs through node directly: "pnpm exec" as $SERVICE_USER would try to
# download the pnpm version pinned in package.json into a home it cannot write
NODE_BIN=$(command -v node)

cat > /etc/systemd/system/mdhaps-plugins.service << EOF
[Unit]
Description=MDHAPS plugin host
After=network.target

[Service]
User=$PLUGINS_USER
Group=$PLUGINS_USER
WorkingDirectory=$INSTALL_DIR/core/plugin-host
Environment=NODE_ENV=production
Environment=PLUGINS_DIR=$INSTALL_DIR/plugins
Environment=PLUGIN_HOST_PORT=$PORT_PLUGINS
Environment=PLUGIN_HOST_SECRET=$PLUGIN_HOST_SECRET
Environment=MDHAPS_API_URL=http://127.0.0.1:$PORT_API/api
ExecStart=$NODE_BIN dist/index.js
Restart=always
RestartSec=5
# Плагины читают только свой код; писать могут лишь во временный каталог
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
InaccessiblePaths=-$INSTALL_DIR/core/api -$INSTALL_DIR/.git -$INSTALL_DIR/data -$INSTALL_DIR/backups -$INSTALL_DIR/config -$INSTALL_DIR/content

[Install]
WantedBy=multi-user.target
EOF
chmod 600 /etc/systemd/system/mdhaps-plugins.service  # содержит PLUGIN_HOST_SECRET

cat > /etc/systemd/system/mdhaps-api.service << EOF
[Unit]
Description=MDHAPS API
After=network.target redis-server.service mdhaps-plugins.service
Wants=redis-server.service mdhaps-plugins.service

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$API_DIR
ExecStart=$API_DIR/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port $PORT_API --no-access-log --proxy-headers --forwarded-allow-ips 127.0.0.1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/mdhaps-admin.service << EOF
[Unit]
Description=MDHAPS Admin
After=network.target mdhaps-api.service

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$INSTALL_DIR/core/admin
Environment=NODE_ENV=production
# next start reads next.config.js again, so basePath must match the build
Environment=ADMIN_BASE_PATH=/admin
ExecStart=$NODE_BIN node_modules/next/dist/bin/next start -H 127.0.0.1 -p $PORT_ADMIN
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/mdhaps-theme.service << EOF
[Unit]
Description=MDHAPS Site
After=network.target mdhaps-api.service

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$INSTALL_DIR/themes/$THEME
Environment=NODE_ENV=production
Environment=MDHAPS_API_URL=http://127.0.0.1:$PORT_API/api
Environment=REVALIDATE_SECRET=$REVALIDATE_SECRET
ExecStart=$NODE_BIN node_modules/next/dist/bin/next start -H 127.0.0.1 -p $PORT_THEME
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
chmod 600 /etc/systemd/system/mdhaps-theme.service  # содержит REVALIDATE_SECRET

# Ежедневный бэкап базы, загрузок и настроек в $INSTALL_DIR/backups (хранятся 14 последних)
cat > /etc/systemd/system/mdhaps-backup.service << EOF
[Unit]
Description=MDHAPS backup

[Service]
Type=oneshot
WorkingDirectory=$API_DIR
ExecStart=$API_DIR/venv/bin/python scripts/backup.py create --keep 14
EOF

cat > /etc/systemd/system/mdhaps-backup.timer << EOF
[Unit]
Description=Daily MDHAPS backup

[Timer]
OnCalendar=*-*-* 03:30
RandomizedDelaySec=30m
Persistent=true

[Install]
WantedBy=timers.target
EOF

if [ "$ANALYTICS" = "1" ]; then
    print_step "Аналитика (ClickHouse)..."
    MDHAPS_INSTALL_DIR="$INSTALL_DIR" MDHAPS_PORT_ANALYTICS="$PORT_ANALYTICS" bash "$INSTALL_DIR/deploy/installers/setup-analytics.sh"
fi

if [ "$SEARCH" = "1" ]; then
    print_step "Поиск (Meilisearch)..."
    MDHAPS_INSTALL_DIR="$INSTALL_DIR" MDHAPS_PORT_SEARCH="$PORT_SEARCH" bash "$INSTALL_DIR/deploy/installers/setup-search.sh"
fi

# ==================== ШАГ 7: NGINX ====================
print_header "Шаг 7: Nginx"

PROXY_HEADERS='        access_log off;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";'

# Маршруты сайта: одинаковые для http и https
LOCATIONS="    # Медиафайлы до 10 МБ (лимит API)
    client_max_body_size 12m;

    # API и загруженные файлы: путь передаётся как есть (без \"/\" в конце proxy_pass)
    location /api/ {
        proxy_pass http://127.0.0.1:$PORT_API;
        proxy_set_header X-Forwarded-Proto \$scheme;
$PROXY_HEADERS
    }

    location /uploads/ {
        proxy_pass http://127.0.0.1:$PORT_API;
        proxy_set_header X-Forwarded-Proto \$scheme;
$PROXY_HEADERS
    }

    # Админка собрана с basePath=/admin
    location = /admin {
        proxy_pass http://127.0.0.1:$PORT_ADMIN;
        proxy_set_header X-Forwarded-Proto \$scheme;
$PROXY_HEADERS
    }

    location /admin/ {
        proxy_pass http://127.0.0.1:$PORT_ADMIN;
        proxy_set_header X-Forwarded-Proto \$scheme;
$PROXY_HEADERS
    }

    location / {
        proxy_pass http://127.0.0.1:$PORT_THEME;
        # Localized rewrites also use this loopback listener on rollback to Next 14.
        proxy_set_header X-Forwarded-Proto http;
$PROXY_HEADERS
    }"

# Проверочные файлы Let's Encrypt (получение и продление сертификата) отдаются по http отсюда
ACME_ROOT=/var/www/letsencrypt
CERT_DIR="/etc/letsencrypt/live/$DOMAIN"

# Конфиг nginx: с сертификатом — https и перенаправление с http, без него — только http
write_nginx() {
    local acme="    location /.well-known/acme-challenge/ { root $ACME_ROOT; }"
    if [ -f "$CERT_DIR/fullchain.pem" ]; then
        local ssl_options=""
        [ -f /etc/letsencrypt/options-ssl-nginx.conf ] && ssl_options="    include /etc/letsencrypt/options-ssl-nginx.conf;"
        cat > /etc/nginx/sites-available/mdhaps << NGINX
server {
    listen 80;
    server_name $DOMAIN;
$acme
    location / { return 301 https://\$host\$request_uri; }
}

server {
    listen 443 ssl;
    server_name $DOMAIN;

    ssl_certificate $CERT_DIR/fullchain.pem;
    ssl_certificate_key $CERT_DIR/privkey.pem;
$ssl_options
    # браузеры полгода открывают сайт только по https
    add_header Strict-Transport-Security "max-age=15552000" always;

$LOCATIONS
}
NGINX
    else
        cat > /etc/nginx/sites-available/mdhaps << NGINX
server {
    listen 80;
    server_name $DOMAIN;
$acme

$LOCATIONS
}
NGINX
    fi
}

reload_nginx() {
    nginx -t 2>&1 | tail -2 || die "Ошибка в конфигурации nginx"
    if [ "$HAS_SYSTEMD" = "1" ]; then
        systemctl enable nginx >/dev/null 2>&1
        systemctl reload nginx || systemctl restart nginx
    fi
}

mkdir -p "$ACME_ROOT"
write_nginx
ln -sf /etc/nginx/sites-available/mdhaps /etc/nginx/sites-enabled/mdhaps
rm -f /etc/nginx/sites-enabled/default
reload_nginx
print_success "Nginx настроен"

if [ "$HTTPS" = "1" ] && [ ! -f "$CERT_DIR/fullchain.pem" ]; then
    if [ "$HAS_SYSTEMD" = "1" ]; then
        print_step "Сертификат Let's Encrypt для $DOMAIN..."
        # webroot: проверочный файл отдаёт уже настроенный nginx; продлевает таймер certbot
        if certbot certonly --webroot -w "$ACME_ROOT" -d "$DOMAIN" --non-interactive --agree-tos \
               -m "$LE_EMAIL" --deploy-hook "systemctl reload nginx" > "$INSTALL_DIR/certbot.log" 2>&1; then
            write_nginx
            reload_nginx
            print_success "HTTPS включён, http перенаправляется на https"
        else
            tail -5 "$INSTALL_DIR/certbot.log" | sed 's/^/  /'
            print_error "Сертификат не получен (лог: $INSTALL_DIR/certbot.log). Сайт работает по http."
            print_info "Когда DNS домена будет указывать на сервер, запустите установщик ещё раз."
        fi
    else
        print_info "systemd не запущен: сертификат не запрашивается"
    fi
fi

# Next.js фиксирует NEXT_PUBLIC_* при сборке. Ждём результата certbot:
# при отказе в сертификате сайт и ссылки должны остаться на HTTP.
SCHEME=http
if [ -f "$CERT_DIR/fullchain.pem" ]; then SCHEME=https; fi
PUBLIC_URL="$SCHEME://$DOMAIN"
SETTINGS_FILE="$INSTALL_DIR/config/site-settings.json"
"$API_DIR/venv/bin/python" - "$SETTINGS_FILE" "$SITE_NAME" "$PUBLIC_URL" "$ADMIN_EMAIL" << 'EOF'
import json, sys
from pathlib import Path
path, name, url, email = sys.argv[1:]
settings = Path(path)
data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {
    "siteName": name, "adminEmail": email,
}
data["siteUrl"] = url
settings.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
EOF
chown "$SERVICE_USER:$SERVICE_USER" "$SETTINGS_FILE"

print_step "Сборка админки и сайта для $PUBLIC_URL (несколько минут)..."
install -m 600 /dev/null "$INSTALL_DIR/build.log"
ADMIN_BASE_PATH=/admin NEXT_PUBLIC_API_URL="" \
    NEXT_PUBLIC_SITE_URL="$PUBLIC_URL" NEXT_PUBLIC_ADMIN_URL="$PUBLIC_URL/admin" \
    MDHAPS_API_URL="http://127.0.0.1:$PORT_API/api" NEXT_TELEMETRY_DISABLED=1 \
    pnpm turbo run build --filter=@mdhaps/admin "--filter=@mdhaps/theme-$THEME" --filter=@mdhaps/plugin-host \
    > "$INSTALL_DIR/build.log" 2>&1 \
    || { tail -30 "$INSTALL_DIR/build.log"; die "Сборка не удалась, полный лог: $INSTALL_DIR/build.log"; }
chown -R "$SERVICE_USER:$SERVICE_USER" "$INSTALL_DIR/core/admin/.next" "$INSTALL_DIR/themes/$THEME/.next"
print_success "Сборка готова"
(cd "$API_DIR" && venv/bin/python scripts/backup.py create --label installation --keep 2)

if [ "$HAS_SYSTEMD" = "1" ]; then
    bash "$INSTALL_DIR/deploy/installers/next-service-status.sh" /etc/systemd/system
    systemctl daemon-reload
    systemctl enable mdhaps-plugins mdhaps-api mdhaps-admin mdhaps-theme >/dev/null 2>&1
    systemctl enable --now mdhaps-backup.timer >/dev/null 2>&1
    systemctl restart mdhaps-plugins mdhaps-api mdhaps-admin mdhaps-theme
    print_success "Сервисы запущены"
else
    print_info "Сервисы созданы в /etc/systemd/system/mdhaps-*.service"
fi

# ==================== ШАГ 8: ПРОВЕРКА ====================
if [ "$HAS_SYSTEMD" = "1" ]; then
    print_header "Шаг 8: Проверка"
    ok=true
    check() {
        local name=$1 url=$2 attempts=${3:-30} code="" i deadline=$((SECONDS + 180))
        for ((i = 1; i <= attempts && SECONDS < deadline; i++)); do
            # сайт — через nginx по имени домена, но на этом сервере (DNS может ещё не указывать сюда);
            code=$(curl -s --max-time 8 --noproxy '*' -o /dev/null -w '%{http_code}' \
                --resolve "$DOMAIN:80:127.0.0.1" --resolve "$DOMAIN:443:127.0.0.1" "$url" || true)
            [ "$code" = "200" ] && break
            if ((i < attempts && SECONDS < deadline)); then sleep 2; fi
        done
        if [ "$code" = "200" ]; then print_success "$name: $url"; else print_error "$name: $url отвечает $code"; ok=false; fi
    }
    # First imports can take over a minute on a cold two-core VM. Still require HTTP 200.
    check "API" "$SCHEME://$DOMAIN/api/health/ready" 90
    check "Контроль сессий" "$SCHEME://$DOMAIN/api/health/editorial"
    check "Сайт" "$SCHEME://$DOMAIN/"
    "$API_DIR/venv/bin/python" -I "$INSTALL_DIR/deploy/installers/verify_theme.py" "$THEME" "$PORT_THEME" "$PORT_API" || ok=false
    check "Админка" "$SCHEME://$DOMAIN/admin/login"
    check "Плагины" "http://127.0.0.1:$PORT_PLUGINS/health"
    if [ "$SEARCH" = "1" ]; then check "Поиск" "http://127.0.0.1:$PORT_SEARCH/health"; fi
    if [ "$ANALYTICS" = "1" ]; then check "Аналитика" "http://127.0.0.1:$PORT_ANALYTICS/ping"; fi
    if [ "$SCHEME" = https ]; then
        "$API_DIR/venv/bin/python" "$INSTALL_DIR/deploy/operations/monitor.py" public --url "https://$DOMAIN" || ok=false
    else
        print_info "Режим HTTP не допускается к публикации. Для входа требуется HTTPS."
    fi
    if [ "$ok" = false ]; then
        echo -e "  ${YELLOW}Логи: journalctl -u mdhaps-api -u mdhaps-admin -u mdhaps-theme -u mdhaps-plugins -u mdhaps-search -u mdhaps-analytics -n 50${NC}"
        die "Установка не прошла проверку готовности"
    fi
else
    print_info "Файлы установлены. Запустите сервисы вручную и проверьте $SCHEME://$DOMAIN/api/health/ready"
    exit 0
fi

# ==================== ГОТОВО ====================
print_header "Установка завершена"

echo -e "  ${WHITE}Сайт:${NC}     $SCHEME://$DOMAIN/"
echo -e "  ${WHITE}Админка:${NC}  $SCHEME://$DOMAIN/admin/  (вход: $ADMIN_EMAIL)"
echo -e "  ${WHITE}API:${NC}      $SCHEME://$DOMAIN/api/health"
echo ""
echo -e "  ${WHITE}Файлы:${NC}    $INSTALL_DIR  (настройки API: $ENV_FILE)"
echo -e "  ${WHITE}Сервисы:${NC}  systemctl status mdhaps-api mdhaps-admin mdhaps-theme mdhaps-plugins"
echo -e "  ${WHITE}Плагины:${NC}  папка и допуск версии в $INSTALL_DIR/plugins/approved.json → systemctl restart mdhaps-plugins → админка, Plugins"
if [ "$SEARCH" = "1" ]; then
    echo -e "  ${WHITE}Поиск:${NC}    $SCHEME://$DOMAIN/search (служба mdhaps-search)"
else
    echo -e "  ${WHITE}Поиск:${NC}    выключен; включить: sudo bash $INSTALL_DIR/deploy/installers/setup-search.sh"
fi
if [ "$ANALYTICS" = "1" ]; then
    echo -e "  ${WHITE}Аналитика:${NC} $SCHEME://$DOMAIN/admin/analytics (служба mdhaps-analytics)"
else
    echo -e "  ${WHITE}Аналитика:${NC} выключена; включить: sudo bash $INSTALL_DIR/deploy/installers/setup-analytics.sh"
fi
echo -e "  ${WHITE}Бэкапы:${NC}   $INSTALL_DIR/backups (каждую ночь; сейчас: systemctl start mdhaps-backup)"
echo -e "  ${WHITE}Обновление:${NC} sudo bash $INSTALL_DIR/deploy/installers/update.sh"
echo ""
if [ "$SCHEME" = "http" ]; then
    echo -e "  ${YELLOW}Дальше:${NC}"
    echo -e "    ${GRAY}1. Направьте DNS домена $DOMAIN на этот сервер${NC}"
    echo -e "    ${GRAY}2. HTTPS: запустите установщик ещё раз с MDHAPS_HTTPS=1 (данные и секреты сохранятся)${NC}"
fi
echo ""
