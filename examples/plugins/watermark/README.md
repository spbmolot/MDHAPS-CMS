# Водяной знак / Watermark

Скопируйте папку `watermark` в `PLUGINS_DIR`, перезапустите
[хост плагинов](../../../docs/ru/plugins.md), синхронизируйте и включите
«Водяной знак». Обновите страницу админки этой версии. Нужны права редактора,
загрузки и использования плагинов. Для отключения выключите плагин и обновите страницу.

В медиатеке выберите JPEG, PNG или WebP (от 64 пикселей по каждой стороне,
до 24 Мп), введите короткую подпись (до 64 символов) и нажмите «Водяной знак».
Браузер создаст статичную копию `-watermarked.webp` с подписью справа внизу.
Если длинная сторона больше 16 383 пикселей, копия пропорционально уменьшается до предела WebP.
Если текст не помещается, сократите его. Если файл больше 10 МиБ, выберите
меньшее фото. Повторное успешное нажатие создаёт ещё одну копию.

The host receives only dimensions and signature. The browser needs a CORS-readable
or same-origin image and canvas WebP support. Disabling the plugin and reloading
hides the controls without deleting copies. Originals are never updated.
