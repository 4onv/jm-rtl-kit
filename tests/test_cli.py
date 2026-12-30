import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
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

    def test_recursive_with_exclusions_and_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "nested").mkdir()
            a = root / "a.css"
            a.write_text("a { left: 1px }", encoding="utf-8")
            (root / "nested" / "b.HTML").write_text('<html lang="ar">', encoding="utf-8")
            (root / "notes.txt").write_text("a { left: 0 }", encoding="utf-8")
            for name in ["node_modules", "dist", "build", "vendor", ".git", ".venv"]:
                (root / name).mkdir()
                (root / name / "skip.css").write_text("a { left: 0 }", encoding="utf-8")
            (root / ".hidden.css").write_text("a { left: 0 }", encoding="utf-8")
            status, out, _ = self.run_cli([str(root), str(a), "--recursive", "--json", "--fail-on-findings"])
            report = json.loads(out)
            self.assertEqual(status, 1)
            self.assertEqual(report["findings_count"], 2)
            self.assertEqual([Path(f["file"]).name for f in report["files"]], ["a.css", "b.HTML"])

    def test_recursive_requires_flag_and_nonempty_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            status, out, _ = self.run_cli([tmp, "--json"])
            self.assertEqual(status, 2)
            self.assertIn("--recursive", json.loads(out)["errors"][0]["error"])
            status, out, _ = self.run_cli([tmp, "--recursive", "--json"])
            self.assertEqual(status, 2)
            self.assertIn("No supported", json.loads(out)["errors"][0]["error"])

    def test_recursive_no_symlink_follow(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root, other = Path(tmp), Path(outside)
            (root / "real.css").write_text("a { color: red }", encoding="utf-8")
            (other / "secret.css").write_text("a { left: 0 }", encoding="utf-8")
            try:
                (root / "linked").symlink_to(other, target_is_directory=True)
                (root / "linked.css").symlink_to(other / "secret.css")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable on this platform")
            status, out, _ = self.run_cli([tmp, "--recursive", "--json"])
            report = json.loads(out)
            self.assertEqual(status, 0)
            self.assertEqual(report["findings_count"], 0)
            self.assertEqual(len(report["files"]), 1)
            self.assertEqual(self.run_cli([str(root / "linked.css")])[0], 2)

    def test_file_limit_is_error_with_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.css", "b.css", "c.css"):
                (root / name).write_text("a { left: 0 }", encoding="utf-8")
            with patch("jm_rtl_kit.__main__.MAX_FILES", 2):
                status, out, _ = self.run_cli([tmp, "--recursive", "--json"])
            report = json.loads(out)
            self.assertEqual(status, 2)
            self.assertEqual(len(report["files"]), 2)
            self.assertIn("2 distinct files", report["errors"][0]["error"])

    def test_directory_entry_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.css").write_text("a {}", encoding="utf-8")
            (root / "b.txt").write_text("x", encoding="utf-8")
            with patch("jm_rtl_kit.__main__.MAX_ENTRIES", 1):
                status, out, _ = self.run_cli([tmp, "--recursive", "--json"])
            self.assertEqual(status, 2)
            self.assertIn("exceeded 1 entries", json.loads(out)["errors"][0]["error"])

    def test_total_read_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.css", "b.css"):
                (root / name).write_text("a {color:red}", encoding="utf-8")
            with patch("jm_rtl_kit.__main__.MAX_TOTAL_BYTES", 20):
                status, out, _ = self.run_cli([tmp, "--recursive", "--json"])
            report = json.loads(out)
            self.assertEqual(status, 2)
            self.assertEqual(len(report["files"]), 1)
            self.assertIn("combined read budget", report["errors"][0]["error"])

    def test_finding_limit_reports_partial_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.css"
            path.write_text("a { left:0; right:0; margin-left:0 }", encoding="utf-8")
            with patch("jm_rtl_kit.__main__.MAX_FINDINGS", 2):
                status, out, _ = self.run_cli([str(path), "--json"])
            report = json.loads(out)
            self.assertEqual(status, 2)
            self.assertEqual(report["findings_count"], 2)
            self.assertIn("report is partial", report["errors"][0]["error"])


if __name__ == "__main__":
    unittest.main()
