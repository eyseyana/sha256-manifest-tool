"""Building and verifying SHA-256 manifests for directory trees.

The manifest format stays small: an optional ``#`` header followed by
``<digest><two spaces><posix path>`` records, one per file. Plain text keeps
manifests diffable and checkable with coreutils when the tool is unavailable.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Sequence

CHUNK_SIZE = 1 << 20
HEADER = "# sha256-manifest v1"
DIGEST_LEN = 64
_HEX = frozenset("0123456789abcdef")


class ManifestError(ValueError):
    """Raised when a manifest line cannot be parsed."""


@dataclass(frozen=True, order=True)
class Entry:
    """A single file record inside a manifest."""

    digest: str
    path: str

    def to_line(self) -> str:
        """Render the record in the on-disk format."""
        return f"{self.digest}  {self.path}"


@dataclass
class BuildResult:
    """Files hashed during a build run."""

    root: Path
    entries: list[Entry] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.entries)

    def as_text(self) -> str:
        """Serialise the result as manifest text."""
        lines = [HEADER]
        lines.extend(entry.to_line() for entry in self.entries)
        return "\n".join(lines) + "\n"


@dataclass
class VerifyReport:
    """Difference between a manifest and the current tree."""

    matched: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.changed or self.missing or self.unexpected)

    def summary(self) -> str:
        return (
            f"{len(self.matched)} matched, {len(self.changed)} changed, "
            f"{len(self.missing)} missing, {len(self.unexpected)} unexpected"
        )


def hash_file(path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    """Return the lowercase hex SHA-256 digest of ``path``."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_posix(root: Path, path: Path) -> str:
    """Express ``path`` relative to ``root`` using forward slashes."""
    return path.relative_to(root).as_posix()


def iter_files(root: Path, ignore: Sequence[str] = ()) -> Iterator[Path]:
    """Yield regular files below ``root`` in sorted order."""
    if not root.is_dir():
        raise NotADirectoryError(f"not a directory: {root}")
    patterns = tuple(ignore)
    for candidate in sorted(root.rglob("*")):
        if not candidate.is_file() or candidate.is_symlink():
            continue
        if any(candidate.match(pattern) for pattern in patterns):
            continue
        yield candidate


def build_manifest(root: Path, ignore: Sequence[str] = ()) -> BuildResult:
    """Hash every file below ``root`` and collect the records."""
    result = BuildResult(root=root)
    for path in iter_files(root, ignore):
        rel = relative_posix(root, path)
        result.entries.append(Entry(digest=hash_file(path), path=rel))
    return result


def _check_digest(digest: str, lineno: int) -> str:
    lowered = digest.lower()
    if len(lowered) != DIGEST_LEN or not set(lowered) <= _HEX:
        raise ManifestError(f"line {lineno}: invalid digest")
    return lowered


def parse_manifest(text: str) -> list[Entry]:
    """Parse manifest text into entries, ignoring comments and blanks."""
    entries: list[Entry] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        digest, sep, path = line.partition("  ")
        if not sep:
            raise ManifestError(f"line {lineno}: expected '<digest>  <path>'")
        entry = Entry(digest=_check_digest(digest, lineno), path=path.strip())
        if not entry.path:
            raise ManifestError(f"line {lineno}: empty path")
        if entry.path in seen:
            raise ManifestError(f"line {lineno}: duplicate path {entry.path}")
        seen.add(entry.path)
        entries.append(entry)
    return entries


def read_manifest(path: Path) -> list[Entry]:
    """Load and parse a manifest from disk."""
    return parse_manifest(path.read_text(encoding="utf-8"))


def save_manifest(result: BuildResult, path: Path) -> None:
    """Write a build result to ``path`` as UTF-8 text."""
    path.write_text(result.as_text(), encoding="utf-8")


def verify_manifest(root: Path, expected: Sequence[Entry]) -> VerifyReport:
    """Compare the tree at ``root`` against ``expected`` records."""
    report = VerifyReport()
    recorded = {entry.path: entry.digest for entry in expected}
    for path in iter_files(root):
        rel = relative_posix(root, path)
        actual = hash_file(path)
        want = recorded.pop(rel, None)
        if want is None:
            report.unexpected.append(rel)
        elif want == actual:
            report.matched.append(rel)
        else:
            report.changed.append(rel)
    report.missing.extend(sorted(recorded))
    report.matched.sort()
    report.changed.sort()
    report.unexpected.sort()
    return report
