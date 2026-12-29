"""Populate an empty, local PostgreSQL lab with multilingual CMS records.

Run after init_db.py. Never deletes or replaces existing rows.
"""
import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

import asyncpg

# The English version is also present in the locale table, as in Studio.
TEXT = {
    "en": (
        "English",
        "City garden",
        "A quiet courtyard connects the library and the public garden.",
    ),
    "ru": (
        "Русский",
        "Городской сад",
        "Тихий двор связывает библиотеку и городской сад.",
    ),
    "ar": (
        "العربية",
        "حديقة المدينة",
        "يربط الفناء الهادئ بين المكتبة والحديقة العامة.",
    ),
    "de": (
        "Deutsch",
        "Stadtgarten",
        "Ein ruhiger Innenhof verbindet die Bibliothek mit dem Stadtgarten.",
    ),
    "fr": (
        "Français",
        "Jardin urbain",
        "Une cour paisible relie la bibliothèque au jardin public.",
    ),
    "es": (
        "Español",
        "Jardín urbano",
        "Un patio tranquilo conecta la biblioteca con el jardín público.",
    ),
    "pt": (
        "Português",
        "Jardim urbano",
        "Um pátio tranquilo liga a biblioteca ao jardim público.",
    ),
    "ja": ("日本語", "都市の庭", "静かな中庭が図書館と公共庭園をつないでいます。"),
    "zh": ("中文", "城市花园", "一座安静的庭院连接着图书馆和公共花园。"),
    "hi": ("हिन्दी", "शहर का बगीचा", "एक शांत आँगन पुस्तकालय को सार्वजनिक उद्यान से जोड़ता है।"),
}


def uid(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"mdhaps-scale/{key}"))


def fields(i: int, code: str) -> str:
    _, title, sentence = TEXT[code]
    link = 1 if i % 4 == 0 else max(1, i - 1)
    if i % 103 == 0:
        link = 999999
    paragraphs = "".join(
        f"<p>{sentence} {i}.{j} {sentence}</p>" for j in range(1, 8 + i % 7)
    )
    return json.dumps(
        {
            "title": f"{title} · {i:05d}",
            "excerpt": sentence,
            "body": f'<h2>{title}</h2>{paragraphs}<a href="/{code}/blog/garden-{link:05d}">{title} {link}</a>',
            "tags": f"garden, zone-{i % 25:02d}",
            "author": "Studio",
        },
        ensure_ascii=False,
    )


async def seed(url: str, email: str, count: int) -> None:
    from urllib.parse import urlsplit

    target = urlsplit(url)
    if (
        target.hostname not in {"127.0.0.1", "::1"}
        or target.scheme not in {"postgresql+asyncpg", "postgresql"}
        or not target.path.startswith("/mdhaps_scale_")
        or target.query
        or target.fragment
        or not 100 <= count <= 100000
    ):
        raise ValueError(
            "Use an empty local mdhaps_scale_* database and 100–100000 records"
        )
    con = await asyncpg.connect(url.replace("postgresql+asyncpg:", "postgresql:"))
    try:
        async with con.transaction():
            if not (await con.fetchval("SELECT current_database()")).startswith(
                "mdhaps_scale_"
            ):
                raise ValueError("Refusing a non-lab database")
            await con.execute("LOCK TABLE content, locales IN EXCLUSIVE MODE")
            if await con.fetchval("SELECT EXISTS(SELECT 1 FROM content)"):
                raise ValueError("Content already exists. Use a fresh lab.")
            owner = await con.fetchval("SELECT id FROM users WHERE email=$1", email)
            if not owner:
                raise ValueError("Run init_db.py first with the lab administrator")
            for code, (name, _, _) in TEXT.items():
                await con.execute(
                    """INSERT INTO locales (id,code,name,native_name,is_default,is_active,direction)
                    VALUES ($1,$2,$3,$3,$4,true,$5) ON CONFLICT(code) DO NOTHING""",
                    uid(code),
                    code,
                    name,
                    code == "en",
                    "rtl" if code == "ar" else "ltr",
                )
            locales = dict(await con.fetch("SELECT code,id FROM locales"))
            if set(locales) != set(TEXT):
                raise ValueError("Unexpected locales in lab")
            now = datetime.now(UTC).replace(microsecond=0)
            translates = 0
            for start in range(1, count + 1, 100):
                posts, versions, copies = [], [], []
                for i in range(start, min(count + 1, start + 100)):
                    slug = f"garden-{i:05d}"
                    key = uid(slug)
                    status = "draft" if i % 10 == 0 else "published"
                    created = now - timedelta(minutes=(count - i) * 5)
                    schedule = (
                        (now + timedelta(days=1 + (i // 20) % 24))
                        if i % 20 == 0
                        else None
                    )
                    value = fields(i, "en")
                    version = 2 if i % 7 == 0 else 1
                    posts.append(
                        (
                            key,
                            "post",
                            slug,
                            status,
                            version,
                            value,
                            owner,
                            owner,
                            created,
                            created,
                            created if status == "published" else None,
                            schedule,
                        )
                    )
                    for n in range(1, version + 1):
                        snapshot = (
                            value
                            if n == version
                            else value.replace("City garden", "Garden")
                        )
                        versions.append(
                            (
                                uid(f"{slug}/{n}"),
                                key,
                                n,
                                "post",
                                slug,
                                status,
                                snapshot,
                                "create" if n == 1 else "update",
                                owner,
                                created,
                            )
                        )
                    for j, code in enumerate(TEXT):
                        if j and (i + 3 * j) % 5 == 0:
                            continue
                        draft = j and (i + j) % 13 == 0
                        copies.append(
                            (
                                uid(f"{slug}/{code}"),
                                key,
                                locales[code],
                                fields(i, code),
                                "draft" if draft else "published",
                                60 if draft else 100,
                                1,
                                1 if j % 2 else version,
                                owner,
                                created,
                                created,
                            )
                        )
                for table, columns, rows in (
                    (
                        "content",
                        "id content_type_id slug status version fields created_by updated_by created_at updated_at published_at publish_at",
                        posts,
                    ),
                    (
                        "content_versions",
                        "id content_id version content_type_id slug status fields change_type created_by created_at",
                        versions,
                    ),
                    (
                        "content_translations",
                        "id content_id locale_id fields status progress version source_version translated_by created_at updated_at",
                        copies,
                    ),
                ):
                    await con.copy_records_to_table(
                        table, columns=columns.split(), records=rows
                    )
                translates += len(copies)
                if (start - 1) % 5000 == 0:
                    print(f"Prepared {start - 1 + len(posts)}/{count} entries", flush=True)
        # Keep the 1.x baseline runnable before the transactional tag index exists.
        if await con.fetchval("SELECT to_regclass('content_tag_index') IS NOT NULL"):
            await con.execute("ANALYZE content_tag_index")
        for table in ("content", "content_versions", "content_translations"):
            await con.execute(f"ANALYZE {table}")
        print(
            json.dumps(
                {"posts": count, "translations": translates, "locales": len(TEXT)}
            )
        )
    finally:
        await con.close()


if __name__ == "__main__":
    asyncio.run(
        seed(
            os.environ["MDHAPS_SCALE_DATABASE_URL"],
            os.environ["E2E_ADMIN_EMAIL"],
            int(os.environ.get("MDHAPS_SCALE_SIZE", "5000")),
        )
    )
