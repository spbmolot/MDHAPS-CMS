# Text Stats

A window described entirely in `plugin.json`: the admin has no code for this
plugin. Install this directory in the plugin host, sync and enable **Text Stats**
in Plugins. In the content editor, expand **Text stats**, choose words or
characters and press **Count** to see a number for every text field.

`adminActions[].ui` declares the form (`fields`), what the editor sends
(`send`: readable text of every field) and how the answer is shown (`result`:
one row per field). The plugin reads nothing else and never saves the draft.
Disable the plugin and reopen the editor to remove the window.
