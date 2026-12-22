"""WP4: server-side locale overlay and object-typed relations in GraphQL."""

from sqlalchemy import event

import app.db.session as db_session
from app.config import get_settings


def graphql(client, query, headers=None):
    response = client.post("/api/graphql", json={"query": query}, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def create_locale(client, headers, code="ru", name="Russian", native_name="Русский", **extra):
    response = client.post(
        "/api/i18n/locales",
        headers=headers,
        json={"code": code, "name": name, "native_name": native_name, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_post(client, headers, slug, status="published", fields=None):
    response = client.post(
        "/api/content/post",
        headers=headers,
        json={
            "slug": slug,
            "status": status,
            "fields": fields or {"title": slug, "body": f"Body {slug}"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_translation(client, headers, slug, locale_code, status="published", fields=None, meta=None):
    payload = {"locale_code": locale_code, "fields": fields or {}, "status": status}
    if meta is not None:
        payload["meta"] = meta
    response = client.post(
        f"/api/i18n/content/post/{slug}/translations",
        headers=headers,
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_type(client, headers, name, fields):
    response = client.post(
        "/api/content-types",
        headers=headers,
        json={"name": name, "label": name.capitalize(), "fields": fields},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_entry(client, headers, content_type, slug, fields, status="published"):
    response = client.post(
        f"/api/content/{content_type}",
        headers=headers,
        json={"slug": slug, "status": status, "fields": fields},
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- overlay semantics --------------------------------------------------------


def test_overlay_semantics_table(api):
    """Every row of the theme overlay semantics, pinned server-side."""
    client, admin = api
    create_locale(client, admin)
    create_post(
        client,
        admin,
        "overlay-post",
        fields={
            "title": "Original title",
            "body": "Original body",
            "excerpt": "Original excerpt",
            "tags": "original, tags",
            "author": "Original author",
            "featured_image": "/original.png",
        },
    )
    create_translation(
        client,
        admin,
        "overlay-post",
        "ru",
        fields={
            "title": "  ",  # whitespace-only: falls back
            "body": "",  # empty string: falls back
            "excerpt": "Русский отрывок",  # non-empty string wins
            "tags": ["раз", "два"],  # non-empty array wins
            "author": None,  # explicit null: falls back
            # featured_image absent: falls back
        },
    )

    body = graphql(
        client,
        '{ post(slug: "overlay-post", locale: "ru") { title body excerpt tags author featuredImage fieldsJson } }',
    )

    assert "errors" not in body, body
    post = body["data"]["post"]
    assert post["title"] == "Original title"
    assert post["body"] == "Original body"
    assert post["excerpt"] == "Русский отрывок"
    assert post["author"] == "Original author"
    assert post["featuredImage"] == "/original.png"
    # An array overlaid onto a String-typed field cannot satisfy the scalar
    # type contract: the typed field is null, while fieldsJson — the untyped
    # escape hatch — carries the exact merged array.
    assert post["tags"] is None
    assert post["fieldsJson"]["tags"] == ["раз", "два"]
    assert post["fieldsJson"]["excerpt"] == "Русский отрывок"
    assert post["fieldsJson"]["title"] == "Original title"


def test_overlay_zero_and_false_are_real_values(api):
    client, admin = api
    create_locale(client, admin)
    created = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "product",
            "label": "Product",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "price", "type": "number", "label": "Price"},
                {"name": "in_stock", "type": "boolean", "label": "In stock"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    create_entry(
        client, admin, "product", "widget",
        {"title": "Widget", "price": 10, "in_stock": True},
    )
    response = client.post(
        "/api/i18n/content/product/widget/translations",
        headers=admin,
        json={
            "locale_code": "ru",
            "fields": {"price": 0, "in_stock": False, "title": "Виджет"},
            "status": "published",
        },
    )
    assert response.status_code == 201, response.text

    body = graphql(
        client,
        '{ product(slug: "widget", locale: "ru") { title price inStock } }',
    )

    assert "errors" not in body, body
    product = body["data"]["product"]
    assert product["price"] == 0
    assert product["inStock"] is False
    assert product["title"] == "Виджет"


def test_empty_array_falls_back_but_nonempty_wins(api):
    client, admin = api
    create_locale(client, admin)
    create_post(client, admin, "arrays", fields={"title": "T", "body": "B", "tags": "original"})
    create_translation(client, admin, "arrays", "ru", fields={"tags": []})

    empty = graphql(client, '{ post(slug: "arrays", locale: "ru") { fieldsJson } }')
    assert empty["data"]["post"]["fieldsJson"]["tags"] == "original"

    # Now overwrite the translation with a non-empty array
    updated = client.put(
        "/api/i18n/content/post/arrays/translations/ru",
        headers=admin,
        json={"fields": {"tags": ["переведено"]}},
    )
    assert updated.status_code == 200, updated.text
    nonempty = graphql(client, '{ post(slug: "arrays", locale: "ru") { fieldsJson } }')
    assert nonempty["data"]["post"]["fieldsJson"]["tags"] == ["переведено"]


# --- visibility ---------------------------------------------------------------


def test_anonymous_gets_overlay_only_for_published_translation_of_active_locale(api):
    client, admin = api
    create_locale(client, admin)
    create_post(client, admin, "vis-post", fields={"title": "Visible", "body": "B"})
    create_translation(client, admin, "vis-post", "ru", status="draft", fields={"title": "Черновик"})

    draft = graphql(client, '{ post(slug: "vis-post", locale: "ru") { title translationMeta } }')
    assert draft["data"]["post"]["title"] == "Visible"

    updated = client.put(
        "/api/i18n/content/post/vis-post/translations/ru",
        headers=admin,
        json={"status": "published", "meta": {"seo": "ру-мета"}},
    )
    assert updated.status_code == 200, updated.text
    published = graphql(client, '{ post(slug: "vis-post", locale: "ru") { title translationMeta } }')
    assert published["data"]["post"]["title"] == "Черновик"  # same text, now published
    assert published["data"]["post"]["translationMeta"] == {"seo": "ру-мета"}

    # Deactivating the locale hides the overlay from anonymous again
    deactivated = client.put("/api/i18n/locales/ru", headers=admin, json={"is_active": False})
    assert deactivated.status_code == 200, deactivated.text
    inactive = graphql(client, '{ post(slug: "vis-post", locale: "ru") { title translationMeta } }')
    assert inactive["data"]["post"]["title"] == "Visible"
    assert inactive["data"]["post"]["translationMeta"] is None

    # A privileged caller still sees the translation of the inactive locale
    admin_view = graphql(
        client,
        '{ post(slug: "vis-post", locale: "ru") { title translationMeta } }',
        headers=admin,
    )
    assert admin_view["data"]["post"]["title"] == "Черновик"
    assert admin_view["data"]["post"]["translationMeta"] == {"seo": "ру-мета"}


def test_privileged_sees_draft_translation_in_overlay(api):
    client, admin = api
    create_locale(client, admin)
    create_post(client, admin, "priv-post", fields={"title": "Original", "body": "B"})
    create_translation(client, admin, "priv-post", "ru", status="draft", fields={"title": "Черновой"})

    anonymous = graphql(client, '{ post(slug: "priv-post", locale: "ru") { title } }')
    assert anonymous["data"]["post"]["title"] == "Original"

    privileged = graphql(client, '{ post(slug: "priv-post", locale: "ru") { title } }', headers=admin)
    assert privileged["data"]["post"]["title"] == "Черновой"


def test_unknown_locale_is_clean_original_not_error(api):
    client, admin = api
    create_post(client, admin, "nolocale", fields={"title": "Solo", "body": "B"})

    body = graphql(client, '{ post(slug: "nolocale", locale: "xx") { title translationMeta } }')

    assert "errors" not in body, body
    assert body["data"]["post"]["title"] == "Solo"
    assert body["data"]["post"]["translationMeta"] is None


def test_list_overlay_uses_same_rules(api):
    client, admin = api
    create_locale(client, admin)
    create_post(client, admin, "list-one", fields={"title": "One", "body": "B1"})
    create_post(client, admin, "list-two", fields={"title": "Two", "body": "B2"})
    create_translation(client, admin, "list-one", "ru", fields={"title": "Раз"})

    body = graphql(
        client,
        '{ postList(locale: "ru", sort: "slug") { items { slug title } } }',
    )

    assert "errors" not in body, body
    items = {item["slug"]: item["title"] for item in body["data"]["postList"]["items"]}
    assert items == {"list-one": "Раз", "list-two": "Two"}


# --- relations ----------------------------------------------------------------


def seed_relation_types(client, admin):
    create_type(
        client,
        admin,
        "writer",
        [
            {"name": "name", "type": "text", "label": "Name", "required": True},
            {"name": "masterpiece", "type": "relation", "label": "Masterpiece", "relation_type": "novel"},
        ],
    )
    create_type(
        client,
        admin,
        "novel",
        [
            {"name": "title", "type": "text", "label": "Title", "required": True},
            {"name": "writer", "type": "relation", "label": "Writer", "relation_type": "writer"},
        ],
    )


def test_relation_resolves_nested_object_and_cycle_terminates(api):
    client, admin = api
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "tolstoy", {"name": "Tolstoy", "masterpiece": "war-peace"})
    create_entry(client, admin, "novel", "war-peace", {"title": "War and Peace", "writer": "tolstoy"})

    # A -> B -> A -> B: the cycle does not hang; depth-limit bounds how deep
    # a client can nest, finite nesting just resolves.
    body = graphql(
        client,
        """
        {
          novel(slug: "war-peace") {
            title
            writer { name masterpiece { title writer { name } } }
          }
        }
        """,
    )

    assert "errors" not in body, body
    novel = body["data"]["novel"]
    assert novel["title"] == "War and Peace"
    assert novel["writer"]["name"] == "Tolstoy"
    assert novel["writer"]["masterpiece"]["title"] == "War and Peace"
    assert novel["writer"]["masterpiece"]["writer"]["name"] == "Tolstoy"


def test_cyclic_relation_deeper_than_depth_limit_is_rejected(api):
    """Cycles cannot hang execution: depth-limit(10) rejects deep nesting."""
    client, admin = api
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "cycle-w", {"name": "W", "masterpiece": "cycle-n"})
    create_entry(client, admin, "novel", "cycle-n", {"title": "N", "writer": "cycle-w"})

    # Alternating relation hops: each pair adds two selection levels, so
    # five pairs put the innermost field at depth 12 — beyond the limit of 10.
    deep = "name"
    for _ in range(5):
        deep = "writer { masterpiece { %s } }" % deep
    body = graphql(client, '{ novel(slug: "cycle-n") { title %s } }' % deep)
    assert "errors" in body
    assert any("depth" in str(error.get("message", "")).lower() for error in body["errors"]), body

    # ...while a shallow cycle query resolves normally (execution itself
    # cannot loop: clients must write out every level explicitly).
    shallow = graphql(
        client,
        '{ novel(slug: "cycle-n") { writer { masterpiece { writer { name } } } } }',
    )
    assert "errors" not in shallow, shallow
    assert shallow["data"]["novel"]["writer"]["masterpiece"]["writer"]["name"] == "W"


def test_relation_to_draft_is_null_for_anonymous_but_visible_to_admin(api):
    client, admin = api
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "secret-author", {"name": "Secret"}, status="draft")
    create_entry(client, admin, "novel", "open-novel", {"title": "Open", "writer": "secret-author"})

    anonymous = graphql(client, '{ novel(slug: "open-novel") { writer { name } } }')
    assert "errors" not in anonymous, anonymous
    assert anonymous["data"]["novel"]["writer"] is None

    privileged = graphql(client, '{ novel(slug: "open-novel") { writer { name status } } }', headers=admin)
    assert privileged["data"]["novel"]["writer"]["name"] == "Secret"
    assert privileged["data"]["novel"]["writer"]["status"] == "draft"


def test_relation_to_missing_slug_is_null(api):
    client, admin = api
    seed_relation_types(client, admin)
    create_entry(client, admin, "novel", "orphan", {"title": "Orphan", "writer": "ghost"})

    body = graphql(client, '{ novel(slug: "orphan") { writer { name } } }')

    assert "errors" not in body, body
    assert body["data"]["novel"]["writer"] is None


def test_locale_is_transitive_into_relations_and_overridable(api):
    client, admin = api
    create_locale(client, admin)
    create_locale(client, admin, code="de", name="German", native_name="Deutsch")
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "pushkin", {"name": "Pushkin", "masterpiece": "onegin"})
    create_entry(client, admin, "novel", "onegin", {"title": "Onegin", "writer": "pushkin"})
    client.post(
        "/api/i18n/content/novel/onegin/translations",
        headers=admin,
        json={"locale_code": "ru", "fields": {"title": "Онегин"}, "status": "published"},
    )
    client.post(
        "/api/i18n/content/writer/pushkin/translations",
        headers=admin,
        json={"locale_code": "ru", "fields": {"name": "Пушкин"}, "status": "published"},
    )
    client.post(
        "/api/i18n/content/writer/pushkin/translations",
        headers=admin,
        json={"locale_code": "de", "fields": {"name": "Puschkin"}, "status": "published"},
    )

    transitive = graphql(
        client,
        '{ novel(slug: "onegin", locale: "ru") { title writer { name } } }',
    )
    assert "errors" not in transitive, transitive
    assert transitive["data"]["novel"]["title"] == "Онегин"
    # the relation inherits the parent locale: no separate argument needed
    assert transitive["data"]["novel"]["writer"]["name"] == "Пушкин"

    overridden = graphql(
        client,
        '{ novel(slug: "onegin", locale: "ru") { writer(locale: "de") { name } } }',
    )
    assert "errors" not in overridden, overridden
    assert overridden["data"]["novel"]["writer"]["name"] == "Puschkin"

    no_locale = graphql(client, '{ novel(slug: "onegin") { writer { name } } }')
    assert no_locale["data"]["novel"]["writer"]["name"] == "Pushkin"


def test_combined_filters_sort_locale_and_relations(api):
    client, admin = api
    create_locale(client, admin)
    created = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "review",
            "label": "Review",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "rating", "type": "number", "label": "Rating"},
                {"name": "novel", "type": "relation", "label": "Novel", "relation_type": "novel"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "w1", {"name": "W1", "masterpiece": "n1"})
    create_entry(client, admin, "novel", "n1", {"title": "N1", "writer": "w1"})
    create_entry(client, admin, "review", "r-1", {"title": "Review one", "rating": 5, "novel": "n1"})
    create_entry(client, admin, "review", "r-2", {"title": "Review two", "rating": 3, "novel": "n1"})
    client.post(
        "/api/i18n/content/review/r-1/translations",
        headers=admin,
        json={"locale_code": "ru", "fields": {"title": "Отзыв один"}, "status": "published"},
    )
    client.post(
        "/api/i18n/content/novel/n1/translations",
        headers=admin,
        json={"locale_code": "ru", "fields": {"title": "Роман"}, "status": "published"},
    )

    body = graphql(
        client,
        """
        {
          reviewList(where: {rating: {gte: 4}}, sort: "-slug", locale: "ru") {
            total
            items { slug title novel { title } }
          }
        }
        """,
    )

    assert "errors" not in body, body
    data = body["data"]["reviewList"]
    assert data["total"] == 1
    assert data["items"][0]["slug"] == "r-1"
    assert data["items"][0]["title"] == "Отзыв один"
    # overlay is transitive into the relation as well
    assert data["items"][0]["novel"]["title"] == "Роман"


# --- N+1 measurement ----------------------------------------------------------


def count_selects_during(engine, fn):
    statements = []

    def listener(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", listener)
    try:
        fn()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", listener)
    return len(statements)


def test_list_with_locale_and_relations_has_constant_query_count(api, monkeypatch):
    """The number of SQL statements must not grow with the list size."""
    client, admin = api
    create_locale(client, admin)
    seed_relation_types(client, admin)
    create_entry(client, admin, "writer", "batch-writer", {"name": "BW", "masterpiece": "n-0"})
    for index in range(10):
        slug = f"n-{index}"
        create_entry(client, admin, "novel", slug, {"title": f"Novel {index}", "writer": "batch-writer"})
        client.post(
            f"/api/i18n/content/novel/{slug}/translations",
            headers=admin,
            json={"locale_code": "ru", "fields": {"title": f"Роман {index}"}, "status": "published"},
        )

    engine = db_session.get_engine(get_settings())
    query = """
    {
      novelList(limit: %d, sort: "slug", locale: "ru") {
        items { slug title writer { name } }
      }
    }
    """

    def fetch_novels(limit):
        result = graphql(client, query % limit)
        assert "errors" not in result, result
        items = result["data"]["novelList"]["items"]
        assert len(items) == limit
        for index, item in enumerate(items):
            assert item["title"] == f"Роман {index}"
            assert item["writer"]["name"] == "BW"

    # The registry TTL starts during seeding. On slower runs, expiration
    # between samples would add a type-registry SELECT to just one request.
    monkeypatch.setattr("app.services.content_types.CACHE_TTL_SECONDS", float("inf"))
    fetch_novels(5)  # Warm the schema and type registry before measuring.
    five = count_selects_during(engine, lambda: fetch_novels(5))
    ten = count_selects_during(engine, lambda: fetch_novels(10))
    print(f"N+1 measurement: 5 items -> {five} SELECTs, 10 items -> {ten} SELECTs")

    assert five == ten, f"per-item queries detected: 5 items -> {five} SELECTs, 10 items -> {ten} SELECTs"
    assert five > 0
