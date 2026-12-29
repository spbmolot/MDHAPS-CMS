"""Compatibility of manifests before activation or registry changes.

Keep the restricted version grammar in sync with core/plugin-host/src/compatibility.ts.
"""

import re
from typing import Any, Literal

from fastapi import HTTPException

from app import __version__
from app.config import get_settings

Kind = Literal["theme", "plugin"]
Version = tuple[int, int, int]
SDK_VERSION = "1.0.0"
PLUGIN_API_VERSION = "1.2.0"
CAPABILITIES = {
    "theme": ("content", "i18n", "pageBlocks", "forms", "previewRoutes", "menus"),
    "plugin": ("hooks", "routes", "adminActions", "contentTypes", "fields", "python", "settings"),
}

_PART = r"(0|[1-9][0-9]{0,8})"
_VERSION = re.compile(rf"{_PART}\.{_PART}\.{_PART}")
_COMPARATOR = re.compile(r"(>=|<=|>|<|=|\^|~)?" + _VERSION.pattern)


_TWO_PREVIEW = re.compile(r"2\.0\.0-(?:beta|rc)\.[1-9][0-9]{0,8}")


def contract_version(component: str, actual: str) -> str:
    """Only the named CMS/API previews implement the 2.0.0 extension contract.

    Build identifiers remain unchanged in diagnostics. SDK, Plugin API and
    manifest comparators still require stable versions.
    """
    if component in ("cms", "api") and isinstance(actual, str) and _TWO_PREVIEW.fullmatch(actual):
        return "2.0.0"
    return actual


def _version(text: str) -> Version | None:
    if not isinstance(text, str):
        return None
    match = _VERSION.fullmatch(text)
    if not match:
        return None
    return int(match[1]), int(match[2]), int(match[3])


def _matches(version: Version, expression: str) -> bool:
    match = _COMPARATOR.fullmatch(expression)
    if not match:
        return False
    op = match[1]
    major, minor, patch = int(match[2]), int(match[3]), int(match[4])
    target = major, minor, patch
    if op == "^":
        length = 1 if major else 2 if minor else 3
        return version >= target and version[:length] == target[:length]
    if op == "~":
        return version >= target and version[:2] == target[:2]
    if op == "<=":
        return version <= target
    if op == ">=":
        return version >= target
    if op == "<":
        return version < target
    if op == ">":
        return version > target
    return version == target


def satisfies(actual: str, requirement: object) -> bool:
    """Accept conjunctions of stable x.y.z comparators. Reject malformed ranges."""
    if not isinstance(requirement, str) or len(requirement) > 256 or not requirement.isascii():
        return False
    parsed = _version(actual)
    terms = re.findall(r"\S+", requirement, flags=re.ASCII)
    return parsed is not None and bool(terms) and all(_matches(parsed, term) for term in terms)


def incompatible(reason: str) -> HTTPException:
    return HTTPException(409, {"code": "extension_incompatible", "reason": reason})


def check_manifest(kind: Kind, manifest: dict[str, Any]) -> dict[str, Any]:
    """Legacy extensions with no declared requirements retain their existing behavior."""
    versions = {"cms": __version__, "api": get_settings().api_version}
    if kind == "theme":
        versions["sdk"] = SDK_VERSION
    else:
        versions["pluginApi"] = PLUGIN_API_VERSION
    validate_requirements(kind, manifest, versions)
    return {"compatible": True, "versions": versions, "capabilities": list(CAPABILITIES[kind])}


def validate_requirements(kind: Kind, manifest: dict[str, Any], versions: dict[str, str]) -> None:
    """Validate against explicit versions, including a remote Fleet target."""
    if not isinstance(manifest, dict):
        raise incompatible(f"Expected a {kind} manifest object")
    required = manifest.get("requires", {})
    if not isinstance(required, dict):
        raise incompatible("Expected an object in requires")
    supported = CAPABILITIES[kind]
    for key, requirement in required.items():
        if key == "capabilities":
            if not isinstance(requirement, list) or any(
                item not in supported for item in requirement
            ):
                raise incompatible(f"Unsupported {kind} capability in requires.capabilities")
            continue
        name = "cms" if key == "mdhaps" else key
        if name not in versions:
            raise incompatible(f"Unknown {kind} requirement")
        if not satisfies(contract_version(name, versions[name]), requirement):
            raise incompatible(f"requires.{key} is incompatible with {versions[name]}")
    if "mdhapsVersion" in manifest and not satisfies(
        contract_version("cms", versions["cms"]), manifest["mdhapsVersion"]
    ):
        raise incompatible(f"mdhapsVersion is incompatible with {versions['cms']}")
