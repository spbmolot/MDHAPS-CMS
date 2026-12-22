"""WP3: typed filters over JSON content fields in GraphQL lists."""

from datetime import UTC, datetime

from sqlalchemy.dialects import postgresql, sqlite

from app.db.utils.json_filters import ContentFieldFilter, json_filter_condition


def graphql(client, query, headers=None):
    response = client.post("/api/graphql", json={"query": query}, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def create_product_type(client, admin):
    response = client.post(
        "/api/content-types",
        headers=admin,
        json={
            "name": "product",
            "label": "Product",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "description", "type": "textarea", "label": "Description"},
                {"name": "price", "type": "number", "label": "Price"},
                {"name": "in_stock", "type": "boolean", "label": "In stock"},
                {"name": "release_date", "type": "date", "label": "Release date"},
                {"name": "release_at", "type": "datetime", "label": "Release at"},
                {"name": "mode", "type": "select", "label": "Mode", "options": ["standard", "deluxe"]},
                {"name": "image", "type": "image", "label": "Image"},
                {"name": "manual", "type": "file", "label": "Manual"},
                {"name": "related_post", "type": "relation", "label": "Related", "relation_type": "post"},
            ],
        },
    )
    assert response.status_code == 201, response.text


def product_fields(title, price, **overrides):
    values = {
        "title": title,
        "description": f"Description of {title}",
        "price": price,
        "in_stock": True,
        "release_date": "2026-01-15",
        "release_at": "2026-01-15T12:30:00+02:00",
        "mode": "standard",
        "image": "/uploads/product.png",
        "manual": "/uploads/manual.pdf",
        "related_post": "launch-post",
    }
    values.update(overrides)
    return values


def create_product(client, admin, slug, title, price, status="published", **overrides):
    response = client.post(
        "/api/content/product",
        headers=admin,
        json={
            "slug": slug,
            "status": status,
            "fields": product_fields(title, price, **overrides),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def slugs(data, key="productList"):
    return [item["slug"] for item in data[key]["items"]]


def test_exact_eq_filters_for_every_field_kind(api):
    client, admin = api
    create_product_type(client, admin)
    create_product(client, admin, "chair", "Chair", 10)
    create_product(
        client,
        admin,
        "table",
        "Table",
        20,
        description="Other",
        in_stock=False,
        release_date="2026-02-01",
        release_at="2026-02-01T10:00:00Z",
        mode="deluxe",
        image="/uploads/table.png",
        manual="/uploads/table.pdf",
        related_post="other-post",
    )

    body = graphql(
        client,
        """
        {
          text: productList(where: {title: {eq: "Chair"}}) { items { slug } total }
          textarea: productList(where: {description: {eq: "Other"}}) { items { slug } total }
          number: productList(where: {price: {eq: 10}}) { items { slug } total }
          boolean: productList(where: {inStock: {eq: false}}) { items { slug } total }
          date: productList(where: {releaseDate: {eq: "2026-02-01"}}) { items { slug } total }
          datetime: productList(where: {releaseAt: {eq: "2026-02-01T10:00:00Z"}}) { items { slug } total }
          select: productList(where: {mode: {eq: "deluxe"}}) { items { slug } total }
          image: productList(where: {image: {eq: "/uploads/table.png"}}) { items { slug } total }
          file: productList(where: {manual: {eq: "/uploads/table.pdf"}}) { items { slug } total }
          relation: productList(where: {relatedPost: {eq: "other-post"}}) { items { slug } total }
        }
        """,
    )

    assert "errors" not in body, body
    expected = {
        "text": ["chair"],
        "textarea": ["table"],
        "number": ["chair"],
        "boolean": ["table"],
        "date": ["table"],
        "datetime": ["table"],
        "select": ["table"],
        "image": ["table"],
        "file": ["table"],
        "relation": ["table"],
    }
    for alias, wanted in expected.items():
        assert slugs(body["data"], alias) == wanted, alias
        assert body["data"][alias]["total"] == 1, alias


def test_number_comparisons_are_numeric_and_boundaries_are_correct(api):
    client, admin = api
    create_product_type(client, admin)
    create_product(client, admin, "nine", "Nine", 9)
    create_product(client, admin, "ten", "Ten", 10)
    create_product(client, admin, "twenty", "Twenty", 20)

    body = graphql(
        client,
        """
        {
          gt: productList(where: {price: {gt: 9}}, sort: "slug") { items { slug } total }
          gte: productList(where: {price: {gte: 10}}, sort: "slug") { items { slug } total }
          lt: productList(where: {price: {lt: 10}}, sort: "slug") { items { slug } total }
          lte: productList(where: {price: {lte: 10}}, sort: "slug") { items { slug } total }
          ne: productList(where: {price: {ne: 10}}, sort: "slug") { items { slug } total }
          range: productList(where: {price: {gte: 10, lt: 20}}, sort: "slug") { items { slug } total }
        }
        """,
    )

    assert "errors" not in body, body
    # Critical portability assertion: 10 and 20 compare after 9 numerically,
    # not lexicographically as JSON text.
    assert slugs(body["data"], "gt") == ["ten", "twenty"]
    assert slugs(body["data"], "gte") == ["ten", "twenty"]
    assert slugs(body["data"], "lt") == ["nine"]
    assert slugs(body["data"], "lte") == ["nine", "ten"]
    assert slugs(body["data"], "ne") == ["nine", "twenty"]
    assert slugs(body["data"], "range") == ["ten"]
    assert body["data"]["gt"]["total"] == 2


def test_string_contains_is_case_sensitive_and_escapes_like_wildcards(api):
    client, admin = api
    create_product_type(client, admin)
    create_product(client, admin, "blue-chair", "Blue Chair", 10)
    create_product(client, admin, "blue-stool", "blue stool", 20)
    create_product(client, admin, "cotton", "100% cotton", 30)

    body = graphql(
        client,
        """
        {
          capital: productList(where: {title: {contains: "Chair"}}) { items { slug } }
          lower: productList(where: {title: {contains: "chair"}}) { items { slug } }
          blueLower: productList(where: {title: {contains: "blue"}}) { items { slug } }
          percent: productList(where: {title: {contains: "%"}}) { items { slug } }
          ne: productList(where: {title: {ne: "Blue Chair"}}, sort: "slug") { items { slug } }
        }
        """,
    )

    assert "errors" not in body, body
    assert slugs(body["data"], "capital") == ["blue-chair"]
    # contains is deliberately case-sensitive; "Blue Chair" does not match "chair".
    assert slugs(body["data"], "lower") == []
    assert slugs(body["data"], "blueLower") == ["blue-stool"]
    # `%` is a literal substring, not a LIKE wildcard that would match everything.
    assert slugs(body["data"], "percent") == ["cotton"]
    assert slugs(body["data"], "ne") == ["blue-stool", "cotton"]


def test_date_and_datetime_range_comparisons_and_timezone_normalization(api):
    client, admin = api
    create_product_type(client, admin)
    create_product(
        client,
        admin,
        "january",
        "January",
        1,
        release_date="2026-01-15",
        # Same instant as 2026-01-15T10:30:00Z, deliberately stored with +02:00.
        release_at="2026-01-15T12:30:00+02:00",
    )
    create_product(
        client,
        admin,
        "february",
        "February",
        2,
        release_date="2026-02-15",
        release_at="2026-02-15T10:30:00Z",
    )

    body = graphql(
        client,
        """
        {
          dateGte: productList(where: {releaseDate: {gte: "2026-02-01"}}) { items { slug } }
          dateLt: productList(where: {releaseDate: {lt: "2026-02-01"}}) { items { slug } }
          dateEq: productList(where: {releaseDate: {eq: "2026-01-15"}}) { items { slug } }
          dtEq: productList(where: {releaseAt: {eq: "2026-01-15T10:30:00Z"}}) { items { slug } }
          dtGt: productList(where: {releaseAt: {gt: "2026-01-15T10:30:00Z"}}) { items { slug } }
          dtLte: productList(where: {releaseAt: {lte: "2026-01-15T10:30:00Z"}}) { items { slug } }
        }
        """,
    )

    assert "errors" not in body, body
    assert slugs(body["data"], "dateGte") == ["february"]
    assert slugs(body["data"], "dateLt") == ["january"]
    assert slugs(body["data"], "dateEq") == ["january"]
    assert slugs(body["data"], "dtEq") == ["january"]
    assert slugs(body["data"], "dtGt") == ["february"]
    assert slugs(body["data"], "dtLte") == ["january"]


def test_unknown_filter_field_is_a_graphql_validation_error(api):
    client, admin = api
    create_product_type(client, admin)

    body = graphql(
        client,
        '{ productList(where: {notDeclared: {eq: "x"}}) { items { slug } } }',
    )

    assert "errors" in body
    assert body.get("data") is None or body["data"].get("productList") is None
    message = " ".join(error.get("message", "") for error in body["errors"])
    assert "notDeclared" in message


def test_filters_do_not_leak_drafts_to_anonymous_users(api):
    client, admin = api
    create_product_type(client, admin)
    create_product(client, admin, "secret-draft", "Needle", 42, status="draft")
    create_product(client, admin, "public", "Public", 1)

    anonymous = graphql(
        client,
        '{ productList(where: {title: {eq: "Needle"}, price: {eq: 42}}) { items { slug } total } }',
    )
    assert "errors" not in anonymous, anonymous
    assert anonymous["data"]["productList"]["items"] == []
    assert anonymous["data"]["productList"]["total"] == 0

    admin_body = graphql(
        client,
        '{ productList(where: {title: {eq: "Needle"}, price: {eq: 42}}) { items { slug } total } }',
        headers=admin,
    )
    assert slugs(admin_body["data"]) == ["secret-draft"]
    assert admin_body["data"]["productList"]["total"] == 1


def test_filters_combine_with_sort_pagination_and_total(api):
    client, admin = api
    create_product_type(client, admin)
    for index in range(5):
        create_product(client, admin, f"match-{index}", "Match", 100 + index)
    create_product(client, admin, "other", "Other", 1)

    body = graphql(
        client,
        """
        {
          productList(
            where: {price: {gte: 100}, title: {contains: "Match"}}
            sort: "slug"
            page: 2
            limit: 2
          ) {
            items { slug }
            total
            page
            limit
            pages
          }
        }
        """,
    )

    assert "errors" not in body, body
    data = body["data"]["productList"]
    assert [item["slug"] for item in data["items"]] == ["match-2", "match-3"]
    assert data["total"] == 5
    assert data["page"] == 2
    assert data["limit"] == 2
    assert data["pages"] == 3


def test_postgresql_compilation_casts_numeric_json_text_to_float():
    condition = json_filter_condition(
        ContentFieldFilter("price", "number", "gt", 9),
        "postgresql",
    )

    compiled = str(condition.compile(dialect=postgresql.dialect()))

    assert "->>" in compiled
    assert "AS FLOAT" in compiled
    assert "%(fields_1)s" in compiled  # the JSON key is a bind parameter, not SQL text
    assert "%(param_1)s" in compiled   # the compared value is a bind parameter too


def test_postgresql_datetime_compilation_uses_timestamptz_and_utc_default():
    condition = json_filter_condition(
        ContentFieldFilter("release_at", "datetime", "lt", datetime(2026, 1, 1, tzinfo=UTC)),
        "postgresql",
    )

    compiled = str(condition.compile(dialect=postgresql.dialect()))

    assert "TIMESTAMP WITH TIME ZONE" in compiled
    assert "concat" in compiled
    assert "~*" in compiled


def test_sqlite_datetime_adapter_normalizes_naive_input_as_utc():
    condition = json_filter_condition(
        ContentFieldFilter("release_at", "datetime", "eq", datetime(2026, 1, 1, 1, 2, 3)),
        "sqlite",
    )

    compiled = condition.compile(dialect=sqlite.dialect(), compile_kwargs={"literal_binds": True}).string

    assert "strftime" in compiled
    assert "2026-01-01 01:02:03.000" in compiled
