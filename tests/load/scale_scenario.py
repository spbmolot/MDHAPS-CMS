"""Closed-loop editorial sessions with public traffic and a real cache worker outage."""
import asyncio
import json
import math
import secrets
from collections import Counter, defaultdict
from datetime import UTC, datetime
from time import perf_counter as monotonic

import httpx
import psutil

from editor_scale import (
    AUDIT,
    LANGUAGES,
    MARKER,
    SESSION,
    draft,
    login,
    marker,
    prepare,
    request,
)
from large_catalog import uid
from scale_stack import API, EMAIL, SITE
from workload import require

FORM = "scale-contact"
CYCLE = 8
VISITOR_KEEPALIVE_S = 2
TARGETS = {"list": 1000, "save": 1000, "publish": 3000, "form": 1500, "read": 1500}


def now():
    return datetime.now(UTC).isoformat()


def percentile(values, pct):
    if not values:
        return None
    return round(sorted(values)[math.ceil(len(values) * pct / 100) - 1], 2)


def visitor_client():
    # Leave room between retiring an idle HTTP/1.1 connection and the public
    # API closing it at 5 s. Replaying a POST after a read error is unsafe.
    return httpx.AsyncClient(
        base_url=SITE,
        trust_env=False,
        timeout=30,
        limits=httpx.Limits(
            max_connections=100,
            max_keepalive_connections=20,
            keepalive_expiry=VISITOR_KEEPALIVE_S,
        ),
    )


def transport_codes(error):
    """Include numeric OS diagnostics only, never chained exception text."""
    if isinstance(error, httpx.TransportError):
        for _ in range(8):
            if isinstance(error, OSError):
                return {
                    key: code
                    for key in ("errno", "winerror")
                    if isinstance(code := getattr(error, key, None), int)
                    and not isinstance(code, bool)
                }
            if error is None:
                break
            error = error.__cause__ or error.__context__
    return {}


class Timings:
    def __init__(self):
        self.samples = defaultdict(list)
        self.failures = defaultdict(Counter)
        self.peak = Counter()
        self.busy = Counter()
        self.errors = defaultdict(list)
        self.worst = {}
        self.worst_at = {}

    async def timed(self, name, operation, *args):
        start = monotonic()
        self.busy[name] += 1
        self.peak[name] = max(self.peak[name], self.busy[name])
        try:
            return await operation(*args)
        except Exception as exc:
            reason = type(exc).__name__
            if isinstance(exc, httpx.HTTPStatusError):
                reason = "http_" + str(exc.response.status_code)
            self.failures[name][reason] += 1
            # Correlate faults with worker outages without logging URLs,
            # credentials, request bodies or exception messages.
            if len(self.errors[name]) < 12:
                self.errors[name].append(
                    dict(
                        at=now(),
                        reason=reason,
                        elapsed_ms=round((monotonic() - start) * 1000, 2),
                        **transport_codes(exc),
                    )
                )
            return None
        finally:
            self.busy[name] -= 1
            duration = (monotonic() - start) * 1000
            self.samples[name].append(duration)
            if duration > self.worst.get(name, -1):
                self.worst[name] = duration
                self.worst_at[name] = now()

    def results(self):
        return {
            name: dict(
                count=len(times),
                errors=sum(self.failures[name].values()),
                reasons=dict(self.failures[name]),
                error_samples=list(self.errors[name]),
                slowest_finished=self.worst_at[name],
                peak=self.peak[name],
                p50_ms=percentile(times, 50),
                p95_ms=percentile(times, 95),
                p99_ms=percentile(times, 99),
                max_ms=round(max(times), 2),
            )
            for name, times in self.samples.items()
        }


def session(base=API):
    return httpx.AsyncClient(
        base_url=base,
        headers={"Origin": API, "X-MDHAPS-Session": "1"},
        timeout=30,
        trust_env=False,
    )


async def initialize(owner, password):
    await request(
        owner, SESSION + "/login", "POST", json={"email": EMAIL, "password": password}
    )
    forms = (await request(owner, "/api/forms"))["forms"]
    if not forms:
        await request(
            owner,
            "/api/forms",
            "POST",
            json={
                "slug": FORM,
                "title": {"en": "Scale contact"},
                "submit_label": {"en": "Send"},
                "published": True,
                "fields": [
                    {
                        "key": "email",
                        "label": {"en": "Email"},
                        "type": "email",
                        "required": True,
                    }
                ],
            },
        )
    elif [f["slug"] for f in forms] != [FORM]:
        raise ValueError("Unexpected forms in test database")


async def audit(owner):
    status = (await request(owner, AUDIT + "/status"))["audit_status"]
    require(status["state"] in ("running", "ready"))
    return status


async def wait_audit(owner, timeout, *, verbose=False):
    start = monotonic()
    last = -1
    while monotonic() - start < timeout:
        status = await audit(owner)
        if status["state"] == "ready":
            return status
        if verbose and int(monotonic() - start) // 30 != last:
            last = int(monotonic() - start) // 30
            print(
                "Audit",
                status["mode"],
                status["processed"],
                status["total"],
                flush=True,
            )
        await asyncio.sleep(2 if verbose else 0.5)
    raise TimeoutError("SEO audit is still running")


async def make_clients(stack, db, size, n, origins):
    accounts = await prepare(db, size, n)
    clients = [
        await stack.enter_async_context(session(origins[i % len(origins)]))
        for i in range(n)
    ]
    for client, account in zip(clients, accounts, strict=True):
        await login(client, account)
    return clients


async def depth(db):
    row = await db.fetchrow(
        """select count(*) as waiting,
       COALESCE(EXTRACT(epoch FROM (clock_timestamp()-min(created_at))),0) as age,
       count(*) FILTER (WHERE last_error IS NOT NULL) as retry
       from sync_jobs where channel='theme'"""
    )
    return {
        "pending": row["waiting"],
        "oldest_s": round(float(row["age"]), 3),
        "retry": row["retry"],
    }


async def drain(db, timeout):
    start = monotonic()
    while monotonic() - start < timeout:
        if (await depth(db))["pending"] == 0:
            return True
        await asyncio.sleep(0.5)
    return False


class Phase:
    recovery_channels = ("theme",)

    def __init__(self, servers, db, owner, clients, size, seconds, run):
        self.servers = servers
        self.db = db
        self.owner = owner
        self.clients = clients
        self.size = size
        self.seconds = seconds
        self.run = run
        self.token = secrets.token_hex(6)
        self.metrics = Timings()
        self.ack = []
        self.leads = []
        self.participation = Counter()
        self.queue = []
        self.seo = Counter()
        self.seo_modes = Counter()
        self.audit_generations = set()
        self.checkpoint = None
        self.recovery = {}
        self.first_wave = []
        self.clock = monotonic()
        self.start = now()
        self.step = min(CYCLE, max(3, seconds // 4))
        self.public_reads = 0

    def elapsed(self):
        return monotonic() - self.clock

    async def listing(self, client, i, turn):
        page = 1 + (i * 173 + turn * 67) % (self.size // 10)
        data = await request(client, "/api/editor-content/post", params={"page": page})
        require(
            data["total"] == self.size
            and data["page"] == page
            and len(data["items"]) == 10
        )
        require(all(row["id"] == uid(row["slug"]) for row in data["items"]))
        return True

    async def open_record(self, client, i):
        row = await request(client, "/api/content/post/" + draft(i))
        require(row["id"] == uid(draft(i)) and row["status"] in ("draft", "published"))
        return row

    async def change(self, client, i, row, op):
        current = row["version"]
        slug = draft(i)
        path = "/api/content/post/" + slug
        fields = dict(row["fields"])
        if op == "save":
            fields["body"] = (
                MARKER.sub("", fields["body"])
                + f'<a href="{marker(i,current+1)}">scale</a>'
            )
            fields["title"] = f"Scale {self.token} {i} {current+1}"
            updated = await request(
                client,
                path,
                "PUT",
                json={"expected_version": current, "fields": fields},
            )
            status = "draft"
        else:
            status = "published" if op == "publish" else "draft"
            updated = await request(
                client, path + "/" + op, "POST", params={"expected_version": current}
            )
        self.ack.append(
            (uid(slug), current + 1, status, fields["title"], fields["body"])
        )
        require(
            updated["id"] == uid(slug)
            and updated["version"] == current + 1
            and updated["status"] == status
            and updated["fields"]["title"] == fields["title"]
            and updated["fields"]["body"] == fields["body"]
        )
        if op == "save":
            self.participation[i] += 1
        return updated

    async def editor(self, i, client):
        timed = self.metrics.timed
        turn = 0
        # Align the first wave, stagger subsequent cycles by editor, and avoid catch-up bursts.
        while self.elapsed() < self.seconds:
            before = monotonic()
            await timed("list", self.listing, client, i, turn)
            if not turn:
                self.first_wave.append((monotonic() - before) * 1000)
            row = await timed("open", self.open_record, client, i)
            if row and row["status"] == "published":
                row = await timed("unpublish", self.change, client, i, row, "unpublish")
            if row:
                row = await timed("save", self.change, client, i, row, "save")
            if row and (i + turn) % 4 == 0:
                row = await timed("publish", self.change, client, i, row, "publish")
                if row:
                    await timed("unpublish", self.change, client, i, row, "unpublish")
            turn += 1
            due = min(
                self.seconds, turn * self.step + (i / len(self.clients)) * self.step
            )
            await asyncio.sleep(max(0, due - self.elapsed()))

    async def public(self, visitor, turn):
        code = LANGUAGES[turn % len(LANGUAGES)]
        number = 1 + ((turn * 37) % max(1, self.size // 10)) * 10
        slug = f"garden-{number:05d}"
        res = await visitor.get(f"/{code}/blog/{slug}")
        res.raise_for_status()
        require(
            f'lang="{code}"' in res.text
            and f"{number:05d}" in res.text
            and "</article>" in res.text
        )
        self.public_reads += 1

    async def submit(self, visitor, turn):
        path = API + "/api/public/forms/" + FORM
        data = {"locale": LANGUAGES[turn % len(LANGUAGES)], "version": 1}
        token = (
            (await visitor.post(path + "/view", json=data))
            .raise_for_status()
            .json()["token"]
        )
        email = f"m{self.token}-{turn}@example.org"
        payload = dict(
            data, token=token, consent=True, website="", values={"email": email}
        )
        res = await visitor.post(
            path + "/submit", files=[("payload", (None, json.dumps(payload)))]
        )
        require(res.raise_for_status().json()["ok"] is True)
        self.leads.append(email)

    async def monitor(self, unused, turn):
        state = await audit(self.owner)
        require(state["mode"] in {"incremental", "full"})
        self.seo[state["state"]] += 1
        self.seo_modes[state["mode"]] += 1
        if state["generation"] is not None:
            self.audit_generations.add(state["generation"])

    async def periodic(self, name, interval, operation, client=None):
        turn = 0
        while self.elapsed() < self.seconds:
            await self.metrics.timed(name, operation, client, turn)
            turn += 1
            await asyncio.sleep(
                max(0, min(self.seconds, turn * interval) - self.elapsed())
            )

    async def snapshot_backlog(self):
        # New edits keep arriving while the worker recovers. Follow only the
        # jobs waiting when it restarted, separately for each channel.
        rows = await self.db.fetch(
            "select channel, id from sync_jobs where channel=any($1::text[])",
            list(self.recovery_channels),
        )
        pending = {}
        for channel in self.recovery_channels:
            key = "" if channel == "theme" else channel + "_"
            jobs = [row["id"] for row in rows if row["channel"] == channel]
            self.recovery[key + "backlog"] = len(jobs)
            if jobs:
                pending[key] = jobs
        return pending

    async def observe_recovery(self, pending, restarted):
        for key, jobs in list(pending.items()):
            remaining = await self.db.fetchval(
                "select exists(select 1 from sync_jobs where id=any($1::text[]))",
                jobs,
            )
            if not remaining:
                self.recovery[key + "recovered_s"] = round(monotonic() - restarted, 3)
                del pending[key]

    def recovery_upper_bound(self, prefix=""):
        if (
            self.recovery.get(prefix + "backlog")
            and prefix + "recovered_s" not in self.recovery
        ):
            # The last pending jobs drained after visitor traffic ended.
            self.recovery[prefix + "recovered_s"] = round(
                self.elapsed() - self.recovery["restart_at_s"], 3
            )
            self.recovery[prefix + "upper_bound"] = True

    async def observe_queue(self):
        # Stop a real child process; API and the SEO scanner remain active.
        stop_at = self.seconds / 2
        outage = min(30, self.seconds / 5)
        paused = False
        restarted = None
        pending = {}
        mark = -1
        try:
            while True:
                seconds = self.elapsed()
                if not paused and restarted is None and seconds >= stop_at:
                    require(self.servers.worker.poll() is None)
                    self.recovery["before"] = await depth(self.db)
                    await asyncio.to_thread(self.servers.pause)
                    paused = True
                    self.recovery["stopped_at_s"] = round(self.elapsed(), 3)
                if paused and self.elapsed() - self.recovery["stopped_at_s"] >= outage:
                    self.recovery["stopped"] = await depth(self.db)
                    pending = await self.snapshot_backlog()
                    restarted = monotonic()
                    self.recovery["restart_at_s"] = round(self.elapsed(), 3)
                    self.servers.resume()
                    paused = False
                if not paused:
                    require(self.servers.worker.poll() is None)
                if restarted is not None and pending:
                    await self.observe_recovery(pending, restarted)
                sample = await depth(self.db)

                def rss(proc):
                    p = psutil.Process(proc.pid)
                    return round(
                        sum(
                            each.memory_info().rss
                            for each in [p, *p.children(recursive=True)]
                        )
                        / 2**20
                    )

                sample.update(
                    at_s=round(seconds, 2),
                    rss_mib=rss(self.servers.api)
                    + sum(rss(p) for p in self.servers.editors)
                    + sum(rss(p) for p in self.servers.render_apis),
                    cpu=psutil.cpu_percent(),
                )
                self.queue.append(sample)
                if int(seconds) // 60 != mark:
                    mark = int(seconds) // 60
                    if self.checkpoint:
                        self.checkpoint(
                            dict(
                                started=self.start,
                                editors=len(self.clients),
                                run=self.run,
                                elapsed_s=round(seconds),
                                metrics=self.metrics.results(),
                                observed_changes=len(self.ack),
                                observed_forms=len(self.leads),
                                queue=sample,
                                verified=False,
                            )
                        )
                    print(
                        "Progress",
                        len(self.clients),
                        self.run,
                        round(seconds),
                        sample,
                        "acks",
                        len(self.ack),
                        "leads",
                        len(self.leads),
                        "errors",
                        sum(sum(c.values()) for c in self.metrics.failures.values()),
                        flush=True,
                    )
                if seconds >= self.seconds:
                    break
                await asyncio.sleep(min(1, self.seconds - seconds))
        finally:
            if paused:
                self.servers.resume()

    async def reconcile(self):
        # Compare every acknowledged version, including those superseded later.
        matches = 0
        for start in range(0, len(self.ack), 512):
            part = self.ack[start : start + 512]
            hits = await self.db.fetchval(
                """
                select count(*) from unnest($1::text[], $2::int[], $3::text[], $4::text[], $5::text[])
                    as x(content_id, version, status, title, body)
                join content_versions v using (content_id,version)
                where x.status=v.status and x.title=v.fields->>'title' and x.body=v.fields->>'body'
            """,
                *map(list, zip(*part, strict=True)),
            )
            matches += hits
        latest = {}
        for entry in self.ack:
            latest[entry[0]] = entry
        rows = await self.db.fetch(
            """select id,version,status,fields->>'title' as title,fields->>'body' as body
            from content where id=any($1::text[])""",
            list(latest),
        )
        actual = {row["id"]: tuple(row.values()) for row in rows}
        lost_current = sum(actual.get(k) != v for k, v in latest.items())
        leads = await self.db.fetch(
            """select "values"->>'email' as email from form_leads
                where form_slug=$1 and "values"->>'email' like $2""",
            FORM,
            "m" + self.token + "-%",
        )
        delivered = Counter(row["email"] for row in leads)
        expected = Counter(self.leads)
        return dict(
            confirmed_changes=len(self.ack),
            lost_changes=len(self.ack) - matches,
            latest_mismatches=lost_current,
            confirmed_forms=len(self.leads),
            lost_forms=sum((expected - delivered).values()),
            extra_forms=sum((delivered - expected).values()),
        )

    async def check_seo(self):
        # Verify the final link of each independent draft, not just a new timestamp.
        start = monotonic()
        state = await wait_audit(self.owner, 600)
        lag = round(monotonic() - start, 2)
        confirmed = 0
        for i, client in enumerate(self.clients):
            row = await self.open_record(client, i)
            data = await request(
                self.owner,
                AUDIT,
                params={"q": draft(i), "group": "links", "background": True},
            )
            details = [
                issue["detail"]
                for issue in data["issues"]
                if issue["id"] == row["id"]
                and issue["detail"].startswith("/en/blog/scale-check-")
            ]
            # A stale version such as 12 is a prefix of 123. Match the whole
            # link appended by change(), including its position in the body.
            if len(details) == 1 and row["fields"]["body"].endswith(
                f'<a href="{details[0]}">scale</a>'
            ):
                confirmed += 1
        return dict(
            verified=confirmed,
            generations=len(self.audit_generations),
            polls=dict(self.seo),
            mode_polls=dict(self.seo_modes),
            final_mode=state["mode"],
            final_state=state["state"],
            catchup_s=lag,
        )

    def visitors(self, group, visitor):
        group.create_task(self.periodic("read", 1, self.public, visitor))

    async def execute(self):
        if not await drain(self.db, 180):
            raise RuntimeError("The cache queue did not drain before the next phase")
        await wait_audit(self.owner, 600)
        async with visitor_client() as visitor:
            self.clock = monotonic()
            self.start = now()
            psutil.cpu_percent()
            async with asyncio.TaskGroup() as group:
                group.create_task(self.observe_queue())
                self.visitors(group, visitor)
                group.create_task(self.periodic("form", 10, self.submit, visitor))
                group.create_task(self.periodic("seo", 2, self.monitor))
                for i, client in enumerate(self.clients):
                    group.create_task(self.editor(i, client))
        elapsed = self.elapsed()
        drain_start = monotonic()
        drained = await drain(self.db, 240)
        if drained:
            self.recovery_upper_bound()
        stats = dict(
            peak=max(item["pending"] for item in self.queue),
            oldest_s=max(item["oldest_s"] for item in self.queue),
            retries=max(item["retry"] for item in self.queue),
            drained=drained,
            drain_s=round(monotonic() - drain_start, 3),
            end=await depth(self.db),
            samples=len(self.queue),
            peak_api_mib=max(item["rss_mib"] for item in self.queue),
            mean_cpu=round(
                sum(item["cpu"] for item in self.queue) / len(self.queue), 2
            ),
        )
        integrity = await self.reconcile()
        seo = await self.check_seo()
        return dict(
            started=self.start,
            ended=now(),
            editors=len(self.clients),
            run=self.run,
            seconds=self.seconds,
            elapsed_s=round(elapsed, 3),
            active_editors=len(self.participation),
            min_saves=min(self.participation.values(), default=0),
            metrics=self.metrics.results(),
            first_wave_list_p95_ms=percentile(self.first_wave, 95),
            integrity=integrity,
            queue=stats,
            outage=self.recovery,
            seo=seo,
        )
