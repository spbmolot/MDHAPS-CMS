# Editorial workflow and data models

## Define a content type

Use `/settings/content-types`. Give the type a stable machine name and human-readable labels. Define a title, required fields, validation and optional metadata. Use an object for a group of related fields, a list for repeated entries and blocks for sections whose order is controlled by an editor. Test one record with empty optional fields and a second with multiple nested items.

Before renaming a field, making it mandatory or removing a type, export the schema and inspect its dependencies. For integrations use `GET /api/content-types/{name}/dependencies` followed by a preview with `dry_run=true` on supported import or update operations. Supply the original `expected_updated_at` for a guarded change. A new schema may also require data migration, template changes and regenerated types.

## Edit a published page

1. Find the record by type, title or address. Open a working revision to keep the current public version available. Wait for the saved revision number before closing the tab.
2. Discuss changes on the relevant field or block. Resolve the discussion after correcting the value. Internal discussions are separate from public reader comments. Verify all [translations](translations.md) changed with this revision.
3. Assign a reviewer with publishing rights or leave the review unassigned for an eligible editor. Submit for review. The fields become read-only. A reviewer may approve the revision or return it with feedback.
4. Publish the approved version or choose a time in the browser’s time zone. The scheduler processes it on the next pass. A change after approval needs another review. If the removal time has passed, inspect the log and reschedule.

## Calendar, conflicts and history

In `/calendar` find the item in the queue, move it to a date, confirm the time and reopen the card. Check the difference between publication, scheduled revision and removal. A working draft and an already approved release have different actions.

When another editor saves first, compare the base, local and server values. Select a value per field. Lists and blocks are selected as a unit. Confirm the merged result before resuming autosave. If offered a browser recovery copy, check the revision and account before applying it. Restore an older snapshot as a new draft and preview before publishing.

## Independent review and preview

Enable a second reviewer in site settings when needed. The default is off. Save a draft and open the working copy. Anyone who edited the copy or its translations cannot approve that revision. The reviewer needs access to the material and `content:publish`, plus `translations:publish` for translations. Request another review after edits. Direct publication cannot bypass this rule.

An administrator with `settings:manage` reads `GET /api/editorial/policy` and sends `PUT /api/editorial/policy` with the current `version`. Reload the setting after a conflict. This example enables review across the site.

```json
{ "enabled": true, "version": 1 }
```

In a relation field, search for a service or article by title in the selected language. Before deletion, check the pages, working copies, translations and forms visible to you. Discussions follow a moved block by its persistent identifier. If the block was removed or a legacy match cannot be verified, the note remains in history.

Compare the live page and draft at different widths, including mobile. For new material, preview the future page. The theme declares `previewRoutes` in `theme.json`. Use `/[locale]/catalog/[slug]` for a language in the path or `/services/[slug]?lang=[locale]` for a query parameter. Custom types need a page handler in the theme. Forward `preview_token` to the API as `draft_token` with `require_preview=true` and disable caching. Generate fresh preview links after upgrading.

For comparison, allow the admin to embed pages from the theme. Previously scheduled direct publications are paused while independent review is on. Check the calendar before turning it off.

## Editorial queue

In `/content/work` choose a status or select “Assigned to me”. Both filters apply to every task you can open. Use the buttons below the list to browse 30 tasks at a time. Refresh to return to the newest tasks.

Without parameters, `GET /api/editorial` still returns a list of up to 150 records. To page through results, send `paged=true` and `limit=30`. Optionally add `state=review` and `assigned_to_me=true`. Read `items` and pass `next_cursor` as `cursor` with the same filters until it is `null`. Use `offset` separately from the cursor.
