import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "skills"
    / "daily-papers"
    / "fetch_and_score.py"
)
MODULE_SPEC = importlib.util.spec_from_file_location("fetch_and_score", MODULE_PATH)
module = importlib.util.module_from_spec(MODULE_SPEC)
assert MODULE_SPEC.loader is not None
MODULE_SPEC.loader.exec_module(module)


class FetchAndScoreCliTests(unittest.TestCase):
    def test_output_option_writes_unicode_json_as_utf8(self):
        papers = [{"title": "大模型˜评测", "score": 5}]

        with tempfile.TemporaryDirectory() as temp_root:
            output = Path(temp_root) / "结果.json"
            with mock.patch.object(module, "build_top_papers", return_value=papers):
                exit_code = module.main(["--output", str(output)])

            self.assertEqual(exit_code, 0)
            self.assertEqual(
                json.loads(output.read_text(encoding="utf-8"))[0]["title"],
                "大模型˜评测",
            )


if __name__ == "__main__":
    unittest.main()
