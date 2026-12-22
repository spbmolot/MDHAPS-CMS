#!/bin/bash
#
# MDHAPS CMS - аналитика посещений (ClickHouse) для установки на Linux
#
# Использование:
#   sudo bash /var/www/mdhaps/deploy/installers/setup-analytics.sh
#
# Ставит ClickHouse (служба mdhaps-analytics, только 127.0.0.1), создаёт для API
# пользователя с доступом лишь к базе mdhaps_analytics, прописывает подключение
# в core/api/.env. Повторный запуск безопасен: данные сохраняются, при смене
# версии ставится новая.
#
# ClickHouse нужно ~1 ГБ памяти; на сервере с 2 ГБ и меньше лучше обойтись без него
# или подключить внешний ClickHouse (CLICKHOUSE_* в core/api/.env).
# Данные аналитики в бэкапы (scripts/backup.py) не входят.
#
# Переменные: MDHAPS_INSTALL_DIR (по умолчанию — папка, где лежит этот скрипт),
#   MDHAPS_PORT_ANALYTICS (8123)
#

set -euo pipefail

CLICKHOUSE_VERSION="24.8.4.13"  # LTS
CLICKHOUSE_TAG="v$CLICKHOUSE_VERSION-lts"
ANALYTICS_USER="mdhaps-analytics"
DB_USER="mdhaps"
DATABASE="mdhaps_analytics"
BIN=/usr/local/bin/clickhouse
CONF_DIR=/etc/mdhaps-analytics
DATA_DIR=/var/lib/mdhaps-analytics
UNIT=/etc/systemd/system/mdhaps-analytics.service

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; GRAY='\033[0;37m'; NC='\033[0m'
print_step()    { echo -e "${YELLOW}► $1${NC}"; }
print_success() { echo -e "${GREEN}✓ $1${NC}"; }
print_error()   { echo -e "${RED}✗ $1${NC}" >&2; }
print_info()    { echo -e "${GRAY}  $1${NC}"; }
die()           { print_error "$1"; exit 1; }

[ "$EUID" -eq 0 ] || die "Нужны права root: sudo bash setup-analytics.sh"

INSTALL_DIR="${MDHAPS_INSTALL_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
API_DIR="$INSTALL_DIR/core/api"
ENV_FILE="$API_DIR/.env"
[ -f "$ENV_FILE" ] || die "В $INSTALL_DIR нет установленного MDHAPS (нет core/api/.env)"
HAS_SYSTEMD=0; [ -d /run/systemd/system ] && HAS_SYSTEMD=1

env_value() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }
# Порт: из прежней установки, иначе MDHAPS_PORT_ANALYTICS или 8123
PORT=$(grep -oE '<http_port>[0-9]+' "$CONF_DIR/config.xml" 2>/dev/null | grep -oE '[0-9]+' || true)
PORT=${PORT:-${MDHAPS_PORT_ANALYTICS:-8123}}

# ---------- Программа ----------
installed=""
[ -x "$BIN" ] && installed=$("$BIN" server --version 2>/dev/null | grep -oE '[0-9]+(\.[0-9]+){3}' | head -1 || true)
if [ "$installed" != "$CLICKHOUSE_VERSION" ]; then
    case "$(uname -m)" in
        x86_64|amd64) ARCH=amd64 ;;
        aarch64|arm64) ARCH=arm64 ;;
        *) die "ClickHouse: архитектура $(uname -m) не поддерживается" ;;
    esac
    print_step "Загрузка ClickHouse $CLICKHOUSE_VERSION (~140 МБ)..."
    TMP=$(mktemp -d)
    curl -fsSL --retry 3 -o "$TMP/ch.tgz" \
        "https://github.com/ClickHouse/ClickHouse/releases/download/$CLICKHOUSE_TAG/clickhouse-common-static-$CLICKHOUSE_VERSION-$ARCH.tgz" \
        || { rm -rf "$TMP"; die "Не удалось скачать ClickHouse"; }
    tar -xzf "$TMP/ch.tgz" -C "$TMP"
    NEW=$(find "$TMP" -path '*/usr/bin/clickhouse' -type f | head -1)
    [ -n "$NEW" ] && "$NEW" server --version >/dev/null 2>&1 || { rm -rf "$TMP"; die "Скачанный ClickHouse не запускается"; }
    if [ "$HAS_SYSTEMD" = "1" ]; then systemctl stop mdhaps-analytics 2>/dev/null || true; fi
    # данные новая версия читает сама
    install -m 755 "$NEW" "$BIN"
    rm -rf "$TMP"
fi
print_success "ClickHouse $CLICKHOUSE_VERSION"

id -u "$ANALYTICS_USER" >/dev/null 2>&1 \
    || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$ANALYTICS_USER"

# ---------- Пароль и адрес в .env ----------
PASSWORD=""
[ "$(env_value CLICKHOUSE_USER)" = "$DB_USER" ] && PASSWORD=$(env_value CLICKHOUSE_PASSWORD)
PASSWORD=${PASSWORD:-$(openssl rand -hex 24)}
PASSWORD_HASH=$(printf '%s' "$PASSWORD" | sha256sum | cut -d' ' -f1)

ENV_CHANGED=0
if [ "$(env_value CLICKHOUSE_HOST)" != "127.0.0.1" ] || [ "$(env_value CLICKHOUSE_PORT)" != "$PORT" ] \
   || [ "$(env_value CLICKHOUSE_USER)" != "$DB_USER" ] || [ "$(env_value CLICKHOUSE_PASSWORD)" != "$PASSWORD" ] \
   || [ "$(env_value CLICKHOUSE_DATABASE)" != "$DATABASE" ]; then
    ENV_CHANGED=1
    TMP_ENV=$(mktemp)
    grep -vE '^(CLICKHOUSE_HOST|CLICKHOUSE_PORT|CLICKHOUSE_USER|CLICKHOUSE_PASSWORD|CLICKHOUSE_DATABASE)=|^# Аналитика' "$ENV_FILE" > "$TMP_ENV" || true
    {
        echo "# Аналитика: служба mdhaps-analytics (deploy/installers/setup-analytics.sh)"
        echo "CLICKHOUSE_HOST=127.0.0.1"
        echo "CLICKHOUSE_PORT=$PORT"
        echo "CLICKHOUSE_USER=$DB_USER"
        echo "CLICKHOUSE_PASSWORD=$PASSWORD"
        echo "CLICKHOUSE_DATABASE=$DATABASE"
    } >> "$TMP_ENV"
    cat "$TMP_ENV" > "$ENV_FILE"  # на место, с прежними владельцем и правами
    rm -f "$TMP_ENV"
fi

# ---------- Настройки ClickHouse ----------
mkdir -p "$CONF_DIR"
cat > "$CONF_DIR/config.xml" << EOF
<!-- Создано setup-analytics.sh; перезаписывается при каждом запуске -->
<clickhouse>
    <logger><level>warning</level><console>1</console></logger>
    <listen_host>127.0.0.1</listen_host>
    <http_port>$PORT</http_port>
    <path>$DATA_DIR/</path>
    <tmp_path>$DATA_DIR/tmp/</tmp_path>
    <user_files_path>$DATA_DIR/user_files/</user_files_path>
    <format_schema_path>$DATA_DIR/format_schemas/</format_schema_path>
    <user_directories><users_xml><path>users.xml</path></users_xml></user_directories>
    <timezone>UTC</timezone>
    <!-- небольшой сервер: не больше половины памяти, скромные кеши -->
    <max_server_memory_usage_to_ram_ratio>0.5</max_server_memory_usage_to_ram_ratio>
    <mark_cache_size>268435456</mark_cache_size>
    <mlock_executable>false</mlock_executable>
</clickhouse>
EOF
# Единственный пользователь — для API, только своя база; пользователя default без пароля нет
cat > "$CONF_DIR/users.xml" << EOF
<!-- Создано setup-analytics.sh; перезаписывается при каждом запуске -->
<clickhouse>
    <profiles><default><max_memory_usage>1000000000</max_memory_usage></default></profiles>
    <quotas><default/></quotas>
    <users>
        <$DB_USER>
            <password_sha256_hex>$PASSWORD_HASH</password_sha256_hex>
            <networks><ip>127.0.0.1</ip><ip>::1</ip></networks>
            <profile>default</profile>
            <quota>default</quota>
            <grants><query>GRANT ALL ON $DATABASE.*</query></grants>
        </$DB_USER>
    </users>
</clickhouse>
EOF
chown -R "root:$ANALYTICS_USER" "$CONF_DIR"
chmod 750 "$CONF_DIR"
chmod 640 "$CONF_DIR"/*.xml

cat > "$UNIT" << EOF
[Unit]
Description=MDHAPS analytics (ClickHouse)
After=network.target

[Service]
User=$ANALYTICS_USER
Group=$ANALYTICS_USER
StateDirectory=mdhaps-analytics
StateDirectoryMode=0700
UMask=0077
WorkingDirectory=$DATA_DIR
ExecStart=$BIN server --config-file=$CONF_DIR/config.xml
Restart=always
RestartSec=5
LimitNOFILE=262144
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

# API стартует и без аналитики и подключится к ней сам, но лучше после неё
mkdir -p /etc/systemd/system/mdhaps-api.service.d
cat > /etc/systemd/system/mdhaps-api.service.d/analytics.conf << EOF
[Unit]
Wants=mdhaps-analytics.service
After=mdhaps-analytics.service
EOF

if [ "$HAS_SYSTEMD" != "1" ]; then
    print_info "systemd не запущен: служба mdhaps-analytics создана, но не запущена"
    exit 0
fi

systemctl daemon-reload
systemctl enable mdhaps-analytics >/dev/null 2>&1
systemctl restart mdhaps-analytics
URL="http://127.0.0.1:$PORT"
for _ in $(seq 1 60); do
    curl -sf "$URL/ping" >/dev/null && break
    sleep 1
done
curl -sf "$URL/ping" >/dev/null || die "ClickHouse не запустился: journalctl -u mdhaps-analytics -n 50"
# проверка входа тем же пользователем, что и у API
curl -sf -u "$DB_USER:$PASSWORD" --data-binary "SELECT 1" "$URL/" >/dev/null \
    || die "ClickHouse не принимает пользователя $DB_USER: journalctl -u mdhaps-analytics -n 50"
print_success "Служба mdhaps-analytics: $URL"

# работающий API прочитал .env при запуске: без перезапуска он не узнает о ClickHouse
if [ "$ENV_CHANGED" = "1" ]; then systemctl try-restart mdhaps-api; fi
