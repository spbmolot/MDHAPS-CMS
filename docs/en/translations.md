# Translation center

## Configure languages

Activate languages and choose the default in `/settings/locales`. The interface supports English, Russian, Arabic, German, Spanish, French, Hindi, Japanese, Portuguese and Chinese. Interface language and content language are separate. A requested language may have no published content. Review navigation, forms and metadata for each public language.

## A change from 12 to 16 weeks

1. Publish a service with a 12-week lead time and prepare two translations. Save the original again with 16 weeks. Open `/translations`, filter by type or title and select the outdated translations.
2. Open a cell. Compare the previous original, new original and translated value. Correct the text and any repeated value in blocks. Confirm the translation against the current source and submit or publish according to your rights.
3. Return to the same filter. The second language must still need attention. Repeat for that language, then check the public page and the [SEO report](seo.md).

When `minimum_weeks` changes from 12 to 16, Studio updates the label automatically. Check descriptions that still mention the old duration. The example above assumes both translations contain that duration. Changing a shared field alone does not require rewriting every translation.

## Read the matrix

| State       | What to do                                                    |
| ----------- | ------------------------------------------------------------- |
| `missing`   | Create a translation for the target language.                 |
| `unknown`   | Source history is incomplete. Compare the full text manually. |
| `stale`     | Review the saved differences and update this translation.     |
| `draft`     | Finish editing before requesting review.                      |
| `review`    | Ask the responsible reviewer for a decision.                  |
| `published` | Confirm the public URL and current source.                    |

The matrix counts language cells. A page of results contains distinct originals. With concurrent edits, reopen the latest translation and reconcile differences before saving. The server uses revision identity and version to distinguish a replaced translation from an edit. The first request after a restart builds an in-memory status index.

PostgreSQL needs migration `027` to compare translatable fields. Apply all pending migrations through `028`. The matrix skips block styles in `_design` and top-level fields marked `shared: true`. Version history keeps all changes. If a translation still contains an old number, correct it or confirm the difference. In the API send `confirm_numbers` with the current `expected_source_version`.

The percentage measures completion of translatable text fields, including nested fields. Shared fields and media are excluded. Empty strings and unchanged source copies in a draft do not count. Publishing can approve identical wording. You can omit fields, but supplied values must match their types. Check older data if the editor reports a mismatch.

From `core/api` run `python -m scripts.translation_quality` for a read-only check. After backing up, run `python -m scripts.translation_quality --apply` to recalculate stored percentages. The command leaves translation text unchanged.

The duration check looks for digits next to a word for weeks. Check durations written in words manually. If the old number refers to a different service, confirm the difference after review.
