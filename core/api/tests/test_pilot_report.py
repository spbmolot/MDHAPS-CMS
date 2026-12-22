"""Cross-site integrity, safe exports and decision rules for the pilot."""

import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

from scripts.pilot import __main__, dashboard, report
from scripts.pilot.search_pilot import summarize_site


@pytest.fixture
def sample():
    queries = [{"locale": lang, "relevant": ["a"]} for lang in ("ru", "en")]
    rows = [
        {
            "index": i,
            "locale": q["locale"],
            "mode": mode,
            "ms": 5 + i,
            "hit_at_5": True,
            "hits": ["a"],
        }
        for i, q in enumerate(queries)
        for mode in ("keyword", "hybrid")
    ]
    search = {
        "source": "control",
        "model": "multilingual-e5-small",
        "repeats": 1,
        "ratio": 0.5,
        "sites": {
            site: summarize_site({"documents": ["a"], "queries": queries}, rows, 1)
            for site in ("journal", "studio")
        },
    }
    groups = report._read(report.HERE / "translation-demo.json")
    trials = [trial for group in groups.values() for trial in group]
    return search, trials, report._read(report.HERE / "builder-demo.json")


def test_demo_round_trip(sample, tmp_path, monkeypatch):
    search, trials, pages = sample
    path = tmp_path / "search.json"
    path.write_text(json.dumps(search), "utf-8")
    out, html = tmp_path / "summary.json", tmp_path / "index.html"
    args = [
        "pilot",
        "report",
        "--demo",
        "--search",
        str(path),
        "--out",
        str(out),
        "--html",
        str(html),
    ]
    monkeypatch.setattr(sys, "argv", args)
    __main__.main()
    result = json.loads(out.read_text("utf-8"))
    assert result == report.aggregate(search, trials, pages, demo=True)
    assert result["source"] == "synthetic" and result["search"]["source"] == "control"
    journal = result["sites"]["journal"]
    assert journal["builder"]["second_page"]["median_ms"] == 301000
    assert journal["builder"]["mismatch_rate"] == 0.5
    assert journal["builder"]["failure_rate"] == 0.333333
    assert journal["builder"]["reuse_rate"] == 0.636364
    assert journal["translation"]["pairs"] == 6
    assert journal["translation"]["saving_percent"] > 0
    assert result["sites"]["studio"]["translation"]["saving_percent"] < 0
    priorities = result["priorities"]
    assert [p["code"] for p in priorities] == ["media", "import", "preview", "layout"]
    assert priorities[0]["total_ms"] == 431000
    assert priorities[0]["sites"]["studio"]["count"] == 8
    text = html.read_text("utf-8")
    assert "смоделированы" in text
    picker = (Path(__file__).resolve().parents[3] / "packages/appearance/accent.js").read_text(
        "utf-8"
    )
    digest = base64.b64encode(hashlib.sha256(picker.encode()).digest()).decode()
    assert re.findall(r"<script\b[^>]*>(.*?)</script>", text, re.S) == [picker]
    assert f"default-src 'none'; script-src 'sha256-{digest}';" in text
    for key in (trials[0]["pair_id"], pages[0]["session_id"], trials[0]["trial"]):
        assert key not in text and key not in out.read_text("utf-8")
    with pytest.raises(SystemExit):
        __main__.main()
    assert html.read_text("utf-8") == text


@pytest.mark.parametrize("source", ["control", "pilot"])
def test_measured_files_without_samples_do_not_imply_zero(sample, source, tmp_path):
    search, trials, pages = sample
    search["source"] = source

    def write(name, row):
        path = tmp_path / name
        path.write_text(json.dumps(row), "utf-8-sig")
        return path

    for page in pages:
        page.update(
            source=source,
            preview_checks=0,
            preview_mismatches=0,
            import_attempts=0,
            import_failures=0,
            costs=[],
            blocks=0,
            reused_sections=0,
        )
    pages[0]["costs"] = [{"code": "text", "category": "block", "count": 1, "total_ms": 999999}]
    result = report.compile_report(
        write("search.json", search),
        [write(f"t{i}.json", dict(t, source=source)) for i, t in enumerate(reversed(trials))],
        [write(f"p{i}.json", p) for i, p in enumerate(pages)],
    )
    assert result["source"] == source
    assert not result["priorities"]
    data = result["sites"]["studio"]["builder"]
    assert data["reuse_rate"] is data["failure_rate"] is data["mismatch_rate"] is None
    assert "Повторяющихся операций пока нет" in dashboard.render(result)


@pytest.mark.parametrize(
    "change",
    [
        {"preview_checks": 0, "preview_mismatches": 1},
        {"import_attempts": 0, "import_failures": 1},
        {"elapsed_ms": True},
        {"elapsed_ms": 0},
        {"elapsed_ms": 86400001},
        {"blocks": 0},
        {"session_id": "wrong"},
        {"raw_title": "sensitive text"},
        {"site": "<script>"},
        {"costs": [{"category": "block", "code": "import", "count": 1, "total_ms": 1}]},
        {"costs": [{"category": "block", "code": "layout", "count": 0, "total_ms": 1}]},
        {"costs": [{"category": "block", "code": "media", "count": 1, "total_ms": 1}] * 2},
    ],
)
def test_reject_bad_sessions_without_echoing_text(sample, change):
    sample[2][0].update(change)
    with pytest.raises(ValueError, match="builder") as error:
        report.aggregate(*sample, demo=True)
    assert "sensitive text" not in str(error.value)


@pytest.mark.parametrize(
    "mutation", ["delta", "raw", "hit", "latency", "locale", "site", "sample", "gaps", "empty"]
)
def test_reject_inconsistent_search(sample, mutation):
    site = sample[0]["sites"]["journal"]["summary"]
    row = site["ru"]["hybrid"]
    if mutation == "delta":
        site["ru"]["delta"]["hit_at_5"] = 1
    elif mutation == "raw":
        row["terms"] = ["private text"]
    elif mutation == "hit":
        row["hit_at_5"] = float("nan")
    elif mutation == "latency":
        row["p95_ms"] = 10
        site["ru"]["delta"]["p95_ms"] = 5
    elif mutation == "gaps":
        for mode in ("keyword", "hybrid"):
            site["ru"][mode].update(weight=2, gap_nonempty_rate=0.0)
        site["ru"]["delta"]["gap_nonempty_rate"] = 0.0
    elif mutation == "empty":
        for mode in ("keyword", "hybrid"):
            site["ru"][mode]["empty_rate"] = 1.0
    elif mutation == "locale":
        del site["en"]
    elif mutation == "site":
        del sample[0]["sites"]["studio"]
    else:
        row["weight"] += 1
    with pytest.raises(ValueError, match="search") as error:
        report.aggregate(*sample, demo=True)
    assert "private text" not in str(error.value)


def test_demo_builder_exports_override_only_the_sample_pages(sample, tmp_path):
    search, _, pages = sample
    path = tmp_path / "search.json"
    path.write_text(json.dumps(search), "utf-8")
    uploads = []
    for index, item in enumerate(pages[::2]):
        target = tmp_path / f"page{index}.json"
        target.write_text(json.dumps(item), "utf-8")
        uploads.append(target)
    result = report.compile_report(path, builder=uploads, demo=True)
    assert result["sites"]["studio"]["builder"]["second_page"]["n"] == 1
    assert result["sites"]["journal"]["builder"]["blocks"] == pages[0]["blocks"]
    assert result["source"] == "synthetic"


def test_mixed_sources_missing_sites_and_duplicates(sample):
    search, trials, pages = sample
    with pytest.raises(ValueError, match="Duplicate builder"):
        report.aggregate(search, trials, pages + pages, demo=True)
    with pytest.raises(ValueError, match="sites must match"):
        report.aggregate(search, trials, pages[:2], demo=True)
    with pytest.raises(ValueError, match="sources"):
        report.aggregate(search, trials, pages)
    with pytest.raises(ValueError, match="session files"):
        report.compile_report(None, ["one"], demo=True)
    with pytest.raises(ValueError, match="Provide both"):
        report.compile_report(None)
    search["source"] = "pilot"
    with pytest.raises(ValueError, match="control"):
        report.aggregate(search, trials, pages, demo=True)
