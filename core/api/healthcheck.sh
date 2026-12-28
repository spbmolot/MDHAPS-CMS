#!/usr/bin/env bash
# Bash builtins keep the probe independent of Python imports during cold starts.
set -euo pipefail
port=${API_PORT:-8000}
[[ $port =~ ^[0-9]{1,5}$ ]] || exit 1
exec 3<>"/dev/tcp/127.0.0.1/$port"
printf 'GET /api/health/ready HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n' >&3
read -r -t 8 protocol status _ <&3
printf 'Readiness HTTP %s\n' "$status"
[[ $protocol == HTTP/* && $status == 200 ]]
