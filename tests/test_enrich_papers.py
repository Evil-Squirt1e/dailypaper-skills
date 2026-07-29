import asyncio
import contextlib
import importlib.util
import io
import shutil
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import AsyncMock, patch


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "daily-papers"
    / "enrich_papers.py"
)
MODULE_SPEC = importlib.util.spec_from_file_location(
    "daily_papers_enrich_papers", MODULE_PATH
)
enrich_papers = importlib.util.module_from_spec(MODULE_SPEC)
assert MODULE_SPEC.loader is not None
MODULE_SPEC.loader.exec_module(enrich_papers)


class ExtractAffiliationsPdfTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_pdftotext_returns_empty_and_warns_only_once_without_shell(self):
        stderr = io.StringIO()
        shell = AsyncMock(side_effect=AssertionError("shell must not be invoked"))

        with (
            patch.object(shutil, "which", return_value=None),
            patch.object(enrich_papers.asyncio, "create_subprocess_shell", shell),
            patch.object(enrich_papers.asyncio, "sleep", new=AsyncMock()),
            contextlib.redirect_stderr(stderr),
        ):
            results = await asyncio.gather(
                enrich_papers.extract_affiliations_pdf(
                    "2601.00001", asyncio.Semaphore(2)
                ),
                enrich_papers.extract_affiliations_pdf(
                    "2601.00002", asyncio.Semaphore(2)
                ),
            )

        self.assertEqual(results, [[], []])
        shell.assert_not_awaited()
        self.assertEqual(stderr.getvalue().lower().count("pdftotext"), 1)

    async def test_uses_argument_list_and_unicode_temp_path(self):
        pdftotext = r"C:\Program Files\Poppler 中文\pdftotext.exe"
        process = AsyncMock()
        process.returncode = 0
        process.communicate.return_value = (
            b"Paper Title\nAlice Smith, Bob Jones\nTsinghua University\n\nAbstract\n",
            b"",
        )
        exec_process = AsyncMock(return_value=process)
        shell = AsyncMock(side_effect=AssertionError("shell must not be invoked"))

        with tempfile.TemporaryDirectory() as temp_root:
            pdf_path = Path(temp_root) / "含 空格的目录" / "2601.12345.pdf"
            with (
                patch.object(shutil, "which", return_value=pdftotext),
                patch.object(
                    enrich_papers, "temp_file_path", return_value=pdf_path
                ) as temp_path,
                patch.object(
                    urllib.request,
                    "urlopen",
                    return_value=io.BytesIO(b"%PDF-1.7 test"),
                ),
                patch.object(
                    enrich_papers.asyncio,
                    "create_subprocess_exec",
                    exec_process,
                ),
                patch.object(
                    enrich_papers.asyncio, "create_subprocess_shell", shell
                ),
            ):
                affiliations = await enrich_papers.extract_affiliations_pdf(
                    "2601.12345", asyncio.Semaphore(1), retries=1
                )

            self.assertEqual(affiliations, ["Tsinghua University"])
            self.assertEqual(pdf_path.read_bytes(), b"%PDF-1.7 test")
            temp_path.assert_called_once_with("2601.12345.pdf")
            exec_process.assert_awaited_once_with(
                pdftotext,
                "-l",
                "2",
                str(pdf_path),
                "-",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            shell.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
