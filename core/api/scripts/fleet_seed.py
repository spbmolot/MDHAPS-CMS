"""Initialize one empty installation. Run in a separate, clean Python process."""
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "core/api"))
sys.path.append(str(ROOT))

from examples.studio.translations import seed_translations  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db.init_db import init_database  # noqa: E402
from app.db.session import close_db, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.content_types import default_content_types  # noqa: E402
from scripts.site_bundle import import_site  # noqa: E402


@asynccontextmanager
async def _offline(_app):
    # No running services exist yet. Defer search, scheduling and retry
    # workers to the first real startup. The normal API writes the outbox.
    await init_db(get_settings())
    try:
        yield
    finally:
        await close_db()


def seed(name: str, template: str, email: str, password: str):
    asyncio.run(init_database(get_settings().database_url, email, password))
    app.router.lifespan_context = _offline
    with TestClient(app, base_url="http://127.0.0.1") as client:
        result = client.post("/api/auth/login", json={"email": email, "password": password})
        headers = {"Authorization": "Bearer " + result.raise_for_status().json()["access_token"]}
        client.headers.update(headers)
        if template == "studio":
            demo = ROOT / "examples/studio"
            profile = json.loads((demo / "site.json").read_text("utf-8"))
            profile["presentation"]["footerText"] = name
            entries = json.loads((demo / "content.json").read_text("utf-8"))
        else:
            profile = {
                "version": 1,
                "theme": "default",
                "settings": {"language": "ru"},
                "presentation": {"footerText": name},
                "types": {
                    key: {"label": obj["label"], "fields": obj["fields"]}
                    for key, obj in default_content_types().items()
                },
                "sections": [],
            }
            entries = [
                {
                    "content_type_id": "post",
                    "slug": "welcome",
                    "status": "published",
                    "fields": {
                        "title": name,
                        "excerpt": "Первая публикация",
                        "body": "<p>Здесь можно рассказать о проекте и его команде.</p>",
                    },
                },
            ]
        for group in ("settings", "presentation"):
            profile[group]["siteName"] = name
        import_site(client, profile, apply=True, content=entries)
        locales = client.get("/api/i18n/locales?active_only=false").raise_for_status().json()
        if any(item["code"] == "ru" for item in locales):
            client.put(
                "/api/i18n/locales/ru", json={"is_default": True, "is_active": True}
            ).raise_for_status()
        else:
            client.post(
                "/api/i18n/locales",
                json={
                    "code": "ru",
                    "native_name": "Русский",
                    "name": "Russian",
                    "is_default": True,
                },
            ).raise_for_status()
        if template == "studio":
            seed_translations(client, headers)


if __name__ == "__main__":
    seed(**json.loads(sys.stdin.buffer.read().decode("utf-8")))
