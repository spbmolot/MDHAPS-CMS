"""Validate full release evidence. A shorter diagnostic run cannot open the gate."""
import argparse
import json
import math
from pathlib import Path

from scale_scenario import TARGETS
from scale_mixed import READERS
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


def evaluate(report, *, strict=True, require_mixed=False):
    failures = []
    summary = []
    try:
        meta = report["meta"]
        runs = report["runs"]
        mixed = bool(meta.get("search") or meta.get("analytics") or "readers" in meta)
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
            # Older reports predate the final language checkpoint. A new
            # report must never pass while its last ten reads are pending.
            if ("public_read_locales" in meta or "view_ids" in meta) and (
                sorted(meta.get("public_read_locales", [])) != sorted(TEXT)
            ):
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
                if "view_ids" in meta or "view_ids" in row:
                    ids = row.get("view_ids", {})
                    if (
                        meta.get("view_ids") is not True
                        or not all(count_of(v) for v in ids.values())
                        or ids != {
                            "confirmed": successful["collect"],
                            "matched": successful["collect"],
                            "missing": 0,
                            "unconfirmed": 0,
                            "duplicates": 0,
                        }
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
            if (
                row["seo"]["verified"] != n
                or row["seo"]["final_state"] != "ready"
                or row["seo"]["generations"] < 2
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument(
        "--require-mixed",
        action="store_true",
        help="Require both themes, search, analytics, launch timings and successful preflight",
    )
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf8"))
    verdict = evaluate(report, require_mixed=args.require_mixed)
    if args.require_mixed and verdict["ok"] and "public_read_locales" in report["meta"]:
        try:
            directory = args.report.parent
            preflight = json.loads(
                (directory / "preflight-2.0.0.json").read_text(encoding="utf8")
            )
            samples = json.loads((directory / "public-read.json").read_text(encoding="utf8"))
            if preflight["status"] != "no_blockers_found" or [
                row["locale"] for row in samples
            ] != report["meta"]["public_read_locales"]:
                raise ValueError
        except (OSError, TypeError, ValueError, KeyError):
            verdict["failures"].append("missing or inconsistent release evidence")
            verdict["ok"] = False
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
