"""Numbers must be reviewed in the exact language, field and working revision."""
import asyncio

import pytest
from sqlalchemy import delete

from app.db.models.audit import AuditLog
from app.db.session import get_session_context
from app.services.translation_state import retained_number_checks, retained_numbers
from tests.test_editorial import RU, act
from tests.test_i18n import create_locale, create_post


@pytest.mark.parametrize("phrase", [
    "12 weeks", "12 недель", "12 Wochen", "12 semaines", "12 semanas", "12 semanas de projeto",
    "١٢ أسبوعًا", "１２週間", "１２周", "१२ सप्ताह", "۱۲ هفته",
])
def test_retained_numerals_keep_the_localized_spelling(phrase):
    before = {"title": "12 weeks · 20 USD"}
    after = {"title": "16 weeks · 20 USD"}
    checks = list(retained_number_checks(before, after, {"title": phrase + " · 20"}))
    assert len(checks) == 1
    assert checks[0]["numbers"] == [phrase[:2]]
    assert not retained_numbers(before, after, {"title": "112 / 20", "body": phrase})
    assert not retained_numbers(before, {"title": "１２ weeks · 20"}, {"title": phrase})
    assert retained_numbers({"title": "१२"}, {"title": "١٦"}, {"title": "１２"}) == ["title"]


def draft(c, h):
    create_locale(c, h)
    create_locale(c, h, "fr", "French", "Français")
    create_post(c, h, fields={"title": "12 weeks, 75 EUR", "body": "12 weeks"})
    act(c, h, "save", fields={"title": "16 weeks, 80 EUR", "body": "16 weeks"})
    act(c, h, "save", locale="ru", fields={"title": "12 недель, 75 EUR", "body": "12 недель"})
    act(c, h, "save", locale="fr", fields={"title": "12 semaines, 80 EUR"})


def ids(checks):
    return [number["id"] for check in checks for number in check["numbers"]]


def test_each_number_and_translation_must_be_reviewed(api):
    c, h = api
    draft(c, h)
    detail = act(c, h, "submit", 422, confirm_numbers=True)["detail"]
    assert detail["code"] == "review_numbers"
    checks = detail["checks"]
    assert {(r["locale"], r["field"]) for r in checks} == {
        ("ru", "title"), ("ru", "body"), ("fr", "title"),
    }
    ru = next(r for r in checks if r["locale"] == "ru" and r["field"] == "title")
    assert (ru["before"], ru["after"]) == ("12 weeks, 75 EUR", "16 weeks, 80 EUR")
    assert [n["value"] for n in ru["numbers"]] == ["12", "75"]
    confirmations = ids(checks)
    assert len(set(confirmations)) == len(confirmations) == 4
    for incomplete in (
        ids([check for check in checks if check["locale"] == "ru"]),
        confirmations[:-1], confirmations + confirmations[:1],
    ):
        retry = act(c, h, "submit", 422, number_confirmations=incomplete)
        assert retry["detail"]["checks"] == checks
    act(c, h, "submit", number_confirmations=confirmations[::-1])
    act(c, h, "approve")
    act(c, h, "publish")
    assert c.get(RU[:-2] + "fr").json()["fields"]["title"] == "12 semaines, 80 EUR"


def test_reopen_and_new_revision_each_invalidate_confirmations(api):
    c, h = api
    draft(c, h)
    prior = ids(act(c, h, "submit", 422)["detail"]["checks"])
    act(c, h, "submit", number_confirmations=prior)
    act(c, h, "reopen")
    fresh = ids(act(c, h, "submit", 422, number_confirmations=prior)["detail"]["checks"])
    assert not set(fresh).intersection(prior)
    act(c, h, "save", locale="fr", fields={"title": "16 semaines, 80 EUR"})
    revised = act(c, h, "submit", 422, number_confirmations=fresh)["detail"]["checks"]
    assert {check["locale"] for check in revised} == {"ru"}
    assert not set(ids(revised)).intersection(fresh)
    act(c, h, "submit", number_confirmations=ids(revised))
    act(c, h, "approve")
    act(c, h, "publish")


def test_pre_upgrade_approval_cannot_publish_unreviewed_numbers(api):
    async def forget_decision():
        async with get_session_context() as session:
            await session.execute(delete(AuditLog).where(AuditLog.action == "editorial.submit"))
            await session.commit()

    c, h = api
    draft(c, h)
    previous = ids(act(c, h, "submit", 422)["detail"]["checks"])
    act(c, h, "submit", number_confirmations=previous)
    act(c, h, "approve")
    asyncio.run(forget_decision())
    error = act(c, h, "publish", 409, number_confirmations=previous)
    assert error["detail"]["code"] == "number_review_expired"
    act(c, h, "reopen")
    current = ids(act(c, h, "submit", 422)["detail"]["checks"])
    act(c, h, "submit", number_confirmations=current)
    act(c, h, "approve")
    act(c, h, "publish")


def test_all_fields_returned_including_beyond_twenty():
    checks = list(retained_number_checks(
        {"items": ["12 months"] * 25}, {"items": ["16 months"] * 25},
        {"items": ["١٢ شهرًا"] * 25},
    ))
    assert [c["field"] for c in checks] == [f"items.{i}" for i in range(25)]
