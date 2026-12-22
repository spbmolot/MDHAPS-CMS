"""
Security-тесты GraphQL-эндпоинта (/api/graphql).

Проверяемые свойства:
- introspection в production-режиме выключена (DisableIntrospection), в
  development — работает: схема не должна раскрываться публично в проде;
- depth-limit отклоняет чрезмерно вложенные запросы (защита от дорогих
  документов, в том числе циклических relation-цепочек);
- read-only контракт: в схеме нет типа Mutation, любая mutation-операция
  отклоняется ещё на валидации;
- лимиты действуют и без аутентификации: они срабатывают на этапе валидации,
  до резолверов, поэтому аноним не может обойти их.

Изоляция та же, что у остальных security-тестов: временная SQLite, fakeredis.
Production-режим проверяется отдельным роутером с environment="production" —
так же, как это делает core/api/tests/test_graphql.py, потому что общее
тестовое окружение работает в development.
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import get_settings
from app.graphql.router import MAX_DEPTH, create_graphql_router


def graphql(client, query, headers=None):
    return client.post("/api/graphql", json={"query": query}, headers=headers or {})


def error_text(body):
    return " ".join(str(error.get("message", "")) for error in body.get("errors", []))


class TestGraphQLIntrospection:
    """Introspection: включена в dev, выключена в production"""

    def test_introspection_allowed_in_development(self, client):
        """В development схема introspect'ится — это осознанный dev-режим"""
        response = graphql(client, "{ __schema { queryType { name } } }")

        assert response.status_code == 200, response.text
        body = response.json()
        assert "errors" not in body, body
        assert body["data"]["__schema"]["queryType"]["name"] == "Query"

    def test_introspection_rejected_in_production(self, client):
        """В production introspection-запрос отклоняется валидацией.

        client-фикстура нужна не для запроса, а для поднятого движка БД,
        который использует context-dependency роутера; сам запрос идёт в
        отдельное приложение с production-настройками.
        """
        production_settings = get_settings().model_copy(update={"environment": "production"})
        app = FastAPI()
        app.include_router(create_graphql_router(production_settings), prefix="/api")
        prod_client = TestClient(app)

        response = prod_client.post(
            "/api/graphql", json={"query": "{ __schema { types { name } } }"}
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert "errors" in body
        assert body.get("data") is None or "__schema" not in (body.get("data") or {})
        assert "introspection" in error_text(body).lower()

    def test_introspection_of_type_fields_rejected_in_production(self, client):
        """__type-запрос (второй канал introspection) тоже отклоняется"""
        production_settings = get_settings().model_copy(update={"environment": "production"})
        app = FastAPI()
        app.include_router(create_graphql_router(production_settings), prefix="/api")
        prod_client = TestClient(app)

        response = prod_client.post(
            "/api/graphql", json={"query": '{ __type(name: "Query") { fields { name } } }'}
        )

        body = response.json()
        assert "errors" in body
        assert "introspection" in error_text(body).lower()


class TestGraphQLAbuseLimits:
    """Лимиты против дорогих запросов действуют до резолверов"""

    def test_depth_limit_rejects_deep_query(self, client):
        """Документ глубже MAX_DEPTH отклоняется с ошибкой про depth.

        Достаточно анонимного запроса: лимит — валидационное правило,
        оно не зависит от аутентификации и от существования полей в схеме.
        """
        depth = MAX_DEPTH + 2
        query = "{ " + "a { " * depth + "x" + " }" * depth + " }"

        body = graphql(client, query).json()

        assert "errors" in body
        assert "depth" in error_text(body).lower()

    def test_alias_fanout_is_rejected(self, client):
        """Алиас-фанат (умножение стоимости одного запроса) отклоняется"""
        aliases = " ".join(f"a{i}: health" for i in range(20))

        body = graphql(client, "{ " + aliases + " }").json()

        assert "errors" in body
        assert "alias" in error_text(body).lower()


class TestGraphQLReadOnlyContract:
    """Схема read-only: типа Mutation нет, mutations отклоняются"""

    def test_mutation_operation_is_rejected(self, client):
        """Mutation-документ не проходит валидацию — схема без мутаций"""
        body = graphql(client, 'mutation { createPost(slug: "x") }').json()

        assert "errors" in body
        # graphql-core отвечает на это 'Schema is not configured for mutations'
        # либо отклоняет неизвестное поле — оба исхода означают отказ.
        assert body.get("data") is None

    def test_mutation_cannot_write_even_with_admin_token(self, client, admin_headers):
        """Даже с токеном super_admin через GraphQL ничего записать нельзя"""
        body = graphql(
            client,
            'mutation { deleteContent(id: "any") }',
            headers=admin_headers,
        ).json()

        assert "errors" in body
        assert body.get("data") is None
