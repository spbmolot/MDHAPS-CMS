from datetime import date

import pytest

from pilot_readiness import KINDS, STEPS, blank, review

TODAY = date(2026, 8, 31)


def complete():
    data = blank()
    for kind, item in data.items():
        for step in STEPS:
            item[step] = "TEST-" + step
        item.update(
            project=kind,
            submission="TEST-123",
            rto_seconds=420,
            rpo_seconds=0,
            start_utc="2026-08-01",
        )
        for row in item["days"]:
            row.update(
                record="TEST-123",
                critical_open=0,
                confirmed_losses=0,
                unexplained_omissions=0,
            )
    return data


def test_thirty_complete_days_with_distinct_permissions():
    assert review(complete(), TODAY) == []
    assert review(blank(), TODAY)
    assert review(complete(), date(2026, 8, 30))
    assert review(dict.fromkeys(KINDS), TODAY)


@pytest.mark.parametrize(
    "key,value",
    [
        ("project", "Catalog"),
        ("permission", ""),
        ("handover", None),
        ("restore", ""),
        ("submission", ""),
        ("rpo_seconds", False),
        ("rto_seconds", -1),
        ("days", []),
        ("start_utc", "2027-01-01"),
        ("launch_review", "unsafe@example.org"),
    ],
)
def test_incomplete_review_fails_closed(key, value):
    docs = complete()
    docs["service"][key] = value
    failures = review(docs, TODAY)
    assert failures and "unsafe@" not in str(failures)


@pytest.mark.parametrize(
    "i,key,value",
    [
        (0, "day", 2),
        (0, "day", True),
        (12, "record", ""),
        (5, "confirmed_losses", 1),
        (1, "unexplained_omissions", 1),
        (29, "critical_open", 1),
        (22, "critical_open", None),
    ],
)
def test_no_missing_days_or_hidden_losses(i, key, value):
    docs = complete()
    docs["catalog"]["days"][i][key] = value
    assert review(docs, TODAY)
