# Windows 原生核心流程适配实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 让每日论文推荐、单篇阅读、Obsidian 写入和索引更新在 Windows PowerShell 中原生运行，同时保持 Linux/macOS 兼容。

**架构：** 以 `_shared/user_config.py` 作为跨平台路径边界，Python 脚本使用显式输入输出参数和无 shell 的子进程调用。外部 Poppler 工具作为可选增强能力，缺失时降级而非中断核心流程。

**技术栈：** Python 3.9+ 标准库、`unittest`、PowerShell、Codex skills Markdown、Poppler（可选）

---

## 文件结构

- 修改 `skills/_shared/user_config.py`：集中提供系统临时目录、原子 UTF-8 写入。
- 修改 `skills/daily-papers/fetch_and_score.py`：增加显式输出文件参数。
- 修改 `skills/daily-papers/enrich_papers.py`：移除 PDF 回退中的 shell 管道。
- 修改 `skills/daily-papers/download_note_images.py`：显式检测可选工具并安全降级。
- 修改六个核心 `SKILL.md`：改成 PowerShell 与 POSIX 都可执行的命令。
- 创建 `tests/`：跨平台路径、CLI 输出、外部工具降级、skill 指令静态检查。
- 创建 `scripts/install-windows.ps1`：可恢复地安装 skills 并写本机配置。

### 任务 1：建立跨平台临时目录与 UTF-8 原子写入

**文件：**
- 创建：`tests/__init__.py`
- 创建：`tests/test_user_config.py`
- 修改：`skills/_shared/user_config.py`

- [ ] **步骤 1：编写失败的临时目录测试**

```python
class TempPathTests(unittest.TestCase):
    def test_temp_dir_uses_system_temp_and_dedicated_subdirectory(self):
        with mock.patch.object(tempfile, "gettempdir", return_value=self.temp_root):
            path = user_config.get_temp_dir()
        self.assertEqual(path, Path(self.temp_root) / "dailypaper-skills")
        self.assertTrue(path.is_dir())
```

- [ ] **步骤 2：运行测试并确认因当前实现使用 `~/tmp` 而失败**

运行：`python -m unittest tests.test_user_config.TempPathTests.test_temp_dir_uses_system_temp_and_dedicated_subdirectory -v`

预期：FAIL，实际路径不是 `<system-temp>/dailypaper-skills`。

- [ ] **步骤 3：实现系统临时目录**

```python
import tempfile

def get_temp_dir() -> Path:
    tmp_dir = Path(tempfile.gettempdir()) / "dailypaper-skills"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir
```

- [ ] **步骤 4：编写失败的原子 UTF-8 写入测试**

```python
def test_write_text_atomic_preserves_unicode(self):
    destination = self.root / "含 空格" / "result.json"
    user_config.write_text_atomic(destination, '{"title":"模型˜评测"}\n')
    self.assertEqual(destination.read_text(encoding="utf-8"), '{"title":"模型˜评测"}\n')
    self.assertEqual(list(destination.parent.glob("*.tmp")), [])
```

- [ ] **步骤 5：运行测试并确认函数不存在**

运行：`python -m unittest tests.test_user_config.TempPathTests.test_write_text_atomic_preserves_unicode -v`

预期：ERROR，`write_text_atomic` 尚未定义。

- [ ] **步骤 6：实现同目录临时文件加 `os.replace` 的原子写入**

```python
def write_text_atomic(path: str | Path, data: str) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(data, encoding="utf-8")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
```

- [ ] **步骤 7：运行任务测试**

运行：`python -m unittest tests.test_user_config -v`

预期：2 个或更多测试全部 PASS。

- [ ] **步骤 8：提交**

```powershell
git add tests/__init__.py tests/test_user_config.py skills/_shared/user_config.py
git commit -m "fix: use cross-platform temporary storage"
```

### 任务 2：让抓取结果通过显式参数安全写出

**文件：**
- 创建：`tests/test_fetch_and_score_cli.py`
- 修改：`skills/daily-papers/fetch_and_score.py`

- [ ] **步骤 1：编写失败的 CLI 输出测试**

测试使用 `mock.patch` 让网络抓取返回固定的 Unicode 论文数据，并调用
`main(["--output", path])`：

```python
def test_output_option_writes_utf8_json(self):
    with mock.patch.object(module, "build_top_papers", return_value=[
        {"title": "大模型˜评测", "score": 5}
    ]):
        exit_code = module.main(["--output", str(self.output)])
    self.assertEqual(exit_code, 0)
    self.assertEqual(
        json.loads(self.output.read_text(encoding="utf-8"))[0]["title"],
        "大模型˜评测",
    )
```

- [ ] **步骤 2：运行测试并确认 `main` 不接受参数或解析器不认识 `--output`**

运行：`python -m unittest tests.test_fetch_and_score_cli -v`

预期：FAIL 或 ERROR，原因是 CLI 接口缺失。

- [ ] **步骤 3：提取可测试的计算入口并增加 `--output`**

```python
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    top = build_top_papers(args)
    payload = json.dumps(top, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        write_text_atomic(args.output, payload)
    else:
        sys.stdout.write(payload)
    return 0
```

保留当前日期、天数和抓取选项的既有语义；`__main__` 使用
`raise SystemExit(main())`。

- [ ] **步骤 4：运行任务测试与现有语法检查**

运行：`python -m unittest tests.test_fetch_and_score_cli -v`

运行：`python -m compileall -q skills`

预期：全部 PASS，编译退出码 0。

- [ ] **步骤 5：提交**

```powershell
git add tests/test_fetch_and_score_cli.py skills/daily-papers/fetch_and_score.py
git commit -m "feat: add portable fetch output option"
```

### 任务 3：移除富化阶段的 shell 管道并提供 Poppler 降级

**文件：**
- 创建：`tests/test_enrich_papers.py`
- 修改：`skills/daily-papers/enrich_papers.py`

- [ ] **步骤 1：编写失败的缺少 Poppler 降级测试**

```python
def test_pdf_affiliation_fallback_skips_when_pdftotext_missing(self):
    semaphore = asyncio.Semaphore(1)
    with mock.patch.object(shutil, "which", return_value=None):
        result = asyncio.run(module.extract_affiliations_pdf("2401.00001", semaphore))
    self.assertEqual(result, [])
```

同时断言没有调用 `asyncio.create_subprocess_shell`。

- [ ] **步骤 2：运行并确认当前代码仍尝试 shell 管道**

运行：`python -m unittest tests.test_enrich_papers.EnrichCompatibilityTests.test_pdf_affiliation_fallback_skips_when_pdftotext_missing -v`

预期：FAIL，当前实现进入 shell 调用或没有工具检测。

- [ ] **步骤 3：实现无 shell 的 PDF 回退**

实现边界：

```python
def find_optional_tool(name: str) -> str | None:
    return shutil.which(name)

async def download_to_file(url: str, destination: Path, timeout: int) -> bool:
    # 使用 urllib.request 在 asyncio.to_thread 中下载，并原子替换目标文件。

async def pdf_first_pages_text(pdf_path: Path, pdftotext: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        pdftotext, "-l", "2", str(pdf_path), "-",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
```

导入 `extract_affiliations.py` 中的 `extract_affiliations(text)`，不再启动第二个
Python 进程。找不到 `pdftotext` 时返回空列表，并通过一次性警告函数写入
stderr。

- [ ] **步骤 4：编写并运行含空格临时路径测试**

用临时路径 `临时 PDF/paper one.pdf` 和伪造的异步 subprocess 验证参数列表
完整传递，不经过 shell 字符串。

运行：`python -m unittest tests.test_enrich_papers -v`

预期：全部 PASS。

- [ ] **步骤 5：运行完整测试并提交**

运行：`python -m unittest discover -s tests -v`

```powershell
git add tests/test_enrich_papers.py skills/daily-papers/enrich_papers.py
git commit -m "fix: make PDF enrichment shell independent"
```

### 任务 4：让单篇阅读在缺少 `pdfimages` 时安全降级

**文件：**
- 创建：`tests/test_download_note_images.py`
- 修改：`skills/daily-papers/download_note_images.py`

- [ ] **步骤 1：编写失败的工具缺失测试**

```python
def test_pdf_extract_returns_none_without_pdfimages(self):
    with mock.patch.object(shutil, "which", return_value=None):
        result = asyncio.run(module.try_pdf_extract(
            "2401.00001", self.assets, "方法 A", 1, asyncio.Semaphore(1)
        ))
    self.assertIsNone(result)
    self.assertFalse(self.assets.exists())
```

- [ ] **步骤 2：运行并确认当前代码仍尝试启动 `pdfimages`**

运行：`python -m unittest tests.test_download_note_images -v`

预期：FAIL 或 ERROR，原因是没有显式工具检测。

- [ ] **步骤 3：实现可选工具检测与清理**

在进入 PDF 下载前调用 `shutil.which("pdfimages")`。不可用时直接返回
`None`；下载与提取异常时删除不完整 PDF 和本轮产生的无效图片。命令继续
使用 `create_subprocess_exec`，并传入解析后的工具完整路径。

- [ ] **步骤 4：增加损坏图片不会改写笔记的测试**

创建含 Unicode 标题和不可达图片的临时 Markdown，模拟直接下载与 PDF 回退
都失败，验证原文未被替换且摘要中的 `failed == 1`。

- [ ] **步骤 5：运行测试并提交**

运行：`python -m unittest tests.test_download_note_images -v`

运行：`python -m unittest discover -s tests -v`

```powershell
git add tests/test_download_note_images.py skills/daily-papers/download_note_images.py
git commit -m "fix: degrade gracefully without Poppler images"
```

### 任务 5：更新核心 skills 的跨平台指令

**文件：**
- 创建：`tests/test_skill_portability.py`
- 修改：`skills/daily-papers/SKILL.md`
- 修改：`skills/daily-papers-fetch/SKILL.md`
- 修改：`skills/daily-papers-review/SKILL.md`
- 修改：`skills/daily-papers-notes/SKILL.md`
- 修改：`skills/paper-reader/SKILL.md`
- 修改：`skills/generate-mocs/SKILL.md`
- 修改：`README.md`
- 修改：`ARCHITECTURE.md`

- [ ] **步骤 1：编写失败的核心文档静态检查**

```python
FORBIDDEN = (
    "/tmp/daily_papers",
    "python3 ../",
    "cat /tmp",
    " | pdftotext",
)

def test_core_skills_do_not_require_unix_only_commands(self):
    for path in CORE_SKILLS:
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN:
            self.assertNotIn(token, text, f"{token!r} found in {path}")
```

- [ ] **步骤 2：运行并确认多个现有文档失败**

运行：`python -m unittest tests.test_skill_portability -v`

预期：FAIL，报告现有 `/tmp`、`python3` 和管道。

- [ ] **步骤 3：更新命令与数据流说明**

抓取 skill 使用：

```text
python ../daily-papers/fetch_and_score.py --output "<TOP30_PATH>"
python ../daily-papers/enrich_papers.py "<TOP30_PATH>" "<ENRICHED_PATH>"
```

`TOP30_PATH` 与 `ENRICHED_PATH` 通过以下命令获得：

```text
python -c "import sys; sys.path.insert(0, '../_shared'); from user_config import temp_file_path; print(temp_file_path('daily_papers_top30.json'))"
```

单篇阅读和索引命令统一用 `python`，并说明 Poppler 是图片/PDF 机构回退的
可选依赖。删除本次非目标 Zotero 路径的强制步骤，但保留“可选、未验证”
标注。

- [ ] **步骤 4：运行文档检查与完整测试**

运行：`python -m unittest tests.test_skill_portability -v`

运行：`python -m unittest discover -s tests -v`

预期：全部 PASS。

- [ ] **步骤 5：提交**

```powershell
git add tests/test_skill_portability.py skills README.md ARCHITECTURE.md
git commit -m "docs: make core workflows PowerShell compatible"
```

### 任务 6：安装脚本、本机配置与端到端验证

**文件：**
- 创建：`scripts/install-windows.ps1`
- 创建：`tests/test_install_windows.py`
- 修改：`README.md`
- 本机安装文件：`C:\Users\weiran\.codex\skills\_shared\user-config.local.json`

- [ ] **步骤 1：编写失败的安装脚本静态与沙盒测试**

测试在临时 `CODEX_HOME` 中执行 PowerShell 脚本，传入临时 Vault，验证：

```python
self.assertTrue((codex_home / "skills" / "daily-papers" / "SKILL.md").is_file())
self.assertTrue((codex_home / "skills" / "_shared" / "user-config.local.json").is_file())
self.assertEqual(config["paths"]["obsidian_vault"], str(vault))
```

第二次安装前放置标记文件，验证产生时间戳备份且标记文件可恢复。

- [ ] **步骤 2：运行并确认安装脚本不存在**

运行：`python -m unittest tests.test_install_windows -v`

预期：FAIL，`scripts/install-windows.ps1` 不存在。

- [ ] **步骤 3：实现可恢复安装**

脚本参数：

```powershell
param(
  [Parameter(Mandatory=$true)][string]$VaultPath,
  [string]$CodexHome = (Join-Path $env:USERPROFILE '.codex')
)
```

脚本解析绝对路径，验证 Vault 存在；若目标中存在本套 skill 的任何目录，将
它们整体复制到 `$CodexHome\skill-backups\dailypaper-skills-<timestamp>`；
随后复制仓库 `skills` 内容，并使用 UTF-8 无 BOM 写入
`_shared\user-config.local.json`。

- [ ] **步骤 4：运行安装测试**

运行：`python -m unittest tests.test_install_windows -v`

预期：首次安装与备份测试全部 PASS。

- [ ] **步骤 5：运行完整验证**

运行：`python -m unittest discover -s tests -v`

运行：`python -m compileall -q skills`

运行：`git diff --check`

在临时 Vault 中运行索引脚本，验证包含中文与空格的路径成功创建目录页。

- [ ] **步骤 6：提交安装器**

```powershell
git add scripts/install-windows.ps1 tests/test_install_windows.py README.md
git commit -m "feat: add recoverable Windows skill installer"
```

- [ ] **步骤 7：安装到本机**

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install-windows.ps1 `
  -VaultPath 'C:\Users\weiran\Documents\Obsidian Vault'
```

验证：

```powershell
Get-ChildItem "$env:USERPROFILE\.codex\skills" |
  Where-Object Name -in @('_shared','daily-papers','daily-papers-fetch',
    'daily-papers-review','daily-papers-notes','paper-reader','generate-mocs')
```

- [ ] **步骤 8：推送功能分支**

运行：`git status --short --branch`

运行：`git log --oneline origin/main..HEAD`

运行：`git push -u origin feat/windows-native-core`

预期：远程分支创建成功，本地分支跟踪
`origin/feat/windows-native-core`。
