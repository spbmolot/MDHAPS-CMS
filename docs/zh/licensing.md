# 许可与署名

## 使用 MDHAPS

MDHAPS Team 依据 [MIT 许可证](../../LICENSE)发布其软件和文档。可以免费使用、修改项目，为客户部署，并销售包含该项目的产品。所有副本或实质性部分都要保留版权及许可声明。最简单的做法是随附完整的 `LICENSE` 文件。[OSI 发布的 MIT 原文](https://opensource.org/license/mit)说明了授权及不提供担保的条款。

MIT 允许自行决定是否在公开页脚署名。如要致谢，可链接到 [GitHub 上的 MDHAPS](https://github.com/spbmolot/MDHAPS-CMS)。即使修改页脚，分享副本时仍需附上许可证。请分别审查自己的内容、第三方插件和媒体。

## 源码附带的内容

[第三方声明](../../THIRD_PARTY_NOTICES.md)列出锁定的 npm 包、Python 依赖和 Compose 中声明的服务，并链接到上游项目。它们各自适用相应许可证。源码包包含下列界面组件声明。

- [Inter](https://github.com/rsms/inter) 来自 [Fontsource](https://github.com/fontsource/font-files)。请将作者声明和 [SIL 开放字体许可证](../../licenses/inter-OFL.txt)随字体文件一并保留。
- [Lucide](https://github.com/lucide-icons/lucide) 包含衍生自 [Feather](https://github.com/feathericons/feather) 的图标。分发图标时保留[双方声明](../../licenses/lucide-react.txt)。
- [Tiptap](https://github.com/ueberdosis/tiptap) 提供编辑器。[MIT 声明](../../licenses/tiptap.txt)取自该包所用的上游源码修订版。

源码包不附带已安装的依赖、容器镜像、外部模型或站点内容。清单包含可选平台和开发工具。Python 依赖文件描述直接依赖，具体的传递依赖取决于构建环境。

在 Windows 上，[Memurai Developer](https://docs.memurai.com/en/config-license) 仅获许可用于开发与测试，连续使用十天后会关闭。生产环境请选择独立配置的 Redis 服务器或具备适当许可的兼容服务。请核对实际服务器发行版的软件条款。

## 检查和更新声明

在仓库根目录使用 Python 3.12 执行以下命令。新克隆的干净仓库可以离线检查。

```bash
python tools/credits/generate.py --check
python -m unittest discover -s tools/credits
```

1. 更改依赖后，审核报告中的新增和删除项。检查已发布产物中的确切包版本、仓库所有者及许可证文件。参考包元数据、[npm 仓库](https://www.npmjs.com/)或 [PyPI](https://pypi.org/)。保留上游子组件的声明。
2. 将核实的版本或依赖要求、许可证和规范仓库网址写入 `tools/credits/upstream.tsv`。对缺失或不明确的条目不要擅自标注 MIT。界面资源更改时，对照上游发行版核对 `licenses/` 下的新文本并更新 `ASSETS`（位于 `tools/credits/generate.py`）。其 SHA-256 哈希针对使用 LF 换行的 UTF-8 文本。
3. 重新生成索引，审核差异，所有更新放在同一次变更中。

```bash
python tools/credits/generate.py
python tools/credits/generate.py --check
git diff -- THIRD_PARTY_NOTICES.md tools/credits licenses
```

## 分发构建产物

使用干净的检出副本、锁定版本安装的 pnpm 依赖及专用虚拟环境，环境中应包含目标平台所需的依赖。指定新的输出目录。

```bash
python tools/credits/generate.py --bundle dist/credits
```

1. 检查 `inventory.json`。辅助工具复制可用的 npm 顶层声明和 Python 发行包的许可证文件，包括已安装的传递依赖。当前环境中的所有发行包都会列入。请将结果与实际分发的文件核对。
2. 对照相应上游发行版逐一处理 `missing_texts` 中的条目。单独检查编译分块、嵌套或内置源码、原生库及生成的资源。命令成功只表示收集完成，无法证明法律合规。
3. 随附适用的许可证文本、版权和署名声明，以及要求提供的源码或修改信息。参见 [Apache 2.0 第 4 节关于再分发的规定](https://www.apache.org/licenses/LICENSE-2.0)。另行核对各服务的实际版本，特别是 [Redis 版本矩阵](https://redis.io/legal/licenses/)和 [Grafana 许可证](https://github.com/grafana/grafana/blob/v10.2.2/LICENSE)。再分发前记录镜像摘要。
