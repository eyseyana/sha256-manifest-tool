import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from manifest_tool.cli import main


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.root = base / "tree"
        self.root.mkdir()
        (self.root / "one.txt").write_text("one\n", encoding="utf-8")
        (self.root / "two.txt").write_text("two\n", encoding="utf-8")
        self.manifest = base / "manifest.txt"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()


class BuildCommandTest(CliTestCase):
    def test_build_writes_manifest(self) -> None:
        code, out, _ = self.run_cli("build", str(self.root), "--out", str(self.manifest))
        self.assertEqual(code, 0)
        self.assertIn("2 entries", out)
        self.assertEqual(len(self.manifest.read_text(encoding="utf-8").splitlines()), 3)

    def test_build_rejects_missing_root(self) -> None:
        code, _, err = self.run_cli(
            "build", str(self.root / "nope"), "--out", str(self.manifest)
        )
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)


class VerifyCommandTest(CliTestCase):
    def build(self) -> None:
        self.run_cli("build", str(self.root), "--out", str(self.manifest))

    def test_verify_clean_tree(self) -> None:
        self.build()
        code, out, _ = self.run_cli(
            "verify", str(self.root), "--manifest", str(self.manifest)
        )
        self.assertEqual(code, 0)
        self.assertIn("2 matched", out)

    def test_verify_reports_drift(self) -> None:
        self.build()
        (self.root / "two.txt").write_text("edited\n", encoding="utf-8")
        code, out, _ = self.run_cli(
            "verify", str(self.root), "--manifest", str(self.manifest)
        )
        self.assertEqual(code, 1)
        self.assertIn("changed: two.txt", out)

    def test_quiet_suppresses_summary(self) -> None:
        self.build()
        code, out, _ = self.run_cli(
            "verify", str(self.root), "--manifest", str(self.manifest), "--quiet"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_missing_manifest_is_usage_error(self) -> None:
        code, _, err = self.run_cli(
            "verify", str(self.root), "--manifest", str(self.manifest)
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
