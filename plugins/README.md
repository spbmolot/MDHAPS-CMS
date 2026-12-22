# plugins/

Установленные плагины MDHAPS: каждый — папка с `plugin.json` и модулем Node.js.
Их загружает сервис `mdhaps-plugins` (core/plugin-host) при запуске.

После добавления или обновления плагина перезапустите сервис, затем в админке:
Plugins → «Sync with server».

Пример — `examples/plugins/seo`. Как написать свой — [руководство по плагинам](../docs/ru/plugins.md).
Содержимое папки (кроме этого файла) в git не попадает.
