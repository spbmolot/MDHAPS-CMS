# Publica tu primera página

## Comprueba la instalación

1. Completa la [instalación](installation.md) e inicia los tres procesos. Abre [la consola](http://127.0.0.1:3011) con la cuenta de administrador que creaste. En servidores la consola suele estar en `/admin`. Las rutas del resto del manual son relativas a esa consola.
2. En Configuración, introduce el nombre del sitio, la URL pública canónica y los datos de contacto. Prueba los enlaces con el origen público real. Revisa el tema activo antes de crear contenido. Default y Studio tienen distintos requisitos de contenido y bloques.
3. Abre `/settings/locales`. Comprueba los idiomas activos y el predeterminado para el contenido nuevo. El perfil guarda el idioma y el color de tu interfaz y el modo claro u oscuro. Cambiar la interfaz no traduce los artículos.

## Usa una página de prueba

En Contenido, elige el tipo de página, crea un registro y asígnale una dirección única como `about-team`. Añade un título y una introducción breve. Rellena los campos obligatorios y guarda el borrador. Si falta el tipo, revisa el esquema en `/settings/content-types` y el [contrato del tema](themes.md).

Usa la vista previa como editor y comprueba el diseño móvil. Abre la URL pública normal en una ventana privada sin el token de vista previa. Una página nueva sin publicar debe seguir siendo privada. Con el permiso adecuado, publícala ahora o sigue el proceso de [revisión editorial](content.md). Abre el enlace del tema a la página publicada para confirmar el título y el idioma.

## Pruebas de aceptación

- Vuelve a cargar la página sin iniciar sesión. Si aún ves la versión anterior, revisa la invalidación de la caché del tema y la [solución de problemas](troubleshooting.md).
- Crea una [traducción](translations.md), cambia de idioma en el sitio público y genera el [informe SEO](seo.md).
- Inicia sesión con una cuenta restringida y comprueba que solo estén disponibles las acciones asignadas. Antes de invitar al equipo configura las [copias de seguridad](recovery.md).
