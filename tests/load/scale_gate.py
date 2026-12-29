"""Validate full release evidence. A shorter diagnostic run cannot open the gate."""
import argparse
import json
import math
from pathlib import Path

from scale_scenario import TARGETS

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


def evaluate(report, *, strict=True):
    failures = []
    summary = []
    try:
        meta = report["meta"]
        runs = report["runs"]
        if strict:
            if report["profile"] != "full" or (
                meta["posts"],
                meta["translations"],
                meta["languages"],
            ) != (100000, 820000, 10):
                failures.append("release data profile")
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
            if set(ops) != OPS:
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
            if strict and n == 32:
                for name, threshold in TARGETS.items():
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
            summary.append(
                dict(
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
    args = parser.parse_args()
    verdict = evaluate(json.loads(args.report.read_text(encoding="utf8")))
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
