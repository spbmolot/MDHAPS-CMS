# Licencias y atribución

## Uso de MDHAPS

MDHAPS Team publica su software y documentación bajo la [licencia MIT](../../LICENSE). Puedes usar el proyecto gratis, modificarlo, desplegarlo para clientes y vender productos que lo incluyan. Conserva los avisos de derechos de autor y de permiso en todas las copias o partes sustanciales. Lo más sencillo es distribuir el archivo `LICENSE` completo. El [texto MIT publicado por OSI](https://opensource.org/license/mit) explica el permiso y la exclusión de garantías.

La licencia MIT permite elegir si se incluye un crédito público en el pie de página. Para reconocer al proyecto, enlaza a [MDHAPS en GitHub](https://github.com/spbmolot/MDHAPS-CMS). Modificar el pie no elimina la obligación de incluir la licencia en las copias compartidas. Revisa aparte tu contenido, los plugins de terceros y los archivos multimedia.

## Qué acompaña al código fuente

Los [avisos de terceros](../../THIRD_PARTY_NOTICES.md) enlazan a los proyectos de origen de los paquetes npm fijados, requisitos de Python y servicios declarados en Compose. Sus licencias se aplican por separado. El paquete de código contiene los siguientes avisos de la interfaz.

- [Inter](https://github.com/rsms/inter) procede de [Fontsource](https://github.com/fontsource/font-files). Conserva el aviso de los autores y la [SIL Open Font License](../../licenses/inter-OFL.txt) junto con los archivos de la fuente.
- [Lucide](https://github.com/lucide-icons/lucide) incluye iconos derivados de [Feather](https://github.com/feathericons/feather). Conserva [ambos avisos](../../licenses/lucide-react.txt) con los iconos distribuidos.
- [Tiptap](https://github.com/ueberdosis/tiptap) proporciona el editor. El [aviso MIT](../../licenses/tiptap.txt) procede de la revisión del código original usada por el paquete.

El paquete de código no incluye dependencias instaladas, imágenes de contenedores, modelos externos ni contenido del sitio. El inventario incluye plataformas opcionales y herramientas de desarrollo. Los requisitos de Python describen dependencias directas. El conjunto exacto de dependencias transitivas varía según el entorno de compilación.

En Windows, la licencia de [Memurai Developer](https://docs.memurai.com/en/config-license) solo permite desarrollo y pruebas. El servicio se detiene tras diez días de uso continuo. En producción elige un servidor Redis suministrado por separado o un servicio compatible con licencia adecuada. Verifica las condiciones de la distribución real del servidor.

## Verificación y actualización de avisos

Ejecuta los siguientes comandos desde la raíz del repositorio con Python 3.12. La comprobación funciona sin conexión en un clon limpio.

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. Tras cambiar dependencias, revisa las altas y bajas indicadas. Verifica la versión exacta del paquete, el propietario del repositorio y los archivos de licencia del artefacto publicado. Usa los metadatos del paquete, el [registro npm](https://www.npmjs.com/) o [PyPI](https://pypi.org/). Conserva los avisos originales de los subcomponentes.
2. Actualiza `tools/credits/upstream.tsv` con la versión o requisito revisado, la licencia y la URL canónica del repositorio. No asignes MIT a entradas ausentes o ambiguas. Si cambia un recurso de interfaz, compara el texto nuevo de `licenses/` con la versión original y actualiza `ASSETS` en `tools/credits/generate.py`. Los hashes SHA-256 cubren texto UTF-8 con finales de línea LF.
3. Regenera el índice, revisa las diferencias e incluye todas las actualizaciones en el mismo cambio.

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## Distribución de una compilación

Usa una copia de trabajo limpia con instalación de pnpm bloqueada y un entorno virtual exclusivo con las dependencias de la plataforma de destino. Indica un nuevo directorio de salida.

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. Revisa `inventory.json`. La herramienta copia los avisos npm disponibles en el nivel superior y los archivos de licencia de distribuciones Python, incluidos los paquetes transitivos instalados. Incluye todas las distribuciones del entorno activo. Coteja el resultado con los archivos que realmente se distribuyen.
2. Resuelve cada entrada de `missing_texts` con la versión original correspondiente. Revisa por separado los fragmentos compilados, el código anidado o de terceros incorporado, las bibliotecas nativas y los recursos generados. El éxito del comando confirma que terminó la recopilación. No certifica el cumplimiento legal.
3. Incluye los textos de licencia pertinentes, avisos de derechos de autor y atribución y la información exigida sobre el código fuente o las modificaciones. Consulta [Apache 2.0, sección 4 sobre redistribución](https://www.apache.org/licenses/LICENSE-2.0). Revisa aparte las versiones reales de los servicios, especialmente la [matriz de versiones de Redis](https://redis.io/legal/licenses/) y la [licencia de Grafana](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE). Registra los resúmenes criptográficos de las imágenes antes de redistribuirlas.
