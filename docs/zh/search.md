# 搜索与索引

## 启用关键词搜索

设置 `SEARCH_ENABLED=false` 后，搜索请求返回 503。API 停止探测搜索服务，暂停已有索引任务，并停止添加新任务。如果已启用搜索但 Meilisearch 发生故障，监控系统会告警，更新会在队列中等待。在项目根目录启动本地容器并检查运行状态。

```sh
docker compose up -d meilisearch
curl http://127.0.0.1:7710/health
```

若 API 在宿主机运行，将以下设置加入 `core/api/.env` 并重启进程。本地 Compose 仅开放回环端口。服务器上请配置 Meilisearch 身份验证，对应的 `MEILISEARCH_MASTER_KEY` 只提供给服务器，禁止浏览器直接访问。不同站点使用独立的搜索实例。

```dotenv
SEARCH_ENABLED=true
MEILISEARCH_URL=http://127.0.0.1:7710
MEILISEARCH_REINDEX_TIMEOUT_SECONDS=300
```

对于已有内容，从 `core/api` 用当前 Python 环境重建全部索引。数据库和搜索设置应与运行中的 API 一致。先确认目标主机及临时索引所需的可用空间。

```sh
python scripts/reindex_search.py
```

仅处理一种内容类型（如博客文章）时，将全量命令换为 `python scripts/reindex_search.py --type post`。系统创建独立索引，成功处理后再切换。同一站点避免并发重建。若队列繁忙，请在设置中查看并等待当前任务完成。

## 检查结果

每个内容类型与语言组合有独立索引。默认语言使用原文。若要在其他语言的公开结果中出现，原文和译文均须发布。译文待处理时访客仍能以默认语言搜到原文。未指定 `locale` 时使用当前默认语言，请确保已配置。

测试时发布一条标题含 garden 的 `post`。启用英语，若其并非默认语言则发布英语译文。发送请求时不要使用编辑会话。Windows 示例可用 `curl.exe`。

```sh
curl "http://127.0.0.1:8020/api/search?q=garden&locale=en&content_type=post&limit=10&offset=0"
curl "http://127.0.0.1:8020/api/search/suggest?q=gard&locale=en&limit=5"
```

- 将 `hits` 与已发布记录比较。公开 API 根据数据库核对匹配项，过期结果在索引更新期间可能暂时消失。有草稿权限的编辑可能看到不同结果。
- 将 `limit` 设为 1 至 100 条记录，用 `offset` 选择起点。`total` 为估算值。每个索引默认最多匹配 1,000 条，因此不宜用搜索响应统计整个目录。
- `processing_time_ms` 字段为搜索处理时间。用户感知延迟要测量完整 HTTP 请求。在[数据分析](analytics.md)中查看频繁无结果的搜索。

## 混合与向量搜索

默认使用关键词搜索。要与语义搜索对比，请用 Compose 中的 Meilisearch 1.13.3 和本地 Ollama 服务搭建独立实验环境。在运行 Ollama 的机器上下载模型。

```sh
ollama pull bge-m3
```

以下设置假定使用 Docker Desktop 且 Ollama 运行在宿主机。使用 Meilisearch 能访问的地址。Linux 可使用容器私有网络中的地址。检查模型服务连通性，重启 API 并重建索引。为大型档案生成向量可能耗时很长。

```dotenv
SEARCH_SEMANTIC_ENABLED=true
SEARCH_SEMANTIC_PROVIDER=ollama
SEARCH_SEMANTIC_OLLAMA_URL=http://host.docker.internal:11434
SEARCH_SEMANTIC_MODEL=bge-m3
SEARCH_SEMANTIC_EMBEDDER=default
```

针对单个 `content_type` 和语言，以不同的 `semantic_ratio` 比较同一查询。零表示仅用关键词，一表示语义搜索，中间值则混合两者。正值要求只有一个索引。

```sh
curl "http://127.0.0.1:8020/api/search?q=courtyard&locale=en&content_type=post&semantic_ratio=0.5"
```

使用兼容的嵌入 API 时设置 `SEARCH_SEMANTIC_PROVIDER=openai`、`SEARCH_SEMANTIC_OPENAI_BASE_URL`，必要时设置 `SEARCH_SEMANTIC_OPENAI_API_KEY`。选择该提供方支持的模型。仅在确知维数时设置 `SEARCH_SEMANTIC_DIMENSIONS`。**提供方会收到用于建索引的文档文本（含草稿）和搜索查询。** 启用前确认可共享这些数据。外部连接使用 HTTPS，限制对密钥和搜索服务备份的访问。

## 双站点试验

在装有 Docker 和 Python 3.12 的隔离机器上，从 `core/api` 创建独立环境。容器可通过网络访问临时模型处理服务。下方 PowerShell 示例将模型和结果放在仓库外。每次运行使用新的输出文件。对照数据包含两个虚构站点的英语和俄语查询，使用本地 CPU 模型 `multilingual-e5-small`。这是独立实验。更改线上站点前请用自己的模型和数据重复评估。

```powershell
$run = Join-Path $env:TEMP ("mdhaps-pilot-" + [guid]::NewGuid())
python -m venv "$run/venv"
$py = "$run/venv/Scripts/python.exe"
& $py -m pip install -r requirements.txt -r scripts/pilot/requirements.txt
& $py -m scripts.pilot models --models "$run/models"
& $py -m scripts.pilot compare-search --models "$run/models" --ratio 0.5 --repeats 3 --out "$run/search.json"
```

使用自有数据时，参照[杂志](../../core/api/scripts/pilot/corpora/journal.json)及[服务目录](../../core/api/scripts/pilot/corpora/studio.json)示例准备至少两个文件。删除个人数据，将 `source` 设为 `pilot`，指定唯一站点代码并为每条查询列出相关文档。用 `--data` 传入文件路径。按站点和语言分别比较前五条结果中有相关项的查询比例（`hit_at_5`）及 `p95_ms` 延迟。另行检查没有合适答案的查询。

## 故障排查

- 400 时检查启用的语言、类型机器名及语义搜索是否开启。422 时核对参数范围，确保查询非空。
- 503 时检查 Meilisearch 地址和密钥、模型可用性及 API 日志。搜索服务启动后 API 尝试重新连接的间隔至少 30 秒。
- 结果为空时检查发布状态及[译文](translations.md)，再检查同步情况。导入旧数据后请重建索引。更换模型后若索引耗时过长，请先检查服务负载和任务日志，再考虑调高 `MEILISEARCH_REINDEX_TIMEOUT_SECONDS`。
