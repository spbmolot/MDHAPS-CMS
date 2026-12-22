# Roles, permisos y sesiones

## Elige el rol mínimo necesario

En Usuarios → Roles, crea un rol, asígnalo a un usuario de prueba e inicia sesión en otro perfil del navegador. Los cambios se aplican en la siguiente solicitud. Recarga las pestañas abiertas. Prueba acciones permitidas y denegadas, incluido el acceso directo a una URL guardada.

| Tarea | Permisos que revisar |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| Escribir borradores propios y subir imágenes | `content:write:own`, `media:write:own`. También permiten leer otros borradores y la biblioteca multimedia. |
| Moderar comentarios | `comments:moderate` |
| Revisar traducciones y SEO | `content:read`, `versions:read`, `translations:read` |
| Traducir y publicar | `translations:write`, `translations:publish`. Para publicar el original se usa `content:publish`. |
| Diseñar formularios o gestionar clientes potenciales | `forms:manage` y `leads:manage` son independientes. |

Comprueba los permisos heredados al guardar. Un rol que permite leer otros borradores no aísla a los clientes. Usa [sitios independientes](fleet.md) para separarlos. Revisa los roles personalizados y las cuentas inactivas tras actualizar.

## Sesiones del navegador

La consola usa cookies de sesión y la cabecera `X-MDHAPS-Session`. Usa `apiFetch` en el código de administración. Los tokens de acceso y renovación duran por defecto 15 minutos y 7 días, respectivamente. Los de renovación rotan al usarse. Cambiar la contraseña en el perfil cierra las demás sesiones. Si falla el acceso repetidamente, espera a que venza el límite temporal y revisa Redis y los orígenes permitidos del navegador.

## Claves de integración

En `/settings/api-keys` crea una clave de alcance limitado por servicio, fija la caducidad y guarda el valor devuelto en un gestor de secretos. Prueba una solicitud permitida y otra restringida con la clave en un sitio de prueba. Revoca las claves sustituidas. Los permisos de integración no abarcan todos los privilegios interactivos. Revisa `/settings/audit-log` tras cambiar el acceso. Consulta [API](api.md).
