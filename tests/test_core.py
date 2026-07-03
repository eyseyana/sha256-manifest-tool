import hashlib
import tempfile
import unittest
from pathlib import Path

from manifest_tool.core import (
    Entry,
    ManifestError,
    build_manifest,
    hash_file,
    parse_manifest,
    verify_manifest,
)


class TreeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "alpha.txt").write_text("alpha\n", encoding="utf-8")
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "beta.bin").write_bytes(b"\x00\x01\x02")
        (nested / "gamma.txt").write_text("gamma\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()


class HashFileTest(TreeTestCase):
    def test_matches_hashlib(self) -> None:
        target = self.root / "alpha.txt"
        self.assertEqual(hash_file(target), hashlib.sha256(b"alpha\n").hexdigest())

    def test_small_chunks_agree(self) -> None:
        target = self.root / "nested" / "beta.bin"
        self.assertEqual(hash_file(target, chunk_size=1), hash_file(target))


class BuildManifestTest(TreeTestCase):
    def test_paths_are_relative_and_sorted(self) -> None:
        result = build_manifest(self.root)
        self.assertEqual(
            [entry.path for entry in result.entries],
            ["alpha.txt", "nested/beta.bin", "nested/gamma.txt"],
        )

    def test_ignore_globs_remove_entries(self) -> None:
        result = build_manifest(self.root, ["*.bin"])
        self.assertEqual(
            [entry.path for entry in result.entries],
            ["alpha.txt", "nested/gamma.txt"],
        )

    def test_text_has_header_and_trailing_newline(self) -> None:
        text = build_manifest(self.root).as_text()
        lines = text.splitlines()
        self.assertTrue(lines[0].startswith("#"))
        self.assertEqual(len(lines), 4)
        self.assertTrue(text.endswith("\n"))

    def test_missing_root_raises(self) -> None:
        with self.assertRaises(NotADirectoryError):
            build_manifest(self.root / "absent")


class ParseManifestTest(unittest.TestCase):
    def test_roundtrip(self) -> None:
        digest = "a" * 64
        entries = parse_manifest(f"# header\n{digest}  dir/file.txt\n")
        self.assertEqual(entries, [Entry(digest=digest, path="dir/file.txt")])

    def test_bad_digest_rejected(self) -> None:
        with self.assertRaises(ManifestError):
            parse_manifest("xyz  file.txt\n")

    def test_missing_separator_rejected(self) -> None:
        with self.assertRaises(ManifestError):
            parse_manifest("a" * 64 + " file.txt\n")

    def test_duplicate_paths_rejected(self) -> None:
        line = "b" * 64 + "  same.txt\n"
        with self.assertRaises(ManifestError):
            parse_manifest(line + line)


class VerifyManifestTest(TreeTestCase):
    def test_clean_tree_matches(self) -> None:
        entries = build_manifest(self.root).entries
        report = verify_manifest(self.root, entries)
        self.assertTrue(report.ok)
        self.assertEqual(len(report.matched), 3)

    def test_reports_change_missing_and_unexpected(self) -> None:
        entries = build_manifest(self.root).entries
        (self.root / "alpha.txt").write_text("changed\n", encoding="utf-8")
        (self.root / "nested" / "beta.bin").unlink()
        (self.root / "late.txt").write_text("late\n", encoding="utf-8")
        report = verify_manifest(self.root, entries)
        self.assertFalse(report.ok)
        self.assertEqual(report.changed, ["alpha.txt"])
        self.assertEqual(report.missing, ["nested/beta.bin"])
        self.assertEqual(report.unexpected, ["late.txt"])
        self.assertIn("1 matched", report.summary())
