"""Publish missing Studio demo translations after importing site.json and content.json."""
import argparse
import json
import os
import re
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
LOCALES = {
    "ru": ("Russian", "Русский"),
    "en": ("English", "English"),
    "zh": ("Chinese", "简体中文"),
    "es": ("Spanish", "Español"),
    "fr": ("French", "Français"),
    "de": ("German", "Deutsch"),
    "pt": ("Portuguese", "Português"),
    "ja": ("Japanese", "日本語"),
    "ar": ("Arabic", "العربية"),
    "hi": ("Hindi", "हिन्दी"),
}


def seed_translations(
    client: httpx.Client,
    headers: dict[str, str],
    *,
    dry_run: bool = False,
    set_source_ru: bool = False,
) -> int:
    """Return the number of translations created (or planned in dry-run mode)."""
    entries = json.loads((HERE / "content.json").read_text(encoding="utf-8"))
    translations = json.loads((HERE / "translations.json").read_text(encoding="utf-8"))
    slugs = {entry["slug"] for entry in entries}
    if translations.keys() != LOCALES.keys() - {"ru"} or any(
        fields.keys() != slugs for fields in translations.values()
    ):
        raise ValueError("Incomplete Studio translation set")

    def read(path):
        return client.get("/api/" + path, headers=headers).raise_for_status().json()

    # Check the entire source set before enabling any locales. The slugs alone
    # cannot distinguish the demo from a customised site.
    if read("settings/theme")["theme"] != "studio":
        raise ValueError("Import the Studio profile before loading translations")
    pending = []
    for entry in entries:
        slug = entry["slug"]
        path = f"content/{entry['content_type_id']}/{slug}"
        source = read(path)
        expected = dict(entry, version=1, meta=None, publish_at=None, unpublish_at=None)
        # This sample contains a single hero and service grid. Server-assigned
        # IDs may differ per site, but every other property must still match.
        if entry["content_type_id"] == "page":
            seen = set()
            blocks = source["fields"].get("blocks")
            if not isinstance(blocks, list):
                raise ValueError(f"Studio source differs from the unedited demo at {path}")
            for block in blocks:
                if isinstance(block, dict) and "_block_id" in block:
                    token = block.pop("_block_id")
                    if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token) or token in seen:
                        raise ValueError(f"Invalid Studio block identity at {path}")
                    seen.add(token)
        if any(source[key] != value for key, value in expected.items()):
            raise ValueError(f"Studio source differs from the unedited demo at {path}")
        endpoint = f"i18n/{path}/translations"
        existing = {item["locale_code"] for item in read(endpoint)["items"]}
        for code, records in translations.items():
            if code not in existing:
                pending.append((endpoint, {
                    "locale_code": code, "fields": records[slug], "status": "published",
                }))

    locales = {row["code"]: row for row in read("i18n/locales?active_only=false")}
    current = next((code for code, row in locales.items() if row["is_default"]), None)
    if current != "ru":
        warning = (
            f"The Studio originals are Russian, but the site's default locale is "
            f"{current or 'unset'}. Setting ru as default affects the entire site."
        )
        if not set_source_ru:
            warning += " To confirm, pass --set-source-ru with --apply."
            if not dry_run:
                raise ValueError(warning)
        print(warning)
    changes = []
    for code, (name, native) in LOCALES.items():
        if code not in locales:
            changes.append(("POST", "i18n/locales", {
                "code": code, "name": name, "native_name": native,
                "direction": "rtl" if code == "ar" else "ltr",
                "is_default": code == "ru",
            }))
        elif code == "ru" and current != "ru":
            changes.append(("PUT", "i18n/locales/ru", {"is_active": True, "is_default": True}))
        elif not locales[code]["is_active"]:
            changes.append(("PUT", f"i18n/locales/{code}", {"is_active": True}))

    if dry_run:
        print(f"Locales to add, activate or set as default: {len(changes)}")
        return len(pending)

    # The API validates the fields and page blocks. Never PUT a translation,
    # even if an editor creates one between the preflight and POST.
    changes.extend(("POST", endpoint, data) for endpoint, data in pending)
    for method, endpoint, data in changes:
        response = client.request(method, "/api/" + endpoint, headers=headers, json=data)
        if not response.is_success:
            code = data.get("locale_code") or data.get("code", "")
            raise ValueError(f"{method} {endpoint} {code}: {response.status_code} {response.text[:500]}")
    return len(pending)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="API origin without /api")
    parser.add_argument("--apply", action="store_true", help="Activate locales and publish translations")
    parser.add_argument(
        "--set-source-ru", action="store_true",
        help="Confirm changing the site-wide default locale to Russian for these demo originals",
    )
    args = parser.parse_args()
    token = os.environ.get("MDHAPS_TOKEN")
    if not token:
        parser.error("Set MDHAPS_TOKEN to an administrator access token")
    try:
        with httpx.Client(base_url=args.url, timeout=30) as client:
            count = seed_translations(
                client, {"Authorization": f"Bearer {token}"},
                dry_run=not args.apply, set_source_ru=args.set_source_ru,
            )
    except (httpx.HTTPError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Translations {'published' if args.apply else 'to publish'}: {count}")
