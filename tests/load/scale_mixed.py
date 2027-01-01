"""Combined editor, visitor, search, analytics, SEO and worker outage trials."""
import asyncio
import json
from collections import Counter
from contextlib import contextmanager
from time import monotonic

import httpx

from editor_scale import draft
from lab import HOST, ROOT, origin, stop
from large_catalog import TEXT, uid
from scale_scenario import Phase
from scale_stack import API, STUDIO_PORT, check_studio, isolated_env, ready, start
from workload import require

STUDIO = origin(STUDIO_PORT)
READERS = (1, 10, 50)
PAGE = "scale-studio"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"


@contextmanager
def studio(folder, env, *, render_origin=API):
    theme = check_studio()
    process = start(
        folder,
        "studio",
        [
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "-H",
            HOST,
            "-p",
            str(STUDIO_PORT),
        ],
        theme,
        dict(
            isolated_env(),
            NEXT_TELEMETRY_DISABLED="1",
            MDHAPS_API_URL=render_origin + "/api",
            NEXT_PUBLIC_API_URL=API,
            NEXT_PUBLIC_SITE_URL=STUDIO,
            REVALIDATE_SECRET=env["REVALIDATE_SECRET"],
        ),
    )
    try:
        asyncio.run(ready(STUDIO + "/api/theme-runtime", process))
        yield
    finally:
        stop(process)


async def add_page(db):
    # Keep the editorial fixture of 100k posts intact. One additional page
    # exercises real block rendering in the other theme.
    require(
        (await db.fetchval("select current_database()")).startswith("mdhaps_scale_")
    )
    fields = json.dumps(
        {
            "title": PAGE,
            "blocks": [
                {"type": "hero", "title": PAGE, "text": "A garden for everyone"}
            ],
        }
    )
    # A raw page insert bypasses the editor. Install the same block schema as
    # the page builder so the upgrade inventory can verify the live hero.
    schema = ROOT / "examples/page-builder/content-types.json"
    page = json.loads(schema.read_text(encoding="utf8"))["page"]
    async with db.transaction():
        await db.execute(
            """
            insert into content_types (id, name, label, fields)
            values ($1, 'page', $2, $3)
            on conflict (name) do update set fields = excluded.fields
            """,
            uid("type/page"),
            page["label"],
            json.dumps(page["fields"]),
        )
        created = await db.fetchval(
            """
            insert into content (id,content_type_id,slug,status,version,fields,created_by,
                                updated_by,created_at,updated_at,published_at)
            select $1,'page',$2,'published',1,$3,created_by,updated_by,now(),now(),now()
            from content where id=$4 on conflict (id) do nothing returning id
        """,
            uid(PAGE),
            PAGE,
            fields,
            uid("garden-00001"),
        )
        if created:
            await db.execute(
                """
                insert into content_versions (id,content_id,version,content_type_id,slug,
                                             status,fields,change_type,created_by,created_at)
                select $1,id,version,content_type_id,slug,status,fields,'create',created_by,created_at
                from content where id=$2
            """,
                uid(PAGE + "/1"),
                created,
            )
        require(
            await db.fetchval("select slug from content where id=$1", uid(PAGE)) == PAGE
        )


async def search_totals(env, db):
    # A /health response cannot prove that all locales were indexed.
    async with httpx.AsyncClient(
        base_url=env["MEILISEARCH_URL"],
        trust_env=False,
        headers={"Authorization": "Bearer " + env["MEILISEARCH_MASTER_KEY"]},
    ) as client:
        indexes = (await client.get("/stats")).raise_for_status().json()["indexes"]
    actual = {code: indexes["post_" + code]["numberOfDocuments"] for code in TEXT}
    expected = dict(
        await db.fetch(
            """
        select l.code, count(*) from content_translations t join locales l on l.id=t.locale_id
        join content c on c.id=t.content_id where c.content_type_id='post' and
        t.status='published' and not l.is_default group by l.code
    """
        )
    )
    expected["en"] = await db.fetchval(
        "select count(*) from content where content_type_id='post'"
    )
    require(actual == expected)
    return actual


async def analytics_query(env, sql, **params):
    require(
        env["CLICKHOUSE_HOST"] == HOST and env["CLICKHOUSE_DATABASE"] == "mdhaps_scale"
    )
    async with httpx.AsyncClient(
        trust_env=False,
        auth=(env["CLICKHOUSE_USER"], env["CLICKHOUSE_PASSWORD"]),
        timeout=10,
    ) as client:
        res = await client.post(
            f"http://{HOST}:{env['CLICKHOUSE_PORT']}/",
            content=sql,
            params=params,
        )
        return res.raise_for_status().text


async def counters(env):
    data = await analytics_query(
        env,
        "SELECT (SELECT count() FROM mdhaps_scale.page_views), "
        "(SELECT count() FROM mdhaps_scale.search_queries)",
    )
    views, searches = map(int, data.split())
    return {"views": views, "searches": searches}


async def reconcile_views(env, token, confirmed):
    """Equal totals can hide a missing event offset by a duplicate."""
    data = await analytics_query(
        env,
        "SELECT title FROM mdhaps_scale.page_views "
        "WHERE startsWith(title, {prefix:String}) FORMAT TabSeparated",
        param_prefix=token + "-",
    )
    recorded = Counter(data.splitlines())
    return {
        "confirmed": len(confirmed),
        "matched": len(confirmed.intersection(recorded)),
        "missing": len(confirmed.difference(recorded)),
        "unconfirmed": len(recorded.keys() - confirmed),
        "duplicates": sum(n - 1 for n in recorded.values()),
    }


async def wait_for_index(db, timeout=300):
    """Measure post-check backlog separately from the mid-phase outage."""
    query = "select count(*) from sync_jobs where channel='search'"
    start = monotonic()
    initial = pending = await db.fetchval(query)
    while pending and monotonic() - start < timeout:
        await asyncio.sleep(1)
        pending = await db.fetchval(query)
    return {
        "search_backlog_at_check": initial,
        "search_pending": pending,
        "search_drain_s": round(monotonic() - start, 3),
    }


class MixedPhase(Phase):
    recovery_channels = ("theme", "search")

    def visitors(self, group, visitor):
        self.readers = READERS[self.run - 1]
        self.visits = [0] * self.readers
        self.confirmed_views = set()
        visitor.headers["User-Agent"] = AGENT
        for i in range(self.readers):
            group.create_task(self.reader(visitor, i))
        group.create_task(self.periodic("search", 2, self.search, visitor))

    async def search(self, visitor, turn):
        code = tuple(TEXT)[turn % len(TEXT)]
        res = await visitor.get(
            API + "/api/search",
            params={
                "content_type": "post",
                "locale": code,
                "limit": 5,
                "q": TEXT[code][1],
            },
        )
        hits = res.raise_for_status().json()["hits"]
        require(bool(hits) and all(hit["status"] == "published" for hit in hits))

    async def read_page(self, visitor, article, code, turn):
        if article:
            await self.public(visitor, turn)
            number = 1 + ((turn * 37) % (self.size // 10)) * 10
            return f"/{code}/blog/garden-{number:05d}"
        path = f"/{code}/{PAGE}"
        response = (await visitor.get(STUDIO + path)).raise_for_status()
        require('data-block="hero"' in response.text and PAGE in response.text)
        return path

    async def collect(self, visitor, path, code, serial):
        # Give each synthetic view a distinct title without changing the API.
        event = f"{self.token}-{serial}"
        result = await visitor.post(
            API + "/api/analytics/collect",
            json={"locale": code, "path": path, "title": event},
        )
        require(result.raise_for_status().status_code == 204)
        self.confirmed_views.add(event)

    async def reader(self, visitor, i):
        # First wave arrives together. Space subsequent requests across each
        # 8-second cycle. The single-reader baseline uses one request a second.
        delay = 1 if self.readers == 1 else 8
        turn = 0
        while self.elapsed() < self.seconds:
            serial = i + turn * self.readers
            serial += self.run * 1723 + 19 * len(self.clients)
            code = tuple(TEXT)[serial % len(TEXT)]
            article = (turn + i) % 4 != 3
            path = await self.metrics.timed(
                "read" if article else "studio",
                self.read_page,
                visitor,
                article,
                code,
                serial,
            )
            if path:
                self.visits[i] += 1
                await self.metrics.timed(
                    "collect", self.collect, visitor, path, code, serial
                )
            turn += 1
            due = min(self.seconds, (turn + i / self.readers) * delay)
            await asyncio.sleep(max(0, due - self.elapsed()))

    async def current_index_versions(self, env):
        # Public search intentionally excludes drafts. Check private documents
        # against the latest committed versions after all worker jobs drain.
        rows = await self.db.fetch(
            "select id, version, status, fields->>'title' as title from content "
            "where id=any($1::text[])",
            [uid(draft(i)) for i in range(len(self.clients))],
        )
        matched = 0
        async with httpx.AsyncClient(
            base_url=env["MEILISEARCH_URL"],
            trust_env=False,
            timeout=10,
            headers={"Authorization": "Bearer " + env["MEILISEARCH_MASTER_KEY"]},
        ) as client:
            for row in rows:
                response = await client.get(
                    "/indexes/post_en/documents/" + row["id"],
                    params={"fields": "source_version,status,title"},
                )
                if response.status_code == 404:
                    continue
                doc = response.raise_for_status().json()
                if (doc.get("source_version"), doc.get("status"), doc.get("title")) == (
                    row["version"],
                    row["status"],
                    row["title"],
                ):
                    matched += 1
        return matched

    async def execute(self):
        env = self.servers.env
        before = await counters(env)
        result = await super().execute()
        expected = {}
        for key, op in (("views", "collect"), ("searches", "search")):
            sample = result["metrics"][op]
            expected[key] = sample["count"] - sample["errors"]
        start = monotonic()
        while True:
            after = await counters(env)
            actual = {k: after[k] - before[k] for k in before}
            if actual == expected or monotonic() - start >= 45:
                break
            await asyncio.sleep(1)
        result.update(
            readers=self.readers,
            min_reads=min(self.visits),
            analytics=actual,
            analytics_wait_s=round(monotonic() - start, 2),
            view_ids=await reconcile_views(env, self.token, self.confirmed_views),
        )
        result.update(await wait_for_index(self.db))
        if not result["search_pending"]:
            self.recovery_upper_bound("search_")
        result["search_verified"] = await self.current_index_versions(env)
        return result
