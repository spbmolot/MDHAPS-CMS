"""GraphQL endpoint skeleton: auth semantics, introspection toggle, abuse limits."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import get_settings
from app.graphql.router import MAX_DEPTH, create_graphql_router


def graphql(client, query, headers=None):
    return client.post("/api/graphql", json={"query": query}, headers=headers or {})


def test_content_types_query_anonymous(api):
    client, _ = api

    response = graphql(client, "{ contentTypes { name label } }")

    assert response.status_code == 200, response.text
    body = response.json()
    assert "errors" not in body, body
    types = {item["name"]: item for item in body["data"]["contentTypes"]}
    # post and page are seeded on a fresh database
    assert {"post", "page"} <= set(types)
    assert types["post"]["label"]


def test_health_query(api):
    client, _ = api

    body = graphql(client, "{ health }").json()

    assert body["data"]["health"] == "ok"


def test_invalid_bearer_token_is_401_not_anonymous(api):
    client, _ = api

    response = graphql(
        client,
        "{ contentTypes { name } }",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401


def test_valid_admin_token(api):
    client, root = api

    response = graphql(client, "{ contentTypes { name label } }", headers=root)

    assert response.status_code == 200, response.text
    assert response.json()["data"]["contentTypes"]


def test_introspection_enabled_in_development(api):
    client, _ = api

    response = graphql(client, "{ __schema { queryType { name } } }")

    assert response.status_code == 200, response.text
    body = response.json()
    assert "errors" not in body, body
    assert body["data"]["__schema"]["queryType"]["name"] == "Query"


def test_introspection_disabled_in_production(api):
    client, _ = api  # sets up the database engine the context dependency uses

    production_settings = get_settings().model_copy(update={"environment": "production"})
    app = FastAPI()
    app.include_router(create_graphql_router(production_settings), prefix="/api")
    prod_client = TestClient(app)

    response = prod_client.post(
        "/api/graphql", json={"query": "{ __schema { queryType { name } } }"}
    )

    body = response.json()
    assert body.get("data") is None or "__schema" not in (body.get("data") or {})
    assert "errors" in body
    assert "introspection" in json_error_text(body).lower()


def json_error_text(body):
    return " ".join(str(error.get("message", "")) for error in body.get("errors", []))


def test_depth_limit_rejects_deep_queries(api):
    client, _ = api

    # A document nested deeper than MAX_DEPTH; the depth rule walks the AST
    # regardless of whether the leaf fields exist in the schema.
    depth = MAX_DEPTH + 2
    query = "{ " + "a { " * depth + "x" + " }" * depth + " }"
    response = graphql(client, query)

    body = response.json()
    assert "errors" in body
    assert "depth" in json_error_text(body).lower()


def test_query_within_depth_limit_passes_validation(api):
    client, _ = api

    body = graphql(client, "{ contentTypes { name label } health }").json()

    assert "errors" not in body, body
    assert body["data"]["health"] == "ok"


def test_alias_limit_rejects_alias_fanout(api):
    client, _ = api

    aliases = " ".join(f"a{i}: health" for i in range(20))
    body = graphql(client, "{ " + aliases + " }").json()

    assert "errors" in body
    assert "alias" in json_error_text(body).lower()
