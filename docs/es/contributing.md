# Cómo contribuir a MDHAPS

## Propón un cambio

Describe el problema del usuario, el resultado esperado y cómo verificarlo. Para informes confidenciales sigue la [política de seguridad](security.md). Mantén un tono respetuoso en los debates, valora el trabajo por sus méritos y usa datos ficticios en los ejemplos.

1. Sigue la [configuración local](installation.md). Crea una rama a partir de `master` actualizada. Limita cada solicitud de cambios a una sola modificación.
2. Añade una prueba de regresión. Ejecuta las [comprobaciones de desarrollo](development.md). Verifica los cambios de esquema en SQLite y PostgreSQL, incluidas la reversión y la actualización. Para cambios de interfaz incluye capturas de escritorio, móvil y diseño de derecha a izquierda.
3. Actualiza [todas las traducciones del manual](localization.md), migraciones, ejemplos y créditos de terceros cuando corresponda. Incluye el repositorio de origen y la licencia del código y los recursos reutilizados. No incluyas en Git datos del sitio, secretos, copias de seguridad, compilaciones generadas para el navegador ni ajustes específicos de tu equipo.
4. Usa Conventional Commits, por ejemplo `fix(api): preserve draft versions`. Para paquetes publicables añade un registro de cambios con `pnpm changeset` y describe la compatibilidad. Documenta los cambios incompatibles y cómo revertirlos.

## Antes de la revisión

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

Enumera las pruebas que ejecutaste, sus resultados y los riesgos pendientes. Confirma que tienes derecho a aportar tu trabajo bajo la licencia [MIT](../../LICENSE). El [proceso de publicación](releases.md) es independiente de la integración del código.
