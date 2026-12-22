"""Permission vocabulary shared by user roles, API keys and the admin interface."""

from collections.abc import Iterable

# Wildcards and legacy scope spellings are never assignable to a custom role.
PERMISSIONS = (
    "dashboard:read",
    "content:read",
    "content:write:own",
    "content:write",
    "content:publish",
    "content:delete",
    "content:preview",
    "versions:read",
    "translations:read",
    "translations:write",
    "translations:publish",
    "translations:delete",
    "content_types:read",
    "content_types:manage",
    "media:read",
    "media:write:own",
    "media:write",
    "search:read",
    "search:stats",
    "analytics:read",
    "users:manage",
    "roles:manage",
    "settings:manage",
    "operations:read",
    "themes:manage",
    "locales:manage",
    "plugins:use",
    "plugins:manage",
    "api_keys:manage",
    "webhooks:manage",
    "audit:read",
    "cache:revalidate",
    "comments:moderate",
    "forms:manage",
    "leads:manage",
)

_IMPLIES = {
    "settings:manage": ("operations:read",),
    "content:read": ("content_types:read", "versions:read", "translations:read"),
    "content:write:own": ("content:read",),
    "content:write": ("content:write:own",),
    "content:publish": ("content:write",),
    "content:delete": ("content:read",),
    "content:preview": ("content:read",),
    "versions:read": ("content_types:read",),
    "translations:read": ("content_types:read",),
    "translations:write": ("content:read",),
    "translations:publish": ("translations:write",),
    "translations:delete": ("translations:read",),
    "content_types:manage": ("content_types:read",),
    "media:write:own": ("media:read",),
    "media:write": ("media:write:own",),
    "search:read": ("search:stats",),
    "plugins:manage": ("plugins:use",),
}


def expand_permissions(grants: Iterable[str]) -> set[str]:
    """Explicit allowlist. Historical custom roles may have arbitrary JSON."""
    result = {name for name in grants if isinstance(name, str) and name in PERMISSIONS}
    pending = list(result)
    while pending:
        for implied in _IMPLIES.get(pending.pop(), ()):
            if implied not in result:
                result.add(implied)
                pending.append(implied)
    return result


IMPLIED_PERMISSIONS = {
    key: sorted(expand_permissions([key]) - {key}) for key in PERMISSIONS
}


FLEET_CLIENT = "fleet_client"


def role_permissions(name: str, grants: list[str]) -> set[str]:
    # Clients may only see explicitly linked projects. A persisted grant, even
    # from an older installation, can never turn this into a CMS account.
    if name == FLEET_CLIENT or not isinstance(grants, list):
        return set()
    if name == "super_admin" and "*" in grants:
        return set(PERMISSIONS)
    return expand_permissions(grants)


def issuer_allows(role: str, grants: list[str], permissions: set[str]) -> bool:
    """A key must stay within its issuer's live grants at edit time and use time."""
    issuer = role_permissions(role, grants)
    return "api_keys:manage" in issuer and permissions <= issuer

# These are initial grants. Authenticated requests read the persisted policy.
_VIEWER = ["content_types:read", "versions:read", "translations:read", "media:read", "search:stats"]
_CONTRIBUTOR = [*_VIEWER, "content:read", "content:write:own", "media:write:own", "translations:write"]
SYSTEM_ROLES = {
    FLEET_CLIENT: [],
    "super_admin": ["*"],
    # Existing and new administrators inherit operations:read via settings:manage.
    "admin": [p for p in PERMISSIONS if p != "operations:read"],
    "editor": [
        *_CONTRIBUTOR,
        "content:write",
        "content:publish",
        "translations:publish",
        "content:delete",
        "content:preview",
        "media:write",
        "search:read",
        "analytics:read",
        "plugins:use",
        "cache:revalidate",
        "comments:moderate",
    ],
    "contributor": _CONTRIBUTOR,
    "viewer": _VIEWER,
}

# A key is a separate principal. Even '*' never grants a user session,
# administration rights or "own" scopes based on the creator's identity.
MACHINE_PERMISSIONS = frozenset({
    "content:read", "content:write", "content:publish", "content:delete",
    "content:preview", "versions:read", "translations:read", "translations:write",
    "translations:publish", "translations:delete", "content_types:read", "media:read", "media:write",
    "search:read", "search:stats", "comments:moderate",
})
_LEGACY_SCOPES = {
    "read:content": ("content:read", "content:preview"),
    "write:content": (
        "content:publish", "content:delete", "content:preview",
        "translations:write", "translations:publish", "translations:delete",
    ),
    "read:media": ("media:read",),
    "write:media": ("media:write",),
    "read:search": ("search:read",),
}
# Existing wildcard keys must not gain access to operational details on update.
EXPLICIT_SCOPES = frozenset({"operations:read"})
ALLOWED_SCOPES = MACHINE_PERMISSIONS.union(_LEGACY_SCOPES, EXPLICIT_SCOPES, {"*"})


def key_permissions(scopes: Iterable[str]) -> set[str]:
    """Preserve existing API-key wire formats without exposing other permissions."""
    grants = set()
    for scope in scopes:
        if scope == "*":
            grants.update(MACHINE_PERMISSIONS)
        elif scope in MACHINE_PERMISSIONS or scope in EXPLICIT_SCOPES:
            grants.add(scope)
        elif scope in _LEGACY_SCOPES:
            grants.update(_LEGACY_SCOPES[scope])
    return expand_permissions(grants)
