# Сверка перевода / Translation check

Скопируйте каталог `translation-check` в `PLUGINS_DIR`, перезапустите
[хост плагинов](../../../docs/ru/plugins.md) с Python 3.12, синхронизируйте
список плагинов и включите «Сверка перевода». В редакторе перевода нажмите
«Сверить перевод». Для отключения выключите плагин и обновите страницу.

Проверка сравнивает текстовые поля черновика с открытым оригиналом, в том
числе по индексам вложенных списков. Для каждого поля учитываются повторы
чисел и переменных вида `{name}` или `{{user.id}}`. Например, при переводе
`{name}: 12 из 12` как `Total: 12` не хватает `{name}` и одного `12`.
Десятичные запятая и точка равнозначны, разделители тысяч не распознаются.
После правки повторите проверку. Она не меняет и не сохраняет материал.

Copy this folder into `PLUGINS_DIR`, restart the [plugin host](../../../docs/en/plugins.md)
with Python 3.12, sync and enable the plugin. In the translation editor, click
**Check translation** to find missing numbers and placeholders per text field,
including repeated occurrences. Lists are matched by index. Decimal commas
and points are equivalent; thousands grouping is not supported. Recheck after
editing. No changes are saved or sent to external services. Disable and reload
to remove the action.
