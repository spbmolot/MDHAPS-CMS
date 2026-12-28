# @mdhaps/plugin-host

## 1.2.0

### Minor Changes

- a3269c2: Support the optional Atom 1.0 plugin that serves the latest 20 published posts at /api/ext/atom/feed.xml.
- 131a8e0: Support the optional IndexNow plugin that tells search engines the address of a post when it is published, updated or unpublished. After-hooks receive `previous_slug` when a save renames an entry.
- 0ac4aa3: Support the optional JSON Feed 1.1 plugin that serves the latest 20 published posts at /api/ext/json-feed/feed.json.
- 722de33: Support the optional JSON-LD plugin that serves schema.org Article markup for a published post at /api/ext/json-ld/post/:slug.

## 1.1.0

### Minor Changes

- 8d8d70f: Support the optional RSS 2.0 plugin that serves the latest 20 published posts at /api/ext/rss/feed.xml.
