"""Open-loop RU/EN readers and concurrent browser sessions on a disposable local stack."""

import argparse
import asyncio
import html
import json
import math
import os
import random
import re
import secrets
from collections import Counter, defaultdict
from contextlib import AsyncExitStack, contextmanager
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

Locale = Literal["en", "ru"]
Route = Literal["home", "blog", "article", "page", "content", "search", "media"]
Weights = Annotated[dict[str, PositiveInt], Field(min_length=1, max_length=100)]
DEFAULT_PROFILE = Path(__file__).with_name("profile.json")


class Phase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")
    rps: int = Field(ge=1, le=1000)
    seconds: int = Field(ge=1, le=86400)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    seed: int
    concurrency: int = Field(ge=1, le=512)
    timeout_seconds: float = Field(gt=0, le=120)
    editors: int = Field(ge=1, le=50)
    edit_interval_seconds: float = Field(ge=0.1, le=3600)
    articles: list[PositiveInt] = Field(min_length=1, max_length=100)
    routes: dict[Route, PositiveInt] = Field(min_length=1)
    locales: dict[Locale, PositiveInt] = Field(min_length=1)
    queries: dict[Locale, Weights]
    media_kib: Weights
    phases: list[Phase] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_workload(self):
        names = [p.name for p in self.phases]
        if len(set(names)) < len(names) or "seed" in names:
            raise ValueError("Duplicate phase or reserved phase name")
        if set(self.queries) != {"en", "ru"} or any(
            not q.strip() or len(q) > 80
            for terms in self.queries.values()
            for q in terms
        ):
            raise ValueError("Provide short synthetic RU and EN queries")
        if any(
            not re.fullmatch(r"[1-9][0-9]{0,3}", k) or int(k) > 8192
            for k in self.media_kib
        ):
            raise ValueError("Expected PNG sizes in KiB from 1 to 8192")
        return self


def load_profile(profile=None):
    data = json.loads(DEFAULT_PROFILE.read_text(encoding="utf-8"))
    if isinstance(profile, (Path, str)):
        profile = json.loads(Path(profile).read_text(encoding="utf-8"))
    return Profile.model_validate(data if profile is None else data | profile)


def local_origin(origin):
    if (
        not re.fullmatch(r"http://127\.0\.0\.1:[1-9]\d{3,4}", origin)
        or urlsplit(origin).port < 1024
    ):
        raise ValueError("Use a disposable local origin http://127.0.0.1:PORT")
    return origin


@dataclass
class Metrics:
    # Round up to one millisecond. A soak test must not retain each response.
    latencies: Counter = field(default_factory=Counter)
    failures: Counter = field(default_factory=Counter)
    missed: int = 0

    def merge(self, other):
        self.latencies.update(other.latencies)
        self.failures.update(other.failures)
        self.missed += other.missed

    def report(self):
        requests = self.latencies.total()
        result = {
            "requests": requests,
            "missed": self.missed,
            "errors": self.failures.total(),
            "error_types": dict(self.failures),
        }
        for p in (50, 95, 99):
            rank = math.ceil(requests * p / 100)
            value = None
            for ms, count in sorted(self.latencies.items()):
                rank -= count
                if rank <= 0:
                    value = ms
                    break
            result[f"p{p}_ms"] = value
        return result


class InvalidResponse(Exception):
    """Categorize failed invariants without storing payloads or credentials."""


def require(condition):
    if not condition:
        raise InvalidResponse


async def measure(metrics, due, operation, timeout):
    try:
        async with asyncio.timeout(timeout):
            return await operation()
    except httpx.HTTPStatusError as exc:
        metrics.failures[str(exc.response.status_code)] += 1
    except (httpx.HTTPError, TimeoutError) as exc:
        metrics.failures[type(exc).__name__] += 1
    except (InvalidResponse, ValueError, KeyError, TypeError, AttributeError):
        metrics.failures["invalid_response"] += 1
    finally:
        metrics.latencies[math.ceil((perf_counter() - due) * 1000)] += 1


def client(origin, profile, **kwargs):
    return httpx.AsyncClient(
        base_url=origin,
        timeout=profile.timeout_seconds,
        trust_env=False,
        limits=httpx.Limits(max_connections=profile.concurrency),
        **kwargs,
    )


async def post(client, path, **kwargs):
    return (await client.post(path, **kwargs)).raise_for_status().json()


def png(size, rng):
    side = math.isqrt(int(size) * 1024 // 3)
    image = Image.frombytes("RGB", (side, side), rng.randbytes(side * side * 3))
    data = BytesIO()
    image.save(data, "PNG", compress_level=0)
    return data.getvalue()


def title(slug, locale):
    return ("Материал " if locale == "ru" else "Article ") + slug


async def seed(admin, profile, editors):
    prefix = "load" + secrets.token_hex(6)
    posts = [f"{prefix}-{i}" for i in range(len(profile.articles))]
    page = prefix + "-page"
    locales = (await admin.get("/api/i18n/locales")).raise_for_status().json()
    if not any(item["is_default"] and item["code"] == "en" for item in locales):
        raise ValueError("A fresh stack with English as default is required")
    if not any(item["code"] == "ru" for item in locales):
        await post(
            admin,
            "/api/i18n/locales",
            json={
                "code": "ru",
                "name": "Russian",
                "native_name": "Русский",
            },
        )

    for slug in [*posts, page]:
        kind = "page" if slug == page else "post"
        for locale in ("en", "ru"):
            terms = html.escape(" ".join(profile.queries[locale]))
            data = {
                "status": "published",
                "fields": {
                    "title": title(slug, locale),
                    "body": f"<p>{terms}</p>" * 8,
                },
            }
            if locale == "en":
                await post(admin, f"/api/content/{kind}", json={**data, "slug": slug})
            else:
                await post(
                    admin,
                    f"/api/i18n/content/{kind}/{slug}/translations",
                    json={**data, "locale_code": locale},
                )

    images = {}
    rng = random.Random(profile.seed)
    for size in profile.media_kib:
        image = png(size, rng)
        file = (f"{prefix}-{size}.png", image, "image/png")
        result = await post(admin, "/api/media/upload", files={"file": file})
        require(result["url"].startswith("/uploads/") and result["size"] == len(image))
        images[size] = (result["url"], len(image))

    roles = (await admin.get("/api/admin/roles")).raise_for_status().json()
    role = next(role for role in roles["items"] if role["name"] == "editor")
    for i, editor in enumerate(editors):
        editor.slug = f"{prefix}-draft-{i}"
        auth = {
            "email": f"{editor.slug}@example.com",
            "password": secrets.token_urlsafe(24),
        }
        await post(
            admin,
            "/api/admin/users",
            json={**auth, "role_id": role["id"], "username": editor.slug},
        )
        await post(editor.session, "/api/auth/session/login", json=auth)
        await post(
            editor.session,
            "/api/content/post",
            json={
                "slug": editor.slug,
                "status": "draft",
                "fields": {"title": editor.slug, "body": "<p>Initial</p>"},
            },
        )

    return {
        "posts": posts,
        "page": page,
        "drafts": [e.slug for e in editors],
        "media_bytes": {size: length for size, (_, length) in images.items()},
    }, images


async def wait_for_index(reader, posts):
    marker = posts[0].split("-")[0]
    async with asyncio.timeout(90):
        for locale in ("ru", "en"):
            params = {
                "q": marker,
                "locale": locale,
                "content_type": "post",
                "limit": 100,
            }
            while True:
                response = await reader.get("/api/search", params=params)
                if response.status_code == 200:
                    visible = {hit["slug"] for hit in response.json()["hits"]}
                    if visible.issuperset(posts):
                        break
                elif response.status_code != 503:
                    response.raise_for_status()
                await asyncio.sleep(0.5)


@dataclass
class Editor:
    session: httpx.AsyncClient
    slug: str = ""
    last_title: str | None = None

    async def request(self, **kwargs):
        method = "POST" if kwargs else "GET"
        path = f"/api/editorial/post/{self.slug}"
        result = await self.session.request(method, path, **kwargs)
        if result.status_code == 401:
            await post(self.session, "/api/auth/session/refresh")
            result = await self.session.request(method, path, **kwargs)
        return result.raise_for_status().json()

    async def read(self):
        current = await self.request()
        if self.last_title:
            require(current["revision"]["fields"]["title"] == self.last_title)
        latest = current["latest"]
        return {
            "base_version": current["base_version"],
            "expected_id": latest["id"] if latest else None,
            "expected_lock": latest["lock"] if latest else None,
        }

    async def save(self, current, name):
        fields = {"title": name, "body": f"<p>{name}</p>"}
        result = await self.request(
            json={**current, "action": "save", "fields": fields}
        )
        require(result["state"] == "editing")
        self.last_title = name

    async def run(self, phase, start, profile, groups):
        interval = profile.edit_interval_seconds
        reads, writes = groups["editor.open"], groups["editor.save"]
        for i in range(math.ceil(phase.seconds / interval)):
            due = start + i * interval
            await asyncio.sleep(max(0, due - perf_counter()))
            if perf_counter() >= min(start + phase.seconds, due + interval):
                reads.missed += 1
                writes.missed += 1
                continue
            current = await measure(reads, due, self.read, profile.timeout_seconds)
            if current is None:
                writes.missed += 1
                continue
            name = f"{self.slug}-{phase.name}-{i}"
            await measure(
                writes,
                perf_counter(),
                lambda: self.save(current, name),
                profile.timeout_seconds,
            )
        await measure(
            groups["editor.verify"], perf_counter(), self.read, profile.timeout_seconds
        )


def choose(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


@dataclass
class Readers:
    session: httpx.AsyncClient
    site: str
    profile: Profile
    content: dict
    images: dict
    rng: random.Random

    def plan(self):
        route = choose(self.rng, self.profile.routes)
        if route == "media":
            size = choose(self.rng, self.profile.media_kib)
            path, length = self.images[size]
            return f"media.{size}KiB", lambda: self.media(path, length)

        locale = choose(self.rng, self.profile.locales)
        group = f"{route}.{locale}"
        if route == "search":
            term = choose(self.rng, self.profile.queries[locale])
            return group, lambda: self.search(locale, term)
        if route == "content":
            return group, lambda: self.content_list(locale)

        path = "/ru" if locale == "ru" else ""
        expected = ""
        if route in ("blog", "article"):
            path += "/blog"
        if route in ("article", "page"):
            slug = (
                self.content["page"]
                if route == "page"
                else self.rng.choices(
                    self.content["posts"], weights=self.profile.articles
                )[0]
            )
            path += "/" + slug
            expected = title(slug, locale)
        return group, lambda: self.html(path or "/", locale, expected)

    async def html(self, path, locale, expected):
        response = (
            await self.session.get(
                self.site + path,
                headers={
                    "Accept-Language": locale,
                    "Cookie": f"locale_choice={locale}",
                },
            )
        ).raise_for_status()
        require("<html" in response.text and expected in response.text)

    async def media(self, path, length):
        response = (await self.session.get(path)).raise_for_status()
        require(
            len(response.content) == length and response.content.startswith(b"\x89PNG")
        )

    async def content_list(self, locale):
        response = await self.session.get(
            "/api/content/post", params={"locale": locale}
        )
        items = response.raise_for_status().json()["items"]
        require(items and all(item["status"] == "published" for item in items))

    async def search(self, locale, term):
        params = {"q": term, "locale": locale, "content_type": "post"}
        response = await self.session.get("/api/search", params=params)
        hits = response.raise_for_status().json()["hits"]
        require(any(hit["slug"] in self.content["posts"] for hit in hits))

    async def run(self, phase, start, groups):
        pending = set()
        async with asyncio.TaskGroup() as tasks:
            for i in range(phase.rps * phase.seconds):
                due = start + i / phase.rps
                await asyncio.sleep(max(0, due - perf_counter()))
                name, operation = self.plan()
                metrics = groups[name]
                # Never replay delayed slots in a burst or hide a saturated generator.
                if (
                    len(pending) >= self.profile.concurrency
                    or perf_counter() - due >= 1 / phase.rps
                ):
                    metrics.missed += 1
                    continue
                task = tasks.create_task(
                    measure(metrics, due, operation, self.profile.timeout_seconds)
                )
                pending.add(task)
                task.add_done_callback(pending.discard)


async def run_phase(phase, readers, editors):
    groups = defaultdict(Metrics)
    start = perf_counter()
    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(readers.run(phase, start, groups))
        for editor in editors:
            tasks.create_task(editor.run(phase, start, readers.profile, groups))
        await asyncio.sleep(phase.seconds)
    elapsed = perf_counter() - start
    public, editorial = Metrics(), Metrics()
    for name, metrics in groups.items():
        if name.startswith("editor."):
            editorial.merge(metrics)
        else:
            public.merge(metrics)
    return {
        "name": phase.name,
        "seconds": phase.seconds,
        "elapsed_seconds": round(elapsed, 3),
        "target_rps": phase.rps,
        "measured_rps": round(public.latencies.total() / elapsed, 3),
        "readers": public.report(),
        "editors": editorial.report(),
        "groups": {name: metrics.report() for name, metrics in sorted(groups.items())},
        "ok": not (
            public.failures or editorial.failures or public.missed or editorial.missed
        ),
    }


@contextmanager
def notify(on_phase, name):
    if on_phase:
        on_phase(name, True)
    try:
        yield
    finally:
        if on_phase:
            on_phase(name, False)


async def run_workload(*, api, site, email, password, profile=None, on_phase=None):
    """Create content on an isolated instance. The owner disposes of the full stack."""
    api, site = local_origin(api), local_origin(site)
    profile = load_profile(profile)
    async with AsyncExitStack() as stack:
        # Never share authenticated cookie jars, even between ports on the same host.
        public = await stack.enter_async_context(client(api, profile))
        headers = {"Origin": api, "X-MDHAPS-Session": "1"}
        editors = [
            Editor(
                await stack.enter_async_context(client(api, profile, headers=headers))
            )
            for _ in range(profile.editors)
        ]
        with notify(on_phase, "seed"):
            async with client(api, profile) as admin:
                auth = await post(
                    admin,
                    "/api/auth/login",
                    json={"email": email, "password": password},
                )
                admin.headers["Authorization"] = "Bearer " + auth["access_token"]
                content, images = await seed(admin, profile, editors)
            if "search" in profile.routes:
                await wait_for_index(public, content["posts"])

        readers = Readers(
            public, site, profile, content, images, random.Random(profile.seed)
        )
        phases = []
        for phase in profile.phases:
            with notify(on_phase, phase.name):
                phases.append(await run_phase(phase, readers, editors))
        for editor in editors:
            await post(editor.session, "/api/auth/session/logout")

    return {
        "seed": content,
        "phases": phases,
        "ok": all(phase["ok"] for phase in phases),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--isolated",
        required=True,
        action="store_true",
        help="This stack is disposable, including DB, uploads, Redis and search",
    )
    parser.add_argument("--api", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(
        run_workload(
            api=args.api,
            site=args.site,
            profile=args.profile,
            email=os.environ["LOAD_ADMIN_EMAIL"],
            password=os.environ["LOAD_ADMIN_PASSWORD"],
        )
    )
    data = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(data + "\n", encoding="utf-8")
    else:
        print(data)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
