"""SHA-256 manifest tooling for directory transfer checks."""

from .core import (
    BuildResult,
    Entry,
    ManifestError,
    VerifyReport,
    build_manifest,
    parse_manifest,
    verify_manifest,
)

__all__ = [
    "BuildResult",
    "Entry",
    "ManifestError",
    "VerifyReport",
    "build_manifest",
    "parse_manifest",
    "verify_manifest",
]

__version__ = "0.1.0"
