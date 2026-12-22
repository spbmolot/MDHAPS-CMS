"""Pilot logic stays testable without local model files or Docker."""
import json
import sqlite3

import pytest

from scripts.pilot import metrics, site, translation
from scripts.pilot.__main__ import HERE


@pytest.fixture
def corpus():
    return json.loads((HERE / "control.json").read_text("utf-8"))


def test_control_covers_both_languages(corpus):
    metrics.validate(corpus)
    assert len(corpus["documents"]) == 12
    assert len(corpus["queries"]) == 48
    assert corpus["source"] == "control"


@pytest.mark.parametrize("corruption", ["labels", "duplicate", "missing_language"])
def test_bad_judgments(corpus, corruption):
    if corruption == "labels":
        corpus["queries"][0]["relevant"] = ["unavailable"]
    if corruption == "duplicate":
        corpus["queries"].append(corpus["queries"][0])
    if corruption == "missing_language":
        corpus["queries"] = [row for row in corpus["queries"] if row["locale"] == "ru"]
    with pytest.raises(ValueError):
        metrics.validate(corpus)


def test_top_five_does_not_reward_duplicates_or_sixth_place():
    assert metrics.score(["x", "a", "a", "c", "d", "b"], ["a", "b"]) == {
        "precision_at_5": 0.2,
        "hit_at_5": 1,
        "hit_at_1": 0,
    }
    assert metrics.score([], ["a"])["precision_at_5"] == 0
    assert metrics.score(["a"], ["a"])["hit_at_1"] == 1
    assert metrics.latency(range(20, 0, -1)) == {
        "n": 20,
        "median_ms": 10.5,
        "p95_ms": 19,
        "max_ms": 20,
    }
    with pytest.raises(ValueError):
        metrics.latency([])


def test_profile_only_uses_aggregates(tmp_path):
    path = tmp_path / "source.db"
    with sqlite3.connect(path) as db:
        db.executescript(
            """
        CREATE TABLE content(id,content_type_id,status,fields);
        CREATE TABLE content_translations(content_id,status);
        INSERT INTO content VALUES(1,'post','published','PRIVATE'),(2,'page','draft','x');
        INSERT INTO content_translations VALUES(1,'published'),(2,'published');
        """
        )
    db.close()
    before = path.read_bytes()
    shape = site.profile(path)
    assert path.read_bytes() == before
    assert shape["translations"] == 1
    rows = list(site.synthetic(shape, 10))
    assert len(rows) == 20
    assert sum(bool(row[3]) for row in rows) == 10
    assert "PRIVATE" not in str(shape) + str(rows)
    with pytest.raises(sqlite3.OperationalError):
        site.profile(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()


def test_generated_trial_escapes_markup_and_omits_reference(tmp_path, monkeypatch, corpus):
    monkeypatch.setattr(translation, "translator", lambda _: lambda text: "Черновик")
    corpus["documents"][0]["en"]["body"] = "</script><img src=x>"
    path = tmp_path / "trial.html"
    translation.prepare_trial(corpus, None, path)
    html = path.read_text("utf-8")
    assert "</script><img" not in html
    assert "PILOT_DATA" not in html
    assert corpus["documents"][0]["ru"]["body"] not in html
    assert metrics.distance("дом", "дома") == 1
    assert metrics.distance("слово", "слово") == 0


def test_session_analysis_uses_only_matched_texts():
    def session(group, mode):
        return dict(
            group=group,
            trial="x",
            source="control",
            model="mt",
            results=[
                dict(
                    id=1,
                    mode=mode,
                    skipped=False,
                    editor_ms=120 if mode == "model" else 300,
                    model_ms=20,
                ),
                dict(id=2, mode=mode, skipped=group == "B", editor_ms=200, model_ms=10),
            ],
        )

    a, b = session("A", "model"), session("B", "manual")
    result = translation.paired(a, b)
    assert result["pairs"] == result["excluded"] == 1
    assert result["including_inference"]["total_ms"] == 140
    assert result["manual"]["total_ms"] == 300
    with pytest.raises(ValueError):
        translation.paired(a, a)
    with pytest.raises(ValueError):
        translation.paired(a, dict(b, trial="something else"))
    b["results"][0]["editor_ms"] = -2
    with pytest.raises(ValueError):
        translation.paired(a, b)
