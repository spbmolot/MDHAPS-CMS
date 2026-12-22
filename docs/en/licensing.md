# Licensing and attribution

## Using MDHAPS

MDHAPS Team publishes its software and documentation under the [MIT license](../../LICENSE). You can use the project for free, modify it, deploy it for clients and sell products that include it. Keep the copyright and permission notices in all copies or substantial portions. The easiest way is to distribute the complete `LICENSE` file. The [MIT text published by OSI](https://opensource.org/license/mit) explains the permission and warranty disclaimer.

A public footer credit is optional under MIT. If you want to credit the project, link to [MDHAPS on GitHub](https://github.com/spbmolot/MDHAPS-CMS). Changing the footer leaves the obligation to include the license with shared copies intact. Review your own content, third-party plugins and media separately.

## What travels with the source

[Third-party notices](../../THIRD_PARTY_NOTICES.md) link to the upstream projects for the locked npm packages, Python requirements and services declared in Compose. Their licenses apply separately. The source archive contains the following notices for the interface.

- [Inter](https://github.com/rsms/inter) comes from [Fontsource](https://github.com/fontsource/font-files). Keep the authors’ notice and the [SIL Open Font License](../../licenses/inter-OFL.txt) with the font files.
- [Lucide](https://github.com/lucide-icons/lucide) includes icons derived from [Feather](https://github.com/feathericons/feather). Preserve [both notices](../../licenses/lucide-react.txt) with the distributed icons.
- [Tiptap](https://github.com/ueberdosis/tiptap) supplies the editor. The [MIT notice](../../licenses/tiptap.txt) comes from the upstream source revision used by the package.

The source archive does not ship installed dependencies, container images, external models or site content. The inventory includes optional platforms and development tools. Python requirements describe direct dependencies. The exact transitive set depends on the build environment.

On Windows, [Memurai Developer](https://docs.memurai.com/en/config-license) is licensed for development and testing only and shuts down after ten days of continuous use. For production, choose a separately provisioned Redis server or an appropriately licensed compatible service. Check the software terms of the actual server distribution.

## Checking and updating notices

Run the following commands from the repository root with Python 3.12. The check works offline in a clean clone.

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. After changing dependencies, review the reported additions and removals. Check the exact package version, repository owner and license files in the published artifact. Use the package metadata, the [npm registry](https://www.npmjs.com/) or [PyPI](https://pypi.org/). Keep upstream subcomponent notices.
2. Update `tools/credits/upstream.tsv` with the reviewed version or requirement, license and canonical repository URL. Do not assign MIT to missing or ambiguous entries. If an interface asset changes, verify the new text under `licenses/` against the upstream release and refresh `ASSETS` in `tools/credits/generate.py`. Its SHA-256 hashes cover UTF-8 text with LF line endings.
3. Regenerate the index, review the diff and include all updates in the same change.

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## Distributing a build

Use a clean checkout with the frozen pnpm installation and a dedicated virtual environment containing the dependencies for the target platform. Pass a new output directory.

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. Review `inventory.json`. The helper copies available top-level npm notices and Python distribution license files including installed transitive packages. Every distribution in the active environment is included. Reconcile the result with the files actually shipped.
2. Resolve each entry in `missing_texts` against the corresponding upstream release. Check compiled chunks, nested or vendored sources, native libraries and generated assets separately. A successful command means collection finished. It does not certify legal compliance.
3. Include the relevant license texts, copyright and attribution notices and any required source or modification information. See the [Apache 2.0, section 4 on redistribution](https://www.apache.org/licenses/LICENSE-2.0). Check the actual service versions separately, especially the [Redis version matrix](https://redis.io/legal/licenses/) and [Grafana license](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE). Record the image digests before redistribution.
