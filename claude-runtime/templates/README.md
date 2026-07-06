# Writing Agent Workspace Templates

这里预留给后续的工作区模板文件。

当前 plugin 模式主要依赖 `scripts/bootstrap_workspace.py`，职责分两层：

- 全局库（SessionStart hook 每次执行，不碰项目目录）：
  - `~/.claude/styles/` 用户风格库，只补缺不覆盖
  - `~/.claude/workflows/` 机器契约，以插件为准强制同步
- 写作工作区（仅 `--with-workspace` 时，由工作流导演在流程启动时调用）：
  - `articles/`
  - `scripts/`
