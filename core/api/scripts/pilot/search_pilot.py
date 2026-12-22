"""Compare two or more editorial sites without combining corpora or exposing queries."""

import asyncio
import json
import logging
import multiprocessing
import re
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import bench, metrics, models, site

CORPORA = Path(__file__).resolve().parent / "corpora"
DEFAULT_DATA = [CORPORA / "journal.json", CORPORA / "studio.json"]
MODES = ("keyword", "hybrid")
MEASURES = ("hit_at_5", "empty_rate", "gap_nonempty_rate", "p50_ms", "p95_ms", "p99_ms")


def read_corpora(paths):
    datasets = {}
    for number, path in enumerate(DEFAULT_DATA if paths is None else paths, 1):
        try:
            dataset = json.loads(path.read_text(encoding="utf-8-sig"))
            metrics.validate(dataset, allow_gaps=True)
            code = dataset["site"]
            if not re.fullmatch("[a-z][a-z0-9-]{0,31}", code) or code in datasets:
                raise ValueError("Expected a unique site code")
            for query in dataset["queries"]:
                weight = query.get("weight", 1)
                if isinstance(weight, bool) or not isinstance(weight, int) or weight <= 0:
                    raise ValueError("Expected a positive integer weight")
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            # Never interpolate a term, label, document or parse error with input text.
            reason = str(exc) if type(exc) is ValueError else "Check JSON fields and types"
            raise ValueError(f"Invalid search corpus #{number}. {reason}") from None
        datasets[code] = dataset

    if len(datasets) < 2:
        raise ValueError("Supply at least two sites")
    if len({dataset["source"] for dataset in datasets.values()}) != 1:
        raise ValueError("Do not mix control and pilot corpora")
    return datasets


def _rate(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def _summarize(queries, rows, repeats):
    """One observation per query per round. Never expand frequency counts into copies."""
    counts = Counter(row["index"] for row in rows)
    if counts != {index: repeats for index in queries}:
        raise ValueError("Missing or duplicated query observations")

    weights = {index: q.get("weight", 1) for index, q in queries.items()}
    total = sum(weights.values())
    answerable = sum(weights[i] for i, query in queries.items() if query["relevant"])
    hits = empty = gap_nonempty = 0
    durations = []
    for row in rows:
        i = row["index"]
        weight = weights[i]
        durations.append((row["ms"], weight))
        if not row["hits"]:
            empty += weight
        elif not queries[i]["relevant"]:
            gap_nonempty += weight
        elif row["hit_at_5"]:
            hits += weight

    durations.sort()

    def percentile(p):
        rank = (p * total * repeats + 99) // 100
        for duration, weight in durations:
            rank -= weight
            if rank <= 0:
                return round(duration, 3)
        raise ValueError("Missing latency observations")

    return {
        "queries": len(queries),
        "weight": total,
        "answerable_queries": sum(bool(q["relevant"]) for q in queries.values()),
        "answerable_weight": answerable,
        "requests": len(rows),
        "hit_at_5": _rate(hits, answerable * repeats),
        "empty_rate": _rate(empty, total * repeats),
        "gap_nonempty_rate": _rate(gap_nonempty, (total - answerable) * repeats),
        **{f"p{p}_ms": percentile(p) for p in (50, 95, 99)},
    }


def summarize_site(dataset, rows, repeats):
    if len(rows) != len(dataset["queries"]) * repeats * len(MODES):
        raise ValueError("Unexpected sample count")
    summary = {}
    for lang in ("ru", "en"):
        queries = {i: q for i, q in enumerate(dataset["queries"]) if q["locale"] == lang}
        modes = {}
        for mode in MODES:
            observed = [r for r in rows if r["locale"] == lang and r["mode"] == mode]
            modes[mode] = _summarize(queries, observed, repeats)
        modes["delta"] = {
            key: round(modes["hybrid"][key] - modes["keyword"][key], 6)
            if modes["keyword"][key] is not None
            else None
            for key in MEASURES
        }
        summary[lang] = modes
    return {"documents": len(dataset["documents"]), "summary": summary}


def _run_site(dataset, models_dir, repeats, ratio, root):
    # This dedicated worker owns app configuration and does not send raw data to the caller.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    queries = {row["q"] for row in dataset["queries"]}
    with models.embeddings(models_dir, queries) as endpoint, site.meili() as service:
        site.configure(root, service, 60, endpoint)
        report = asyncio.run(bench.compare(dataset, repeats, ratio))
    return summarize_site(dataset, report["samples"], repeats)


def compare_sites(paths, models_dir, repeats=3, ratio=0.5):
    """Use a fresh application process, SQLite and private Meili container per site."""
    if (
        isinstance(repeats, bool)
        or not isinstance(repeats, int)
        or repeats < 1
        or isinstance(ratio, bool)
        or not isinstance(ratio, int | float)
        or not 0 < ratio <= 1
    ):
        raise ValueError("Expected positive repetitions and a ratio in (0, 1]")
    datasets = read_corpora(paths)
    sites = {}
    for code, dataset in datasets.items():
        # An imported API holds references to cached settings. Never reuse its process.
        # On Windows the worker must release all SQLite handles before cleanup.
        with (
            tempfile.TemporaryDirectory() as temp,
            ProcessPoolExecutor(
                max_workers=1, mp_context=multiprocessing.get_context("spawn")
            ) as worker,
        ):
            job = worker.submit(
                _run_site, dataset, models_dir, repeats, ratio, Path(temp).resolve()
            )
            try:
                sites[code] = job.result()
            except Exception as exc:
                raise RuntimeError(
                    f"Search comparison failed for {code} ({type(exc).__name__})"
                ) from None
    return {
        "source": next(iter(datasets.values()))["source"],
        "model": models.E5,
        "ratio": ratio,
        "repeats": repeats,
        "sites": sites,
    }
