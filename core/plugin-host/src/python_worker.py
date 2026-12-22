"""Python plugin adapter. One process per discovery, hook or route."""

import asyncio
import inspect
import json
import os
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

# Only protocol messages go to stdout. A plugin's print must not corrupt them.
_output = sys.stdout
sys.stdout = open(os.devnull, "w", encoding="utf-8")


def send(**message):
    print(json.dumps(message, ensure_ascii=True, allow_nan=False), file=_output, flush=True)


def receive():
    return json.loads(sys.stdin.buffer.readline())


class Rejected(Exception):
    pass


def reject(message):
    raise Rejected(str(message))


class API:
    """Forward to the host's authenticated API client without exposing the token."""

    @staticmethod
    def fetch(path, *, method="GET", body=None, headers=None):
        send(kind="api", path=path, method=method, body=body, headers=headers or {})
        response = receive()
        if response.get("error"):
            raise RuntimeError("API request failed")
        return response


class Logger:
    @staticmethod
    def _write(level, message, meta=None):
        send(kind="log", level=level, message=str(message), meta=meta or {})

    def debug(self, message, meta=None):
        self._write("debug", message, meta)

    def info(self, message, meta=None):
        self._write("info", message, meta)

    def warn(self, message, meta=None):
        self._write("warn", message, meta)

    def error(self, message, meta=None):
        self._write("error", message, meta)


def main():
    entry = Path(sys.argv[1])
    sys.path.insert(0, str(entry.parent))
    request = receive()
    module = runpy.run_path(str(entry))
    hooks = module.get("hooks", {})
    routes = module.get("routes", [])
    if not isinstance(hooks, dict) or not all(callable(fn) for fn in hooks.values()):
        raise TypeError("invalid hooks")
    if not isinstance(routes, list) or not all(callable(r.get("handler")) for r in routes):
        raise TypeError("invalid routes")
    if request["action"] == "describe":
        return {
            "hooks": list(hooks),
            "routes": [{key: r[key] for key in ("method", "path", "auth")} for r in routes],
        }
    ctx = SimpleNamespace(**request["context"], api=API(), log=Logger(), reject=reject)
    if request["action"] == "hook":
        fn = hooks[request["name"]]
    else:
        route = routes[request["index"]]
        # Reject a changed route until a host restart revalidates its permissions.
        if any(route[k] != request["route"][k] for k in ("method", "path", "auth")):
            raise RuntimeError("route changed")
        fn = route["handler"]
    result = fn(request["payload"], ctx)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    return result


if __name__ == "__main__":
    try:
        send(kind="result", value=main())
    except Rejected as exc:
        send(kind="rejected", message=str(exc)[:1000])
    except Exception as exc:
        # A traceback can contain credentials or the content being edited.
        send(kind="failed", category=type(exc).__name__)
