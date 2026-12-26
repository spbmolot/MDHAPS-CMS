# Типограф / Typography

Скопируйте каталог `typographer` в `PLUGINS_DIR`, перезапустите
[хост плагинов](../../../docs/ru/plugins.md) с Python 3.12, синхронизируйте
список плагинов и включите «Типограф». В редакторе существующего материала
выберите поле и нажмите «Предпросмотр». Для отключения выключите плагин и
обновите страницу.

Пример: `"Привет" - мир` → `«Привет» — мир`. Плагин меняет парные прямые
кавычки и один или два дефиса между пробелами только в копии текста.
Код и ссылки HTML, обычные ссылки и блоки кода Markdown пропускаются.
Проверьте результат перед копированием: сложная вложенная разметка не разбирается
полностью. Исходное поле не меняется. Ограничение — 100 000 символов.

Copy this folder into `PLUGINS_DIR`, restart the [plugin host](../../../docs/en/plugins.md)
with Python 3.12, sync and enable the plugin. In an existing entry select a
text field under Typography and choose Preview. Disable and reload to remove it.
The local preview replaces paired double quotes and spaced hyphens with Russian
quotes and em dashes, skipping HTML code and links and common Markdown equivalents.
Review complex nested markup before copying. No writes or external services;
100,000 characters maximum.
