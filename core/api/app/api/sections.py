"""Reusable copies of individual page.blocks items, never live references."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.content_types import type_for_write
from app.config import get_settings
from app.db.models.section import Section
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services.audit import record_audit
from app.services.content_types import validate_content_fields
from app.services.publication import SectionInput, section_schema_from_definition, validate_section

router = APIRouter()


class SectionView(SectionInput):
    id: str
    valid: bool


async def section_schema(session: AsyncSession) -> dict | None:
    definition = await type_for_write(session, get_settings(), "page")
    return section_schema_from_definition(definition)


@router.get("")
async def list_sections(
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_permission("content:read")),
) -> list[SectionView]:
    sections = (await session.scalars(select(Section).order_by(Section.name))).all()
    if not sections:
        return []
    schema = await section_schema(session)
    result = []
    for item in sections:
        fields, errors = validate_content_fields(schema or {}, {"blocks": [item.block]})
        result.append(
            SectionView(
                id=item.id,
                name=item.name,
                valid=schema is not None and not errors,
                block=item.block if errors else fields["blocks"][0],
            )
        )
    return result


@router.post("", status_code=201)
async def save_section(
    data: SectionInput,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_permission("content:write")),
) -> SectionView:
    schema = await section_schema(session)
    item = Section(name=data.name, block=validate_section(schema, data.block))
    session.add(item)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "Section name already in use") from exc
    record_audit(session, user, "section.create", "section", item.id, {"name": item.name})
    return SectionView(id=item.id, name=item.name, block=item.block, valid=True)


@router.delete("/{section_id}", status_code=204)
async def remove_section(
    section_id: str,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_permission("content:delete")),
) -> None:
    item = await session.get(Section, section_id)
    if item is None:
        raise HTTPException(404, "Section not found")
    record_audit(session, user, "section.delete", "section", item.id, {"name": item.name})
    await session.delete(item)
