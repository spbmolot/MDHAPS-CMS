# Media and comments

## Prepare and organize files

1. Open `/media` and upload an image you may redistribute. Open its preview to edit the alternative text and focal point. Describe the information the image conveys, then inspect the crop in the theme.
2. Create a folder for storage and collections for reuse. One file belongs to at most one folder and can appear in multiple collections. Uploading while a group is selected adds the file there. Removing the group preserves the files.
3. Filter by name, alternative text or caption. Select up to 20 editable files for a batch action. Changing the page or filter resets the selection. Folder changes preserve existing public URLs.

## Duplicates and variants

The duplicate filter compares original bytes. Re-encoded images may look identical but have different fingerprints. Inspect existing page references before removing a copy. WebP variants are produced in the background. Back up the uploads directory, then from `core/api` run the following for older images.

```sh
python scripts/generate_media_variants.py
```

If an old image returns 404, check `UPLOADS_DIR` and the proxy path `/uploads/`. Review the proposed transfer with `python scripts/migrate_uploads.py --dry-run` before moving legacy files.

## Moderate reader comments

Enable `commentsEnabled` in site settings and open a published post in Default. Send a test comment from a private window. A moderator with `comments:moderate` reviews it before it appears publicly. Check that a pending comment stays hidden. Keep internal field discussions in the [editorial workflow](content.md).
