# @mdhaps/plugin-api

## 1.1.0

### Minor Changes

- 5378502: Show plugin action buttons in the admin interface language: an action in `plugin.json` can list `labels` by language next to its `label`, and plugins without translations keep their single caption.
- 18e9660: Let a plugin describe its own window: an action in `plugin.json` can carry `ui` with the form, what the editor sends and how the answer is shown, so a plugin with a window needs no change in the admin. The UTM, Markdown, brand dictionary, translation check, typographer and AI rewrite windows now come from their manifests.
