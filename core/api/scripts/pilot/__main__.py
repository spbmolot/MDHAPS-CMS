"""Run from core/api with python -m scripts.pilot."""
import argparse
import asyncio
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path

from . import bench, metrics, models, site

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    fetch = commands.add_parser("models")
    load = commands.add_parser("load")
    search = commands.add_parser("search")
    translate = commands.add_parser("translation")
    translate.add_argument("--site", help="Anonymous site code for reviewed A/B sessions")
    compare = commands.add_parser("compare-search", help="Benchmark RU/EN on separate sites")
    compare.add_argument("--data", nargs="+", type=Path)
    summary = commands.add_parser("report", help="Combine reviewed sessions and search metrics")
    summary.add_argument("--search", type=Path, required=True)
    summary.add_argument("--translations", type=Path, nargs="+")
    summary.add_argument("--builder", type=Path, nargs="+")
    summary.add_argument(
        "--demo", action="store_true", help="Use synthetic sessions for journal and studio"
    )
    summary.add_argument("--html", type=Path, help="Also write an offline HTML summary")
    sessions = commands.add_parser("sessions")
    sessions.add_argument("files", nargs=2, type=Path)
    for cmd in (fetch, search, compare, translate):
        cmd.add_argument("--models", type=Path, required=True)
    for cmd in (search, translate):
        cmd.add_argument("--data", type=Path, default=HERE / "control.json")
    for cmd in (search, compare, translate, load, summary):
        cmd.add_argument("--out", type=Path, required=True)
    for cmd in (search, compare):
        cmd.add_argument("--ratio", type=float, default=0.5)
        cmd.add_argument("--repeats", type=int, default=3)
    load.add_argument("--site-db", required=True, type=Path)
    load.add_argument("--scale", type=int, default=1)
    load.add_argument("--tick", type=float, default=60)
    load.add_argument("--delay", type=int, default=250)
    load.add_argument("--waves", type=int, default=30)
    load.add_argument("--readers", type=int, default=8)
    args = parser.parse_args()
    if args.action == "sessions":
        from .translation import paired

        print(
            json.dumps(
                paired(*(json.loads(path.read_text("utf-8")) for path in args.files)), indent=2
            )
        )
        return
    if args.action == "models":
        for name in models.FILES:
            models.prepare(args.models, name, download=True)
        return
    if args.out.exists():
        parser.error("Choose a new output file")
    if args.action in ("compare-search", "report"):
        try:
            if args.action == "compare-search":
                from .search_pilot import compare_sites

                result = compare_sites(args.data, args.models, args.repeats, args.ratio)
            else:
                from .dashboard import render
                from .report import compile_report

                if args.html and (args.html.exists() or args.html.resolve() == args.out.resolve()):
                    parser.error("Choose a new, separate HTML file")
                result = compile_report(
                    args.search, args.translations, args.builder, demo=args.demo
                )
                if args.html:
                    with args.html.open("x", encoding="utf-8") as output:
                        output.write(render(result))
            with args.out.open("x", encoding="utf-8") as output:
                json.dump(result, output, ensure_ascii=False, indent=2, allow_nan=False)
        except (ValueError, OSError, RuntimeError) as exc:
            parser.error(str(exc))
        return
    if args.action == "load":
        if (
            min(args.scale, args.delay, args.waves, args.readers) < 1
            or not 0.1 <= args.tick <= 3600
        ):
            parser.error("Expected positive load parameters and a 0.1–3600 second tick")
        shape = site.profile(args.site_db)
    else:
        dataset = json.loads(args.data.read_text("utf-8"))
        metrics.validate(dataset, allow_gaps=args.action == "translation")
        if args.action == "translation":
            from .translation import prepare_trial

            prepare_trial(dataset, args.models, args.out, site=args.site)
            return
        if not 0 < args.ratio <= 1 or args.repeats < 1:
            parser.error("Expected a ratio in (0,1] and at least one repetition")

    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        service = stack.enter_context(site.meili())
        if args.action == "search":
            endpoint = stack.enter_context(
                models.embeddings(args.models, {r["q"] for r in dataset["queries"]})
            )
            site.configure(root, service, 60, endpoint)
            report = asyncio.run(bench.compare(dataset, args.repeats, args.ratio))
        else:
            site.configure(root, service, args.tick)
            report = asyncio.run(
                bench.load(shape, args.scale, args.tick, args.delay, args.waves, args.readers)
            )
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2)
    print("Report written to", args.out)


if __name__ == "__main__":
    main()
