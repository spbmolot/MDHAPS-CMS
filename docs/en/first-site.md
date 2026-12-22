# Publish your first page

## Check the installation

1. Complete [installation](installation.md) and start all three processes. Open [the console](http://127.0.0.1:3011) using the administrator account you created. Server installations normally place the console at `/admin`. The rest of the manual gives paths relative to that console.
2. In Settings enter the site name, canonical public URL and contact details. Use the actual public origin when testing links. Inspect the active theme before creating content. Default and Studio have different content and block requirements.
3. Open `/settings/locales`. Check the active languages and the default language for new content. Your own interface language, color and light or dark mode are stored in the profile. Changing the interface does not translate an article.

## Use a test page

In Content select the page type, create a new record and give it a unique address such as `about-team`. Add a title and a short introduction. Complete required fields and save a draft. If the type is missing, check the schema in `/settings/content-types` and the [theme contract](themes.md).

Preview as an editor and check the mobile layout. Open the normal public URL in a private window without the preview token. A new unpublished page must remain private. Publish immediately with the appropriate permission or follow [editorial review](content.md). Use the theme’s link to the published page to confirm its title and language.

## Acceptance checks

- Reload the page anonymously. If the old version remains, check theme invalidation and [troubleshooting](troubleshooting.md).
- Create one [translation](translations.md), switch languages on the public site and run the [SEO report](seo.md).
- Sign in with a restricted account and verify that only assigned actions are available. Before inviting the team configure [backups](recovery.md).
