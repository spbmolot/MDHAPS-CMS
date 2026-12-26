# Фотостудия / Photo Studio

Install the matching admin build and copy this folder to `PLUGINS_DIR` as
`photo-studio`. Follow the [plugin host setup](../../../docs/en/plugins.md),
restart the host, sync and enable **Фотостудия** in Plugins. Reload the admin.
No extra dependencies or storage permissions are needed on the host.

В медиатеке выберите JPEG, PNG или WebP, при необходимости задайте фокус
и нажмите **Фотостудия**. Нужны права на редактирование фото, загрузку
и использование плагинов. Кнопка создаёт три новых файла без увеличения:

- `-cover.jpg`: обложка 16:9, ширина до 1600 пикселей;
- `-thumbnail.jpg`: квадрат до 320 × 320;
- `-copy.webp`: полный кадр до 4096 пикселей по длинной стороне.

Оригинал не меняется. Для JPEG прозрачный фон становится белым.
Если копия превышает 10 МиБ, браузер уменьшит её размеры перед загрузкой.
При сбое загрузки нажмите кнопку ещё раз, не закрывая карточку: повторятся
только неподтверждённые загрузки. После 3/3 новое нажатие создаст новый набор.

The host receives dimensions and focus only. The browser needs canvas WebP
encoding and same-origin or CORS-readable originals. Outputs are still images,
not animations. They use the ordinary media upload endpoint and current library
scope. Disabling the plugin hides the action after reload and leaves copies intact.
