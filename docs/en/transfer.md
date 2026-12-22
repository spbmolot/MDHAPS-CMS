# Imports and sandbox

## Prepare a small batch

Open `/transfer` in a user session with `content:write`. Export posts or pages from WordPress using Tools → Export in WXR format. The sample in `examples/studio/wordpress-demo.xml` contains two records. Both become drafts, even if one was published in WordPress. You can also supply UTF-8 CSV or a JSON array.

```csv
type,slug,title,body,excerpt
post,summer,Summer,"<p>Our garden is open.</p>",News
page,services,Services,What we do,
```

```json
[{ "type": "page", "slug": "team", "fields": { "title": "Team", "body": "About us" } }]
```

Provide a nonempty title and body and satisfy any extra required fields in the target schema. Keep each file under 2 MiB, with at most 200 records including skipped rows and at most 120,000 characters per field. Split a large export by date.

## Inspect the preview

1. Check cleaned text and addresses. The wizard retains basic formatting, removes attributes, scripts, image embeds and link destinations. Restore media and links manually. Authors, comments, schedules, credentials and taxonomies need a separate migration plan.
2. Resolve conflicts, select the intended rows and import. Confirm the new records in Content, review their translations and publish separately. If the target changed between preview and import, repeat the preview.

## Stage selected edits

In `/sandbox` narrow the selection to 1–1,000 records. Create a copy, edit fields or blocks, compare changed paths and preview. Connected Studio services can still reflect live data. This copy covers selected content and is unsuitable as a full server backup.

Approve changes, review the destination addresses and apply only the selected items with `content:publish`. Published records update on the site and drafts remain drafts. Resolve conflicts with the current version before retrying. Removing the sandbox does not undo applied changes. Use [revision history](content.md) to roll back.
