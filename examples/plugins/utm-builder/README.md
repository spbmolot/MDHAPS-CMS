# UTM Builder

Install this directory in the plugin host, sync and enable **UTM Builder** in Plugins.
In the content editor, expand **UTM Builder**, enter an absolute HTTP(S) URL
without credentials and at least one campaign value. Choose **Preview** and
**Copy URL**. If clipboard access is unavailable, select and copy the preview manually.

Only filled tags replace existing values. Empty fields leave existing tags alone.
The plugin preserves other query parameters and the fragment. It sends the URL
and tags to the local plugin host, not the destination. It never saves the draft.
Disable the plugin and reopen the editor to remove the panel.
