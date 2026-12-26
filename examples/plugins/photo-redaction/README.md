# Photo redaction / Скрытие деталей

Copy this directory to PLUGINS_DIR, restart the plugin host and sync Plugins.
Enable **Скрытие деталей** and reload the admin. In Media, select an editable
JPEG, PNG or WebP with known dimensions and click **Скрыть детали**. Drag rectangles or enter opposite corners in whole percentages from the top left,
undo the last if needed and save a new PNG (up to 24 MP and 10 MiB).
The preview and PNG use the same opaque black rectangles. For animated WebP or PNG, the copy is a single frame. Only dimensions and rectangle coordinates go to the editor-only plugin route.

Only share the new file. The original and its existing URLs remain accessible.
Disable the plugin in Plugins and reload to remove the action.

## Скрытие деталей

Скопируйте каталог в `PLUGINS_DIR`, перезапустите сервис плагинов и синхронизируйте список. Включите «Скрытие деталей» и обновите страницу админки. В медиатеке выберите доступное для редактирования изображение JPEG, PNG или WebP с известными размерами до 24 Мп.

Нажмите «Скрыть детали». Выделите область мышью или укажите два противоположных угла в целых процентах от левого верхнего угла и нажмите «Добавить». Можно закрыть несколько областей и отменить последнее выделение. Проверьте границы закраски и сохраните PNG размером до 10 МиБ. Для анимации сохранится один кадр.

Браузер закрашивает области непрозрачным чёрным цветом. Плагин получает только размеры и координаты. **Оригинал остаётся доступным по прежней ссылке.** Для публикации выберите новую копию.
