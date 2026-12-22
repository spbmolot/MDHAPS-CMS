"""Metrics shared by control runs and operator-provided relevance labels."""
from math import ceil
from statistics import mean, median


def latency(samples):
    values = sorted(samples)
    if not values:
        raise ValueError("Missing samples")
    return {
        "n": len(values),
        "median_ms": round(median(values), 2),
        "p95_ms": round(values[ceil(0.95 * len(values)) - 1], 2),
        "max_ms": round(values[-1], 2),
    }


def validate(dataset, *, allow_gaps=False):
    if dataset["source"] not in {"control", "pilot"}:
        raise ValueError("Expected control or pilot")
    if not isinstance(dataset["documents"], list) or not dataset["documents"]:
        raise ValueError("Expected a non-empty corpus")
    if not isinstance(dataset["queries"], list):
        raise ValueError("Expected a list of queries")
    slugs = set()
    for row in dataset["documents"]:
        if not isinstance(row["slug"], str) or not row["slug"].strip() or row["slug"] in slugs:
            raise ValueError("Missing or duplicate slug")
        slugs.add(row["slug"])
        for lang in ("en", "ru"):
            if not all(row[lang][key].strip() for key in ("title", "body")):
                raise ValueError("Missing bilingual content")
    seen = set()
    for row in dataset["queries"]:
        key = row["locale"], " ".join(row["q"].casefold().split())
        if not key[1] or key in seen or key[0] not in ("en", "ru"):
            raise ValueError("Empty, duplicate or unsupported query")
        seen.add(key)
        if (
            not isinstance(row["relevant"], list)
            or (not row["relevant"] and not allow_gaps)
            or len(row["relevant"]) != len(set(row["relevant"]))
            or not set(row["relevant"]) <= slugs
        ):
            raise ValueError("Expected unique relevance labels from this corpus")
    if {lang for lang, _ in seen} != {"en", "ru"}:
        raise ValueError("Both languages are required")


def score(hits, relevant):
    found = set(hits[:5]).intersection(relevant)
    return {
        "precision_at_5": len(found) / 5,
        "hit_at_5": int(bool(found)),
        "hit_at_1": int(bool(hits) and hits[0] in relevant),
    }


def summarize(rows):
    # Each query has equal weight. Repeat requests only for timing.
    unique = {row["index"] for row in rows}
    return {
        **latency([row["ms"] for row in rows]),
        "queries": len(unique),
        **{
            key: round(mean(row[key] for row in rows), 4)
            for key in ("precision_at_5", "hit_at_5", "hit_at_1")
        },
    }


def distance(left, right):
    """Levenshtein distance, in Unicode characters. Not a time estimate."""
    previous = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        current = [i]
        for j, b in enumerate(right, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]
