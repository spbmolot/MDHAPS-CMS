"""Main API router"""

from fastapi import APIRouter

from app.api import (
    admin,
    analytics,
    api_keys,
    audit,
    auth,
    catalog_views,
    comments,
    content,
    content_transfer,
    content_types,
    editor_tools,
    editorial,
    fleet,
    forms,
    geo,
    health,
    i18n,
    launch,
    media,
    plugin_routes,
    plugins,
    relations,
    revalidation,
    search,
    sections,
    site_audit,
    site_templates,
    starters,
    themes,
    transfer_domain,
    translation_center,
    versions,
    webhooks,
    wp_jobs,
)
from app.config import get_settings
from app.graphql.router import create_graphql_router

api_router = APIRouter()
api_router.include_router(launch.router, prefix="/launch", tags=["Launch review"])
api_router.include_router(starters.router, prefix="/starters", tags=["Starters"])
api_router.include_router(catalog_views.router, tags=["Catalog"])
api_router.include_router(site_audit.router, prefix="/site-audit", tags=["Site audit"])
api_router.include_router(editor_tools.router, tags=["Editorial tools"])
api_router.include_router(relations.router, tags=["Editorial tools"])
api_router.include_router(content_transfer.router, tags=["Content transfer"])
api_router.include_router(transfer_domain.router, tags=["Content transfer"])
api_router.include_router(wp_jobs.router, tags=["Content transfer"])
api_router.include_router(forms.router, tags=["Forms"])
api_router.include_router(fleet.router, prefix="/fleet", tags=["Agency"])
api_router.include_router(editorial.router, prefix="/editorial", tags=["Editorial"])

# Include health check routes
api_router.include_router(health.router, prefix="", tags=["Health"])

# Read-only GraphQL API at /api/graphql (skeleton in WP1; content queries in WP2)
api_router.include_router(create_graphql_router(get_settings()), tags=["GraphQL"])

# Include admin routes
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])

# Include auth routes
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# Include API key management routes
api_router.include_router(api_keys.router, prefix="/api-keys", tags=["API Keys"])

# Include audit log routes
api_router.include_router(audit.router, prefix="/audit-log", tags=["Audit Log"])

# Include versions routes (before content to ensure specific paths match first)
api_router.include_router(versions.router, prefix="/content", tags=["Versions"])

# Include content routes
api_router.include_router(site_templates.router, prefix="/content", tags=["Content"])
api_router.include_router(content.router, prefix="/content", tags=["Content"])
api_router.include_router(comments.router, prefix="/comments", tags=["Comments"])

# Include content types routes
api_router.include_router(content_types.router, prefix="/content-types", tags=["Content Types"])

# Include media routes
api_router.include_router(media.router, prefix="/media", tags=["Media"])

# Include search routes
api_router.include_router(search.router, prefix="/search", tags=["Search"])

# Include webhooks routes
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])

# Include analytics routes
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])

# Include i18n routes
api_router.include_router(i18n.router, prefix="/i18n", tags=["Internationalization"])
api_router.include_router(translation_center.router, prefix="/i18n/center", tags=["Internationalization"])

# Include theme discovery/settings routes
api_router.include_router(sections.router, prefix="/sections", tags=["Page sections"])
api_router.include_router(themes.router, tags=["Themes"])

# Include client geo/locale detection routes
api_router.include_router(geo.router, prefix="/geo", tags=["Geo"])

# Include plugins routes
api_router.include_router(plugins.router, prefix="/plugins", tags=["Plugins"])

# Routes of enabled plugins: /api/ext/<slug>/...
api_router.include_router(plugin_routes.router, prefix="/ext", tags=["Plugin routes"])

# Include theme cache revalidation routes
api_router.include_router(revalidation.router, prefix="/revalidate", tags=["Revalidation"])
