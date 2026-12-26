# Photo redaction / Скрытие деталей

Copy this directory to PLUGINS_DIR, restart the plugin host and sync Plugins.
Enable **Скрытие деталей** and reload the admin. In Media, select an editable
JPEG, PNG or WebP and click **Скрыть детали**. Drag rectangles or enter opposite corners in whole percentages from the top left,
undo the last if needed and save a new PNG (up to 24 MP and 10 MiB).
The browser flattens opaque black masks into the displayed frame; the editor-only
plugin route receives dimensions and rectangle coordinates, not image bytes.

Only share the new file. The original and its existing URLs remain accessible.
Disable the plugin in Plugins and reload to remove the action.
