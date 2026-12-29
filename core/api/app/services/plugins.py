"""Plugins: the API side of the plugin host (core/plugin-host).

Plugins are Node.js packages in plugins/<slug> on the server, run by the plugin
host in its own process. The API
- keeps a registry (the plugins table) synced from the host: what is
  installed, which hooks and routes each plugin has, enabled flag, settings;
- calls before-hooks inside content requests (a plugin can change fields or
  refuse the save) and after-hooks from the event side effects;
- proxies /api/ext/<slug>/... to plugin routes after checking auth itself.

Before-hooks fail closed: if an enabled plugin subscribed to the hook cannot be
reached, the save is refused (503) rather than silently skipping its checks.
"""

import re
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.logging import get_logger
from app.db.models.plugin import Plugin
from app.security.auth import TokenData
from app.services.content_types import ContentTypeUpdate
from app.services.extension_contract import check_manifest, incompatible

logger = get_logger(__name__)

BEFORE_HOOKS = ("content.beforeSave", "content.beforeDelete")
AFTER_HOOKS = (
    "content.created",
    "content.updated",
    "content.published",
    "content.unpublished",
    "content.deleted",
    "media.uploaded",
    "media.updated",
    "media.deleted",
)


class PluginHostUnavailable(Exception):
    """The host is not configured, not running or answered nonsense."""


@dataclass
class Caller:
    """Who the plugin acts for; token lets ctx.api call the API as that user."""
    user: TokenData | None = None
    token: str | None = None

    def __post_init__(self) -> None:
        if self.user is not None and self.user.auth_type == "api_key":
            self.token = None

    def as_json(self) -> dict[str, Any]:
        user = None
        if self.user:
            user = {"id": self.user.user_id, "email": self.user.email, "role": self.user.role}
        return {"user": user, "token": self.token}


class PluginHost:
    def __init__(self, url: str, secret: str, timeout: float, route_timeout: float | None = None) -> None:
        self.url = url.rstrip("/")
        self.headers = {"X-Plugin-Host-Secret": secret}
        self.timeout = timeout
        # Routes can be long-running (an LLM call); hooks cannot, they run inside a transaction
        self.route_timeout = route_timeout or timeout

    async def _request(self, method: str, path: str, json: dict | None = None, timeout: float | None = None) -> Any:
        try:
            async with httpx.AsyncClient(timeout=timeout or self.timeout) as client:
                response = await client.request(method, f"{self.url}{path}", json=json, headers=self.headers)
        except httpx.HTTPError as e:
            raise PluginHostUnavailable(f"plugin host unreachable: {e}") from e
        if response.status_code != 200:
            raise PluginHostUnavailable(f"plugin host answered {response.status_code}: {response.text[:200]}")
        return response.json()

    async def list_plugins(self) -> list[dict[str, Any]]:
        return await self._request("GET", "/plugins")

    async def run_hook(self, hook: str, calls: list[dict], payload: dict, caller: Caller) -> dict:
        return await self._request(
            "POST", f"/hooks/{hook}", {"plugins": calls, "payload": payload, **caller.as_json()}
        )

    async def run_route(self, slug: str, settings: dict, request: dict, caller: Caller) -> dict:
        return await self._request(
            "POST", f"/routes/{slug}", {"settings": settings, "request": request, **caller.as_json()},
            timeout=self.route_timeout,
        )


def get_plugin_host() -> PluginHost | None:
    """None when PLUGIN_HOST_URL is not set: plugins are off."""
    settings = get_settings()
    if not settings.plugin_host_url or not settings.plugin_host_secret:
        return None
    return PluginHost(
        settings.plugin_host_url,
        settings.plugin_host_secret,
        settings.plugin_host_timeout,
        route_timeout=settings.plugin_route_timeout,
    )


# --- registry ------------------------------------------------------------------

# Where the admin may render a plugin action button; extending the list is a conscious API change
ADMIN_ACTION_PLACEMENTS = ("translation-editor", "content-editor", "media-library")
ADMIN_ACTION_AUTH = ("public", "user", "editor", "admin")
ADMIN_ACTION_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ADMIN_ACTION_LOCALE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")

# Shown instead of a password-format setting value; sending it back keeps the stored secret
MASKED_SECRET = "********"


# Strength order of the auth levels; a weaker button than its route is always an author's mistake
AUTH_STRENGTH = {"public": 0, "user": 1, "editor": 2, "admin": 3}


UI_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
UI_SOURCES = ("values", "slug", "texts", "plain-texts", "source-texts", "draft-texts", "selected-text")
UI_FIELD_TYPES = ("text", "url", "textarea", "number", "select", "checkbox")
UI_RESULT_KEYS = {
    "copy": ("type", "key", "label", "format"),
    "download": ("type", "key", "extension", "mime"),
    "text": ("type", "key", "label", "apply"),
    "list": ("type", "key", "item", "heading", "empty", "more"),
}


def _admin_action_ui_error(ui: Any) -> str | None:
    """adminActions[].ui describes a window the admin draws from the manifest alone, so anything
    unknown is refused. Mirrors actionUiError in core/plugin-host/src/loader.ts."""

    def is_name(value: Any) -> bool:
        return isinstance(value, str) and bool(UI_NAME.match(value))

    def is_caption(value: Any) -> bool:
        return isinstance(value, str) and 0 < len(value) <= 500

    def is_text(value: Any) -> bool:
        if isinstance(value, dict):
            return bool(value) and all(
                isinstance(locale, str) and ADMIN_ACTION_LOCALE.match(locale) and is_caption(caption)
                for locale, caption in value.items()
            )
        return is_caption(value)

    def unknown(value: dict, keys: tuple[str, ...]) -> str | None:
        return next((key for key in value if key not in keys), None)

    if not isinstance(ui, dict):
        return "ui must be an object"
    extra = unknown(ui, ("title", "submit", "fields", "send", "requires", "result"))
    if extra:
        return f"ui.{extra} is not supported"
    for key in ("title", "submit"):
        if key in ui and not is_text(ui[key]):
            return f'ui.{key} must be a caption or {{"language": "caption"}}'

    if "fields" in ui:
        fields = ui["fields"]
        if not isinstance(fields, list) or len(fields) > 20:
            return "ui.fields must be a list of at most 20 fields"
        names: set[str] = set()
        for index, field in enumerate(fields):
            where = f"ui.fields[{index}]"
            if not isinstance(field, dict):
                return f"{where} must be an object"
            extra = unknown(
                field, ("name", "label", "type", "options", "default", "placeholder", "maxLength", "wide")
            )
            if extra:
                return f"{where}.{extra} is not supported"
            if not is_name(field.get("name")) or field["name"] in names:
                return f'{where}.name must be a unique name like "tone"'
            names.add(field["name"])
            if not is_text(field.get("label")):
                return f"{where}.label is required"
            kind = field.get("type", "text")
            if kind not in UI_FIELD_TYPES:
                return f"{where}.type must be one of {', '.join(UI_FIELD_TYPES)}"
            if (kind == "select") != ("options" in field):
                return f'{where}.options are required for "select" and only for it'
            if "options" in field:
                options = field["options"]
                if (
                    not isinstance(options, list)
                    or not 0 < len(options) <= 50
                    or not all(
                        isinstance(option, dict)
                        and not unknown(option, ("value", "label"))
                        and isinstance(option.get("value"), str)
                        and is_text(option.get("label"))
                        for option in options
                    )
                ):
                    return f'{where}.options must be a list of {{"value", "label"}}'
            if "default" in field:
                default = field["default"]
                if kind == "checkbox":
                    fits = isinstance(default, bool)
                elif kind == "number":
                    fits = isinstance(default, int | float) and not isinstance(default, bool)
                else:
                    fits = isinstance(default, str)
                if not fits:
                    return f"{where}.default does not match the field type"
            if "placeholder" in field and not isinstance(field["placeholder"], str):
                return f"{where}.placeholder must be a string"
            if "maxLength" in field:
                limit = field["maxLength"]
                if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                    return f"{where}.maxLength must be a positive integer"
            if "wide" in field and not isinstance(field["wide"], bool):
                return f"{where}.wide must be true or false"

    if "send" in ui:
        if not isinstance(ui["send"], dict):
            return 'ui.send must be {"key": "source"}'
        for key, source in ui["send"].items():
            if not is_name(key):
                return f'ui.send.{key} must be a name like "text"'
            if not isinstance(source, str) or not (
                source in UI_SOURCES or (source.startswith("field:") and is_name(source[6:]))
            ):
                return f'ui.send.{key} must be "field:<name>" or one of {", ".join(UI_SOURCES)}'

    if "requires" in ui:
        needs = ui["requires"]
        if not isinstance(needs, list) or not all(
            isinstance(need, dict)
            and not unknown(need, ("field", "type"))
            and is_name(need.get("field"))
            and ("type" not in need or is_name(need["type"]))
            for need in needs
        ):
            return 'ui.requires must be a list of {"field", "type"}'

    if "result" in ui:
        result = ui["result"]
        if not isinstance(result, dict) or not isinstance(result.get("type"), str) or result["type"] not in UI_RESULT_KEYS:
            return f"ui.result.type must be one of {', '.join(UI_RESULT_KEYS)}"
        extra = unknown(result, UI_RESULT_KEYS[result["type"]])
        if extra:
            return f'ui.result.{extra} is not supported for "{result["type"]}"'
        if not is_name(result.get("key")):
            return 'ui.result.key must be a name like "text"'
        for key in ("label", "heading", "empty"):
            if key in result and not is_text(result[key]):
                return f'ui.result.{key} must be a caption or {{"language": "caption"}}'
        if "format" in result and result["format"] != "url":
            return 'ui.result.format must be "url"'
        if "apply" in result and not isinstance(result["apply"], bool):
            return "ui.result.apply must be true or false"
        if result["type"] == "download":
            extension = result.get("extension")
            if not isinstance(extension, str) or not re.fullmatch(r"[a-z0-9]{1,10}", extension):
                return 'ui.result.extension must be like "md"'
            mime = result.get("mime")
            if mime is not None and not (
                isinstance(mime, str) and re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+", mime)
            ):
                return 'ui.result.mime must be like "text/markdown"'
        if result["type"] == "list":
            item = result.get("item")
            if (
                not isinstance(item, str)
                or len(item) > 500
                or not re.search(r"\{(?:field:)?[A-Za-z_][A-Za-z0-9_]*\}", item)
            ):
                return 'ui.result.item must be a row template like "{name}: {value}"'
            if "more" in result:
                more = result["more"]
                if (
                    not isinstance(more, dict)
                    or unknown(more, ("key", "text"))
                    or not is_name(more.get("key"))
                    or not is_text(more.get("text"))
                ):
                    return 'ui.result.more must be {"key", "text"}'
    return None


def _admin_action_error(actions: Any, routes: list[dict]) -> str | None:
    """adminActions declare buttons the admin shows for a plugin; every field is required,
    and the button's route must be one of the plugin's declared routes."""
    if actions is None:
        return None
    if not isinstance(actions, list):
        return "invalid adminActions in plugin.json: must be a list"
    paths = {}
    for route in routes:
        path = route.get("path", "")
        paths.setdefault(path.rstrip("/") or "/", []).append(route.get("auth"))
    for index, action in enumerate(actions):
        where = f"adminActions[{index}]"
        if not isinstance(action, dict):
            return f"invalid {where} in plugin.json: must be an object"
        for key in ("id", "label", "placement", "route", "auth"):
            if not isinstance(action.get(key), str) or not action[key]:
                return f"invalid {where} in plugin.json: {key} is required"
        if not ADMIN_ACTION_ID.match(action["id"]):
            return f'invalid {where} in plugin.json: id must be slug-like ("translate")'
        if action["placement"] not in ADMIN_ACTION_PLACEMENTS:
            return f"invalid {where} in plugin.json: placement must be one of {', '.join(ADMIN_ACTION_PLACEMENTS)}"
        if action["auth"] not in ADMIN_ACTION_AUTH:
            return f"invalid {where} in plugin.json: auth must be one of {', '.join(ADMIN_ACTION_AUTH)}"
        if not action["route"].startswith("/"):
            return f'invalid {where} in plugin.json: route must start with "/"'
        labels = action.get("labels")
        if labels is not None:
            if not isinstance(labels, dict):
                return f'invalid {where} in plugin.json: labels must be {{"language": "caption"}}'
            for locale, caption in labels.items():
                if not ADMIN_ACTION_LOCALE.match(locale) or not isinstance(caption, str) or not caption:
                    return (
                        f"invalid {where} in plugin.json: labels.{locale} must be a caption "
                        f'for a language like "ru"'
                    )
        if action.get("ui") is not None:
            # The media library has no place for a described window yet
            if action["placement"] == "media-library":
                return f"invalid {where} in plugin.json: ui is not supported in the media library"
            problem = _admin_action_ui_error(action["ui"])
            if problem:
                return f"invalid {where} in plugin.json: {problem}"
        target = action["route"].rstrip("/") or "/"
        if target not in paths:
            return f"invalid {where} in plugin.json: no route with path {action['route']} declared in routes"
        # The button may hide the route from low roles (stronger), but showing it to users the
        # route itself rejects (weaker) is a dead button, so it is an error either way
        route_auth = min(paths[target], key=lambda a: AUTH_STRENGTH[a])
        if AUTH_STRENGTH[action["auth"]] < AUTH_STRENGTH[route_auth]:
            return (
                f"invalid {where} in plugin.json: auth '{action['auth']}' is weaker than "
                f"the route's auth '{route_auth}'"
            )
    return None


def _manifest_error(info: dict[str, Any]) -> str | None:
    """Content types, fields and admin actions must be valid for the admin forms."""
    try:
        for content_type in info.get("contentTypes") or []:
            ContentTypeUpdate(fields=content_type.get("fields", []))
        for fields in (info.get("fields") or {}).values():
            ContentTypeUpdate(fields=fields)
    except ValidationError as e:
        first = e.errors()[0]
        return f"invalid field in plugin.json: {'.'.join(map(str, first['loc']))}: {first['msg']}"
    return _admin_action_error(info.get("adminActions"), info.get("routes") or [])


async def sync_registry(session: AsyncSession, host: PluginHost) -> list[Plugin]:
    """Add plugins the host reports, refresh known ones, mark vanished ones unavailable."""
    # Reject the entire batch before updating, disabling or adding any plugin.
    candidates = await host.list_plugins()
    for info in candidates:
        if info.get("errorCode") == "extension_incompatible":
            raise incompatible("The plugin host rejected an incompatible plugin")
        check_manifest("plugin", info)
    reported = {info["slug"]: info for info in candidates}
    existing = {p.slug: p for p in (await session.execute(select(Plugin))).scalars()}

    for slug, info in reported.items():
        plugin = existing.get(slug)
        if plugin is None:
            plugin = Plugin(slug=slug, name=info["name"], settings={}, hooks=[], permissions=[])
            session.add(plugin)
            existing[slug] = plugin
        plugin.name = info["name"]
        plugin.version = info["version"]
        plugin.description = info.get("description")
        plugin.author = info.get("author")
        plugin.homepage = info.get("homepage")
        plugin.settings_schema = info.get("settings")
        plugin.hooks = info.get("hooks") or []
        plugin.manifest = {
            **{key: info[key] for key in ("requires", "mdhapsVersion") if key in info},
            "routes": info.get("routes") or [],
            "contentTypes": info.get("contentTypes") or [],
            "fields": info.get("fields") or {},
            "adminActions": info.get("adminActions") or [],
        }
        plugin.load_error = info.get("error") or _manifest_error(info)
        plugin.is_available = True
        if plugin.load_error and plugin.is_enabled:
            plugin.is_enabled = False
            logger.warning("Plugin disabled: failed to load", plugin=slug, error=plugin.load_error)

    for slug, plugin in existing.items():
        if slug not in reported:
            plugin.is_available = False

    await session.flush()
    return sorted(existing.values(), key=lambda p: p.slug)


async def active_plugins(session: AsyncSession) -> list[Plugin]:
    """Enabled plugins that the host has loaded, in the order hooks run (by slug)."""
    result = await session.execute(
        select(Plugin)
        .where(Plugin.is_enabled.is_(True), Plugin.is_available.is_(True), Plugin.load_error.is_(None))
        .order_by(Plugin.slug)
    )
    return list(result.scalars())


def _calls(plugins: list[Plugin], hook: str) -> list[dict[str, Any]]:
    return [{"slug": p.slug, "settings": p.settings or {}} for p in plugins if hook in (p.hooks or [])]


# --- hooks -----------------------------------------------------------------------

async def run_before_hook(session: AsyncSession, hook: str, payload: dict, caller: Caller) -> dict:
    """Run a before-hook; returns the (possibly changed) payload or raises HTTPException."""
    calls = _calls(await active_plugins(session), hook)
    if not calls:
        return payload

    host = get_plugin_host()
    try:
        if host is None:
            raise PluginHostUnavailable("PLUGIN_HOST_URL is not set")
        result = await host.run_hook(hook, calls, payload, caller)
    except PluginHostUnavailable as e:
        logger.error("Plugin host unavailable for a before-hook", hook=hook, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Plugins are unavailable, the change was not saved. Try again later.",
        ) from e

    if result.get("ok"):
        return result["payload"]
    plugin, message = result.get("plugin"), result.get("message", "")
    if result.get("kind") == "rejected":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=message)
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Plugin '{plugin}' failed, the change was not saved: {message}",
    )


async def run_after_hook(hook: str, payload: dict) -> None:
    """Background: notify subscribed plugins; failures are only logged."""
    from app.db.session import get_session_context  # noqa: PLC0415 - avoids an import cycle

    async with get_session_context() as session:
        calls = _calls(await active_plugins(session), hook)
    if not calls:
        return
    host = get_plugin_host()
    if host is None:
        logger.warning("Plugin after-hook skipped: PLUGIN_HOST_URL is not set", hook=hook)
        return
    result = await host.run_hook(hook, calls, payload, Caller())
    for item in result.get("results", []):
        if not item.get("ok"):
            logger.error("Plugin after-hook failed", hook=hook, plugin=item.get("slug"), error=item.get("error"))


# --- routes ----------------------------------------------------------------------

def match_route(routes: list[dict], method: str, path: str) -> dict | None:
    """Same matching as the host: "/items/:id" matches "/items/42"."""
    parts = [p for p in path.split("/") if p]
    for route in routes:
        if route["method"] != method.upper():
            continue
        segments = [s for s in route["path"].split("/") if s]
        if len(segments) == len(parts) and all(
            s.startswith(":") or s == p for s, p in zip(segments, parts, strict=False)
        ):
            return route
    return None


# --- settings --------------------------------------------------------------------

def _password_keys(schema: dict | None) -> set[str]:
    """Settings keys declared with {"format": "password"}; their values never leave the API."""
    properties = (schema or {}).get("properties", {})
    return {k for k, p in properties.items() if isinstance(p, dict) and p.get("format") == "password"}


def mask_secrets(schema: dict | None, values: dict[str, Any]) -> dict[str, Any]:
    """Replace non-empty password-format values with the mask for the settings form."""
    keys = _password_keys(schema)
    return {k: (MASKED_SECRET if k in keys and v else v) for k, v in values.items()}


def resolve_secret_sentinels(schema: dict | None, values: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """Interpret the mask in values the admin sends back:
    the mask keeps the stored secret, an empty string clears it, anything else is a new secret."""
    keys = _password_keys(schema)
    resolved = dict(values)
    for key in keys & set(resolved):
        if resolved[key] == MASKED_SECRET:
            if current.get(key):
                resolved[key] = current[key]
            else:
                del resolved[key]
        elif resolved[key] == "":
            del resolved[key]
    return resolved


def effective_settings(plugin: Plugin) -> dict[str, Any]:
    """Saved values over the schema defaults (what the plugin sees as ctx.settings)."""
    properties = (plugin.settings_schema or {}).get("properties", {})
    values = {k: p["default"] for k, p in properties.items() if "default" in p}
    return {**values, **(plugin.settings or {})}


def validate_settings(schema: dict | None, values: dict[str, Any]) -> list[str]:
    """Check values against the settings schema subset plugins can declare."""
    properties = (schema or {}).get("properties", {})
    errors = []
    for key in values:
        if key not in properties:
            errors.append(f"{key}: unknown setting")
    types = {"string": str, "boolean": bool, "integer": int, "number": (int, float)}
    for key, prop in properties.items():
        if key not in values or values[key] is None:
            if key in (schema or {}).get("required", []):
                errors.append(f"{key}: required")
            continue
        value = values[key]
        expected = types.get(prop.get("type"), object)
        # bool is an int in Python, but not a number here
        if not isinstance(value, expected) or (isinstance(value, bool) and prop.get("type") != "boolean"):
            errors.append(f"{key}: must be {prop.get('type')}")
            continue
        if "enum" in prop and value not in prop["enum"]:
            errors.append(f"{key}: must be one of {prop['enum']}")
        if isinstance(value, int | float) and not isinstance(value, bool):
            if "minimum" in prop and value < prop["minimum"]:
                errors.append(f"{key}: must be >= {prop['minimum']}")
            if "maximum" in prop and value > prop["maximum"]:
                errors.append(f"{key}: must be <= {prop['maximum']}")
        if isinstance(value, str) and "maxLength" in prop and len(value) > prop["maxLength"]:
            errors.append(f"{key}: at most {prop['maxLength']} characters")
    return errors
