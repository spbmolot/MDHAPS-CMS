"""Verified WordPress jobs run against isolated databases and the real proof state machine."""

import asyncio
import csv
import io
from collections import Counter, defaultdict
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

from sqlalchemy import select, update

from app.api import wp_jobs as api_jobs
from app.core.datetimes import utc_now
from app.db.core_models import Content
from app.db.models.wp_jobs import WordPressJob
from app.db.session import get_session_context
from app.services import wp_jobs, wp_reports, wp_source
from tests import test_transfer_domain
from tests.test_api_keys import auth_key, create_key
from tests.test_permissions import as_user, create_role
from tests.test_transfer_domain import get, issue, post, verified

origin = test_transfer_domain.origin

JOBS = "/api/transfer/wordpress/jobs"


def start(api, source, **options):
    key = verified(api, source)
    result = post(api, JOBS, stage_id=key, confirm=True, **options)
    assert result.status_code == 202, result.text
    return result.json()


def test_inventory_and_apply(api, origin):
    origin["catalog"] = {"posts": 4, "pages": 3}
    job = start(api, origin, batch_size=2)
    path = JOBS + "/" + job["id"]
    ready = get(api, path).json()
    assert ready["status"] == "ready", ready
    assert ready["counts"] == {"planned": 7}
    assert ready["processed"] == ready["total"] == 7 and ready["batches"] == 4
    assert get(api, "/api/content/post/posts-1").status_code == 404
    assert post(api, path + "/apply").status_code == 422
    assert post(api, path + "/apply", confirm=True).status_code == 200
    done = get(api, path).json()
    assert done["status"] == "completed" and done["counts"] == {"created": 7}, done
    assert post(api, path + "/recheck").status_code == 200
    assert get(api, path).json()["counts"] == {"unchanged": 7}
    assert post(api, path + "/apply", confirm=True).status_code == 200
    assert get(api, path).json()["counts"] == {"unchanged": 7}
    assert post(api, path + "/cancel", confirm=True).json()["counts"] == {"untouched": 7}


def run(job):
    return asyncio.run(wp_jobs.process_batch(job["id"], job["generation"]))


def test_pause_restart_reprove_and_no_stale_writes(api, origin, monkeypatch):
    queue = Mock()
    monkeypatch.setattr(api_jobs, "enqueue", queue)
    origin["catalog"] = {"posts": 3, "pages": 0}
    job = start(api, origin, batch_size=1, wp_type="posts")
    path = JOBS + "/" + job["id"]
    duplicate = post(api, JOBS, stage_id=job["id"], batch_size=1, wp_type="posts", confirm=True)
    assert duplicate.json()["id"] == job["id"] and queue.call_count == 1
    assert run(job)
    assert post(api, path + "/pause").json()["status"] == "paused"
    before = len(origin["calls"])
    assert not run(job)
    assert len(origin["calls"]) == before
    job = post(api, path + "/resume").json()
    origin["token"] = "withdrawn"
    assert not run(job)
    paused = get(api, path).json()
    assert paused["error"] == "proof_failed" and paused["processed"] == 1
    assert paused["proof_method"] == "wordpress" and not paused["proof_valid"]
    assert get(api, JOBS).json()["jobs"][0]["proof_method"] == "wordpress"
    assert "token" not in paused and "stage_id" not in paused
    assert origin["calls"][before:] == ["/blog/wp-json/mdhaps/v1/ownership"]
    assert post(api, path + "/resume").status_code == 410
    key = verified(api, origin)
    job = post(api, path + "/resume", stage_id=key).json()
    assert run(job)

    async def stop_worker():
        async with get_session_context() as s:
            await s.execute(
                update(WordPressJob).values(updated_at=utc_now() - timedelta(minutes=10))
            )
            await s.commit()

    asyncio.run(stop_worker())
    assert get(api, path).json()["error"] == "interrupted"
    restart = post(api, path + "/resume").json()
    assert not run(job) and not run(restart)
    ready = get(api, path).json()
    assert ready["status"] == "ready" and ready["processed"] == 3
    data = get(api, path + "/summary.json").json()
    assert [b["first_id"] for b in data["batches"]] == [1, 2, 3]


def test_renewed_inventory_cannot_resume_a_different_generation_or_an_import(api, origin, monkeypatch):
    queue = Mock()
    monkeypatch.setattr(api_jobs, "enqueue", queue)
    origin["catalog"] = {"posts": 1}
    job = start(api, origin, wp_type="posts", batch_size=1)
    path = JOBS + "/" + job["id"]
    paused = post(api, path + "/pause").json()
    assert paused["phase"] == "inventory"
    renewed = verified(api, origin)
    read = {
        "stage_id": renewed,
        "expected_generation": paused["generation"],
        "expected_phase": "inventory",
    }
    resume = path + "/resume"
    assert post(api, resume, expected_phase="inventory").status_code == 409
    assert post(api, resume, **read).is_success
    assert post(api, path + "/pause").is_success
    assert post(api, resume, **read).status_code == 409
    inventory = post(api, resume).json()
    assert not run(inventory)
    assert get(api, path).json()["status"] == "ready"
    assert post(api, path + "/apply", confirm=True).is_success
    writing = post(api, path + "/pause").json()
    assert writing["phase"] == "apply"
    queue.reset_mock()
    assert post(api, resume, **read).status_code == 409
    read["expected_generation"] = writing["generation"]
    assert post(api, resume, **read).status_code == 409
    read["expected_phase"] = "apply"
    assert post(api, resume, **read).status_code == 422
    queue.assert_not_called()
    assert get(api, path).json()["status"] == "paused"
    assert post(api, resume, **read, confirm=True).is_success
    queue.assert_called_once()


def test_reports_and_private_media(api, origin):
    key = start(api, origin, media=True)["id"]
    path = JOBS + "/" + key
    assert not any(u.endswith("flower.png") for u in origin["calls"])
    assert get(api, path + "/report?kind=image").json()["counts"] == {"pending": 2}
    assert post(api, path + "/apply", confirm=True).status_code == 200
    media = get(api, path + "/report?kind=image&limit=1").json()
    assert media["total"] == 2 and len(media["items"]) == 1
    assert media["counts"] == {"imported": 1, "external": 1}, get(api, path).json()
    assert (
        get(api, path + "/report?state=imported")
        .json()["items"][0]["target_url"]
        .startswith("/uploads/")
    )
    for name in ("report.csv", "redirects.csv", "summary.json"):
        response = get(api, path + "/" + name)
        assert response.is_success and "no-store" in response.headers["cache-control"]
        assert "attachment" in response.headers["content-disposition"]
        assert origin["token"] not in response.text and "private-prefill" not in response.text
    assert "/blog/flower" in get(api, path + "/redirects.csv").text
    assert not get(api, path + "/summary.json").json()["domain_switched"]


def test_one_graph_summary_matches_every_exported_row(api, origin, monkeypatch):
    job = start(api, origin, media=True)
    path = JOBS + "/" + job["id"]
    assert post(api, path + "/apply", confirm=True).status_code == 200

    async def add_alias():
        from app.db.models.wp_jobs import WordPressRecord

        async with get_session_context() as session:
            row = await session.scalar(
                select(WordPressRecord).where(WordPressRecord.job_id == job["id"])
            )
            row.baseline = {
                **row.baseline,
                "previous_urls": [row.source_url, "", row.alias, job["site"] + "/before"],
            }
            row.links = [*row.links, job["site"] + "/gone", "https://other.test/"]
            await session.commit()

    asyncio.run(add_alias())

    def read(name):
        response = get(api, f"{path}/{name}.csv")
        assert response.is_success
        return csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))

    counts = defaultdict(Counter)
    for row in read("report"):
        counts[row["kind"]][row["state"]] += 1
    redirects = Counter(row["state"] for row in read("redirects"))
    assert counts["link"]["not_found"] and counts["link"]["external"]
    build = AsyncMock(wraps=wp_reports.routes)
    monkeypatch.setattr(wp_reports, "routes", build)
    summary = get(api, path + "/summary.json").json()
    build.assert_awaited_once()
    assert summary["by_kind"] == counts
    assert summary["redirects"] == redirects


def test_permissions_and_proof_required_even_for_first_batch(api, origin, monkeypatch):
    c, admin = api
    stage_id, _ = issue(api)
    assert post(api, JOBS, stage_id=stage_id, confirm=True).status_code == 409
    assert post(api, JOBS, stage_id=stage_id).status_code == 422
    assert post(api, JOBS, stage_id=stage_id, confirm=True, batch_size=51).status_code == 422
    key = auth_key(create_key(c, admin, ["write:content"])["key"])
    assert c.get(JOBS, headers=key).status_code == 403
    monkeypatch.setattr(api_jobs, "enqueue", Mock())
    job = start(api, origin)
    path = JOBS + "/" + job["id"]
    role = create_role(c, admin, "wp-operator", ["content:write", "settings:manage"])
    _, other = as_user(c, admin, "wpoperator", role)
    for suffix in ("", "/summary.json", "/report", "/redirects.csv"):
        assert c.get(path + suffix, headers=other).status_code == 404
    assert c.get(JOBS, headers=other).json() == {"jobs": []}
    assert c.post(path + "/cancel", headers=other, json={"confirm": True}).status_code == 404
    assert post(api, path + "/cancel").status_code == 422
    assert post(api, path + "/cancel", confirm=True).json()["status"] == "cancelled"
    assert post(api, path + "/resume").status_code == 409
    assert not run(job)


def test_changed_source_requires_new_review_and_cancel_never_deletes_edits(api, origin):
    origin["catalog"] = {"posts": 2}
    job = start(api, origin, wp_type="posts", batch_size=1)
    path = JOBS + "/" + job["id"]
    origin["catalog"]["posts"] = 3
    post(api, path + "/apply", confirm=True)
    stopped = get(api, path).json()
    assert stopped["error"] == "source_changed" and stopped["processed"] == 0
    assert post(api, path + "/resume").status_code == 409
    post(api, path + "/recheck")
    assert get(api, path).json()["counts"] == {"new": 3}
    post(api, path + "/apply", confirm=True)

    async def edit():
        async with get_session_context() as session:
            row = await session.scalar(select(Content).where(Content.slug == "posts-1"))
            row.fields = dict(row.fields, title="My edit")
            row.version += 1
            await session.commit()

    asyncio.run(edit())
    origin["catalog"]["posts"] = 2
    post(api, path + "/recheck")
    assert get(api, path).json()["counts"] == {"unchanged": 1, "edited": 1, "missing": 1}
    result = post(api, path + "/cancel", confirm=True).json()
    assert result["counts"] == {"untouched": 2, "edited": 1}
    assert get(api, "/api/content/post/posts-1").json()["fields"]["title"] == "My edit"


def test_redirects_check_chains_cycles_missing_and_csv_cells():
    assert wp_reports.redirect_issues(
        {
            "/old": "/middle",
            "/middle": "/final",
            "/a": "/b",
            "/b": "/a",
            "/gone": "",
        }
    ) == {"/old": "chain", "/a": "cycle", "/b": "cycle", "/gone": "not_found"}
    assert wp_reports._cell(" =unsafe") == "' =unsafe"


def test_inventory_drift_with_same_count_never_adopts_previously_removed_id(
    api, origin, monkeypatch
):
    read_page = wp_source.wp.read_page
    current = [1, 2]
    origin["catalog"] = {"posts": 2}

    def snapshot(remote, query, kind, cursor):
        rows = read_page(remote, query, kind, cursor)
        for row, value in zip(rows, current, strict=True):
            row.update(id=value, slug=f"posts-{value}", title={"rendered": f"posts {value}"})
        return rows

    monkeypatch.setattr(wp_source.wp, "read_page", snapshot)
    job = start(api, origin, wp_type="posts")
    path = JOBS + "/" + job["id"]
    current[:] = [2, 3]
    post(api, path + "/recheck")
    assert get(api, path).json()["counts"] == {"new": 2, "missing": 1}
    post(api, path + "/recheck")
    assert get(api, path).json()["counts"] == {"new": 2, "missing": 1}
    current[:] = [1, 2]
    post(api, path + "/apply", confirm=True)
    info = get(api, path).json()
    assert info["error"] == "source_changed" and info["processed"] == 0
    assert get(api, path + "/report?kind=post&state=missing").json()["items"][0]["wp_id"] == 1
    assert get(api, "/api/content/post/posts-1").status_code == 404


def test_worker_rolls_back_orphan_drafts_on_failure_and_retries_exactly_once(
    api, origin, monkeypatch
):
    origin["catalog"] = {"posts": 3}
    job = start(api, origin, wp_type="posts", batch_size=2)
    path = JOBS + "/" + job["id"]
    original = wp_jobs.wp_apply.apply_batch

    async def fail_once(*args):
        await original(*args)
        raise OSError("private connection details")

    with monkeypatch.context() as patch:
        patch.setattr(wp_jobs.wp_apply, "apply_batch", fail_once)
        post(api, path + "/apply", confirm=True)
    stopped = get(api, path)
    assert stopped.json()["error"] == "source_unavailable" and stopped.json()["processed"] == 0
    assert "private connection" not in stopped.text
    assert get(api, "/api/content/post/posts-1").status_code == 404
    assert post(api, path + "/resume").is_success
    assert get(api, path).json()["counts"] == {"created": 3}
    assert get(api, path + "/report?kind=post&offset=2&limit=1").json()["items"][0]["wp_id"] == 3


def test_old_drafts_do_not_trigger_public_image_creation(api, origin):
    job = start(api, origin, media=False)
    post(api, JOBS + "/" + job["id"] + "/apply", confirm=True)
    next_job = start(api, origin, media=True)
    path = JOBS + "/" + next_job["id"]
    assert get(api, path).json()["counts"] == {"skipped": 1}
    post(api, path + "/apply", confirm=True)
    assert get(api, path).json()["counts"] == {"skipped": 1}
    assert not any(u.endswith("flower.png") for u in origin["calls"])
    assert get(api, path + "/report?kind=image").json()["counts"] == {"excluded": 2}
