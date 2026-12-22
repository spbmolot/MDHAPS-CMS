# 参与 MDHAPS 项目

## 提出更改

说明用户遇到的问题、预期结果及验证方法。敏感报告请遵循[安全策略](security.md)。讨论时互相尊重，就工作本身进行评审，示例使用虚构数据。

1. 按[本地配置指南](installation.md)操作。从更新后的 `master` 创建分支。每个拉取请求只处理一项更改。
2. 添加回归测试。执行[开发检查](development.md)。数据库结构变更需在 SQLite 和 PostgreSQL 上验证，包括降级及升级。界面变更附上桌面端、移动端及从右到左布局的截图。
3. 按需更新[手册的所有译本](localization.md)、迁移、示例和第三方署名。复用代码及资源时提供上游仓库和许可证。不要提交站点数据、密钥、备份、浏览器端构建产物或特定机器的设置。
4. 使用 Conventional Commits，如 `fix(api): preserve draft versions`。可发布的包请用 `pnpm changeset` 添加变更集并说明兼容性。记录破坏性变更和回滚方法。

## 评审前

```sh
git diff --check
pnpm docs:check
pnpm credits:check
pnpm lint
pnpm type-check
pnpm test
```

列出实际执行的测试、结果和剩余风险。确认您有权依照 [MIT 许可证](../../LICENSE)提交作品。[发行流程](releases.md)独立于代码合并。
