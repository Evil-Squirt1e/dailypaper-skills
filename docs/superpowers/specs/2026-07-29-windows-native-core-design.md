# Windows 原生核心流程适配设计

## 背景

`dailypaper-skills` 当前 `main` 分支已经包含部分 Windows 兼容代码，但核心
skill 文档与脚本仍混用 `/tmp`、`python3`、Bash 重定向、Unix 管道和外部
命令。结果是 Codex 在 Windows PowerShell 中运行“每日论文推荐”或“单篇
阅读”时，需要临场纠正命令与路径，既不稳定也浪费 token。

本次以 Fork `Evil-Squirt1e/dailypaper-skills` 的 `main` 分支为基础，在
`feat/windows-native-core` 分支完成跨平台适配。

## 目标

在 Windows PowerShell 中原生支持以下工作流，同时保持 Linux/macOS 行为：

1. 每日或多日论文抓取、评分与富化。
2. 推荐内容写入 Obsidian。
3. 从 arXiv 链接或本地 PDF 阅读单篇论文并生成 Markdown 笔记。
4. 更新论文笔记与概念笔记索引。
5. 将适配后的 skills 安装到 Windows Codex 用户目录。

已检测到的 Obsidian Vault 为：

`C:\Users\weiran\Documents\Obsidian Vault`

## 非目标

本次不保证以下功能：

- Zotero 数据库查询、分类与批处理。
- `paper_daemon.py` 后台任务。
- Web Viewer。
- Windows 专用 PowerShell 重写。
- 自动 git commit 或 push Obsidian Vault。

## 方案

采用“跨平台 Python 核心”方案。所有平台共用一套 Python 实现，skill 文档
提供不依赖 shell 特性的命令。Windows 不再需要 WSL、Git Bash 或 Unix
coreutils。

### 平台与路径层

在 `_shared/user_config.py` 中统一提供临时目录和临时文件路径：

- 基础目录使用 `tempfile.gettempdir()`。
- 子目录固定为 `dailypaper-skills`，避免污染系统临时目录根。
- 目录按需创建。
- 所有脚本和 skill 文档通过该接口定位
  `daily_papers_top30.json`、`daily_papers_enriched.json` 和临时 PDF。

Windows 示例：

`C:\Users\weiran\AppData\Local\Temp\dailypaper-skills`

### 抓取与富化

`fetch_and_score.py` 增加显式 `--output` 参数，以 UTF-8 写入 JSON。未提供
参数时继续向 stdout 输出，保持现有调用兼容。

`enrich_papers.py` 继续接受输入、输出两个路径参数，但不再通过 shell 管道
执行 PDF 回退：

1. 使用 Python HTTP 客户端或无 shell 的子进程下载 PDF。
2. 将 PDF 写入共享临时目录。
3. 使用参数列表调用 `pdftotext`。
4. 使用当前 Python 解释器 `sys.executable` 调用机构提取器，或直接调用其
   Python 接口。

外部工具不存在、超时或下载失败时，只跳过 PDF 机构回退，保留 HTML 和
arXiv 摘要结果，不使整批任务失败。

### 单篇阅读与图片

`download_note_images.py` 使用跨平台临时路径和 `os.devnull`。在线图片仍为
首选来源。

PDF 图片回退仅在 `pdfimages` 可用时执行。工具不存在或执行失败时：

- 保留可访问的在线图片；
- 无法本地化的图片计入结果摘要；
- Markdown 笔记仍然生成；
- 不留下半下载文件。

### Skill 指令

更新以下核心 skill：

- `daily-papers`
- `daily-papers-fetch`
- `daily-papers-review`
- `daily-papers-notes`
- `paper-reader`
- `generate-mocs`

指令中的可执行命令统一使用 `python`，文件间传递使用显式路径参数，不再
要求 `cat`、管道、重定向、`cp` 或 `/tmp`。临时路径由共享配置模块输出，
Codex 不手工拼接平台路径。

### Obsidian 配置

个人路径写入安装目录中的 `_shared/user-config.local.json`，不提交到公共
分支。仓库中的默认 `user-config.json` 保持通用默认值。

本机配置使用：

```json
{
  "paths": {
    "obsidian_vault": "C:\\Users\\weiran\\Documents\\Obsidian Vault"
  }
}
```

## 错误处理

- 所有 JSON 文件显式使用 UTF-8。
- 网络错误记录到 stderr，并保留已有数据或降级结果。
- 缺少可选 Poppler 工具时给出一次清晰提示，不重复刷屏。
- 输入文件不存在、JSON 无效或 Vault 不存在时返回非零退出码。
- 写文件前创建父目录；临时文件完成后使用原子替换，避免留下截断 JSON。
- 路径通过 `pathlib.Path` 传递，不用字符串拼接 shell 命令。

## 测试

使用 Python 标准库 `unittest`，避免为安装 skills 增加测试依赖。测试覆盖：

1. 临时目录来自 `tempfile.gettempdir()` 且自动创建专用子目录。
2. 临时 JSON 路径在 Windows 风格的含空格、中文目录中可读写。
3. `fetch_and_score.py --output` 生成 UTF-8 JSON。
4. 富化流程在缺少 `pdftotext` 时正确降级。
5. 图片流程在缺少 `pdfimages` 时返回失败计数但不破坏笔记。
6. 核心 skill 文档不再包含 `/tmp`、`python3`、`cat ... |` 等必需的
   Unix-only 调用。
7. 索引脚本能在含中文和空格的 Vault 路径运行。

测试遵循红—绿—重构：每项行为先加入失败测试，再编写最小实现。

## 安装与验证

完成测试后：

1. 运行完整 `unittest` 测试集。
2. 在临时 Vault 中运行离线冒烟测试，验证推荐文件、单篇笔记和索引写入。
3. 检查本机 `C:\Users\weiran\.codex\skills` 是否存在同名目录。
4. 如有冲突，先备份到带时间戳的目录。
5. 安装 `skills` 目录的完整内容，保留 `_shared` 相对布局。
6. 写入本机 `user-config.local.json`。
7. 验证每个核心 skill 都包含有效 `SKILL.md`，并运行配置路径检查。
8. 推送 `feat/windows-native-core` 到 Fork 的 `origin`。

新安装的 skills 在 Codex 的下一轮对话或重启后可被发现。
