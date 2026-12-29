"""WordPress batch decisions are read-only until the checkpoint commits."""

from datetime import timedelta

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import event, func, select

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content, Media, User
from app.db.models.audit import AuditLog
from app.db.models.content_transfer import ImportedSource
from app.db.models.content_type import ContentType
from app.db.models.content_version import ContentVersion
from app.db.models.editorial import EditorialRevision
from app.db.models.plugin import Plugin
from app.db.models.sync_job import SyncJob
from app.db.models.webhook import Webhook, WebhookDelivery
from app.db.session import get_session_context
from app.security.auth import TokenData
from app.services import wp_apply as wp
from app.services.content_types import ensure_content_types_initialized

SITE = "https://source.example.org/news"
PHOTO = SITE + "/wp-content/uploads/2026/picture.png"


def post(ident=1, body="<p>Story</p>", *, kind="post", slug=None):
    slug = slug or f"story-{ident}"
    return {
        "id": ident,
        "type": kind,
        "slug": slug,
        "status": "publish",
        "link": f"{SITE}/{slug}/",
        "title": {"rendered": f"Title &amp; <b>{ident}</b>"},
        "content": {"rendered": body, "protected": False},
        "excerpt": {"rendered": "<p>Summary</p>"},
    }


def baseline(items, results):
    return {
        item.key: wp.Baseline(r.content_id, r.version, r.source_hash, r.target_url, r.content_hash)
        for item, r in zip(items, results, strict=True)
    }


async def initialize(session):
    await ensure_content_types_initialized(session, get_settings())
    admin = await session.scalar(select(User))
    return TokenData(
        user_id=admin.id,
        email=admin.email,
        role="super_admin",
        exp=utc_now() + timedelta(minutes=5),
        permissions={"content:write"},
    )


async def apply(session, user, items, previous=None, targets=None, media=None):
    return await wp.apply_batch(
        session, user, BackgroundTasks(), items, previous or {}, targets or {}, media or {}
    )


async def count(session, model):
    return await session.scalar(select(func.count()).select_from(model))


def test_source_inventory_reuses_legacy_identity_and_sanitizes_urls():
    body = (
        f'<img src="{PHOTO}" alt="OK" onerror="bad()">'
        '<a href="/news/story-2/?utm_source=home#here">Next</a>'
        '<a href="javascript:secret()">ignored</a><a href="/share?token=secret">No</a>'
        '<form><img src="/tracker.png"></form>'
    )
    items = wp.inspect_batch(
        SITE,
        [
            post(body=body),
            {**post(2), "content": {"rendered": "<p>protected</p>", "protected": True}},
            {
                **post(3),
                "link": SITE + "/?token=secret",
                "source_site": "https://other.example.org",
            },
            post(4, kind="page"),
            post(5, "<script>secret()</script>"),
            post(6, "x" * 120001),
            {**post(7), "status": "draft"},
            post(True),
        ],
    )
    assert items[0].links == [SITE + "/story-2"]
    assert items[0].images == [PHOTO]
    assert items[1].candidate is None and items[1].issue == "restricted"
    assert items[2].source_url == items[2].alias == SITE + "/?p=3"
    assert items[3].alias == SITE + "/?page_id=4"
    assert items[4].issue == "empty"
    assert items[5].issue == "invalid"
    assert items[6].issue == "restricted"
    assert items[7].issue == "invalid"
    assert "secret" not in repr(items)
    overflow = "".join(f'<a href="/{i}">URL</a>' for i in range(129))
    assert wp.inspect_batch(SITE, [post(body=overflow)])[0].issue == "too_many"
    with pytest.raises(HTTPException) as limit:
        wp.inspect_batch(SITE, [post(i) for i in range(1, 52)])
    assert limit.value.status_code == 413


async def test_compare_is_read_only_and_batch_rollback_removes_all_side_effects(api):
    source = wp.inspect_batch(SITE, [post(), post(2, kind="page")])
    async with get_session_context() as session:
        assert await count(session, ContentType) == 0
        preview = await wp.compare_batch(
            session, [*source, wp.Item("post", 3, SITE, issue="restricted")], {}
        )
        assert [r.state for r in preview] == ["new", "new", "skipped"]
        assert preview[2].reason == "restricted"
        assert await count(session, ContentType) == 0
        user = await initialize(session)
        for unauthorized in (
            None,
            user.model_copy(update={"permissions": set()}),
            user.model_copy(update={"auth_type": "api_key"}),
        ):
            with pytest.raises(HTTPException) as denied:
                await apply(session, unauthorized, source)
            assert denied.value.status_code == 403
        writes = await apply(session, user, source)
        assert [r.state for r in writes] == ["created", "created"]
        assert await count(session, ContentVersion) == 2
        assert await count(session, ImportedSource) == 4
        assert await count(session, SyncJob) >= 2
        assert await count(session, AuditLog) == 2
        await session.rollback()
        for model in (Content, ContentVersion, ImportedSource, SyncJob, AuditLog):
            assert await count(session, model) == 0


async def test_source_only_change_updates_a_draft_but_renames_and_local_edits_win(api):
    source = wp.inspect_batch(SITE, [post()])
    async with get_session_context() as session:
        user = await initialize(session)
        first = await apply(session, user, source)
        prior = baseline(source, first)
        await session.commit()
        content_id = first[0].content_id
        row = await session.get(Content, content_id)
        assert row.status == "draft" and row.publish_at is None
        assert row.fields == {"title": "Title & 1", "excerpt": "Summary", "body": "<p>Story</p>"}
        assert first[0].target_url == "/blog/story-1"
        assert await wp.local_states(session, prior) == {("post", 1): "untouched"}
        assert (await apply(session, user, source, prior))[0].state == "unchanged"
        await session.commit()
        assert await count(session, ContentVersion) == 1
        # A separate job may see the previous receipt, but can't acquire ownership of it.
        already = (await apply(session, user, source))[0]
        assert already.reason == "imported" and not already.content_id
        edit = wp.inspect_batch(
            SITE, [{**post(body="<p>Revision</p>", slug="new-slug"), "excerpt": {}}]
        )
        preview = (await wp.compare_batch(session, edit, prior))[0]
        assert preview.state == "changed"
        assert row.version == 1
        update = await apply(session, user, edit, prior)
        assert update[0].state == "updated"
        assert update[0].content_id == content_id and update[0].version == 2
        assert update[0].target_url == first[0].target_url
        assert row.slug == "story-1" and row.fields["body"] == "<p>Revision</p>"
        assert "excerpt" not in row.fields
        assert await count(session, ImportedSource) == 3
        await session.commit()
        new_base = baseline(edit, update)
        row.slug = "manual"
        row.fields = {**row.fields, "title": "Editor"}
        row.version += 1
        await session.commit()
        local = (await wp.compare_batch(session, edit, new_base))[0]
        assert (local.state, local.reason, local.target_url) == ("edited", "edited", "/blog/manual")
        conflict = (await apply(session, user, source, new_base))[0]
        assert (conflict.state, conflict.reason) == ("conflict", "both_changed")
        assert conflict.source_hash == update[0].source_hash
        assert row.fields["title"] == "Editor" and row.slug == "manual" and row.version == 3
        assert await count(session, ContentVersion) == 2


async def test_editorial_revision_deleted_rows_and_schedules_are_never_overwritten(api):
    inputs = wp.inspect_batch(SITE, [post(i) for i in range(1, 6)])
    async with get_session_context() as session:
        user = await initialize(session)
        writes = await apply(session, user, inputs)
        old = baseline(inputs, writes)
        await session.commit()
        schedule, live, review, deleted, direct = [
            await session.get(Content, r.content_id) for r in writes
        ]
        schedule.publish_at = utc_now() + timedelta(days=1)
        live.status = "published"
        session.add(
            EditorialRevision(
                content_id=review.id,
                number=1,
                base_version=1,
                state="editing",
                data={"title": "draft"},
                author=user.user_id,
            )
        )
        await session.delete(deleted)
        direct.fields = {**direct.fields, "title": "No version bump"}
        await session.commit()
        states = await wp.local_states(session, old)
        assert list(states.values()) == ["published", "published", "edited", "missing", "edited"]
        remote = wp.inspect_batch(SITE, [post(i, "<p>Updated</p>") for i in range(1, 6)])
        result = await apply(session, user, remote, old)
        assert all(r.state == "conflict" for r in result)
        assert result[3].reason == "missing"
        assert await count(session, Content) == 4
        assert review.version == 1 and direct.fields["title"] == "No version bump"


async def test_forward_links_and_previously_skipped_media_reconcile_without_loss(api):
    source = wp.inspect_batch(
        SITE,
        [
            post(
                body=(
                    f'<p><img src="{PHOTO}" alt="A &amp; B" onload="bad()">'
                    f'<a href="{SITE}/?p=5#part" onclick="bad()">Next</a>'
                    '<script>secret</script><a href="javascript:bad()">Bad</a></p>'
                )
            )
        ],
    )
    async with get_session_context() as session:
        user = await initialize(session)
        first = await apply(session, user, source)
        await session.commit()
        row = await session.get(Content, first[0].content_id)
        assert "bad()" not in row.fields["body"] and "secret" not in row.fields["body"]
        assert "<img" not in row.fields["body"] and SITE + "/?p=5#part" in row.fields["body"]
        session.add(
            Media(
                filename="picture.png",
                mime_type="image/png",
                size=3,
                storage_path="/tmp/temp.png",
                url="/uploads/picture.png",
                uploaded_by=user.user_id,
            )
        )
        await session.commit()
        old = baseline(source, first)
        targets = {wp.canonical(SITE + "/?p=5"): "/blog/new-place"}
        local = {PHOTO: "/uploads/picture.png"}
        linked = await apply(session, user, source, old, targets, local)
        assert linked[0].state == "updated"
        assert '<img src="/uploads/picture.png" alt="A &amp; B">' in row.fields["body"]
        assert 'href="/blog/new-place#part"' in row.fields["body"]
        await session.commit()
        old = baseline(source, linked)
        assert (await apply(session, user, source, old, targets, local))[0].state == "unchanged"
        missing = (await apply(session, user, source, old, targets, {}))[0]
        assert (missing.state, missing.reason) == ("conflict", "media_missing")
        assert "/uploads/picture.png" in row.fields["body"]
        with pytest.raises(HTTPException) as rejected:
            await apply(session, user, source, old, targets, {PHOTO: "/uploads/not-a-media.png"})
        assert rejected.value.status_code == 422
        assert await count(session, ContentVersion) == 2


async def test_batch_roundtrips_are_bounded_and_slug_collisions_are_reported(api):
    source = wp.inspect_batch(SITE, [post(i) for i in range(1, 51)])
    async with get_session_context() as session:
        user = await initialize(session)
        reads = []

        def log(conn, cursor, statement, *unused):
            if statement.lstrip().upper().startswith("SELECT"):
                reads.append(statement)

        engine = session.get_bind()
        event.listen(engine, "before_cursor_execute", log)
        try:
            results = await apply(session, user, source)
            await session.commit()
        finally:
            event.remove(engine, "before_cursor_execute", log)
        assert [row.state for row in results] == ["created"] * 50
        assert len(reads) < 15
        more = wp.inspect_batch(
            SITE,
            [
                {**post(51, slug="story-1"), "link": SITE + "/new/path"},
                post(52, kind="page", slug="blog"),
                post(53),
                {**post(54), "link": SITE + "/story-53/"},
            ],
        )
        plan = await apply(session, user, more)
        assert [(r.state, r.reason) for r in plan] == [
            ("skipped", "duplicate"),
            ("skipped", "reserved"),
            ("created", ""),
            ("conflict", "different_source"),
        ]
        assert await count(session, Content) == 51


async def test_required_plugin_modifications_rejections_and_transactional_webhooks(
    api, monkeypatch
):
    source = wp.inspect_batch(SITE, [post(1), post(2)])
    async with get_session_context() as session:
        user = await initialize(session)
        session.add(Plugin(slug="gate", name="Gate", is_enabled=True, hooks=["content.beforeSave"]))
        session.add(
            Webhook(
                url="https://example.org/endpoint",
                secret="unused",
                events=["content.created"],
                created_by=user.user_id,
            )
        )
        await session.commit()

        async def filter_row(session, caller, *, slug, fields, **kwargs):
            assert caller.user.user_id == user.user_id and caller.token is None
            if slug == "story-2":
                raise HTTPException(422, "private plugin message")
            return {**fields, "title": "Approved"}, {"source": "plugin"}

        monkeypatch.setattr(wp.content, "plugins_before_save", filter_row)
        result = await apply(session, user, source)
        assert [r.state for r in result] == ["created", "skipped"]
        assert result[1].reason == "plugin"
        row = await session.get(Content, result[0].content_id)
        assert row.fields["title"] == "Approved" and row.meta == {"source": "plugin"}
        assert await count(session, WebhookDelivery) == 1
        await session.rollback()
        assert await count(session, WebhookDelivery) == 0

        async def unavailable(*args, **kwargs):
            raise HTTPException(503, "unavailable")

        monkeypatch.setattr(wp.content, "plugins_before_save", unavailable)
        with pytest.raises(HTTPException) as error:
            await apply(session, user, source)
        assert error.value.status_code == 503
        assert await count(session, Content) == 0
