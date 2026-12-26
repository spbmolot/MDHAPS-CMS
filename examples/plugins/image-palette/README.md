# Image palette / Палитра изображения

Copy this directory into the plugin host's PLUGINS_DIR, restart the host, sync plugins in the admin panel and enable **Палитра изображения**. Reload the media library. Select an image and click **Палитра изображения**. Click a swatch to copy its HEX code or **Copy 2 HEX** to copy both separated by a space. Clipboard access requires HTTPS or localhost and browser permission. Disable the plugin and reload to remove the controls.

The browser ignores fully transparent pixels and sends only RGB counts to the local editor-only action. Images up to 24 megapixels with at most 4096 distinct visible RGB colors are counted exactly. More complex images use a 64 × 64 nearest-neighbor sample. If the sample misses all visible pixels, the first 4096 visible colors are used. Ties follow first appearance. The original file and metadata are never modified.
