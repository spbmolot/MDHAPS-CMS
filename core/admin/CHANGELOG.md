# @mdhaps/admin

## 2.0.0-rc.1

- Ship the editorial workspace alongside the automatic Studio installation.
- Keep the API contract at 2.0.0 and database revision at 032.

## 2.0.0-beta.3

- Open a new translation consistently regardless of response order.
- Refresh launch checks without requesting the same report twice.
- Reuse the verification method for a WordPress job and resume with fresh proof.

## 2.0.0-beta.2

- Browse all accessible editorial tasks by status and assignment.
- Review every affected language and field before accepting earlier numbers.
- Refresh launch decisions when delivery routes, page addresses or access change.

## 2.0.0-beta.1

- Review launch checks, record owner decisions and export a client report.

## 1.9.0

- Verify concurrent editorial work, publishing and recovery on isolated multilingual sites.

## 1.8.0

- Check extension requirements against the current CMS before enabling themes or plugins.

## 1.7.0

- Require independent approval when enabled, follow a discussion when its block moves and compare current and draft pages at different screen widths.
- Find related content by title and review affected content, translations and forms before deleting a record.

## 1.6.0

- Show the agreed terms and the lead identifier in the inbox. Reconcile ambiguous CRM deliveries before authorizing a resend.
- Review form activity by locale and version and follow links from the weekly report.

## 1.5.0

- Check site capabilities, public readiness and restore results in Fleet.
- Roll out a CMS release to up to ten sites in order. Confirm each wave, verify restarts and reconcile new submissions before retrying an interrupted update.

## 1.4.0

- Inventory a verified WordPress site and import posts and pages in resumable batches of up to 50. Imported items remain drafts.
- Review changes on both sites, image results and unresolved routes. Download the owner report and redirect table before launch.
- Apply database revision 030. Rolling it back removes batch checkpoints and reports. Back up first.

## 1.3.2

### Patch Changes

- Preserve section identity when translating, moving, duplicating and restoring blocks.
  Preview ambiguous legacy links and confirm their source in the translation editor.
- Apply revision 029 and update the API, admin and active theme together.
  Inspect older pages with `python -m scripts.block_identity` before opting into changes.

## 1.3.1

### Patch Changes

- Check translated scalar types and flag outdated service durations in localized copy.
  Measure completion using translatable text fields. Deploy the API, admin and theme
  together for localized service previews and published language links.
- Select WordPress posts or pages and compare totals before creating drafts.
  Existing clients default to both types. Database revision 028 is unchanged.

## 1.3.0

### Minor Changes

- 38ec7a7: Require a verified source before importing public WordPress posts or feeds by domain.
  Keep previews and images in short-lived, user-specific Redis storage until the editor
  confirms draft creation. Existing transfer clients must send `rights: true` on preview
  and apply, and `confirm: true` on apply. Domain transfers require `settings:manage`
  and `content:write`. No database migration is required.

## 1.2.0

### Minor Changes

- 2df735f: Preview and import posts and pages from WordPress, Ghost, Drupal, Joomla, feeds, CSV and JSON. The import wizard flags conflicts, reuses matching images and resumes from saved drafts. A separate command can export public WordPress posts, pages and images over HTTPS.

  Back up the database and apply migration `028` before using the updated admin panel. Review and publish imported drafts separately. Downgrading removes the import history used to recognize earlier drafts. It leaves the drafts and uploaded files in place.

- ab7359d: Compose pages with two levels of responsive containers, weighted columns, spans and vertical alignment. Start from a localized site kit and create three unpublished pages in one operation. Preview theme-wide colors, fonts and spacing, then save them separately with the `settings:manage` permission.

  Deploy the updated API, theme and editor together. Extend the page schema from the content type editor to enable containers. Review draft addresses and replace example prices and copy before publishing. Revert affected page revisions and the schema before downgrading.

- ab7359d: Edit spacing, colors, typography, grids and section visibility at desktop, tablet and phone widths. Both themes now support statistics, steps, pricing, quotes and FAQs. The library includes searchable layouts and ready-to-edit sections in ten languages.

  Existing block settings remain the base design. Upgrade the API and theme before adding missing sections to the page schema. To roll back, restore the earlier page revisions and schema before reverting the theme or API.

## 1.1.0

### Minor Changes

- 8d8d70f: Support the optional brand dictionary plugin that checks editor text against preferred brand terms without changing the draft.
- 8d8d70f: Support the optional image palette plugin for copying the two most frequent colors of an image as HEX codes in the media library.
- 8d8d70f: Support the optional Markdown export plugin for downloading the current article, including unsaved edits, from the content editor.
- 94a9f6d: Allow editors to hide selected areas on a separate PNG copy with the optional photo redaction plugin.
- 8d8d70f: Support the optional Photo Studio plugin that creates a 16:9 cover, a square thumbnail and a WebP copy of a photo in the media library.
- 5378502: Show plugin action buttons in the admin interface language: an action in `plugin.json` can list `labels` by language next to its `label`, and plugins without translations keep their single caption.
- 18e9660: Let a plugin describe its own window: an action in `plugin.json` can carry `ui` with the form, what the editor sends and how the answer is shown, so a plugin with a window needs no change in the admin. The UTM, Markdown, brand dictionary, translation check, typographer and AI rewrite windows now come from their manifests.
- 8d8d70f: Support the optional translation check plugin that finds missing numbers and placeholders in each translated field.
- 8d8d70f: Support the optional typographer plugin that previews Russian quotation marks and em dashes in the content editor without changing the source field.
- 8d8d70f: Support the optional UTM builder plugin for previewing and copying campaign links in the content editor.
- 90b8564: Support the optional watermark plugin for signed WebP copies in the media library.

### Patch Changes

- 8d8d70f: Keep the word order of watermark captions that mix left-to-right and right-to-left text on the signed WebP copy.
