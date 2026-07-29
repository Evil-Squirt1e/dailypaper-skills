import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).resolve().parents[1] / "skills" / "_shared" / "user_config.py"
MODULE_SPEC = importlib.util.spec_from_file_location("user_config", MODULE_PATH)
user_config = importlib.util.module_from_spec(MODULE_SPEC)
assert MODULE_SPEC.loader is not None
MODULE_SPEC.loader.exec_module(user_config)


class GetTempDirTests(unittest.TestCase):
    def test_uses_system_temp_directory_in_dailypaper_subdirectory(self):
        with tempfile.TemporaryDirectory() as temp_root:
            with patch("tempfile.gettempdir", return_value=temp_root):
                temp_dir = user_config.get_temp_dir()

            self.assertEqual(temp_dir, Path(temp_root) / "dailypaper-skills")
            self.assertTrue(temp_dir.is_dir())


class WriteTextAtomicTests(unittest.TestCase):
    def test_writes_utf8_text_to_nested_unicode_path_without_temp_files(self):
        data = "中文内容 with spaces — Unicode 🐍\n"

        with tempfile.TemporaryDirectory() as temp_root:
            target = Path(temp_root) / "嵌套 目录" / "文档 🐍.txt"

            user_config.write_text_atomic(target, data)

            self.assertEqual(target.read_text(encoding="utf-8"), data)
            self.assertEqual(list(target.parent.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
