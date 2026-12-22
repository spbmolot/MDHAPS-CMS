"""Run the full Playwright suite without publishing credentials or browser captures."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "tests/e2e"


def locations(suites):
    for suite in suites:
        yield from locations(suite.get("suites", []))
        for spec in suite["specs"]:
            if spec["ok"]:
                continue
            name = spec["file"]
            if not re.fullmatch(r"[a-z0-9_-]+\.spec\.ts", name) or not (SPECS / name).is_file():
                continue
            line = int(spec["line"])
            for test in spec["tests"]:
                for result in test["results"]:
                    error = result.get("errorLocation") or {}
                    if Path(error.get("file") or "") in (Path(name), SPECS / name):
                        line = int(error["line"])
            yield f"Failed at tests/e2e/{name}:{line}"


def summary(report):
    # Test titles, exceptions, stdout, attachments and even arbitrary paths can contain secrets.
    stats = report["stats"]
    totals = [f"{key}={int(stats[key])}" for key in ("expected", "unexpected", "skipped", "flaky")]
    totals.append(f"errors={len(report['errors'])}")
    return "\n".join(["Playwright " + " ".join(totals), *locations(report["suites"])])


def main():
    with tempfile.TemporaryDirectory(prefix="mdhaps-browser-") as directory:
        report = Path(directory) / "report.json"
        result = subprocess.run(
            [shutil.which("pnpm") or "pnpm", "exec", "playwright", "test", "--trace=off", "--reporter=json",
             "--output", str(Path(directory) / "results")],
            cwd=ROOT,
            env={**os.environ, "PLAYWRIGHT_JSON_OUTPUT_FILE": str(report)},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            message = summary(json.loads(report.read_bytes()))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            sys.exit("Playwright could not produce a valid report. Check the runner and web servers.")
    print(message)
    if step := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(step, "a", encoding="utf-8") as stream:
            stream.write("### Browser tests\n\n~~~text\n" + message + "\n~~~\n")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
