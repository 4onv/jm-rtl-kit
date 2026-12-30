import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from jm_rtl_kit.__main__ import main, MAX_BYTES


class CliTests(unittest.TestCase):
    def run_cli(self, args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            status = main(args)
        return status, out.getvalue(), err.getvalue()

    def test_json_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.css"
            path.write_text("a { left: 0 }", encoding="utf-8")
            status, out, _ = self.run_cli([str(path), "--json", "--fail-on-findings"])
            self.assertEqual(status, 1)
            self.assertEqual(json.loads(out)["findings_count"], 1)
            self.assertEqual(self.run_cli([str(path)])[0], 0)

    def test_invalid_and_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.html"
            path.write_text('<html lang="ar">', encoding="utf-8-sig")
            status, out, _ = self.run_cli([str(path), str(path.with_suffix(".bin")), "--json"])
            self.assertEqual(status, 2)
            report = json.loads(out)
            self.assertEqual(report["findings_count"], 1)
            self.assertEqual(len(report["errors"]), 1)

    def test_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.css"
            path.write_bytes(b"x" * (MAX_BYTES + 1))
            self.assertEqual(self.run_cli([str(path)])[0], 2)
            path.write_bytes(b"\xff")
            self.assertEqual(self.run_cli([str(path)])[0], 2)

    def test_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.css"
            path.write_text("a {inset-inline-start: 0}", encoding="utf-8")
            status, out, _ = self.run_cli([str(path), "--fail-on-findings"])
            self.assertEqual(status, 0)
            self.assertIn("0 review", out)


if __name__ == "__main__":
    unittest.main()
