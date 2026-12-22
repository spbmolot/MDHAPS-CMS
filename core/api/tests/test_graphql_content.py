"""WP2: dynamic content queries in the generated GraphQL schema."""

import asyncio
from datetime import UTC, datetime

from app.db.models.plugin import Plugin
from app.db.session import get_session_context


def graphql(client, query, headers=None):
    response = client.post("/api/graphql", json={"query": query}, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def create_content(client, headers, slug, status="published", fields=None, content_type="post"):
    response = client.post(
        f"/api/content/{content_type}",
        headers=headers,
        json={
            "slug": slug,
            "status": status,
            "fields": fields if fields is not None else {"title": slug, "body": f"Body {slug}"},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def post_fields(title="Title", body="Body", **extra):
    return {"title": title, "body": body, **extra}


def test_schema_contains_generated_types_and_queries(api):
    client, _ = api

    body = graphql(
        client,
        """
        {
          postType: __type(name: "Post") { name fields { name type { kind name ofType { kind name } } } }
        }
        """,
    )

    assert "errors" not in body, body
    post_fields_by_name = {field["name"]: field for field in body["data"]["postType"]["fields"]}
    assert post_fields_by_name["title"]["type"]["kind"] == "NON_NULL"
    assert post_fields_by_name["excerpt"]["type"]["name"] == "String"
    assert post_fields_by_name["featuredImage"]["type"]["name"] == "String"
    introspection = graphql(
        client,
        '{ queryType: __type(name: "Query") { fields { name } } }',
    )
    query_names = {field["name"] for field in introspection["data"]["queryType"]["fields"]}
    assert {"post", "postList", "page", "pageList"} <= query_names


def test_single_post_by_slug_typed_fields_and_fields_json(api):
    client, admin = api
    create_content(
        client,
        admin,
        "graphql-hello",
        fields=post_fields(
            "GraphQL title",
            "GraphQL body",
            featured_image="/uploads/cover.png",
            unknown_legacy="kept raw",
        ),
    )

    body = graphql(
        client,
        """
        {
          post(slug: "graphql-hello") {
            slug
            status
            title
            body
            featuredImage
            fieldsJson
            meta
            publishAt
            unpublishAt
          }
        }
        """,
    )

    assert "errors" not in body, body
    post = body["data"]["post"]
    assert post["slug"] == "graphql-hello"
    assert post["status"] == "published"
    assert post["title"] == "GraphQL title"
    assert post["featuredImage"] == "/uploads/cover.png"
    assert post["fieldsJson"]["unknown_legacy"] == "kept raw"
    assert post["fieldsJson"]["title"] == "GraphQL title"


def test_list_pagination_and_sort_both_directions(api):
    client, admin = api
    for slug in ("alpha", "beta", "gamma"):
        create_content(client, admin, slug)

    ascending = graphql(
        client,
        '{ postList(page: 1, limit: 2, sort: "slug") { items { slug } total page limit pages } }',
    )
    assert "errors" not in ascending, ascending
    data = ascending["data"]["postList"]
    assert [item["slug"] for item in data["items"]] == ["alpha", "beta"]
    assert data["total"] == 3
    assert data["page"] == 1
    assert data["limit"] == 2
    assert data["pages"] == 2

    descending = graphql(
        client,
        '{ postList(page: 1, limit: 3, sort: "-slug") { items { slug } } }',
    )
    assert [item["slug"] for item in descending["data"]["postList"]["items"]] == ["gamma", "beta", "alpha"]

    second_page = graphql(
        client,
        '{ postList(page: 2, limit: 2, sort: "slug") { items { slug } page pages } }',
    )
    assert [item["slug"] for item in second_page["data"]["postList"]["items"]] == ["gamma"]


def test_anonymous_cannot_see_draft_but_admin_can(api):
    client, admin = api
    create_content(client, admin, "public-post")
    create_content(client, admin, "secret-draft", status="draft")

    anonymous_one = graphql(client, '{ post(slug: "secret-draft") { slug status } }')
    assert anonymous_one["data"]["post"] is None

    anonymous_list = graphql(client, '{ postList(limit: 20, sort: "slug") { items { slug } total } }')
    assert [item["slug"] for item in anonymous_list["data"]["postList"]["items"]] == ["public-post"]
    assert anonymous_list["data"]["postList"]["total"] == 1

    admin_one = graphql(client, '{ post(slug: "secret-draft") { slug status } }', headers=admin)
    assert admin_one["data"]["post"]["status"] == "draft"

    admin_list = graphql(
        client,
        '{ postList(limit: 20, sort: "slug", status: "draft") { items { slug } total } }',
        headers=admin,
    )
    assert [item["slug"] for item in admin_list["data"]["postList"]["items"]] == ["secret-draft"]
    assert admin_list["data"]["postList"]["total"] == 1


def test_api_key_with_read_content_scope_can_see_drafts(api):
    client, admin = api
    create_content(client, admin, "key-visible-draft", status="draft")
    created = client.post(
        "/api/api-keys",
        headers=admin,
        json={"name": "graphql reader", "scopes": ["read:content"]},
    )
    assert created.status_code == 201, created.text
    headers = {"X-API-Key": created.json()["key"]}

    body = graphql(client, '{ post(slug: "key-visible-draft") { slug status } }', headers=headers)

    assert "errors" not in body, body
    assert body["data"]["post"]["status"] == "draft"


def test_draft_token_opens_exact_draft_to_anonymous(api):
    client, admin = api
    create_content(client, admin, "token-draft", status="draft", fields=post_fields("Secret", "Secret body"))
    create_content(client, admin, "other-draft", status="draft")
    token_response = client.post("/api/content/post/token-draft/preview-token", headers=admin)
    assert token_response.status_code == 200, token_response.text
    token = token_response.json()["preview_token"]

    allowed = graphql(
        client,
        '{ post(slug: "token-draft", draftToken: "%s") { slug status title } }' % token,
    )
    assert allowed["data"]["post"]["status"] == "draft"
    assert allowed["data"]["post"]["title"] == "Secret"

    wrong_slug = graphql(
        client,
        '{ post(slug: "other-draft", draftToken: "%s") { slug status } }' % token,
    )
    assert wrong_slug["data"]["post"] is None

    missing = graphql(client, '{ post(slug: "missing") { slug } }')
    assert missing["data"]["post"] is None


def test_new_content_type_is_visible_in_graphql_without_restart(api):
    client, admin = api
    created = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "recipe",
            "label": "Recipe",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "cooking_time", "type": "number", "label": "Cooking time"},
                {"name": "is_vegan", "type": "boolean", "label": "Vegan"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    create_content(
        client,
        admin,
        "soup",
        content_type="recipe",
        fields={"title": "Soup", "cooking_time": 20, "is_vegan": True},
    )

    body = graphql(
        client,
        '{ recipe(slug: "soup") { title cookingTime isVegan fieldsJson } }',
    )

    assert "errors" not in body, body
    assert body["data"]["recipe"]["title"] == "Soup"
    assert body["data"]["recipe"]["cookingTime"] == 20
    assert body["data"]["recipe"]["isVegan"] is True

    # A type mutation invalidates the registry cache as well: the generated
    # schema gains the new field without restarting the API process.
    updated = client.put(
        "/api/content-types/recipe",
        headers=admin,
        json={
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "cooking_time", "type": "number", "label": "Cooking time"},
                {"name": "is_vegan", "type": "boolean", "label": "Vegan"},
                {"name": "servings", "type": "number", "label": "Servings"},
            ]
        },
    )
    assert updated.status_code == 200, updated.text
    create_content(
        client,
        admin,
        "tea",
        content_type="recipe",
        fields={"title": "Tea", "cooking_time": 5, "is_vegan": True, "servings": 2},
    )
    mutated = graphql(client, '{ recipe(slug: "tea") { servings } }')
    assert "errors" not in mutated, mutated
    assert mutated["data"]["recipe"]["servings"] == 2

    filtered = graphql(client, '{ recipeList(where: {servings: {gte: 2}}) { items { slug } total } }')
    assert "errors" not in filtered, filtered
    assert [item["slug"] for item in filtered["data"]["recipeList"]["items"]] == ["tea"]
    assert filtered["data"]["recipeList"]["total"] == 1


def test_date_datetime_number_boolean_select_relation_scalar_mapping(api):
    client, admin = api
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
                {"name": "release_date", "type": "date", "label": "Release date"},
                {"name": "release_at", "type": "datetime", "label": "Release at"},
                {"name": "mode", "type": "select", "label": "Mode", "options": ["a", "b"]},
                {"name": "related_post", "type": "relation", "label": "Related", "relation_type": "post"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    create_content(
        client,
        admin,
        "chair",
        content_type="product",
        fields={
            "title": "Chair",
            "price": 12.5,
            "in_stock": True,
            "release_date": "2026-12-03",
            "release_at": "2026-12-03T10:30:00+00:00",
            "mode": "a",
            "related_post": "some-slug",
        },
    )

    # WP4: a relation whose relation_type exists in the registry resolves to
    # the target object (batched), no longer to the raw slug string.
    create_content(client, admin, "some-slug")

    body = graphql(
        client,
        """
        {
          product(slug: "chair") {
            price
            inStock
            releaseDate
            releaseAt
            mode
            relatedPost { slug title }
          }
        }
        """,
    )

    assert "errors" not in body, body
    product = body["data"]["product"]
    assert product["price"] == 12.5
    assert product["inStock"] is True
    assert product["releaseDate"] == "2026-12-03"
    assert product["releaseAt"].startswith("2026-12-03T10:30:00")
    assert product["mode"] == "a"
    assert product["relatedPost"]["slug"] == "some-slug"
    assert product["relatedPost"]["title"] == "some-slug"


def test_plugin_content_type_is_part_of_generated_schema_without_plugin_host(api):
    client, admin = api

    async def insert_plugin():
        async with get_session_context() as session:
            session.add(
                Plugin(
                    slug="gallery",
                    name="Gallery",
                    version="1.0.0",
                    is_enabled=True,
                    is_available=True,
                    hooks=[],
                    settings={},
                    permissions=[],
                    installed_at=datetime.now(UTC),
                    manifest={
                        "contentTypes": [
                            {
                                "name": "gallery_item",
                                "label": "Gallery item",
                                "fields": [
                                    {"name": "title", "type": "text", "label": "Title", "required": True},
                                    {"name": "image", "type": "image", "label": "Image"},
                                ],
                            }
                        ]
                    },
                )
            )
            await session.commit()

    asyncio.run(insert_plugin())
    create_content(
        client,
        admin,
        "cover",
        content_type="gallery_item",
        fields={"title": "Cover", "image": "/uploads/cover.png"},
    )

    body = graphql(client, '{ galleryItem(slug: "cover") { title image } }')

    assert "errors" not in body, body
    assert body["data"]["galleryItem"]["title"] == "Cover"
    assert body["data"]["galleryItem"]["image"] == "/uploads/cover.png"


def test_user_fields_colliding_with_system_names_get_deterministic_suffixes(api):
    """M1: a type legally declaring slug/meta/created_at must not break the schema.

    The system fields keep their names and semantics; the user fields stay
    reachable under deterministic suffixed names ({camel}_{sha1(raw)[:8]}).
    """
    import hashlib

    client, admin = api
    created = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "collisiontype",
            "label": "Collision type",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "slug", "type": "text", "label": "User slug field"},
                {"name": "meta", "type": "text", "label": "User meta field"},
                {"name": "created_at", "type": "text", "label": "User created_at field"},
            ],
        },
    )
    assert created.status_code == 201, created.text
    create_content(
        client,
        admin,
        "collision-entry",
        content_type="collisiontype",
        fields={
            "title": "Collision entry",
            "slug": "user-slug-value",
            "meta": "user-meta-value",
            "created_at": "user-created-at-value",
        },
    )

    def suffix(raw):
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]

    user_slug = f"slug_{suffix('slug')}"
    user_meta = f"meta_{suffix('meta')}"
    user_created_at = f"createdAt_{suffix('created_at')}"

    selection = " ".join([user_slug, user_meta, user_created_at])
    body = graphql(
        client,
        """
        {
          collisiontype(slug: "collision-entry") {
            slug
            meta
            createdAt
            %s
          }
        }
        """
        % selection,
    )

    assert "errors" not in body, body
    entry = body["data"]["collisiontype"]
    # system fields are untouched: real slug, real meta (null), real timestamp
    assert entry["slug"] == "collision-entry"
    assert entry["meta"] is None
    assert "T" in entry["createdAt"]  # ISO datetime, not the user's string
    # user data survives under the suffixed names
    assert entry[user_slug] == "user-slug-value"
    assert entry[user_meta] == "user-meta-value"
    assert entry[user_created_at] == "user-created-at-value"

    # Deterministic across schema rebuilds: adding an unrelated type forces a
    # rebuild, the suffixed names stay identical and other types are unaffected.
    added = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "unrelatedtype",
            "label": "Unrelated",
            "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
        },
    )
    assert added.status_code == 201, added.text

    rebuilt = graphql(
        client,
        '{ collisiontype(slug: "collision-entry") { ' + user_slug + ' } postList(limit: 1) { total } }',
    )
    assert "errors" not in rebuilt, rebuilt
    assert rebuilt["data"]["collisiontype"][user_slug] == "user-slug-value"
    assert rebuilt["data"]["postList"]["total"] >= 0  # other types unaffected


def test_one_broken_type_does_not_take_down_the_schema(api, monkeypatch):
    """M1 defense-in-depth: per-type isolation in build_schema.

    Type generation is forced to fail for one type (white-box: monkeypatched
    factory); the schema must still build, health/contentTypes and the other
    types must keep working, only the broken type's queries disappear.
    """
    import app.graphql.schema as schema_module

    client, admin = api
    create_content(client, admin, "isolation-post")

    original_factory = schema_module._content_object_type

    def failing_factory(machine_name, definition, type_name, type_names, valid_targets):
        if machine_name == "post":
            raise RuntimeError("simulated generation failure")
        return original_factory(machine_name, definition, type_name, type_names, valid_targets)

    monkeypatch.setattr(schema_module, "_content_object_type", failing_factory)
    try:
        # The schema cache is module-global and keyed by a content fingerprint
        # shared across tests; without clearing, a cached schema from another
        # test would be reused and the patched factory would never run.
        schema_module._schema_cache.clear()
        survivors = graphql(client, "{ health contentTypes { name } pageList(limit: 1) { total } }")
        broken = graphql(client, "{ postList(limit: 1) { total } }")
    finally:
        monkeypatch.undo()
        schema_module._schema_cache.clear()

    # The endpoint answers 200 (graphql() asserts that) with a working schema:
    # health/contentTypes survive, page (unbroken type) survives — only post's
    # queries are gone, instead of a 500 for every GraphQL request.
    assert "errors" not in survivors, survivors
    assert survivors["data"]["health"] == "ok"
    assert survivors["data"]["pageList"]["total"] >= 0

    # post really is excluded (otherwise the test above would be vacuous):
    # its query is unknown to the schema — a validation error, not a 500.
    assert "errors" in broken, broken

    # sanity: with the factory restored the schema is whole again
    restored = graphql(client, "{ postList(limit: 1) { total } }")
    assert "errors" not in restored, restored


def test_relation_degrades_to_raw_slug_when_target_type_is_excluded(api, monkeypatch):
    """M1 isolation follow-up: a relation pointing at an excluded type degrades
    to the raw slug String instead of taking the dependant type (or the schema)
    down with it."""
    import app.graphql.schema as schema_module

    client, admin = api
    created_b = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "depb",
            "label": "Dependency target",
            "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
        },
    )
    assert created_b.status_code == 201, created_b.text
    created_a = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "depa",
            "label": "Dependant",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "linked", "type": "relation", "label": "Linked", "relation_type": "depb"},
            ],
        },
    )
    assert created_a.status_code == 201, created_a.text
    create_content(client, admin, "target-entry", content_type="depb", fields={"title": "Target"})
    create_content(
        client,
        admin,
        "dependant-entry",
        content_type="depa",
        fields={"title": "Dependant", "linked": "target-entry"},
    )

    # Sanity before breaking anything: the relation resolves as an object.
    healthy = graphql(client, '{ depa(slug: "dependant-entry") { linked { title } } }')
    assert "errors" not in healthy, healthy
    assert healthy["data"]["depa"]["linked"]["title"] == "Target"

    original_factory = schema_module._content_object_type

    def failing_factory(machine_name, definition, type_name, type_names, valid_targets):
        if machine_name == "depb":
            raise RuntimeError("simulated generation failure")
        return original_factory(machine_name, definition, type_name, type_names, valid_targets)

    monkeypatch.setattr(schema_module, "_content_object_type", failing_factory)
    try:
        # module-global cache is keyed by a fingerprint shared across tests;
        # without clearing, the patched factory might never run
        schema_module._schema_cache.clear()
        scalar = graphql(client, '{ depa(slug: "dependant-entry") { title linked } }')
        object_selection = graphql(client, '{ depa(slug: "dependant-entry") { linked { title } } }')
    finally:
        monkeypatch.undo()
        schema_module._schema_cache.clear()

    # (a)+(b): schema builds, depa survives, linked is available as the raw slug string
    assert "errors" not in scalar, scalar
    assert scalar["data"]["depa"]["title"] == "Dependant"
    assert scalar["data"]["depa"]["linked"] == "target-entry"

    # non-vacuous: the field really is a scalar now — object selection on it is
    # rejected by validation, so the pass above cannot be the pre-break object type
    assert "errors" in object_selection, object_selection

    # after restore the relation is object-typed again
    restored = graphql(client, '{ depa(slug: "dependant-entry") { linked { title } } }')
    assert "errors" not in restored, restored
    assert restored["data"]["depa"]["linked"]["title"] == "Target"
