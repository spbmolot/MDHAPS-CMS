"""Generate a private, self-contained, counterbalanced editing trial."""
import hashlib
import json
import re
import secrets
import time
from statistics import median

from .appearance import trial_template
from .metrics import distance, latency
from .models import MT, translator

RUBRIC = "en-ru-release-v1"
CRITERIA = ("meaning", "facts", "style")
HEADER = {"schema", "rubric", "pair_id", "site", "source", "model", "trial", "task_count"}
ROW = {"id", "mode", "editor_ms", "model_ms", "skipped", "quality"}


def _check_site(site):
    if not isinstance(site, str) or not re.fullmatch("[a-z][a-z0-9-]{0,31}", site):
        raise ValueError("Use an anonymous site slug")


def prepare_trial(dataset, root, out, *, site=None):
    if site is None:
        site = dataset.get("site")
    if site is not None:
        _check_site(site)
        if dataset.get("site", site) != site:
            raise ValueError("Site does not match the corpus")
    tasks = []
    if len(dataset["documents"]) < 2 or len(dataset["documents"]) % 2:
        raise ValueError("Use an even number of bilingual sentences")
    translate = translator(root)
    translate("Save this page.")
    for index, entry in enumerate(dataset["documents"]):
        source = entry["en"]["body"]
        reference = entry["ru"]["body"]
        started = time.perf_counter()
        suggestion = translate(source)
        elapsed = (time.perf_counter() - started) * 1000
        if not suggestion.strip():
            raise ValueError("Empty suggestion")
        tasks.append(
            {
                "id": index + 1,
                "source": source,
                "draft": suggestion,
                "model_ms": round(elapsed, 2),
                "from_blank": len(reference),
                "from_draft": distance(suggestion, reference),
            }
        )

    fingerprint = hashlib.sha256(
        json.dumps([[r["source"], r["draft"]] for r in tasks]).encode()
    ).hexdigest()
    payload = {"source": dataset["source"], "model": MT, "trial": fingerprint, "tasks": tasks}
    if site is not None:
        # Give the same freshly generated file to both groups. The random
        # identifier belongs to this pair, never to an individual translator.
        payload.update(
            schema=2, rubric=RUBRIC, site=site, pair_id=secrets.token_hex(16), task_count=len(tasks)
        )
    template = trial_template()
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    with out.open("x", encoding="utf-8") as output:
        output.write(template.replace("PILOT_DATA", encoded, 1))
    print(
        json.dumps(
            {
                "source": dataset["source"],
                "model": MT,
                "inference": latency([r["model_ms"] for r in tasks]),
                "characters_from_blank": sum(r["from_blank"] for r in tasks),
                "edits_from_draft": sum(r["from_draft"] for r in tasks),
                "human_sessions": 0,
            }
        )
    )


def paired(first, second):
    """Analyze only matching texts actually completed in both independent sessions."""
    if not isinstance(first, dict) or not isinstance(second, dict):
        raise ValueError("Expected two translation sessions")
    if any((HEADER - {"source", "model", "trial"}) & row.keys() for row in (first, second)):
        return summarize_sessions([first, second], site=first.get("site"))
    # Stage 7 exports have no review. Never include these in multi-site results.
    if (
        {first["group"], second["group"]} != {"A", "B"}
        or any(first[k] != second[k] for k in ("trial", "source", "model"))
        or not first["trial"]
    ):
        raise ValueError("Expected one A and one B session for the same trial")
    left, right = first["results"], second["results"]
    if len(left) != len(right):
        raise ValueError("Different task counts")
    manual, editor, combined = [], [], []
    for n, (one, two) in enumerate(zip(left, right, strict=True), 1):
        if one["id"] != n or two["id"] != n or {one["mode"], two["mode"]} != {"manual", "model"}:
            raise ValueError("Unmatched tasks")
        if one["skipped"] or two["skipped"]:
            continue
        plain, assisted = (one, two) if one["mode"] == "manual" else (two, one)
        values = (plain["editor_ms"], assisted["editor_ms"], assisted["model_ms"])
        if not all(type(x) in (float, int) and 0 <= x < float("inf") for x in values):
            raise ValueError("Invalid timing")
        manual.append(values[0])
        editor.append(values[1])
        combined.append(values[1] + values[2])
    if not manual:
        raise ValueError("No paired measurements")
    return {
        "source": first["source"],
        "model": first["model"],
        "pairs": len(manual),
        "excluded": len(left) - len(manual),
        **{
            k: {**latency(rows), "total_ms": round(sum(rows), 2)}
            for k, rows in (
                ("manual", manual),
                ("editor_with_draft", editor),
                ("including_inference", combined),
            )
        },
    }


def _quality():
    return {
        "completed": 0,
        "passed": 0,
        "skipped": 0,
        "failed_criteria": dict.fromkeys(CRITERIA, 0),
    }


def _integer(value):
    # JSON true and false are int subclasses in Python.
    return isinstance(value, int) and not isinstance(value, bool)


def _check_row(row, index, mode, stats):
    if (
        not isinstance(row, dict)
        or row.keys() != ROW
        or not _integer(row["id"])
        or row["id"] != index
        or row["mode"] != mode
        or not isinstance(row["skipped"], bool)
    ):
        raise ValueError("Unexpected task, mode or fields")
    delay = row["model_ms"]
    if type(delay) not in (float, int) or not 0 <= delay < 2**53 or (mode == "manual" and delay):
        raise ValueError("Invalid model timing in milliseconds")
    quality, duration = row["quality"], row["editor_ms"]
    if row["skipped"]:
        if quality is not None or duration is not None:
            raise ValueError("Skipped tasks cannot have reviews or timing")
        stats["skipped"] += 1
        return None
    if not _integer(duration) or not 0 < duration < 2**53:
        raise ValueError("Invalid editor timing in milliseconds")
    if (
        not isinstance(quality, dict)
        or quality.keys() != set(CRITERIA)
        or any(not isinstance(flag, bool) for flag in quality.values())
    ):
        raise ValueError("Expected the same complete review for each translation")
    stats["completed"] += 1
    for key, passed in quality.items():
        stats["failed_criteria"][key] += int(not passed)
    accepted = all(quality.values())
    stats["passed"] += int(accepted)
    return accepted


def _group_sessions(sessions, site):
    """Match a complete A/B run by its anonymous file ID, regardless of input order."""
    _check_site(site)
    groups = {}
    for session in sessions:
        if (
            not isinstance(session, dict)
            or session.keys() != HEADER | {"group", "results"}
            or not _integer(session["schema"])
            or session["schema"] != 2
            or session["rubric"] != RUBRIC
            or session["site"] != site
            or session["source"] not in ("control", "pilot", "synthetic")
            or session["model"] != MT
            or session["group"] not in ("A", "B")
            or not isinstance(session["trial"], str)
            or not re.fullmatch("[0-9a-f]{64}", session["trial"])
            or not isinstance(session["pair_id"], str)
            or not re.fullmatch("[0-9a-f]{32}", session["pair_id"])
            or not isinstance(session["results"], list)
            or not _integer(session["task_count"])
            or session["task_count"] != len(session["results"])
            or not session["task_count"]
            or session["task_count"] % 2
        ):
            raise ValueError("Expected a complete version 2 translation session for this site")
        pair = groups.setdefault(session["pair_id"], {})
        if session["group"] in pair:
            raise ValueError("Duplicate session for the same group and pair")
        pair[session["group"]] = session
    if not groups or any(set(pair) != {"A", "B"} for pair in groups.values()):
        raise ValueError("Each translation trial requires exactly one A and one B")
    return groups.values()


def _timings(values):
    return {**latency(values), "total_ms": round(sum(values), 2)} if values else None


def summarize_sessions(sessions, *, site):
    """Summarize one site's reviewed trials without exporting trial IDs or texts."""
    groups = _group_sessions(sessions, site)
    quality = {"manual": _quality(), "model": _quality()}
    skipped = rejected = 0
    manual, editor, combined, savings = [], [], [], []
    source = None
    for pair in groups:
        a, b = pair["A"], pair["B"]
        if any(a[key] != b[key] for key in HEADER) or source not in (None, a["source"]):
            raise ValueError("Mixed data sources or unmatched A/B trials")
        source = a["source"]
        for index, rows in enumerate(zip(a["results"], b["results"], strict=True), 1):
            assisted, plain = rows if index % 2 else rows[::-1]
            accepted = (
                _check_row(plain, index, "manual", quality["manual"]),
                _check_row(assisted, index, "model", quality["model"]),
            )
            if None in accepted:
                skipped += 1
            elif not all(accepted):
                rejected += 1
            else:
                manual.append(plain["editor_ms"])
                editor.append(assisted["editor_ms"])
                combined.append(assisted["editor_ms"] + assisted["model_ms"])
                savings.append(manual[-1] - combined[-1])
    for stats in quality.values():
        n = stats["completed"]
        stats["rejected"] = n - stats["passed"]
        stats["acceptance_rate"] = round(stats["passed"] / n, 4) if n else None
    return {
        "site": site,
        "source": source,
        "model": MT,
        "rubric": RUBRIC,
        "session_pairs": len(groups),
        "tasks": len(manual) + skipped + rejected,
        "pairs": len(manual),
        "excluded": skipped + rejected,
        "skipped_pairs": skipped,
        "rejected_pairs": rejected,
        "quality": quality,
        "manual": _timings(manual),
        "editor_with_draft": _timings(editor),
        "including_inference": _timings(combined),
        "paired_saving_ms": round(sum(savings), 2) if savings else None,
        "median_paired_saving_ms": round(median(savings), 2) if savings else None,
        "saving_percent": round(100 * sum(savings) / sum(manual), 2) if manual else None,
    }
