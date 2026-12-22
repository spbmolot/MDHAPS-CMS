"""Join site-level aggregates only. No raw text, trial IDs or user names in the output."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .metrics import latency
from .models import E5
from .translation import summarize_sessions

HERE = Path(__file__).parent
OPERATIONS = {
    "layout": "block",
    "media": "block",
    "text": "block",
    "import": "integration",
    "sync": "integration",
    "preview": "automation",
    "publish": "automation",
    "translation": "automation",
}
SiteCode = Annotated[str, Field(pattern="^[a-z][a-z0-9-]{0,31}$")]
Rate = Annotated[float, Field(ge=0, le=1)]
Positive = Annotated[int, Field(ge=1)]
Count = Annotated[int, Field(ge=0)]
Duration = Annotated[int, Field(ge=1, le=86_400_000)]
Attempts = Annotated[int, Field(ge=0, le=1000)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Cost(Record):
    category: str
    code: str
    count: int = Field(ge=1, le=1000)
    total_ms: Duration

    @model_validator(mode="after")
    def known_operation(self):
        if OPERATIONS.get(self.code) != self.category:
            raise ValueError("Unknown operation or category")
        return self


class BuilderSession(Record):
    version: Literal["mdhaps.builder.v1"] = Field(alias="schema")
    session_id: str = Field(pattern="^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
    source: Literal["synthetic", "control", "pilot"]
    site: SiteCode
    elapsed_ms: Duration
    blocks: Count
    reused_sections: Count
    preview_checks: Attempts
    preview_mismatches: Attempts
    import_attempts: Attempts
    import_failures: Attempts
    costs: list[Cost]

    @model_validator(mode="after")
    def valid_counts(self):
        if (
            self.reused_sections > self.blocks
            or self.preview_mismatches > self.preview_checks
            or self.import_failures > self.import_attempts
            or len({cost.code for cost in self.costs}) != len(self.costs)
        ):
            raise ValueError("Invalid builder measurements or duplicate operation")
        return self


class Measurements(Record):
    queries: Positive
    weight: Positive
    requests: Positive
    answerable_queries: Count
    answerable_weight: Count
    hit_at_5: Rate | None
    empty_rate: Rate
    gap_nonempty_rate: Rate | None
    p50_ms: float = Field(ge=0)
    p95_ms: float = Field(ge=0)
    p99_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def valid_distribution(self):
        gaps = self.queries - self.answerable_queries
        gap_weight = self.weight - self.answerable_weight
        if not (
            gap_weight >= gaps >= 0
            and (gaps == 0) == (gap_weight == 0)
            and self.answerable_weight >= self.answerable_queries
            and (self.answerable_queries == 0) == (self.answerable_weight == 0)
            and (self.hit_at_5 is None) == (self.answerable_weight == 0)
            and (self.gap_nonempty_rate is None) == (gap_weight == 0)
            and self.p50_ms <= self.p95_ms <= self.p99_ms
        ):
            raise ValueError("Invalid search measurements")
        # Empty results include every empty gap and can also include missed targets.
        # All three rates were rounded independently to six decimal places.
        empty_gaps = gap_weight * (1 - (self.gap_nonempty_rate or 0))
        missed = self.answerable_weight * (1 - (self.hit_at_5 or 0))
        margin = self.weight * 2e-6
        if not empty_gaps - margin <= self.weight * self.empty_rate <= empty_gaps + missed + margin:
            raise ValueError("Inconsistent hit and empty rates")
        return self


class Comparison(Record):
    keyword: Measurements
    hybrid: Measurements
    delta: dict[str, float | None]

    @model_validator(mode="after")
    def comparable(self):
        for key in Measurements.model_fields:
            before, after = getattr(self.keyword, key), getattr(self.hybrid, key)
            if key in ("queries", "weight", "requests", "answerable_queries", "answerable_weight"):
                if before != after:
                    raise ValueError("Different search samples")
            else:
                expected = (
                    round(after - before, 6) if before is not None and after is not None else None
                )
                if key not in self.delta or self.delta[key] != expected:
                    raise ValueError("Inconsistent search differences")
        if len(self.delta) != 6:
            raise ValueError("Unexpected search measurements")
        return self


class SearchSite(Record):
    documents: Positive
    summary: dict[Literal["ru", "en"], Comparison]


class SearchResult(Record):
    source: Literal["control", "pilot"]
    model: str
    ratio: float = Field(gt=0, le=1)
    repeats: Positive
    sites: dict[SiteCode, SearchSite] = Field(min_length=2)

    @model_validator(mode="after")
    def complete(self):
        if self.model != E5:
            raise ValueError("Unexpected search model")
        for site in self.sites.values():
            if set(site.summary) != {"ru", "en"}:
                raise ValueError("Expected both RU and EN")
            for comparison in site.summary.values():
                for m in (comparison.keyword, comparison.hybrid):
                    if m.requests != m.queries * self.repeats:
                        raise ValueError("Unexpected search request count")
        return self


def _builder(rows):
    totals = {
        field: sum(getattr(row, field) for row in rows)
        for field in (
            "blocks",
            "reused_sections",
            "preview_checks",
            "preview_mismatches",
            "import_attempts",
            "import_failures",
        )
    }
    for label, numerator, denominator in (
        ("reuse_rate", "reused_sections", "blocks"),
        ("mismatch_rate", "preview_mismatches", "preview_checks"),
        ("failure_rate", "import_failures", "import_attempts"),
    ):
        n = totals[denominator]
        totals[label] = round(totals[numerator] / n, 6) if n else None
    return {"second_page": latency([row.elapsed_ms for row in rows]), **totals}


def _priorities(rows):
    by_code = defaultdict(dict)
    for row in rows:
        for cost in row.costs:
            site = by_code[cost.code].setdefault(row.site, {"count": 0, "total_ms": 0})
            site["count"] += cost.count
            site["total_ms"] += cost.total_ms
    repeated = []
    for code, sites in by_code.items():
        count = sum(s["count"] for s in sites.values())
        if count > 1:
            repeated.append(
                {
                    "code": code,
                    "category": OPERATIONS[code],
                    "count": count,
                    "total_ms": sum(s["total_ms"] for s in sites.values()),
                    "sites": sites,
                }
            )
    return sorted(repeated, key=lambda p: (-p["total_ms"], -p["count"], p["code"]))


def aggregate(search, translations, builder, *, demo=False):
    try:
        result = SearchResult.model_validate(search)
        pages = [BuilderSession.model_validate(item) for item in builder]
    except ValidationError as exc:
        # Pydantic diagnostics may include untrusted text from rejected input.
        kind = "search" if exc.title == "SearchResult" else "builder"
        raise ValueError(f"Invalid {kind} data. Check the export format and counters") from None
    source = "synthetic" if demo else result.source
    if demo and result.source != "control":
        raise ValueError("Use --demo only with control search measurements")
    if len({page.session_id for page in pages}) != len(pages):
        raise ValueError("Duplicate builder session")
    if any(page.source != source for page in pages):
        raise ValueError("Different sources for builder and report")
    groups = defaultdict(list)
    for session in translations:
        if not isinstance(session, dict) or not isinstance(session.get("site"), str):
            raise ValueError("Expected a reviewed translation export")
        groups[session["site"]].append(session)
    if set(result.sites) != set(groups) or set(result.sites) != {p.site for p in pages}:
        raise ValueError("Search, translation and builder sites must match")
    sites = {}
    for name, data in result.sites.items():
        review = summarize_sessions(groups[name], site=name)
        if review["source"] != source:
            raise ValueError("Different sources for translations and report")
        sites[name] = {
            "search": data.model_dump(),
            "translation": review,
            "builder": _builder([p for p in pages if p.site == name]),
        }
    return {
        "schema": "mdhaps.pilot.v1",
        "source": source,
        "search": result.model_dump(exclude={"sites"}),
        "sites": sites,
        "priorities": _priorities(pages),
    }


def _read(path):
    try:
        return json.loads(path.read_text("utf-8-sig"))
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Invalid UTF-8 JSON file") from None


def compile_report(search, translations=None, builder=None, *, demo=False):
    if demo:
        if translations:
            raise ValueError("Do not mix --demo and translation session files")
        trials = [
            trial for group in _read(HERE / "translation-demo.json").values() for trial in group
        ]
        pages = [_read(path) for path in builder] if builder else _read(HERE / "builder-demo.json")
    else:
        if not translations or not builder:
            raise ValueError("Provide both --translations and --builder or use --demo")
        trials = [_read(path) for path in translations]
        pages = [_read(path) for path in builder]
    return aggregate(_read(search), trials, pages, demo=demo)
