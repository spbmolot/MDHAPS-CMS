# @mdhaps/theme-default

## 1.2.1

### Patch Changes

- Declare support for the CMS and HTTP API 2.0 contract in the bundled theme, retaining support for 1.8 and 1.9. The SDK requirement remains 1.x.

## 1.2.0

### Minor Changes

- ab7359d: Compose pages with two levels of responsive containers, weighted columns, spans and vertical alignment. Start from a localized site kit and create three unpublished pages in one operation. Preview theme-wide colors, fonts and spacing, then save them separately with the `settings:manage` permission.

  Deploy the updated API, theme and editor together. Extend the page schema from the content type editor to enable containers. Review draft addresses and replace example prices and copy before publishing. Revert affected page revisions and the schema before downgrading.

- ab7359d: Edit spacing, colors, typography, grids and section visibility at desktop, tablet and phone widths. Both themes now support statistics, steps, pricing, quotes and FAQs. The library includes searchable layouts and ready-to-edit sections in ten languages.

  Existing block settings remain the base design. Upgrade the API and theme before adding missing sections to the page schema. To roll back, restore the earlier page revisions and schema before reverting the theme or API.
