---
'@mdhaps/admin': minor
'@mdhaps/plugin-api': minor
---

Let a plugin describe its own window: an action in `plugin.json` can carry `ui` with the form, what the editor sends and how the answer is shown, so a plugin with a window needs no change in the admin. The UTM, Markdown, brand dictionary, translation check, typographer and AI rewrite windows now come from their manifests.
