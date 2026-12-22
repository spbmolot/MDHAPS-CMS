"""HTTPS deployment probes and incident notifications. See docs/monitoring.md."""

import argparse
import json
import logging
import math
import os
import shutil
import ssl
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx


class Failure(Exception):
    """Safe to print. Never forward server bodies, raw exceptions or credentials."""


def required(config, key):
    name = "MDHAPS_MONITOR_" + key
    value = config.get(name)
    if not isinstance(value, str) or not value.strip():
        raise Failure(f"missing {name}")
    return value


def limit(config, key, default):
    name = "MDHAPS_MONITOR_" + key
    value = str(config.get(name, default))
    if not value.isdecimal() or not 0 < int(value) < 10**9:
        raise Failure(f"invalid {name}")
    return int(value)


def validate_url(url, allow_loopback, *, origin=False):
    target = urlsplit(url)
    local = allow_loopback and target.hostname in ("localhost", "127.0.0.1", "::1")
    if (
        target.scheme != "https" and not (local and target.scheme == "http")
    ) or not target.hostname:
        raise Failure("HTTPS required")
    if target.username is not None or target.fragment or "\\" in url:
        raise Failure("invalid URL")
    if origin and (target.path not in ("", "/") or target.query):
        raise Failure("expected a site origin")
    return url.rstrip("/") if origin else url


def expect(response, status=200):
    if response.status_code != status:
        raise Failure(
            f"{response.request.method} {response.url.path} expected {status}, received {response.status_code}"
        )
    return response


def probe(errors, name, fn):
    try:
        fn()
    except Failure as exc:
        errors[name] = str(exc)
    except (
        httpx.HTTPError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ) as exc:
        errors[name] = type(exc).__name__
    else:
        errors[name] = None


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("src"):
            self.urls[attrs["src"]] = "js"
        if tag == "link" and attrs.get("rel") == "stylesheet" and attrs.get("href"):
            self.urls[attrs["href"]] = "css"


def page(client, path, prefix):
    response = expect(client.get(path))
    if "text/html" not in response.headers.get("content-type", ""):
        raise Failure("HTML expected")
    assets = Assets()
    assets.feed(response.text)
    found = set()
    for src, kind in assets.urls.items():
        target = urlsplit(urljoin(str(response.url), src))
        if not target.path.startswith(prefix):
            continue
        if (target.scheme, target.netloc) != (
            response.url.scheme,
            response.url.netloc.decode(),
        ):
            raise Failure("unexpected asset origin")
        resource = expect(client.get(target.geturl()))
        mime = resource.headers.get("content-type", "").split(";")[0].strip().lower()
        allowed = (
            {"application/javascript", "text/javascript"}
            if kind == "js"
            else {"text/css"}
        )
        if not resource.content or mime not in allowed:
            raise Failure(f"invalid {kind} asset")
        found.add(kind)
    if "js" not in found:
        raise Failure(f"missing scripts under {prefix}")


def admin(client):
    response = client.get("/admin")
    if response.is_redirect:
        location = urlsplit(urljoin(str(response.url), response.headers["location"]))
        if (location.scheme, location.netloc) != (
            response.url.scheme,
            response.url.netloc.decode(),
        ) or not location.path.startswith("/admin/"):
            raise Failure("unexpected /admin redirect")
    else:
        expect(response)
    page(client, "/admin/login", "/admin/_next/static/")


def readiness(client, endpoint, services):
    result = expect(client.get("/api/health/" + endpoint)).json()
    if result["status"] != "ready" or not all(
        result["checks"][k] is True for k in services
    ):
        raise Failure("dependencies unavailable")


def public(client):
    errors = {}
    probe(errors, "site", lambda: page(client, "/", "/_next/static/"))
    probe(errors, "admin", lambda: admin(client))
    probe(errors, "api", lambda: readiness(client, "ready", ("database",)))
    probe(
        errors,
        "editorial",
        lambda: readiness(client, "editorial", ("database", "sessions")),
    )
    return errors


def operations(client, config, errors):
    key = required(config, "API_KEY")
    summary = expect(
        client.get("/api/health/operations", headers={"X-API-Key": key})
    ).json()
    # Older servers have no switch. Only explicit opt-out suppresses alerts.
    search = summary.get("search_enabled") is not False
    errors["redis"] = None if summary["redis"] is True else "unavailable"
    errors["meilisearch"] = None if not search or summary["meilisearch"] is True else "unavailable"
    lag = summary["scheduler_lag_seconds"]
    maximum = limit(config, "SCHEDULER_LAG", 120)
    errors["scheduler"] = f"lag={lag}s" if lag >= maximum else None
    count = limit(config, "QUEUE_LIMIT", 100)
    age = limit(config, "QUEUE_AGE", 300)
    for channel in ("search", "theme"):
        job = summary["jobs"][channel]
        if (channel == "search" and not search) or job.get("enabled") is False:
            errors[channel] = None
            continue
        pending, oldest = job["pending"], job["oldest_seconds"]
        errors[channel] = (
            f"pending={pending}, oldest={oldest}s"
            if pending >= count or oldest >= age
            else None
        )
    hooks = summary["webhooks"]
    backlog = hooks["pending"] + hooks["retrying"]
    # A historical delivery remains failed forever, even after the receiver recovers.
    failed = summary["webhook_failures_1h"]
    errors["webhooks"] = (
        f"backlog={backlog}, failures_1h={failed}"
        if failed > 0 or backlog >= limit(config, "WEBHOOK_LIMIT", 100)
        else None
    )


def disk(config):
    space = shutil.disk_usage(required(config, "DISK"))
    available = space.free * 100 / space.total
    if available < limit(config, "DISK_MIN_PERCENT", 10):
        raise Failure(f"free={available:.2f}%")


def backup(config):
    path = Path(required(config, "BACKUP_MARKER"))
    marker = json.loads(path.read_text(encoding="utf-8-sig"))
    completed = datetime.fromisoformat(marker["completed_at"])
    age = (datetime.now(UTC) - completed).total_seconds() / 3600
    if age < 0 or age >= limit(config, "BACKUP_MAX_HOURS", 30):
        raise Failure(f"offsite backup age={age:.2f}h")


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    tmp.replace(path)


def notify(client, config, url, endpoint, errors, *, test):
    owner = required(config, "OWNER")
    if test:
        active = {}
        changes = [("test", "delivery test"), ("test", None)]
    else:
        path = Path(required(config, "STATE"))
        active = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not isinstance(active, dict):
            raise Failure("invalid monitor state")
        changes = list(errors.items())
    failed = []
    for name, issue in changes:
        if (name in active) == bool(issue):
            continue
        event = {
            "site": url,
            "owner": owner,
            "check": name,
            "status": "firing" if issue else "resolved",
            "detail": issue,
            "runbook": "docs/monitoring.md#" + name,
            "timestamp": datetime.now(UTC).isoformat(),
            "test": test,
        }
        try:
            response = client.post(endpoint, json=event)
            if not response.is_success:
                raise Failure("webhook rejected")
        except (httpx.HTTPError, Failure):
            failed.append(name)
            continue
        if issue:
            active[name] = event["timestamp"]
        else:
            del active[name]
        if not test:
            save_state(path, active)
    if failed:
        raise Failure("alert delivery failed for " + ", ".join(failed))


def publication(reader, writer, config):
    token = "monitor" + uuid.uuid4().hex[:20]
    slug = "probe-" + token
    path = "/api/content/post/" + slug
    entry = {
        "slug": slug,
        "status": "published",
        "fields": {"title": token, "body": "<p>Acceptance check</p>"},
    }
    timeout = limit(config, "SEARCH_TIMEOUT", 30)
    created = False
    try:
        expect(writer.post("/api/content/post", json=entry), 201)
        created = True
        if expect(reader.get(path)).json()["fields"]["title"] != token:
            raise Failure("public API did not publish the probe")
        if token not in expect(reader.get("/blog/" + slug)).text:
            raise Failure("theme did not render the probe")
        if expect(reader.get("/api/health/ready")).json().get("search_enabled") is False:
            return
        deadline = time.monotonic() + timeout
        while True:
            hits = expect(
                reader.get("/api/search", params={"q": token, "content_type": "post"})
            ).json()["hits"]
            if any(hit["slug"] == slug for hit in hits):
                break
            if time.monotonic() >= deadline:
                raise Failure(f"search timeout after {timeout}s")
            time.sleep(1)
    finally:
        try:
            # If a response was lost, delete only a matching, freshly generated probe.
            if not created:
                current = reader.get(path)
                if current.status_code != 404:
                    created = expect(current).json()["fields"]["title"] == token
            if created:
                expect(writer.delete(path), 204)
                expect(reader.get(path), 404)
        except (Failure, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise Failure(f"verify cleanup of {slug}") from exc


def accept(reader, writer, config):
    credentials = {
        "email": required(config, "EMAIL"),
        "password": required(config, "PASSWORD"),
    }
    writer.headers.update(
        {"Origin": str(writer.base_url).rstrip("/"), "X-MDHAPS-Session": "1"}
    )
    expect(writer.post("/api/auth/session/login", json=credentials))
    try:
        for stage in ("login", "refresh"):
            if stage == "refresh":
                expect(writer.post("/api/auth/session/refresh"))
            user = expect(writer.get("/api/auth/me")).json()
            if user["email"].casefold() != credentials["email"].casefold():
                raise Failure(f"unexpected identity after {stage}")
        if not {"content:publish", "content:delete"} <= set(user["permissions"]):
            raise Failure(
                "acceptance requires both publication and cleanup permissions"
            )
        publication(reader, writer, config)
    finally:
        expect(writer.post("/api/auth/session/logout"))


def peak(client, args):
    if not (
        1 <= args.rps <= 100
        and 1 <= args.concurrency <= 20
        and 1 <= args.seconds <= 120
        and args.p95_ms > 0
    ):
        raise Failure(
            "peak requires 1..100 rps, 1..20 workers, 1..120 seconds and positive p95-ms"
        )
    paths = ("/", "/admin/login", "/api/content/post?limit=1", "/api/health/live")

    def sample(path):
        start = time.perf_counter()
        try:
            response = client.get(path)
            ok = response.status_code == 200 and bool(response.content)
        except httpx.HTTPError:
            ok = False
        return (time.perf_counter() - start) * 1000, ok

    tasks = []
    target = args.rps * args.seconds
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as workers:
        pending = set()
        for i in range(target):
            due = start + i / args.rps
            time.sleep(max(0, due - time.perf_counter()))
            pending = {future for future in pending if not future.done()}
            # Count missed slots. Never send an unbounded catch-up burst.
            if (
                len(pending) == args.concurrency
                or time.perf_counter() - due > 1 / args.rps
            ):
                continue
            task = workers.submit(sample, paths[i % len(paths)])
            pending.add(task)
            tasks.append(task)
    elapsed = max(time.perf_counter() - start, args.seconds)
    samples = sorted(future.result() for future in tasks)
    failures = sum(not ok for _, ok in samples)
    missed = target - len(samples)
    stats = {
        "target_rps": args.rps,
        "actual_rps": round(len(samples) / elapsed, 2),
        "seconds": round(elapsed, 2),
        "concurrency": args.concurrency,
        "requests": len(samples),
        "missed": missed,
        "failed": failures,
        "limit_p95_ms": args.p95_ms,
    }
    for p in (50, 95, 99):
        stats[f"p{p}_ms"] = (
            round(samples[math.ceil(p / 100 * len(samples)) - 1][0], 2)
            if samples
            else None
        )
    return not failures and not missed and stats["p95_ms"] <= args.p95_ms, stats


def run(args, config):
    site = validate_url(
        args.url or required(config, "URL"), args.allow_loopback_http, origin=True
    )
    ca_file = args.ca_file or config.get("MDHAPS_MONITOR_CA_FILE")
    tls = ssl.create_default_context(cafile=ca_file or None)

    def connect():
        return httpx.Client(
            base_url=site,
            timeout=10,
            verify=tls,
            trust_env=False,
            follow_redirects=False,
            headers={"User-Agent": "MDHAPS-monitor/1", "Accept-Language": "en"},
        )

    errors = {}
    if args.mode != "test-alert":
        with connect() as reader:
            # Follow a fixed default locale, independent of the monitor's geo-IP.
            reader.cookies.set("locale_choice", "en")
            if args.mode == "peak":
                return peak(reader, args)
            errors = public(reader)
            if args.mode == "accept" and not any(errors.values()):
                with connect() as writer:
                    probe(errors, "accept", lambda: accept(reader, writer, config))
            if args.mode == "check":
                probe(errors, "operations", lambda: operations(reader, config, errors))
                probe(errors, "disk", lambda: disk(config))
                probe(errors, "backup", lambda: backup(config))
    if args.mode in ("check", "test-alert"):
        target = validate_url(required(config, "ALERT_URL"), args.allow_loopback_http)
        with connect() as alerts:
            probe(
                errors,
                "alerts",
                lambda: notify(
                    alerts, config, site, target, errors, test=args.mode == "test-alert"
                ),
            )
    return not any(errors.values()), {"checks": errors}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("public", "accept", "check", "test-alert", "peak")
    )
    parser.add_argument("--url", help="HTTPS origin, e.g. https://cms.example.com")
    parser.add_argument(
        "--config", default=os.getenv("MDHAPS_MONITOR_CONFIG"), help="JSON settings"
    )
    parser.add_argument(
        "--config-only", action="store_true", help="ignore environment overrides"
    )
    parser.add_argument("--ca-file", help="PEM trust store")
    parser.add_argument(
        "--allow-loopback-http", action="store_true", help="development only"
    )
    parser.add_argument("--rps", type=int, default=5)
    parser.add_argument("--seconds", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--p95-ms", type=int, default=1000)
    args = parser.parse_args(argv)
    # The httpx INFO log includes the complete (potentially secret) alert URL.
    http_log = logging.getLogger("httpx")
    previous_level = http_log.level
    http_log.setLevel(logging.WARNING)
    try:
        config = (
            json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
            if args.config
            else {}
        )
        if not isinstance(config, dict):
            raise Failure("expected a JSON object")
        if args.config_only:
            if not args.config:
                raise Failure("missing --config")
        else:
            config.update(
                {k: v for k, v in os.environ.items() if k.startswith("MDHAPS_MONITOR_")}
            )
        ok, report = run(args, config)
    except (Failure, OSError, ValueError, KeyError, TypeError, httpx.HTTPError) as exc:
        ok, report = (
            False,
            {"error": str(exc) if isinstance(exc, Failure) else type(exc).__name__},
        )
    finally:
        http_log.setLevel(previous_level)
    print(json.dumps({"status": "ok" if ok else "failed", **report}, ensure_ascii=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
