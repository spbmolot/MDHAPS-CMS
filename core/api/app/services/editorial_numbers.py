"""Review translated numbers at submission and enforce the same decision at release."""
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit import AuditLog
from app.db.models.editorial import EditorialRevision


def _digest(*parts) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def submission_evidence(confirmed: list[str], lock: int) -> dict:
    """The audit trail stores no translated text or copied business terms."""
    return {
        "submission_lock": lock,
        "number_count": len(confirmed),
        "number_review": _digest(sorted(confirmed)),
    }


async def verify_numbers(
    session: AsyncSession, row: EditorialRevision, checks: list[dict], confirmed: list[str] | None
) -> None:
    if not checks:
        if confirmed:
            raise HTTPException(409, "Number checks changed. Reload the revision.")
        return

    # None means a later transition (approval, scheduling, publication). Never
    # accept client confirmations at that point, including for pre-upgrade drafts.
    lock = row.lock
    evidence = None
    if confirmed is None:
        evidence = await session.scalar(
            select(AuditLog.payload)
            .where(
                AuditLog.entity_type == "content",
                AuditLog.entity_id == row.content_id,
                AuditLog.action == "editorial.submit",
                AuditLog.payload["revision"].as_integer() == row.number,
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(1)
        )
        lock = (evidence or {}).get("submission_lock")

    required = []
    for item in checks:
        # Hash the full field once, even when many different numbers changed.
        basis = _digest(row.id, row.base_version, lock, item)
        item["numbers"] = [{"id": _digest(basis, n), "value": n} for n in item["numbers"]]
        required.extend(number["id"] for number in item["numbers"])
    if confirmed is None:
        if not evidence or evidence.get("number_review") != _digest(sorted(required)):
            raise HTTPException(409, detail={
                "code": "number_review_expired",
                "message": "Reopen the revision and submit it again to review translated numbers.",
            })
    elif sorted(confirmed) != sorted(required):
        detail = {
            "code": "review_numbers", "checks": checks,
            "message": "Review each number retained from the previous source before submitting.",
        }
        if len({item["locale"] for item in checks}) == 1:
            detail["locale"] = checks[0]["locale"]
            detail["fields"] = list(dict.fromkeys(item["field"] for item in checks))
        raise HTTPException(422, detail=detail)
