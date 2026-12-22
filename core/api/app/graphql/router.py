"""GraphQL router factory: schema plus the abuse-protection extensions.

The limits are fixed here so every deployment gets them:
- QueryDepthLimiter(10): nesting deeper than 10 selection levels is rejected
  during validation;
- MaxAliasesLimiter(15): aliases multiply execution cost for a single query;
- MaxTokensLimiter(2000): caps the raw size of the query document.

In production introspection is off (DisableIntrospection) and the GraphiQL
IDE is not served; both stay on in development, like docs/redoc do.
"""

from fastapi.routing import APIWebSocketRoute
from strawberry.fastapi import GraphQLRouter

from app.config import Settings
from app.graphql import schema as schema_module
from app.graphql.context import get_graphql_context

# Re-exported for the WP1 tests/consumers that import the limits from router.
MAX_DEPTH = schema_module.MAX_DEPTH
MAX_ALIASES = schema_module.MAX_ALIASES
MAX_TOKENS = schema_module.MAX_TOKENS
HotSwappableSchema = schema_module.HotSwappableSchema


def create_graphql_router(settings: Settings) -> GraphQLRouter:
    """Build the strawberry router for the given settings (dev vs production).

    The facade is intentionally duck-typed: it selects the immutable generated
    schema for the current content-type registry at the start of every GraphQL
    operation. This keeps schema hot-reload race-free without rebuilding the
    schema on requests where the registry fingerprint has not changed.
    """
    schema = HotSwappableSchema(development=settings.is_development)
    router = GraphQLRouter(
        schema,  # type: ignore[arg-type] - facade implements execute/stream lazily
        path="/graphql",
        context_getter=get_graphql_context,
        graphql_ide="graphiql" if settings.is_development else None,
    )
    # Queries only: the schema has no Subscription type, so the websocket
    # route strawberry always adds would serve nothing — drop it.
    router.routes = [route for route in router.routes if not isinstance(route, APIWebSocketRoute)]
    return router
