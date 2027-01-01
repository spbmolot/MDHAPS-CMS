"""Validate full release evidence. A shorter diagnostic run cannot open the gate."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from scale_scenario import TARGETS
from scale_mixed import READERS
from scale_read import articles
from large_catalog import TEXT

OPS = {"list", "open", "save", "publish", "unpublish", "form", "read", "seo"}


def positive(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


def count_of(value, minimum=0):
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def valid_render_layout(meta):
    # Earlier reports did not record how workers shared listening sockets.
    # Validate the measured machine, not the one rereading the report.
    if "render_listener_workers" not in meta:
        return True
    workers = meta.get("render_workers")
    counts = meta["render_listener_workers"]
    system = meta.get("system")
    if not (
        isinstance(system, str)
        and system
        and count_of(workers)
        and workers <= 2
        and isinstance(counts, list)
        and all(count_of(n, 1) for n in counts)
    ):
        return False
    expected = [workers] if workers else []
    if workers == 2 and system.startswith("Windows"):
        expected = [1, 1]
    return (
        counts == expected
        and count_of(meta.get("editor_processes"), 1)
        and count_of(meta.get("api_processes"), 1)
        and meta["api_processes"] == 1 + meta["editor_processes"] + workers
    )


def valid_editor_cycles(n, ops, successful):
    # Every turn lists and opens a record. An unsuccessful preliminary
    # unpublish can skip the save even after a successful open.
    turns = ops["list"]["count"]
    skipped = successful["open"] - ops["save"]["count"]
    # Each editor publishes once per four turns, with a different offset.
    # Allow one partial cycle each and a missed slot for each failed turn.
    publishes = ops["publish"]["count"]
    missed = turns - successful["save"]
    return (
        turns == ops["open"]["count"]
        and 0 <= skipped <= ops["unpublish"]["errors"]
        and turns - 3 * n <= 4 * (publishes + missed)
        and 4 * publishes <= turns + 3 * n
        # A successful publish always triggers an unpublish attempt.
        # A previous failed attempt or an initially live record adds retries.
        and successful["publish"] <= ops["unpublish"]["count"]
        and successful["unpublish"] <= publishes + n
    )


def evaluate(report, *, strict=True, require_mixed=False):
    failures = []
    summary = []
    try:
        meta = report["meta"]
        runs = report["runs"]
        mixed = bool(meta.get("search") or meta.get("analytics") or "readers" in meta)
        if not valid_render_layout(meta):
            failures.append("render API layout")
        if require_mixed:
            if not mixed:
                failures.append("missing mixed workload")
            if meta.get("target_2_forecast") != "no_blockers_found":
                failures.append("upgrade preflight")
            launch = meta.get("launch_s")
            if (
                not isinstance(launch, list)
                or len(launch) != 2
                or not all(map(positive, launch))
            ):
                failures.append("launch review samples")
        ops_required = OPS | {"studio", "search", "collect"} if mixed else OPS
        if mixed:
            indexes = meta["search_documents"]
            if (
                meta["search"] is not True
                or meta["analytics"] is not True
                or set(indexes) != set(TEXT)
                or indexes["en"] != meta["posts"]
                or any(not count_of(n, 1) for n in indexes.values())
                or meta["themes"] != ["default", "studio"]
                or meta["readers"] != list(READERS)
            ):
                failures.append("mixed services")
        if strict:
            if report["profile"] != "full" or (
                meta["posts"],
                meta["translations"],
                meta["languages"],
            ) != (100000, 820000, 10):
                failures.append("release data profile")
            # Historical reports remain readable outside the release check.
            has_checkpoint = "public_read_locales" in meta or "view_ids" in meta
            if (require_mixed or has_checkpoint) and meta.get(
                "public_read_locales"
            ) != list(TEXT):
                failures.append("public language verification")
            if [(row["editors"], row["run"]) for row in runs] != [
                (n, r) for n in (32, 64) for r in (1, 2, 3)
            ]:
                failures.append("six ordered trials")
        elif not runs:
            failures.append("no trials")
        for row in runs:
            n = row["editors"]
            label = f"{n}/{row['run']}"
            ops = row["metrics"]
            if strict and (
                row["seconds"] != 1800
                or not positive(row["elapsed_s"])
                or row["elapsed_s"] < 1800
            ):
                failures.append(label + " duration")
            if set(ops) != ops_required:
                failures.append(label + " unexpected or missing operations")
                continue
            if (
                not count_of(n, 1)
                or n != row["active_editors"]
                or not count_of(row["min_saves"], 1)
                or n * row["min_saves"] > ops["save"]["count"] - ops["save"]["errors"]
                or ops["list"]["peak"] != n
            ):
                failures.append(label + " inactive editors")
            for name, item in ops.items():
                if not (
                    count_of(item["count"], 1)
                    and count_of(item["errors"])
                    and item["errors"] < item["count"]
                    and positive(item["p95_ms"])
                ):
                    failures.append(label + " invalid " + name)
            errors = sum(x["errors"] for x in ops.values())
            count = sum(x["count"] for x in ops.values())
            if not count or errors * 1000 >= count:
                failures.append(label + " error rate")
            if mixed:
                if not count_of(row["search_verified"]) or row["search_verified"] != n:
                    failures.append(label + " stale search versions")
                readers = row["readers"]
                if (
                    not count_of(row["run"], 1)
                    or row["run"] > len(READERS)
                    or readers != READERS[row["run"] - 1]
                ):
                    failures.append(label + " reader cohort")
                if (
                    not count_of(row["min_reads"], 1)
                    or not count_of(row["search_pending"])
                    or row["search_pending"]
                ):
                    failures.append(label + " inactive reader or pending index jobs")
                successful = {k: op["count"] - op["errors"] for k, op in ops.items()}
                if (
                    strict
                    and require_mixed
                    and not valid_editor_cycles(n, ops, successful)
                ):
                    failures.append(label + " editor workload")
                # Every reader attempts three Default pages and one Studio
                # page per cycle. Each may end with up to three extra attempts.
                if abs(3 * ops["studio"]["count"] - ops["read"]["count"]) > 3 * readers:
                    failures.append(label + " theme traffic mix")
                # A lost HTTP acknowledgement and a missing ClickHouse row are
                # different failures. Count both, without retrying a POST.
                page_reads = successful["read"] + successful["studio"]
                if (
                    page_reads != ops["collect"]["count"]
                    or page_reads != successful["collect"]
                    or row["min_reads"] * readers > page_reads
                ):
                    failures.append(label + " view delivery")
                if row["analytics"] != {
                    "views": successful["collect"],
                    "searches": successful["search"],
                }:
                    failures.append(label + " analytics reconciliation")
                if require_mixed or "view_ids" in meta or "view_ids" in row:
                    ids = row.get("view_ids", {})
                    expected_ids = {
                        "confirmed": successful["collect"],
                        "matched": successful["collect"],
                        "missing": 0,
                        "unconfirmed": 0,
                        "duplicates": 0,
                    }
                    if (
                        meta.get("view_ids") is not True
                        or not all(count_of(v) for v in ids.values())
                        or ids != expected_ids
                    ):
                        failures.append(label + " view identity reconciliation")
                if strict and (
                    successful["search"] < 850
                    or row["min_saves"] < 200
                    or row["min_reads"] < (1600 if readers == 1 else 200)
                ):
                    failures.append(label + " insufficient mixed traffic")
            if strict:
                if any(1000 * m["errors"] >= m["count"] for m in ops.values()):
                    failures.append(label + " operation errors")
                if (
                    ops["read"]["count"] < (150 if mixed else 900)
                    or ops["form"]["count"] < 170
                ):
                    failures.append(label + " insufficient traffic")
                limits = (
                    {**TARGETS, "studio": 1500, "search": 1500} if mixed else TARGETS
                )
                for name, threshold in limits.items():
                    if ops[name]["p95_ms"] > threshold:
                        failures.append(label + " " + name + " p95")
            checks = row["integrity"]
            if any(
                not count_of(checks[k]) or checks[k] != 0
                for k in [
                    "lost_changes",
                    "latest_mismatches",
                    "lost_forms",
                    "extra_forms",
                ]
            ):
                failures.append(label + " integrity")
            expected = sum(
                ops[k]["count"] - ops[k]["errors"]
                for k in ("save", "publish", "unpublish")
            )
            if (
                checks["confirmed_forms"]
                != ops["form"]["count"] - ops["form"]["errors"]
                or checks["confirmed_changes"] != expected
            ):
                failures.append(label + " acknowledgements")
            queue = row["queue"]
            outage = row["outage"]
            if (
                queue["drained"] is not True
                or not count_of(queue["end"]["pending"])
                or queue["end"]["pending"] != 0
                or not count_of(queue["peak"], 1)
                or not positive(queue["oldest_s"])
                or not count_of(outage["backlog"], 1)
                or not positive(outage.get("recovered_s"))
                or not 0
                < outage["stopped_at_s"]
                < outage["restart_at_s"]
                <= row["elapsed_s"]
                or (strict and outage["restart_at_s"] - outage["stopped_at_s"] < 29.9)
            ):
                failures.append(label + " worker recovery")
            if strict and require_mixed:
                if not count_of(outage.get("search_backlog"), 1) or not positive(
                    outage.get("search_recovered_s")
                ):
                    failures.append(label + " search recovery")
                modes = row["seo"].get("mode_polls", {})
                if (
                    not isinstance(modes, dict)
                    or not set(modes) <= {"full", "incremental"}
                    or not all(count_of(value) for value in modes.values())
                    or not modes.get("incremental")
                    or sum(modes.values()) != ops["seo"]["count"] - ops["seo"]["errors"]
                    or row["seo"].get("final_mode") != "incremental"
                ):
                    failures.append(label + " SEO mode")
            generations = row["seo"]["generations"]
            if (
                row["seo"]["verified"] != n
                or row["seo"]["final_state"] != "ready"
                or not count_of(generations, 2)
                or generations > ops["seo"]["count"] - ops["seo"]["errors"]
            ):
                failures.append(label + " incremental SEO")
            delivery = {}
            if mixed:
                delivery = dict(
                    page_reads=page_reads,
                    collect_attempts=ops["collect"]["count"],
                    collect_confirmed=successful["collect"],
                    views_recorded=row["analytics"]["views"],
                    searches_confirmed=successful["search"],
                    searches_recorded=row["analytics"]["searches"],
                )
                if "view_ids" in row:
                    delivery["view_ids"] = row["view_ids"]
            summary.append(
                dict(
                    **delivery,
                    trial=label,
                    operations=count,
                    errors=errors,
                    error_rate=errors / count,
                    p95_ms={name: ops[name]["p95_ms"] for name in sorted(ops)},
                    peak_backlog=queue["peak"],
                    oldest_s=queue["oldest_s"],
                    recovered_s=outage.get("recovered_s"),
                    search_recovered_s=outage.get("search_recovered_s"),
                    seo_mode=row["seo"].get("final_mode"),
                    changes=checks["confirmed_changes"],
                    leads=checks["confirmed_forms"],
                )
            )
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        ZeroDivisionError,
        OverflowError,
    ):
        failures.append("invalid or incomplete evidence")
    return dict(
        ok=not failures, release_profile=strict, failures=failures, trials=summary
    )


def valid_preflight(meta, preflight):
    # The mixed fixture adds one Studio page to the editorial catalogue.
    return (
        preflight["forecast"] is True
        and preflight["target"]["cms"] == preflight["target"]["api"] == "2.0.0"
        and preflight["status"] == meta["target_2_forecast"] == "no_blockers_found"
        and preflight["blockers"] == preflight["unknowns"] == []
        and preflight["database"]["dialect"] == "postgresql"
        and count_of(preflight["content"])
        and count_of(preflight["translations"])
        and preflight["content"] == meta["posts"] + 1
        and preflight["translations"] == meta["translations"]
    )


def valid_public_reads(samples):
    if not isinstance(samples, list) or len(samples) != len(TEXT):
        return False
    for sample, (locale, slug, _) in zip(samples, articles(), strict=True):
        timings = sample["timings_ms"]
        if (
            sample["locale"] != locale
            or sample["slug"] != slug
            or not isinstance(timings, dict)
            or set(timings) != {"html", "post", "translation", "navigation"}
            or not all(map(positive, timings.values()))
        ):
            return False
    return True


def evaluate_bundle(report, directory, *, strict=True, require_mixed=False):
    """One check for both the load runner and the offline CLI."""
    verdict = evaluate(report, strict=strict, require_mixed=require_mixed)
    if require_mixed:
        try:
            meta = report["meta"]
            files = {
                name: (directory / name).read_bytes()
                for name in ("preflight-2.0.0.json", "public-read.json")
            }
            # Bind the two measurements to this run. Otherwise even valid
            # files from a different 100k installation could pass here.
            if meta["evidence_sha256"] != {
                name: hashlib.sha256(data).hexdigest() for name, data in files.items()
            }:
                raise ValueError
            if not valid_preflight(
                meta, json.loads(files["preflight-2.0.0.json"])
            ) or not valid_public_reads(json.loads(files["public-read.json"])):
                raise ValueError
        except (OSError, TypeError, ValueError, KeyError, OverflowError):
            verdict["failures"].append("missing or inconsistent release evidence")
            verdict["ok"] = False
    return verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument(
        "--require-mixed",
        action="store_true",
        help="Require both themes, search, verified views, launch timings, preflight and public reads",
    )
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf8"))
    verdict = evaluate_bundle(
        report, args.report.parent, require_mixed=args.require_mixed
    )
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
