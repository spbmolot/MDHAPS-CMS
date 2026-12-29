"""Check three anonymized pilot records. This is evidence review, never release approval."""
import argparse
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

KINDS = ("service", "publication", "catalog")
STEPS = ("permission", "transfer", "handover", "upgrade", "restore", "launch_review")
LIMITS = ("rto_seconds", "rpo_seconds")
COUNTS = ("critical_open", "confirmed_losses", "unexplained_omissions")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,63}")


def blank():
    return {
        kind: {
            "project": "",
            **dict.fromkeys(STEPS, ""),
            "submission": "",
            "publication": "",
            **dict.fromkeys(LIMITS),
            "start_utc": "",
            "days": [
                {"day": i, "record": "", **dict.fromkeys(COUNTS)} for i in range(1, 31)
            ],
        }
        for kind in KINDS
    }


def reference(value):
    return isinstance(value, str) and REF.fullmatch(value) is not None


def nonnegative(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def review(data, today):
    """Report only field names, never the submitted values or private evidence."""
    problems = []

    def problem(kind, field):
        problems.append(f"{kind}.{field}")

    projects = set()
    if not isinstance(data, dict) or set(data) != set(KINDS):
        return ["expected_three_pilots"]
    for kind in KINDS:
        pilot = data[kind]
        if not isinstance(pilot, dict):
            problem(kind, "invalid")
            continue
        project = pilot.get("project")
        if not reference(project) or project.lower() in projects:
            problem(kind, "distinct_project")
        else:
            projects.add(project.lower())
        for key in STEPS:
            if not reference(pilot.get(key)):
                problem(kind, key)
        if not any(reference(pilot.get(k)) for k in ("submission", "publication")):
            problem(kind, "submission_or_publication")
        for key in LIMITS:
            if not nonnegative(pilot.get(key)):
                problem(kind, key)
        try:
            start = date.fromisoformat(pilot.get("start_utc", ""))
            if today < start + timedelta(days=30):
                problem(kind, "observation_incomplete")
        except (TypeError, ValueError):
            problem(kind, "start_utc")

        days = pilot.get("days")
        if not isinstance(days, list) or len(days) != 30:
            problem(kind, "thirty_days_required")
            continue
        for i, row in enumerate(days, start=1):
            if (
                not isinstance(row, dict)
                or not nonnegative(row.get("day"))
                or row["day"] != i
                or not reference(row.get("record"))
            ):
                problem(kind, f"day_{i}.record")
                continue
            for key in COUNTS:
                value = row.get(key)
                # Earlier issues can be resolved. Losses and unexplained omissions
                # cannot be erased by reporting a clean final day.
                if not nonnegative(value) or (
                    value and (key != "critical_open" or i == 30)
                ):
                    problem(kind, f"day_{i}.{key}")
    return problems


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--template", type=Path, help="Create a new private, blank JSON document"
    )
    mode.add_argument("--check", type=Path, help="Review a completed document locally")
    args = cli.parse_args()
    if args.template:
        with args.template.open("x", encoding="utf-8") as stream:
            json.dump(blank(), stream, indent=2)
            stream.write("\n")
        return 0
    try:
        document = json.loads(args.check.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        cli.error("Unable to read pilot JSON")
    errors = review(document, datetime.now(UTC).date())
    print(
        json.dumps(
            {"complete": not errors, "approval": "manual", "missing_or_failed": errors},
            indent=2,
        )
    )
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
