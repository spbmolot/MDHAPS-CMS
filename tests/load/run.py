"""Run the multi-process production-theme benchmark and failure drills."""
import argparse
import asyncio
import json
from contextlib import suppress
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from statistics import median
from time import monotonic

from burst import run_burst
from lab import Lab
from workload import load_profile, run_workload


def pool_window(before, after):
    """Calculate phase-local quantile upper bounds from disjoint, cumulative bins."""
    previous = {p["pid"]: p for p in before}
    common = [p for p in after if p["pid"] in previous]
    if len(common) != len(before) or len(common) != len(after):
        # In a kill/restart exercise, never subtract counters from different processes.
        return {"processes_changed": True}

    def change(key):
        total = 0
        bounds = common[0]["bounds_ms"]
        buckets = [0] * (len(bounds) + 1)
        for end in common:
            start = previous[end["pid"]][key]
            total += end[key]["total_ms"] - start["total_ms"]
            for i, value in enumerate(end[key]["counts"]):
                buckets[i] += value - start["counts"][i]
        n = sum(buckets)
        result = {"count": n, "total_ms": round(total, 2)}
        for percentile in [50, 95, 99]:
            rank = ceil(n * percentile / 100)
            bound = None
            if n:
                for limit, count in zip(bounds, buckets):
                    rank -= count
                    if rank <= 0:
                        bound = limit
                        break
            result[f"p{percentile}_upper_ms"] = bound
        return result

    return {
        "wait": change("wait"),
        "acquire": change("acquire"),
        "timeouts": sum(p["timeouts"] - previous[p["pid"]]["timeouts"] for p in common),
    }


def summarize_memory(samples):
    def summarize(key):
        values = [s[key] for s in samples]
        window = min(30, max(1, len(values) // 2))
        return {
            "start_mib": values[0],
            "peak_mib": max(values),
            "end_mib": values[-1],
            "median_growth_mib": round(
                median(values[-window:]) - median(values[:window]), 2
            ),
            "window_samples": window,
        }

    return {key: summarize(key) for key in ("api", "theme")}


class Monitor:
    def __init__(self, lab):
        self.lab = lab
        self.started = monotonic()
        self.samples = []
        self.phase = None
        self.edges = {}

    def sample(self):
        values = {k: round(v / 1024**2, 2) for k, v in self.lab.rss().items()}
        self.samples.append(
            {"t": round(monotonic() - self.started, 2), "phase": self.phase, **values}
        )

    async def watch(self):
        while True:
            self.sample()
            await asyncio.sleep(1)

    def event(self, name, active):
        print(
            datetime.now(UTC).isoformat(),
            name,
            "started" if active else "finished",
            flush=True,
        )
        if active:
            self.phase = name
        self.sample()
        if not active:
            self.phase = None
        self.edges.setdefault(name, []).append(asyncio.create_task(self.lab.pools()))

    async def collect(self):
        phases = {}
        for name, edges in self.edges.items():
            before, after = await asyncio.gather(*edges)
            phases[name] = {
                "pool": pool_window(before, after),
                "before": before,
                "after": after,
                "rss": summarize_memory(
                    [s for s in self.samples if s["phase"] == name]
                ),
            }
        return phases


async def run(args):
    report = {
        "started": datetime.now(UTC).isoformat(),
        "ok": False,
        "budget_mib_per_service": args.memory_mib,
        "workers": 2,
    }
    async with Lab() as lab:
        report["postgres"] = list(lab.db.get_server_version()[:3])
        report["scheduler_interval_seconds"] = float(
            lab.env["SCHEDULER_INTERVAL_SECONDS"]
        )
        report["lease_seconds"] = int(lab.env["SYNC_LEASE_SECONDS"])
        report["pool_per_process"] = {
            key: int(lab.env[key])
            for key in (
                "DB_POOL_SIZE",
                "DB_POOL_MAX_OVERFLOW",
                "DB_POOL_TIMEOUT_SECONDS",
            )
        }
        monitor = Monitor(lab)
        task = asyncio.create_task(monitor.watch())
        try:
            if "mixed" in args.scenarios:
                profile = load_profile(args.profile)
                if any(
                    phase.name in {"seed", "burst", "faults"}
                    for phase in profile.phases
                ):
                    raise ValueError("Reserved phase name")
                report["profile"] = profile.model_dump(mode="json", exclude={"queries"})
                report["profile"]["query_weights"] = {
                    language: list(weights.values())
                    for language, weights in profile.queries.items()
                }
                report["mixed"] = await run_workload(
                    api=lab.api,
                    site=lab.site,
                    email=lab.email,
                    password=lab.password,
                    profile=args.profile,
                    on_phase=monitor.event,
                )
                await lab.drain()
                await lab.ensure_admin()
                report["metrics"] = await monitor.collect()
            if "burst" in args.scenarios:
                monitor.event("burst", True)
                report["burst"] = await run_burst(lab, count=args.count)
                monitor.event("burst", False)
                report["metrics"] = await monitor.collect()
            if "faults" in args.scenarios:
                from faults import run_faults

                monitor.event("faults", True)
                await monitor.edges["faults"][0]
                report["faults"] = await run_faults(lab)
                monitor.event("faults", False)
            report["metrics"] = await monitor.collect()
            report["rss"] = summarize_memory(monitor.samples)
            report["finished"] = datetime.now(UTC).isoformat()
            report["ok"] = (
                all(report[name]["ok"] for name in args.scenarios)
                and all(
                    group["peak_mib"] <= args.memory_mib
                    for group in report["rss"].values()
                )
                and all(
                    p["pool"].get("timeouts", 0) == 0
                    for p in report["metrics"].values()
                )
            )
        finally:
            report["samples_mib"] = monitor.samples
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            args.output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    return report["ok"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    choices = ["mixed", "burst", "faults"]
    cli.add_argument("--scenarios", choices=choices, nargs="+", default=choices)
    cli.add_argument("--profile", type=Path)
    cli.add_argument("--count", type=int, default=101)
    cli.add_argument("--memory-mib", type=int, default=1024)
    cli.add_argument("--output", required=True, type=Path)
    raise SystemExit(0 if asyncio.run(run(cli.parse_args())) else 1)
