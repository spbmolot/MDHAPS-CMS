#!/bin/bash
#
# MDHAPS CMS - поиск (Meilisearch) для установки на Linux
#
# Использование:
#   sudo bash /var/www/mdhaps/deploy/installers/setup-search.sh
#
# Ставит Meilisearch (служба mdhaps-search, только 127.0.0.1), прописывает адрес
# и ключ в core/api/.env и заполняет индекс из базы. Повторный запуск безопасен.
# Вызывается из install.sh и update.sh; на установке без поиска его можно запустить
# отдельно, чтобы поиск включить.
#
# Индекс поиска строится из базы, поэтому в бэкапы он не входит: при смене версии
# Meilisearch старые данные удаляются и индекс заполняется заново.
#
# Переменные: MDHAPS_INSTALL_DIR (по умолчанию — папка, где лежит этот скрипт),
#   MDHAPS_PORT_SEARCH (7700)
#

set -euo pipefail

MEILISEARCH_VERSION="1.13.3"  # совместима с Python-клиентом из core/api/requirements.txt
SEARCH_USER="mdhaps-search"
SERVICE_USER="www-data"
BIN=/usr/local/bin/meilisearch
DATA_DIR=/var/lib/mdhaps-search
UNIT=/etc/systemd/system/mdhaps-search.service

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; GRAY='\033[0;37m'; NC='\033[0m'
print_step()    { echo -e "${YELLOW}► $1${NC}"; }
print_success() { echo -e "${GREEN}✓ $1${NC}"; }
print_error()   { echo -e "${RED}✗ $1${NC}" >&2; }
print_info()    { echo -e "${GRAY}  $1${NC}"; }
die()           { print_error "$1"; exit 1; }

[ "$EUID" -eq 0 ] || die "Нужны права root: sudo bash setup-search.sh"

INSTALL_DIR="${MDHAPS_INSTALL_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
API_DIR="$INSTALL_DIR/core/api"
ENV_FILE="$API_DIR/.env"
PYTHON="$API_DIR/venv/bin/python"
[ -f "$ENV_FILE" ] && [ -x "$PYTHON" ] || die "В $INSTALL_DIR нет установленного MDHAPS (нет core/api/.env или venv)"
HAS_SYSTEMD=0; [ -d /run/systemd/system ] && HAS_SYSTEMD=1

env_value() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }
# Порт: из прежней установки, иначе MDHAPS_PORT_SEARCH или 7700
PORT=$(grep -oE -- '--http-addr 127\.0\.0\.1:[0-9]+' "$UNIT" 2>/dev/null | cut -d: -f2 || true)
PORT=${PORT:-${MDHAPS_PORT_SEARCH:-7700}}

# ---------- Программа ----------
installed=""
[ -x "$BIN" ] && installed=$("$BIN" --version 2>/dev/null | awk '{print $2}')
if [ "$installed" != "$MEILISEARCH_VERSION" ]; then
    case "$(uname -m)" in
        x86_64|amd64) ARCH=amd64 ;;
        aarch64|arm64) ARCH=aarch64 ;;
        *) die "Meilisearch: архитектура $(uname -m) не поддерживается" ;;
    esac
    print_step "Загрузка Meilisearch $MEILISEARCH_VERSION..."
    TMP=$(mktemp)
    curl -fsSL --retry 3 -o "$TMP" \
        "https://github.com/meilisearch/meilisearch/releases/download/v$MEILISEARCH_VERSION/meilisearch-linux-$ARCH" \
        || { rm -f "$TMP"; die "Не удалось скачать Meilisearch"; }
    chmod 755 "$TMP"
    "$TMP" --version >/dev/null || { rm -f "$TMP"; die "Скачанный Meilisearch не запускается"; }
    if [ "$HAS_SYSTEMD" = "1" ]; then systemctl stop mdhaps-search 2>/dev/null || true; fi
    mv -f "$TMP" "$BIN"
    # База другой версии Meilisearch не откроется; индекс будет заполнен заново ниже
    if [ -n "$installed" ] && [ -d "$DATA_DIR" ]; then
        print_info "Версия изменилась ($installed → $MEILISEARCH_VERSION): индекс будет построен заново"
        find "$DATA_DIR" -mindepth 1 -delete
    fi
fi
print_success "Meilisearch $("$BIN" --version | awk '{print $2}')"

id -u "$SEARCH_USER" >/dev/null 2>&1 \
    || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$SEARCH_USER"

# ---------- Ключ и адрес в .env ----------
MASTER_KEY=$(env_value MEILISEARCH_MASTER_KEY)
MASTER_KEY=${MASTER_KEY:-$(openssl rand -hex 32)}
SEARCH_URL="http://127.0.0.1:$PORT"

ENV_CHANGED=0
if [ "$(env_value SEARCH_ENABLED)" != true ] || [ "$(env_value MEILISEARCH_URL)" != "$SEARCH_URL" ] || [ "$(env_value MEILISEARCH_MASTER_KEY)" != "$MASTER_KEY" ]; then
    ENV_CHANGED=1
    # прежние строки поиска (и комментарий к ним) заменяются новыми
    TMP_ENV=$(mktemp)
    grep -vE '^(SEARCH_ENABLED|MEILISEARCH_URL|MEILISEARCH_MASTER_KEY)=|^# Поиск' "$ENV_FILE" > "$TMP_ENV" || true
    {
        echo "# Поиск: служба mdhaps-search (deploy/installers/setup-search.sh)"
        echo "SEARCH_ENABLED=true"
        echo "MEILISEARCH_URL=$SEARCH_URL"
        echo "MEILISEARCH_MASTER_KEY=$MASTER_KEY"
    } >> "$TMP_ENV"
    cat "$TMP_ENV" > "$ENV_FILE"  # на место, с прежними владельцем и правами
    rm -f "$TMP_ENV"
fi

# ---------- Служба ----------
cat > "$UNIT" << EOF
[Unit]
Description=MDHAPS search (Meilisearch)
After=network.target

[Service]
User=$SEARCH_USER
Group=$SEARCH_USER
StateDirectory=mdhaps-search
# в индексе есть и черновики: читать его может только служба
StateDirectoryMode=0700
UMask=0077
WorkingDirectory=$DATA_DIR
Environment=MEILI_MASTER_KEY=$MASTER_KEY
ExecStart=$BIN --env production --http-addr 127.0.0.1:$PORT --db-path $DATA_DIR/data.ms --dump-dir $DATA_DIR/dumps --snapshot-dir $DATA_DIR/snapshots --no-analytics
Restart=always
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
chmod 600 "$UNIT"  # содержит MEILI_MASTER_KEY

# API стартует и без поиска и подключится к нему сам, но лучше после него
mkdir -p /etc/systemd/system/mdhaps-api.service.d
cat > /etc/systemd/system/mdhaps-api.service.d/search.conf << EOF
[Unit]
Wants=mdhaps-search.service
After=mdhaps-search.service
EOF

if [ "$HAS_SYSTEMD" != "1" ]; then
    print_info "systemd не запущен: служба mdhaps-search создана, но не запущена; индекс не заполнен"
    exit 0
fi

systemctl daemon-reload
systemctl enable mdhaps-search >/dev/null 2>&1
systemctl restart mdhaps-search
for _ in $(seq 1 30); do
    curl -sf "$SEARCH_URL/health" >/dev/null && break
    sleep 1
done
curl -sf "$SEARCH_URL/health" >/dev/null || die "Meilisearch не запустился: journalctl -u mdhaps-search -n 50"
print_success "Служба mdhaps-search: $SEARCH_URL"

# ---------- Индекс ----------
print_step "Заполнение индекса из базы..."
# от пользователя API: .env и база (SQLite) доступны только ему
OUT=$(cd "$API_DIR" && runuser -u "$SERVICE_USER" -- env PYTHONIOENCODING=utf-8 "$PYTHON" scripts/reindex_search.py 2>&1) \
    || { echo "$OUT" | tail -20 >&2; die "Не удалось заполнить индекс"; }
print_success "$(echo "$OUT" | grep -E '^Indexed' || echo "Индекс заполнен")"

# работающий API прочитал .env при запуске: без перезапуска он не узнает ключ
if [ "$ENV_CHANGED" = "1" ]; then systemctl try-restart mdhaps-api; fi
