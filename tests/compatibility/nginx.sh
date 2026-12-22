#!/usr/bin/env bash
# Usage: bash tests/compatibility/nginx.sh PREVIOUS CANDIDATE [profile.py options]
#        bash tests/compatibility/nginx.sh --check
set -euo pipefail
umask 077

here=$(cd -- "$(dirname -- "$0")" && pwd -P)
if [[ $# -eq 1 && $1 == --check ]]; then
    check_only=true
elif [[ $# -ge 2 ]]; then
    check_only=false
    previous=$(cd -- "$1" && pwd -P)
    candidate=$(cd -- "$2" && pwd -P)
    shift 2
else
    echo 'Expected PREVIOUS CANDIDATE [profile options] or --check' >&2
    exit 2
fi

temp_root=$(cd -- "${TMPDIR:-/tmp}" && pwd -P)
work=$(mktemp -d "$temp_root/mdhaps-nginx.XXXXXXXX")
proxy_pid=''
cleanup() {
    if [[ -n $proxy_pid ]]; then
        kill -QUIT "$proxy_pid" 2>/dev/null || true
        wait "$proxy_pid" || true
    fi
    if [[ $work == "$temp_root"/mdhaps-nginx.???????? && ! -L $work ]]; then
        rm -rf -- "$work"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
    -subj '/CN=127.0.0.1' -addext 'subjectAltName=IP:127.0.0.1' \
    -keyout "$work/key.pem" -out "$work/cert.pem" 2>"$work/openssl.log" || {
    cat "$work/openssl.log" >&2
    exit 1
}

# Expand only the installer's two literal templates. Never source the installer.
python3 - "$here/../../deploy/installers/install.sh" >"$work/nginx.conf" <<'PY'
import re
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
headers, = re.findall(r"^PROXY_HEADERS='([^']*)'$", source, re.M)
locations, = re.findall(r'^LOCATIONS="((?:[^"\\]|\\.)*)"$', source, re.M)
locations = re.sub(r'\\(["\\$])', r'\1', locations)
for key, value in {"PORT_API": "63611", "PORT_ADMIN": "63612", "PORT_THEME": "63613",
                   "PROXY_HEADERS": headers}.items():
    if "$" + key not in locations:
        raise SystemExit(f"Missing {key} in the installer template")
    locations = locations.replace("$" + key, value)
theme = re.search(r'location /\s*{([^}]+)}', locations)
if not theme or "proxy_set_header X-Forwarded-Proto http;" not in theme[1]:
    raise SystemExit("The rollback listener requires HTTP for theme rewrites")
print("""worker_processes 1;
pid nginx.pid;
error_log stderr error;
events { worker_connections 256; }
http {
    access_log off;
    client_body_temp_path body;
    proxy_temp_path proxy;
    fastcgi_temp_path fastcgi;
    uwsgi_temp_path uwsgi;
    scgi_temp_path scgi;
    server {
        listen 127.0.0.1:63610 ssl;
        server_name 127.0.0.1;
        ssl_certificate cert.pem;
        ssl_certificate_key key.pem;
""")
print(locations)
print("    }\n}")
PY

nginx_args=(-p "$work/" -e stderr -c nginx.conf)
nginx -t "${nginx_args[@]}"
if [[ $check_only == true ]]; then
    exit 0
fi

nginx "${nginx_args[@]}" -g 'daemon off;' &
proxy_pid=$!
# A TLS handshake checks readiness without hitting the still-stopped upstreams.
python3 - "$work/cert.pem" <<'PY'
import socket
import ssl
import sys
import time

tls = ssl.create_default_context(cafile=sys.argv[1])
deadline = time.monotonic() + 10
while True:
    try:
        with socket.create_connection(("127.0.0.1", 63610), timeout=2) as conn:
            with tls.wrap_socket(conn, server_hostname="127.0.0.1"):
                break
    except ConnectionRefusedError:
        if time.monotonic() >= deadline:
            raise
        time.sleep(0.1)
PY
python3 "$here/profile.py" "$previous" "$candidate" "$work/cert.pem" "$@"
