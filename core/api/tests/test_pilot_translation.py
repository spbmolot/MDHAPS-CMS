"""Paired translation trials use a shared rubric and never export the translations."""

import base64
import hashlib
import json
import re
from copy import deepcopy

import pytest

from scripts.pilot import translation
from scripts.pilot.__main__ import HERE


@pytest.fixture
def samples():
    return json.loads((HERE / "translation-demo.json").read_text("utf-8"))


def test_two_copies_of_one_trial_are_required(tmp_path, monkeypatch):
    corpus = json.loads((HERE / "corpora" / "journal.json").read_text("utf-8"))
    corpus["documents"][0]["en"]["body"] = "</script><img src=x>"
    monkeypatch.setattr(translation, "translator", lambda _: lambda text: "Черновик")

    def generate(name):
        file = tmp_path / name
        translation.prepare_trial(corpus, None, file)
        html = file.read_text("utf-8")
        assert "</script><img" not in html
        assert corpus["documents"][0]["ru"]["body"] not in html
        picker = (HERE.parents[3] / "packages/appearance/accent.js").read_text("utf-8")
        template = (HERE / "trial.html").read_text("utf-8")
        [ui] = re.findall(r"<script>(.*?)</script>", template, re.S)
        assert re.findall(r"<script>(.*?)</script>", html, re.S) == [picker, ui]
        assert html.count("<script") == 3  # Includes the inert JSON data block.
        hashes = {
            "'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'"
            for script in (ui, picker)
        }
        policy = html.split("script-src ", 1)[1].split(";", 1)[0]
        assert set(policy.split()) == hashes
        data = html.split('id="data">', 1)[1].split("</script>", 1)[0]
        return json.loads(data)

    first, second = generate("first.html"), generate("second.html")
    assert first["pair_id"] != second["pair_id"]
    assert first["trial"] == second["trial"]
    assert first["schema"] == 2
    assert first["site"] == "journal"
    assert first["task_count"] == len(first["tasks"]) == 8
    assert first["rubric"] == translation.RUBRIC
    with pytest.raises(ValueError, match="Site"):
        translation.prepare_trial(corpus, None, tmp_path / "bad.html", site="studio")
    for invalid in ("../journal", "j" * 33):
        with pytest.raises(ValueError, match="anonymous"):
            translation.prepare_trial(corpus, None, tmp_path / "bad.html", site=invalid)


def test_quality_counts_all_completed_rows_but_only_approved_pairs_are_timed(samples):
    a, b = samples["journal"]
    report = translation.paired(b, a)
    assert report["source"] == "synthetic"
    assert report["tasks"] == 8
    assert report["pairs"] == 6
    assert report["skipped_pairs"] == report["rejected_pairs"] == 1
    assert report["quality"]["manual"]["passed"] == 8
    assert report["quality"]["model"] == {
        "completed": 7,
        "passed": 6,
        "rejected": 1,
        "skipped": 1,
        "acceptance_rate": 0.8571,
        "failed_criteria": {"meaning": 0, "facts": 1, "style": 0},
    }
    assert report["manual"]["total_ms"] == 238700
    assert report["editor_with_draft"]["total_ms"] == 145900
    assert report["including_inference"]["total_ms"] == 152600
    assert report["paired_saving_ms"] == 86100
    assert report["median_paired_saving_ms"] == 12895
    assert report["saving_percent"] == 36.07
    assert all(key not in report for key in ("pair_id", "trial", "results"))
    studio = translation.paired(*samples["studio"])
    assert studio["rejected_pairs"] == 2
    assert studio["saving_percent"] == -3.55


def test_multiple_session_pairs_use_anonymous_id_and_source(samples):
    a, b = samples["journal"]
    c, d = deepcopy((a, b))
    c["pair_id"] = d["pair_id"] = "c" * 32
    report = translation.summarize_sessions([c, b, d, a], site="journal")
    assert report["session_pairs"] == 2
    assert report["pairs"] == 12
    assert report["paired_saving_ms"] == 172200
    c["source"] = d["source"] = "pilot"
    with pytest.raises(ValueError, match="Mixed"):
        translation.summarize_sessions([c, b, d, a], site="journal")
    for bad in ([], [a], [b, b], [a, b, c], [a, b, a, b], samples["studio"]):
        with pytest.raises(ValueError):
            translation.summarize_sessions(bad, site="journal")


def test_no_publishable_pairs_means_no_savings_estimate(samples):
    for session in samples["journal"]:
        for row in session["results"]:
            if row["mode"] == "model":
                row.update(skipped=True, quality=None, editor_ms=None)
            else:
                row["quality"]["meaning"] = False
    report = translation.paired(*samples["journal"])
    assert report["pairs"] == 0
    assert report["skipped_pairs"] == report["excluded"] == 8
    assert report["quality"]["model"]["acceptance_rate"] is None
    assert report["quality"]["manual"]["acceptance_rate"] == 0
    assert report["quality"]["manual"]["rejected"] == 8
    assert report["manual"] is report["paired_saving_ms"] is report["saving_percent"] is None


@pytest.mark.parametrize(
    "fields",
    [
        {"rubric": "other"},
        {"schema": 2.0},
        {"source": "pilot"},
        {"site": "studio"},
        {"trial": "2" * 64},
        {"pair_id": "c" * 32},
        {"task_count": 6},
        {"model": "other"},
        {"editor": "name"},
    ],
)
def test_requires_matched_anonymous_sessions(samples, fields):
    a, b = samples["journal"]
    a.update(fields)
    with pytest.raises(ValueError):
        translation.paired(a, b)


@pytest.mark.parametrize(
    "fields",
    [
        {"id": True},
        {"mode": "manual"},
        {"answer": "private"},
        {"skipped": 0},
        {"skipped": True},
        {"editor_ms": None},
        {"editor_ms": True},
        {"editor_ms": 0},
        {"model_ms": -1},
        {"model_ms": float("nan")},
        {"model_ms": float("inf")},
        {"quality": None},
        {"quality": {"meaning": True}},
        {"quality": {"meaning": 1, "facts": True, "style": True}},
    ],
)
def test_invalid_task_cannot_be_used_for_timing(samples, fields):
    a, b = samples["journal"]
    a["results"][0].update(fields)
    with pytest.raises(ValueError):
        translation.paired(a, b)


def test_cannot_swap_groups_or_truncate_a_trial(samples):
    a, b = samples["journal"]
    with pytest.raises(ValueError):
        translation.paired({**a, "group": "B"}, {**b, "group": "A"})
    for session in [a, b]:
        session["results"].pop()
        session["task_count"] -= 1
    with pytest.raises(ValueError):
        translation.paired(a, b)
