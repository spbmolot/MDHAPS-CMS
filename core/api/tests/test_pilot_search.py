"""Multi-site search comparison. No Docker or models needed for these checks."""

import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest

from scripts.pilot import bench, metrics, search_pilot


def write_corpus(tmp_path, corpus):
    path = tmp_path / "input.json"
    path.write_text(json.dumps(corpus), encoding="utf-8-sig")
    return path


def test_demo_corpora_are_separate_bilingual_controls():
    data = search_pilot.read_corpora(None)
    assert set(data) == {"studio", "journal"}
    assert data["studio"]["documents"] != data["journal"]["documents"]
    for site in data.values():
        assert site["source"] == "control"
        for lang in ("ru", "en"):
            queries = [q for q in site["queries"] if q["locale"] == lang]
            assert any(not q["relevant"] for q in queries)
            assert any(q["relevant"] for q in queries)
            assert len({q["weight"] for q in queries}) > 1
        # Earlier single-site experiments do not score gaps.
        with pytest.raises(ValueError, match="relevance"):
            metrics.validate(site)


@pytest.mark.parametrize("weight", [0, -1, 0.5, True, "4", None])
def test_invalid_frequency_aborts_before_inference(tmp_path, weight):
    data = search_pilot.read_corpora(None)["studio"]
    data["queries"][0].update(weight=weight, q="PRIVATE")
    with pytest.raises(ValueError, match="#2.*weight") as exc:
        search_pilot.compare_sites(
            [search_pilot.DEFAULT_DATA[0], write_corpus(tmp_path, data)], None
        )
    assert "PRIVATE" not in str(exc.value)


def test_cross_site_validation(tmp_path):
    first, second = search_pilot.DEFAULT_DATA
    with pytest.raises(ValueError, match="at least two"):
        search_pilot.read_corpora([first])
    with pytest.raises(ValueError, match="unique site"):
        search_pilot.read_corpora([second, second])
    data = search_pilot.read_corpora(None)["studio"]
    data["source"] = "pilot"
    with pytest.raises(ValueError, match="mix"):
        search_pilot.read_corpora([first, write_corpus(tmp_path, data)])
    data["site"] = "PRIVATE @ site"
    with pytest.raises(ValueError, match="site code") as exc:
        search_pilot.read_corpora([first, write_corpus(tmp_path, data)])
    assert "PRIVATE" not in str(exc.value)


@pytest.mark.parametrize("bad", ["query", "labels", "unknown", "body", "json"])
def test_input_errors_do_not_reveal_raw_data(tmp_path, bad):
    data = search_pilot.read_corpora(None)["studio"]
    query = data["queries"][0]
    if bad == "query":
        query["q"] = "Private  text"
        data["queries"].append(dict(query, q=" private TEXT "))
    if bad == "labels":
        query["relevant"] = [data["documents"][0]["slug"]] * 2
    if bad == "unknown":
        query["relevant"] = ["PRIVATE"]
    if bad == "body":
        data["documents"][0]["ru"]["body"] = None
    path = write_corpus(tmp_path, data)
    if bad == "json":
        path.write_text("PRIVATE", encoding="utf-8")
    with pytest.raises(ValueError, match="corpus #2") as exc:
        search_pilot.read_corpora([search_pilot.DEFAULT_DATA[0], path])
    assert "private" not in str(exc.value).lower()


@pytest.mark.parametrize(
    "repeats,ratio", [(0, 0.5), (True, 0.5), (2, 0), (2, 1.1), (2, float("nan"))]
)
def test_invalid_parameters_fail_before_starting_services(repeats, ratio):
    with pytest.raises(ValueError):
        search_pilot.compare_sites(None, None, repeats, ratio)


def test_weighted_metrics_include_gaps_in_empty_rate_only_and_hide_terms():
    queries = [
        {"q": "PRIVATE-0", "locale": "en", "relevant": ["a"], "weight": 94},
        {"q": "PRIVATE-1", "locale": "en", "relevant": ["b"], "weight": 4},
        {"q": "PRIVATE-2", "locale": "en", "relevant": [], "weight": 2},
        {"q": "PRIVATE-3", "locale": "ru", "relevant": ["c"]},
    ]
    dataset = {"documents": [{}, {}, {}], "queries": queries}
    observations = []
    for _ in range(2):
        for mode, results in [
            ("keyword", [["a"], [], [], []]),
            ("hybrid", [["a"], ["b"], ["PRIVATE"], ["c"]]),
        ]:
            for i, hits in enumerate(results):
                observations.append(
                    dict(
                        index=i,
                        mode=mode,
                        locale=queries[i]["locale"],
                        ms=[2, 10, 50, 33][i],
                        hits=hits,
                        **metrics.score(hits, queries[i]["relevant"]),
                    )
                )
    summary = search_pilot.summarize_site(dataset, observations, 2)["summary"]
    assert "PRIVATE" not in json.dumps(summary)
    assert summary["en"]["keyword"] == {
        "queries": 3,
        "weight": 100,
        "answerable_queries": 2,
        "answerable_weight": 98,
        "requests": 6,
        "hit_at_5": round(94 / 98, 6),
        "empty_rate": 0.06,
        "gap_nonempty_rate": 0,
        "p50_ms": 2,
        "p95_ms": 10,
        "p99_ms": 50,
    }
    assert summary["en"]["delta"]["empty_rate"] == -0.06
    assert summary["en"]["delta"]["hit_at_5"] == round(4 / 98, 6)
    assert summary["en"]["delta"]["gap_nonempty_rate"] == 1
    assert summary["ru"]["delta"]["hit_at_5"] == 1
    assert summary["ru"]["delta"]["gap_nonempty_rate"] is None
    assert summary["ru"]["keyword"]["p50_ms"] == 33
    for rows in (observations[1:], [observations[1], *observations[1:]]):
        with pytest.raises(ValueError):
            search_pilot.summarize_site(dataset, rows, 2)


def test_weighted_quantile_uses_each_repeat_and_never_expands_frequencies():
    queries = {0: {"weight": 10**12, "relevant": []}}
    rows = [{"index": 0, "ms": ms, "hits": []} for ms in (5, 3, 1, 8)]
    measured = search_pilot._summarize(queries, rows, 4)
    assert measured["hit_at_5"] is None
    assert measured["empty_rate"] == 1
    assert measured["p50_ms"] == 3
    assert measured["p99_ms"] == 8


@pytest.mark.asyncio
async def test_comparison_rejects_incomplete_indexes_and_skips_warmup(monkeypatch):
    from app.services import search_indexer

    @asynccontextmanager
    async def local_api():
        yield None

    dataset = search_pilot.read_corpora(None)["journal"]
    reindex = AsyncMock(return_value=0)
    request = AsyncMock(return_value=({"hits": []}, 1))
    monkeypatch.setattr(search_indexer, "reindex", reindex)
    monkeypatch.setattr(bench, "populate", AsyncMock())
    monkeypatch.setattr(bench, "api", local_api)
    monkeypatch.setattr(bench, "request", request)
    with pytest.raises(RuntimeError, match="Incomplete search"):
        await bench.compare(dataset, 2, 0.5)
    request.assert_not_called()

    reindex.return_value = len(dataset["documents"])
    report = await bench.compare(dataset, 2, 0.5)
    per_round = len(dataset["queries"]) * 2
    assert request.await_count == 3 * per_round
    rows = report["samples"]
    assert len(rows) == 2 * per_round
    assert [row["mode"] for row in rows[:4]] == ["keyword", "hybrid", "hybrid", "keyword"]
    assert rows[per_round]["mode"] == "hybrid"
