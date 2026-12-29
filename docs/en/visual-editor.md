# Visual editor and reusable sections

## Enable the editor

In the page schema check that `page.blocks` has type `blocks` and that the active theme supports the required block types. See `examples/page-builder/content-types.json`. Back up your current schema and preview the import before applying it. The editor requires write access to the record or translation.

Open the visual editor next to a page or from its editing form. A working revision can also be opened with `&visual=1` on its existing URL. Review locks still apply.

On an existing site, update the theme first. If `blocks` already exists, open the `page` type settings and click **Add missing sections**. Your existing fields and sections stay intact. Review the list and save the schema. See `examples/studio/site.json` for the Studio example.

## Assemble a page

1. Choose a layout or one section in the library. On a populated page the new items follow the selected block. Default supports a cover, cards, text, gallery and call to action. Studio includes a cover and service catalogue. Both themes also support key figures (`stats`), process steps (`steps`), a quotation (`quote`), pricing plans (`pricing`) and questions and answers (`faq`).
2. Edit text in place. Use the side panel for links, images and nested lists. Drag the handle or use the arrow controls. Use Outline to find a section on a long page.
3. Adjust padding and corner radius. Choose text and background colors, a background image, font family, size, weight and alignment. For grids, set 1 to 4 columns and the gap between items.
4. To reuse a design, copy it, select another section and paste the styles. The second section keeps its content. Copying includes settings for every screen size.

## Containers and columns

Add a container (`container`) and open it in the outline. Drag a section into it or use the move buttons. The `blocks` list requires 1 to 12 items. You can nest one more level of containers. Keep the cover `hero` and the service catalogue `service_grid` at the top level.

Choose 1 to 4 columns. In `tracks`, set a weight from 1 to 12 for each column. For example, `[2, 1]` makes the first column twice as wide as the second. Set the gap and vertical alignment (`vertical`). On each child section, choose how many columns it spans (`span`, 1 to 4). Change the proportions on tablets or use `[1]` on phones. The span is limited to the available columns. If the grid itself is narrower than 240 pixels, it switches to one column so that the content stays readable.

## Adapt a section to different screens

Enter a width between 320 and 2560 pixels in the top toolbar. The editor automatically switches to the matching screen mode.

1. Desktop, 1280 pixels. Set the base styles for all screens. For example, display pricing plans in three columns.
2. Tablet, 768 pixels. Below 1024 pixels, tablet overrides replace only the base values you change. Set two columns.
3. Phone, 390 pixels. Below 640 pixels, phone overrides apply on top of tablet settings. Choose one column. Reset that value on the phone to inherit two columns again. Reset it on the tablet as well to return to the original three.

Visibility follows the same rules. To show a section on phones after hiding it on tablets, switch to phone view, select the section in **Outline** and clear **Hide section** under **Design**. Hidden blocks remain in the page source. Never use them to store private data.

If you hide the main cover and no other first-level heading is visible, the theme displays the page title as an `h1`.

Removing a background image in phone view leaves it on larger screens. Reset the image setting to restore the inherited background. You can also reset all overrides for one screen size or restore the theme styles on all screens.

Switch languages and check contrast and line breaks at all three widths. Click **Apply** to transfer your edits to the page form. Save the draft and open the site preview before publishing.

## Page kits and global styles

The library offers three kits. Sora is for a pottery workshop, Loopline for a digital product studio and Bruma for woodland cabins. Review and edit the suggested URLs. The system checks permissions and URLs before creating three drafts in a single operation. A conflict leaves existing pages untouched and creates no drafts. You can also insert one page as a copy after the selected section. Check links, text and sample prices in euros before publishing.

In the cover design panel, choose an illustration for each screen size or restore the theme artwork. In Default, an uploaded cover image takes precedence.

With `settings:manage` you can preview a kit’s styles and adjust the palette, fonts, page width, spacing and rounded corners. Previewing does not change the site. Saving global styles is a separate action that immediately affects every page of the active theme, even while you are editing a draft. Section settings in `_design` override global defaults. The dark palette and the visitor’s personal accent color keep their priority.

## Reuse and undo

Use undo and redo during editing. Save a frequently used section in the library and insert a copy on another page. Review links, translations and image alternatives in the copy. For previously saved changes use [revision history](content.md). Check theme compatibility before switching templates.

In Studio the editor and site fetch published services through `POST /api/public/studio/services`, up to 100 slugs per request. The catalog supplies the localized duration. If a service is missing, check its slug and publication status.

## Keep sections linked

Moving a section preserves its ID. A copy and all its nested copies get new IDs. Translations can rearrange sections. Studio inherits the design of linked sections from the original. Default allows explicit overrides. To keep a section independent, select the option for this language only.

If two quotes cannot be matched automatically, compare them with the original in the translation editor and select a source for each. If the source has no IDs yet, save it first with editing rights or ask an administrator to prepare existing pages. Test the mobile layout and undo before publishing.
