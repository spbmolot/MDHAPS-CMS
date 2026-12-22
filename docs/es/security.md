# Política de seguridad

## Informes privados

Usa el [canal privado de GitHub para informar de vulnerabilidades](https://github.com/spbmolot/MDHAPS-CMS/security/advisories/new) cuando esté activado. Si el formulario privado no está disponible, pide al propietario del repositorio un medio de contacto privado. Evita publicar detalles técnicos en incidencias públicas, solicitudes de cambios y chats. Nunca envíes credenciales reales, volcados de bases de datos, datos personales ni archivos de clientes.

Indica el commit o la versión, el método de instalación, el componente afectado, el rol y los permisos necesarios. Describe el impacto y los pasos mínimos para reproducir el problema con datos ficticios en tu propia instalación de prueba. Elimina tokens, cookies, direcciones IP y secretos de los registros. Coordina la divulgación con los responsables de mantenimiento.

## Código con soporte

Las correcciones de seguridad se aplican al código más reciente de `master`. Antes de actualizar, sigue el [procedimiento de recuperación](recovery.md). Si sospechas una filtración, revoca las claves y sesiones afectadas, cambia los secretos, conserva los registros con acceso restringido y revisa el registro de auditoría.
