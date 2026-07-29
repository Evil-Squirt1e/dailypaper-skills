import asyncio
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "daily-papers"
    / "download_note_images.py"
)
MODULE_SPEC = importlib.util.spec_from_file_location(
    "daily_papers_download_note_images", MODULE_PATH
)
download_note_images = importlib.util.module_from_spec(MODULE_SPEC)
assert MODULE_SPEC.loader is not None
MODULE_SPEC.loader.exec_module(download_note_images)


class PdfFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_pdfimages_skips_pdf_download_and_processes(self):
        exec_process = AsyncMock(
            side_effect=AssertionError("missing pdfimages must not start a process")
        )

        with tempfile.TemporaryDirectory() as temp_root:
            assets_dir = Path(temp_root) / "assets"
            with (
                patch.object(shutil, "which", return_value=None),
                patch.object(
                    download_note_images.asyncio,
                    "create_subprocess_exec",
                    exec_process,
                ),
            ):
                result = await download_note_images.try_pdf_extract(
                    "2601.12345", assets_dir, "方法", 1, asyncio.Semaphore(1)
                )

            self.assertIsNone(result)
            exec_process.assert_not_awaited()
            self.assertFalse(assets_dir.exists())

    async def test_failed_download_and_pdf_fallback_keep_unicode_markdown(self):
        original = "# 中文 标题 🐍\n\n![图](https://arxiv.org/html/2601.12345v1/fig.png)\n"

        with tempfile.TemporaryDirectory() as temp_root:
            note_path = Path(temp_root) / "含 空格" / "方法 🐍.md"
            note_path.parent.mkdir(parents=True)
            note_path.write_text(original, encoding="utf-8")

            with (
                patch.object(download_note_images, "check_url", new=AsyncMock(return_value=False)),
                patch.object(download_note_images, "download_image", new=AsyncMock(return_value=False)),
                patch.object(download_note_images, "try_pdf_extract", new=AsyncMock(return_value=None)),
            ):
                result = await download_note_images.process_note(note_path)

            self.assertEqual(note_path.read_text(encoding="utf-8"), original)
            self.assertEqual(result["failed"], 1)
            self.assertEqual(result["localized"], 0)


if __name__ == "__main__":
    unittest.main()
