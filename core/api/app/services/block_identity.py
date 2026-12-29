"""Document-local identity for schema-declared blocks, including nested containers."""

import re
from collections import defaultdict
from collections.abc import Callable, Iterator
from copy import deepcopy
from json import dumps
from typing import Any
from uuid import uuid4

BLOCK_ID = "_block_id"
_FORMAT = re.compile("[0-9a-f]{32}")
Record = dict[str, Any]


def block_id(block: Record) -> str | None:
    token = block.get(BLOCK_ID)
    return token if isinstance(token, str) and _FORMAT.fullmatch(token) else None


def _content(value: Any, *, keep_design: bool = False) -> Any:
    if isinstance(value, dict):
        block = isinstance(value.get("type"), str)
        return {
            key: _content(v, keep_design=keep_design) for key, v in value.items()
            if not (block and (key == BLOCK_ID or (key == "_design" and not keep_design)))
        }
    if isinstance(value, list):
        return [_content(item, keep_design=keep_design) for item in value]
    return value


def _snapshot(block: Record) -> str:
    return dumps(_content(block, keep_design=True), sort_keys=True, ensure_ascii=False)


def _signature(block: Record) -> str:
    return dumps(_content(block), sort_keys=True, ensure_ascii=False)


def _kind(block: Record) -> str:
    return str(block["type"])


def match_blocks(
    source: list[Any], translated: list[Any], *,
    keys: tuple[Callable[[Record], Any], ...] = (_signature, _kind),
) -> dict[int, int]:
    """Match source indices to target indices inside one parent, never by position.

    An explicit translation ID absent from the source denotes a local section.
    Only unidentified targets can participate in legacy matching.
    """
    left = {i: b for i, b in enumerate(source) if isinstance(b, dict) and isinstance(b.get("type"), str)}
    right = {i: b for i, b in enumerate(translated) if isinstance(b, dict) and isinstance(b.get("type"), str)}
    pairs: dict[int, int] = {}

    if not left or not right:
        return pairs

    def pair_unique(key: Callable[[Record], Any]) -> None:
        indexes: dict[Any, list[int]] = defaultdict(list)
        targets: dict[Any, list[int]] = defaultdict(list)
        for i, block in left.items():
            indexes[key(block)].append(i)
        for j, block in right.items():
            targets[key(block)].append(j)
        for value, rows in indexes.items():
            if value is not None and len(rows) == 1 and len(targets.get(value, [])) == 1:
                i, j = rows[0], targets[value][0]
                pairs[i] = j
                del left[i], right[j]

    pair_unique(lambda b: (b["type"], b[BLOCK_ID]) if block_id(b) else None)
    right = {j: b for j, b in right.items() if BLOCK_ID not in b}
    for key in keys:
        if not left or not right:
            break
        pair_unique(key)
    return pairs


def has_blocks(field: Record) -> bool:
    return (
        field.get("type") == "blocks"
        or any(has_blocks(child) for child in field.get("children") or [])
        or bool(field.get("item") and has_blocks(field["item"]))
    )


def _groups(definitions: list[Record], values: Record, prefix: str = "") -> Iterator[tuple[str, list[Any], Record]]:
    """Only walk declared block fields. A JSON value with a 'type' key is not a block."""
    for field in definitions:
        name = field.get("name")
        if not isinstance(name, str):
            continue
        value = values.get(name)
        path = prefix + name
        if field.get("type") == "blocks" and isinstance(value, list):
            yield path, value, {b["name"]: b for b in field.get("block_types") or []}
        elif field.get("type") == "object" and isinstance(value, dict):
            yield from _groups(field.get("children") or [], value, path + ".")
        elif field.get("type") == "array" and isinstance(value, list):
            children = (field.get("item") or {}).get("children")
            if children:
                for index, item in enumerate(value):
                    if isinstance(item, dict):
                        yield from _groups(children, item, f"{path}.{index}.")


def _walk(definitions: list[Record], fields: Record, prefix: str = "") -> Iterator[tuple[str, Record]]:
    for name, blocks, variants in _groups(definitions, fields, prefix):
        for index, block in enumerate(blocks):
            if isinstance(block, dict) and isinstance(block.get("type"), str):
                path = f"{name}.{index}"
                yield path, block
                children = variants.get(block["type"], {}).get("children") or []
                yield from _walk(children, block, path + ".")


def block_paths(definitions: list[Record], fields: Record) -> dict[str, Record]:
    """All declared block roots, including legacy blocks without an identity."""
    return dict(_walk(definitions, fields))


def _index(definitions: list[Record], fields: Record | None) -> dict[str, Record]:
    return {token: b for _, b in _walk(definitions, fields or {}) if (token := block_id(b))}


def block_id_errors(
    definition: Record, fields: Record, *, previous: Record | None = None, source: Record | None = None,
) -> list[dict[str, str]]:
    definitions = definition.get("fields", [])
    if not any(map(has_blocks, definitions)):
        return []
    original, prior = _index(definitions, source), _index(definitions, previous)
    seen: set[str] = set()
    errors = []
    for path, block in _walk(definitions, fields):
        if BLOCK_ID not in block:
            continue
        token = block_id(block)
        if not token:
            message = "expected 32 lowercase hexadecimal characters"
        elif token in seen:
            message = "duplicate block ID"
        elif any(token in tree and tree[token]["type"] != block["type"] for tree in (original, prior)):
            message = "block ID belongs to a different block type"
        else:
            seen.add(token)
            continue
        errors.append({"field": path + "." + BLOCK_ID, "type": "blocks", "message": message})
    return errors


def assign_block_ids(
    definition: Record, fields: Record, *, previous: Record | None = None, source: Record | None = None,
) -> tuple[Record, list[str]]:
    """Copy a validated write. Report ambiguous translation paths without inventing links.

    Existing IDs are document-wide, even after reparenting. Legacy matches stay
    within one parent. A missing link in the original requires an explicit save
    by its owner before a translation can adopt it.
    """
    definitions = definition.get("fields", [])
    result = deepcopy(fields)
    if not any(map(has_blocks, definitions)):
        return result, []
    occupied = set(_index(definitions, result))
    prior, original = _index(definitions, previous), _index(definitions, source)
    pending: list[str] = []

    def inherit(rows: list[Any], candidates: list[Any], key: Callable[[Record], Any]) -> None:
        if not candidates or all(not isinstance(b, dict) or BLOCK_ID in b for b in rows):
            return
        available = [b for b in candidates if isinstance(b, dict) and block_id(b) not in occupied]
        for i, j in match_blocks(available, rows, keys=(key,)).items():
            token = block_id(available[i])
            if token and BLOCK_ID not in rows[j]:
                rows[j][BLOCK_ID] = token
                occupied.add(token)

    def visit(
        schema: list[Record], values: Record, old: Record, parent: Record, prefix: str, unresolved: bool,
    ) -> None:
        old_groups = {key: rows for key, rows, _ in _groups(schema, old)}
        origin_groups = {key: rows for key, rows, _ in _groups(schema, parent)}
        for name, rows, variants in _groups(schema, values):
            candidates = origin_groups.get(name, [])
            former = old_groups.get(name, [])
            # Only the same document can use styling to distinguish otherwise identical snapshots.
            inherit(rows, former, _snapshot)
            inherit(rows, candidates, _signature)
            inherit(rows, former, _signature)
            # A partial translation can contain one quote while the source contains several.
            # Count only previous local sections in addition to the source's own candidates.
            remaining = former
            if source is not None:
                remaining = candidates + [
                    b for b in former if isinstance(b, dict) and (key := block_id(b)) and key not in original
                ]
            inherit(rows, remaining, _kind)
            kinds = {b["type"] for b in candidates if isinstance(b, dict) and isinstance(b.get("type"), str)}
            for index, block in enumerate(rows):
                if not isinstance(block, dict) or not isinstance(block.get("type"), str):
                    continue
                path = f"{prefix}{name}.{index}"
                token = block_id(block)
                if BLOCK_ID not in block:
                    if source is not None and (unresolved or block["type"] in kinds):
                        pending.append(path)
                    else:
                        token = block[BLOCK_ID] = uuid4().hex
                        occupied.add(token)
                children = variants.get(block["type"], {}).get("children") or []
                if children:
                    visit(
                        children, block, prior.get(token or "", {}), original.get(token or "", {}),
                        path + ".", token is None,
                    )

    visit(definitions, result, previous or {}, source or {}, "", False)
    return result, pending


def resume_fields(definition: Record, requested: Record, saved: Record) -> Record:
    """Ignore only valid server-added IDs when comparing an exact first-import retry."""
    result = deepcopy(saved)
    definitions = definition.get("fields", [])
    client = dict(_walk(definitions, requested))
    for path, block in _walk(definitions, result):
        if block_id(block) and path in client and BLOCK_ID not in client[path]:
            block.pop(BLOCK_ID)
    return result
