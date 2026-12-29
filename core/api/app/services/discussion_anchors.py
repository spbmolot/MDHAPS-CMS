"""Keep the original discussion address immutable and resolve a separate live address."""

from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.content_version import ContentVersion
from app.db.models.editor_tools import Discussion
from app.db.models.editorial import EditorialRevision
from app.services.block_identity import block_id, block_paths

Record = dict[str, Any]
Anchor = tuple[str | None, str | None]


def anchor(blocks: dict[str, Record], path: str, kind: str | None) -> Anchor:
    """Find the innermost block, never a row in a regular array or its enclosing block."""
    prefix = path
    while prefix and kind:
        if prefix in blocks:
            block = blocks[prefix]
            if block.get("type") == kind and (token := block_id(block)):
                return token, path[len(prefix) :]
            break
        prefix = prefix.rpartition(".")[0]
    return None, None


async def _legacy(
    session: AsyncSession, content_id: str, schema: list[Record], notes: list[Discussion]
) -> dict[str, Anchor]:
    """Use the exact historic snapshot if it still exists. At most two queries per page."""
    by_revision: dict[str, list[Discussion]] = defaultdict(list)
    by_version: dict[int, list[Discussion]] = defaultdict(list)
    for note in notes:
        if note.revision_id:
            by_revision[note.revision_id].append(note)
        elif not note.locale:
            by_version[note.source_version].append(note)
    result: dict[str, Anchor] = {}

    def recover(group: list[Discussion], fields: Record) -> None:
        blocks = block_paths(schema, fields)
        for note in group:
            result[note.id] = anchor(blocks, note.path, note.block_type)

    if by_revision:
        for rid, data in await session.execute(
            select(EditorialRevision.id, EditorialRevision.data).where(
                EditorialRevision.content_id == content_id, EditorialRevision.id.in_(by_revision)
            )
        ):
            group = by_revision[rid]
            language = group[0].locale
            snapshot = data.get("translations", {}).get(language, {}) if language else data
            recover(group, snapshot.get("fields") or {})
    if by_version:
        for number, fields in await session.execute(
            select(ContentVersion.version, ContentVersion.fields).where(
                ContentVersion.content_id == content_id, ContentVersion.version.in_(by_version)
            )
        ):
            recover(by_version[number], fields)
    return result


async def resolve(
    session: AsyncSession,
    content_id: str,
    schema: list[Record],
    blocks: dict[str, Record],
    targets: list[Record],
    notes: list[Discussion],
    revision_id: str | None,
    version: int,
) -> dict[str, str]:
    """Resolve only unique identities and existing schema paths in this language."""
    paths = {item["path"]: item["block_type"] for item in targets}
    roots: dict[str, list[str]] = defaultdict(list)
    for path, block in blocks.items():
        if token := block_id(block):
            roots[token].append(path)

    resolved: dict[str, str] = {}
    legacy = []
    for note in notes:
        if note.block_id:
            continue
        if note.revision_id == revision_id and note.source_version == version:
            if note.path in paths and paths[note.path] == note.block_type:
                resolved[note.id] = note.path
        elif note.block_type and not note.block_id:
            legacy.append(note)

    recovered = await _legacy(session, content_id, schema, legacy) if blocks and legacy else {}
    for note in notes:
        token, suffix = recovered.get(note.id, (note.block_id, note.block_suffix))
        if not token or suffix is None or len(roots[token]) != 1:
            continue
        candidate = roots[token][0] + suffix
        if paths.get(candidate) == note.block_type and anchor(
            blocks, candidate, note.block_type
        ) == (token, suffix):
            resolved[note.id] = candidate
    return resolved
