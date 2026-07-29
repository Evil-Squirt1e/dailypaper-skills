"""Static portability checks for the core workflow Markdown instructions."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CORE_MARKDOWN = (
    ROOT / "README.md",
    ROOT / "ARCHITECTURE.md",
    ROOT / "skills" / "daily-papers" / "SKILL.md",
    ROOT / "skills" / "daily-papers-fetch" / "SKILL.md",
    ROOT / "skills" / "daily-papers-review" / "SKILL.md",
    ROOT / "skills" / "daily-papers-notes" / "SKILL.md",
    ROOT / "skills" / "paper-reader" / "SKILL.md",
    ROOT / "skills" / "generate-mocs" / "SKILL.md",
)


class SkillPortabilityTests(unittest.TestCase):
    def test_core_markdown_has_no_posix_only_workflow_commands(self):
        forbidden = (
            "/tmp/daily_papers",
            "python3 ../",
            "cat /tmp",
            "| pdftotext",
        )

        for path in CORE_MARKDOWN:
            content = path.read_text(encoding="utf-8")
            for token in forbidden:
                with self.subTest(path=path.relative_to(ROOT), token=token):
                    self.assertNotIn(token, content)


if __name__ == "__main__":
    unittest.main()
