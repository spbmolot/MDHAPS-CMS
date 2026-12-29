"""Round trip through two disposable API installations and a built Next.js theme."""
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from html.parser import HTMLParser
from urllib.parse import urlsplit
from pathlib import Path

import httpx

from translations import seed_translations

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
API = ROOT / "core" / "api"
STUDIO = ROOT / "themes" / "studio"
PY = sys.executable


class PublicHead(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.alternates = {}
        self.canonical = None
        self.title = ""
        self.language = None
        self.in_title = False
        self.feed(page.raise_for_status().text)

    def handle_starttag(self, tag, attrs):
        item = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "html":
            self.language = item.get("lang")
        if tag == "link" and item.get("rel") in ("canonical", "alternate"):
            url = urlsplit(item["href"])
            assert url.scheme in ("https", "http") and url.netloc
            path = url.path + ("?" + url.query if url.query else "")
            if item["rel"] == "canonical":
                self.canonical = path
            elif "hreflang" in item:
                self.alternates[item["hreflang"]] = path

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


def check_language_links(client, site, headers):
    # The only active languages here are English (source) and Russian.
    path = "/services/house"
    translated = path + "?lang=ru"
    endpoint = "/api/i18n/content/service/house/translations"

    def head(url):
        return PublicHead(client.get(site + url))

    def original():
        assert head(path).alternates == {"en": path, "x-default": path}
        fallback = head(translated)
        assert fallback.canonical == path and not fallback.alternates

    original()
    client.post(endpoint, headers=headers, json={
        "locale_code": "ru", "fields": {"title": "Проверка перевода"},
        "status": "published",
    }).raise_for_status()
    try:
        links = {"en": path, "ru": translated, "x-default": path}
        for url in (path, translated):
            page = head(url)
            assert page.canonical == url and page.alternates == links, page.alternates
            assert page.language == ("ru" if url == translated else "en")
        assert head(translated).title == "Проверка перевода"
    finally:
        client.delete(endpoint + "/ru", headers=headers).raise_for_status()
    original()


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return str(sock.getsockname()[1])


@contextmanager
def server(cmd, cwd, env, health):
    with subprocess.Popen(cmd, cwd=cwd, env=env) as process:
        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(200):
                    if process.poll() is not None:
                        raise RuntimeError("Server exited")
                    try:
                        if client.get(health).is_success:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.3)
                else:
                    raise RuntimeError(f"Server not ready: {health}")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()


def run(directory, source, target=None):
    directory.mkdir()
    key = secrets.token_hex(32)
    env = dict(
        os.environ,
        SECRET_KEY=key,
        JWT_SECRET_KEY=secrets.token_hex(32),
        ENVIRONMENT="development",
        DATABASE_URL=f"sqlite+aiosqlite:///{directory.as_posix()}/api.db",
        CONFIG_DIR=str(directory / "config"),
        UPLOADS_DIR=str(directory / "uploads"),
        BACKUPS_DIR=str(directory / "backups"),
        THEMES_DIR=str(ROOT / "themes"),
        FLEET_DIR="",
        REDIS_URL="redis://127.0.0.1:9/0?socket_connect_timeout=0.1",
        MEILISEARCH_URL="http://127.0.0.1:9",
        CLICKHOUSE_HOST="",
        THEME_REVALIDATE_URL="",
        THEME_RUNTIME_URL="",
        PLUGIN_HOST_URL="",
        PLUGIN_HOST_SECRET="",
        SEARCH_SEMANTIC_ENABLED="false",
        NO_PROXY="127.0.0.1,localhost",
    )
    email = "studio@example.com"
    subprocess.run(
        [PY, "app/db/init_db.py", "--admin-email", email, "--admin-password", key],
        cwd=API,
        env=env,
        check=True,
    )
    api_port = port()
    url = "http://127.0.0.1:" + api_port
    cmd = [
        PY,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        api_port,
        "--no-access-log",
    ]
    with server(cmd, API, env, url + "/api/health"), httpx.Client(
        base_url=url, trust_env=False
    ) as client:
        token = (
            client.post("/api/auth/login", json={"email": email, "password": key})
            .raise_for_status()
            .json()["access_token"]
        )

        def bundle(action, path, *flags):
            subprocess.run(
                [
                    PY,
                    "-m",
                    "scripts.site_bundle",
                    action,
                    str(path),
                    "--url",
                    url,
                    *flags,
                ],
                cwd=API,
                env=dict(env, MDHAPS_TOKEN=token),
                check=True,
            )

        if target:
            bundle("import", source, "--apply")
            bundle("export", target)
            return
        content = str(HERE / "content.json")
        bundle("import", source, "--content", content)
        assert client.get("/api/settings/theme").json()["theme"] == "default"
        bundle("import", source, "--content", content, "--apply")
        assert client.get("/api/settings/theme").json()["theme"] == "studio"
        headers = {"Authorization": "Bearer " + token}
        # The same translated blocks must appear at both the preview and
        # the public address. Missing translations fall back to the source.
        client.post("/api/i18n/locales", headers=headers, json={
            "code": "ru", "name": "Russian", "native_name": "Русский",
        }).raise_for_status()
        fields = client.get("/api/content/page/home").raise_for_status().json()["fields"]
        fields["title"] = "Архитектурное бюро"
        fields["blocks"][0]["title"] = "Дом у реки"
        fields["blocks"][0]["_design"] = {
            "artwork": "cabin", "padX": 24, "padY": 28, "background": "#dcebe5", "color": "#173c35",
            "align": "center", "font": "serif", "size": 18, "headingSize": 44, "weight": 600,
            "tablet": {"hidden": True}, "mobile": {"hidden": False},
        }
        fields["blocks"][1]["_design"] = {"tablet": {"hidden": True}}
        # Exercise all shared sections on a translation while the source keeps
        # its original, unstyled two-block layout.
        fields["blocks"].extend([
            {
                "type": "service_grid", "title": "Другие услуги",
                "services": ["interior", "site", "interior", "site"],
                "_design": {"hidden": True, "mobile": {"hidden": False, "columns": 4, "gap": 16}},
            },
            {
                "type": "stats", "title": "Бюро в цифрах",
                "items": [
                    {"title": "12", "text": "Лет работы"},
                    {"title": "42", "text": "Проекта"},
                    {"title": "8", "text": "Городов"},
                ],
                "_design": {
                    "columns": 3, "gap": 36, "padX": 28, "radius": 24, "headingSize": 40,
                    "tablet": {"columns": 2, "gap": 20, "padX": 16, "headingSize": 32},
                    "mobile": {"columns": 1, "gap": 12, "radius": 8, "headingSize": 26},
                },
            },
            {
                "type": "steps", "title": "Как мы работаем",
                "items": [{"title": "Встреча", "text": "Знакомимся с участком."}],
                "_design": {"tablet": {"hidden": True}, "mobile": {"hidden": False}},
            },
            {
                "type": "pricing", "title": "Тарифы",
                "items": [{"title": "Эскиз", "price": "50 000 ₽", "text": "Два варианта."}],
            },
            {"type": "quote", "title": "Нина", "text": "В доме много света."},
            {
                "type": "faq", "title": "Вопросы и ответы",
                "items": [{"title": "Где встречаемся?", "text": "В студии или онлайн."}],
            },
        ])
        client.post("/api/i18n/content/page/home/translations", headers=headers, json={
            "locale_code": "ru", "fields": fields, "status": "published",
        }).raise_for_status()
        preview = (
            client.post("/api/content/page/home/preview-token", headers=headers)
            .raise_for_status()
            .json()
        )
        site_port = port()
        site = "http://127.0.0.1:" + site_port
        start = [
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "-H",
            "127.0.0.1",
            "-p",
            site_port,
        ]
        with server(start, STUDIO, dict(env, MDHAPS_API_URL=url + "/api"), site):
            # Check the actual server-rendered fallback, then exercise the
            # translation importer twice without replacing the custom Russian page.
            fallback = client.get(site + "/en/home").raise_for_status()
            assert "Пространство для жизни" in fallback.text
            assert 'data-testid="studio-consultation"' not in fallback.text
            assert client.get(site + "/forms/consultation").status_code == 404
            assert client.get(site + "/en/forms/consultation").status_code == 404
            def locales():
                return client.get("/api/i18n/locales?active_only=false").raise_for_status().json()

            check_language_links(client, site, headers)
            before = locales()
            assert next(row["code"] for row in before if row["is_default"]) == "en"
            assert seed_translations(client, headers, dry_run=True) == 54
            try:
                seed_translations(client, headers)
            except ValueError as exc:
                assert "--set-source-ru" in str(exc)
            else:
                raise AssertionError("Changed the default language without confirmation")
            assert locales() == before
            created = seed_translations(client, headers, set_source_ru=True)
            assert created == 54
            assert next(row["code"] for row in locales() if row["is_default"]) == "ru"
            assert PublicHead(client.get(site + "/")).language == "ru"
            specialist = PublicHead(client.get(site + "/specialists/vera?lang=fr"))
            assert specialist.canonical == "/specialists/vera?lang=fr"
            assert specialist.alternates["ru"] == "/specialists/vera"
            assert len(specialist.alternates) == 11
            house = client.get("/api/content/service/house").raise_for_status().json()
            center = client.get(
                "/api/i18n/center", params={"content_id": house["id"]}, headers=headers
            ).raise_for_status().json()
            assert center["counts"]["missing"] == 0 and center["counts"]["published"] == 9
            repeated = seed_translations(client, headers)
            assert repeated == 0
            # A new visible hero takes the heading when the first is hidden.
            client.post("/api/content/page", headers=headers, json={
                "slug": "layout-test", "status": "published",
                "fields": {"title": "Макет", "blocks": [
                    {"type": "hero", "title": "Дом", "text": "Описание дома",
                     "_design": {"mobile": {"hidden": True}}},
                    {"type": "hero", "title": "Сад", "text": "Описание сада"},
                    {"type": "service_grid", "title": "Услуги", "services": ["house"],
                     "_design": {"hidden": True}},
                ]},
            }).raise_for_status()
            # Both the translated publication and preview must keep the source
            # layout while rendering only translated copy, even two levels down.
            layout = {
                "type": "container",
                "_design": {
                    "tracks": [2, 1], "gap": 24, "vertical": "center",
                    "tablet": {"tracks": [1, 1, 1], "gap": 18, "vertical": "start"},
                    "mobile": {"tracks": [1], "gap": 12, "vertical": "stretch"},
                },
                "blocks": [
                    {"type": "quote", "title": "Анна", "text": "Дом",
                     "_design": {"tablet": {"span": 2}}},
                    {"type": "container", "_design": {"gap": 8, "tracks": [1]}, "blocks": [
                        {"type": "quote", "title": "Иван", "text": "Свет",
                         "_design": {"color": "#173c35", "mobile": {"size": 19}}},
                        {"type": "faq", "title": "Вопросы",
                         "items": [{"title": "Когда?", "text": "Завтра."}]},
                    ]},
                    {"type": "quote", "title": "Ольга", "text": "Сад",
                     "_design": {"span": 3, "mobile": {"hidden": True}}},
                ],
            }
            # Swap two quotes in the source, then link the translations by ID.
            # Matching by type and position would hide the wrong quote on mobile.
            layout["blocks"][0]["_design"]["color"] = "#ff0000"
            layout["blocks"][2]["_design"]["color"] = "#0000ff"
            layout["blocks"].reverse()
            grid_page = client.post("/api/content/page", headers=headers, json={
                "slug": "grid-test", "status": "published",
                "fields": {"title": "Отзывы", "blocks": [layout]},
            }).raise_for_status()
            translated = {
                "type": "container", "blocks": [
                    {"type": "quote", "title": "Anna", "text": "House"},
                    {"type": "container", "blocks": [
                        {"type": "quote", "title": "Ivan", "text": "Light"},
                        {"type": "faq", "title": "Questions",
                         "items": [{"title": "When?", "text": "Tomorrow."}]},
                    ]},
                    {"type": "quote", "title": "Olga", "text": "Garden"},
                ],
            }
            base_grid = grid_page.json()["fields"]["blocks"][0]
            translated["_block_id"] = base_grid["_block_id"]
            for section, original in zip(translated["blocks"], reversed(base_grid["blocks"]), strict=True):
                section["_block_id"] = original["_block_id"]
            for locale in locales():
                if locale["code"] != "ru":
                    client.post("/api/i18n/content/page/grid-test/translations", headers=headers, json={
                        "locale_code": locale["code"], "status": "published",
                        "fields": {"title": "Reviews", "blocks": [translated]},
                    }).raise_for_status()
            grid_preview = client.post(
                "/api/content/page/grid-test/preview-token", headers=headers
            ).raise_for_status().json()["preview_token"]
            # Exercise the same inner layout both in one narrow cell and across
            # the full four columns. Long words have no natural break points.
            title = "АрхитектурноСтроительнаяМастерская"
            tracks = {"tracks": [1, 1, 1, 1], "gap": 12}
            compact = [
                {"type": "faq", "title": title, "items": [{"title": title, "text": title}]},
                {"type": "stats", "title": title, "items": [{"title": "288", "text": title}]},
                {"type": "pricing", "title": title,
                 "items": [{"title": title, "text": title, "price": "50 000 ₽"}]},
                {"type": "quote", "title": title, "text": title},
            ]
            narrow = {"type": "container", "_design": tracks, "blocks": compact}
            client.post("/api/content/page", headers=headers, json={
                "slug": "narrow-test", "status": "published",
                "fields": {"title": "Сетка", "blocks": [{
                    "type": "container", "_design": tracks, "blocks": [
                        *compact, narrow, {**narrow, "_design": {**tracks, "span": 4}},
                    ],
                }]},
            }).raise_for_status()
            # Use the actual builder preset, only in this disposable database.
            # Public submissions must reach this runtime API, even though Next
            # was built before either random test port existed.
            preset = json.loads(subprocess.check_output([
                "node", "-e",
                "const {fromTemplate} = require('./core/admin/components/forms/presets.ts');"
                "process.stdout.write(JSON.stringify(fromTemplate('consultation')))",
            ], cwd=ROOT))
            assert preset["channels"] == []
            client.post(
                "/api/forms", headers=headers, json={**preset, "published": True}
            ).raise_for_status()
            # Save a distinct palette in this isolated Studio instance and
            # restore the exact settings even if a browser assertion fails.
            settings_url = "/api/settings/theme"
            previous = client.get(settings_url).raise_for_status().json()["globalStyles"]
            styles = {
                "background": "#f1f4f9", "color": "#102030", "accent": "#165ea5",
                "font": "serif", "headingFont": "mono", "size": 17, "headingSize": 38,
                "radius": 12, "gap": 16, "maxWidth": 1080,
            }

            def change_styles(old, new):
                changed = client.put(settings_url, headers=headers, json={
                    "expectedTheme": "studio", "expectedGlobalStyles": old, "globalStyles": new,
                }).raise_for_status()
                assert changed.json()["globalStyles"] == new

            change_styles(previous, styles)
            try:
                subprocess.run(
                    ["node", "browser.cjs", site, "--global-styles"], cwd=HERE, check=True
                )
            finally:
                change_styles(styles, previous)
            assert client.get(settings_url).raise_for_status().json()["globalStyles"] == previous
            for path, expected in json.loads((HERE / "routes.json").read_text("utf-8")).items():
                response = client.get(site + path)
                assert response.status_code == expected, (path, response.status_code)
            subprocess.run(
                ["node", "browser.cjs", site],
                cwd=HERE,
                check=True,
                env=dict(os.environ, PREVIEW_TOKEN=preview["preview_token"], GRID_PREVIEW=grid_preview),
            )
            leads = client.get("/api/leads", headers=headers).raise_for_status().json()
            assert leads["total"] == 1
            lead = leads["items"][0]
            assert lead["locale"] == "ar" and lead["form_slug"] == "consultation"
            assert lead["values"] == {
                "service": "interior", "specialist": "ilya", "name": "Demo",
                "contact": "email", "email": "visitor@example.org",
            }
            offer = next(field["offer"] for field in lead["fields"] if field["type"] == "service")
            assert offer["slug"] == "interior" and offer["duration"] == "من 8 أسابيع"
            assert "previous" not in offer and "token" not in offer
            assert lead["deliveries"] == []
            stats = client.get("/api/forms", headers=headers).raise_for_status().json()["forms"][0]
            assert stats["views"] == 1 and stats["submissions"] == 1

            # The contact template remains available when consultation cannot be booked.
            contact = {**preset, "slug": "contact", "published": True,
                       "fields": [field for field in preset["fields"] if field["key"] == "name"]}
            client.post("/api/forms", headers=headers, json=contact).raise_for_status()
            form_url = site + "/fr/forms/consultation"
            for specialist in ("ilya", "vera"):
                client.post(
                    f"/api/content/specialist/{specialist}/unpublish", headers=headers
                ).raise_for_status()
            unavailable = client.get(form_url).raise_for_status().text
            assert 'data-testid="public-catalog-empty"' in unavailable
            assert 'href="/fr/forms/contact"' in unavailable
            assert 'data-testid="public-submit"' not in unavailable
            client.post("/api/content/specialist/vera/publish", headers=headers).raise_for_status()
            assert 'data-testid="public-submit"' in client.get(form_url).raise_for_status().text


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        profile = root / "export.json"
        run(root / "source", HERE / "site.json", profile)
        run(root / "destination", profile)
    print("Studio transfer, 10 languages, profile, catalog, design, preview, mobile, forms and 404 passed")
