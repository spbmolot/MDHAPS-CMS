# Translate and publish the manual

## Source of truth

`docs/manual.json` lists chapter slugs in reading order and the ten registered languages. `en` and `ru` are published. Arabic (`ar`) uses right-to-left layout. The other published languages are `de`, `es`, `fr`, `hi`, `ja`, `pt` and `zh`. Adding a language here affects the manual only. Application translations and CMS content have separate workflows.

Edit the UTF-8 Markdown file in each published folder. Use the same filename, heading hierarchy, lists, table dimensions, inline identifiers, code blocks and relative links. Translate prose and link labels. Keep the commands executable and examples free of credentials. For a new page register its name in the manifest and add it to each language’s `README.md`.

## Prepare another language

First register an unused two-letter code, its name, text direction and navigation labels in the manifest. This example assumes you have registered Italian (`it`) and have yet to publish it. Run the command at the repository root to create a draft from English. It refuses to overwrite an existing translation.

```sh
python tools/docs.py init it
```

1. Translate every chapter in `docs/it` including the index. Remove the pending marker only after reviewing each page. Keep URLs, letters in identifiers and file paths unchanged. Check forms, mixed-direction text, table scrolling and code copy on a phone.
2. Review the six labels for the locale in `navigation` in order of use. They cover the search field, an example query, the empty results message, previous and next links, and third-party notices. Add the locale to `published` in the manifest. Until then the folder is absent from the offline language switcher. Ask a reviewer fluent in both languages to compare instructions, constraints, warnings and numeric values. Structural checks cannot assess translation quality.
3. When API routes or settings change, activate the API virtual environment and regenerate `routes.md`. The generator builds the reference for every published language. Add the translated headings and descriptions for a new language to `tools/reference.py` before publishing it. Review new identifiers in all languages before merging.

```sh
python tools/reference.py
python tools/reference.py --check
python tools/docs.py check
python -m unittest discover -s tools/docs_tests
pnpm docs:build
```

## Publish and verify

Open `dist/docs/index.html` with the network disconnected. Search for an API endpoint, switch the page to another language and follow the next chapter. Test dark mode and keyboard navigation. The [release workflow](releases.md) packages the manual separately. Keep the root project overview, security policy and contribution guides synchronized too.
