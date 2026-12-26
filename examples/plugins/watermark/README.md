# Водяной знак / Watermark

Скопируйте папку `watermark` в `PLUGINS_DIR`, перезапустите
[хост плагинов](../../../docs/ru/plugins.md), синхронизируйте и включите
«Водяной знак». Обновите страницу админки этой версии. Нужны права редактора,
загрузки и использования плагинов. Для отключения выключите плагин и обновите страницу.

В медиатеке выберите JPEG, PNG или WebP (от 64 пикселей по каждой стороне,
до 24 Мп), введите короткую подпись (до 64 символов) и нажмите «Водяной знак».
Допустимы буквы, цифры и символы, например ©. Управляющие знаки запрещены.
Браузер создаст статичную копию `-watermarked.webp` с подписью справа внизу.
Если длинная сторона больше 16 383 пикселей, копия пропорционально уменьшается до предела WebP.
При этом размер шрифта остаётся не меньше 12 пикселей. Если после уменьшения
короткая сторона окажется меньше 36 пикселей, выберите другое фото.
Если текст не помещается, сократите его. Если файл больше 10 МиБ, выберите
меньшее фото. Повторное успешное нажатие создаёт ещё одну копию.

Select a JPEG, PNG or WebP image (64 px minimum per side, up to 24 MP), then
enter a short signature and choose Watermark. The host receives only dimensions
and signature. Control characters are not accepted. The static WebP copy must
fit in 10 MiB. Panoramas are scaled to a maximum of 16,383 pixels per side.
The short side must still fit 36 pixels so the signature stays legible.
The browser needs a CORS-readable
or same-origin image and canvas WebP support. Disabling the plugin and reloading
hides the controls without deleting copies. Originals are never updated.
