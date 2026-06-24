"""Command line entry point for the manifest tool."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .core import (
    ManifestError,
    build_manifest,
    read_manifest,
    save_manifest,
    verify_manifest,
)

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_USAGE = 2


def cmd_build(args: argparse.Namespace) -> int:
    """Hash ``args.root`` and write the records to ``args.out``."""
    try:
        result = build_manifest(args.root, args.ignore)
        save_manifest(result, args.out)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    print(f"wrote {len(result)} entries to {args.out}")
    return EXIT_OK


def cmd_verify(args: argparse.Namespace) -> int:
    """Compare ``args.root`` with the manifest at ``args.manifest``."""
    try:
        expected = read_manifest(args.manifest)
        report = verify_manifest(args.root, expected)
    except (OSError, ManifestError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if not args.quiet:
        print(report.summary())
        for label, paths in (
            ("changed", report.changed),
            ("missing", report.missing),
            ("unexpected", report.unexpected),
        ):
            for rel in paths:
                print(f"{label}: {rel}")
    return EXIT_OK if report.ok else EXIT_DRIFT


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser with both subcommands."""
    parser = argparse.ArgumentParser(
        prog="manifest-tool",
        description="Build and verify SHA-256 manifests for directory trees.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="hash a directory into a manifest")
    build.add_argument("root", type=Path)
    build.add_argument("--out", type=Path, required=True)
    build.add_argument("--ignore", action="append", default=[], metavar="GLOB")
    build.set_defaults(handler=cmd_build)

    verify = sub.add_parser("verify", help="check a directory against a manifest")
    verify.add_argument("root", type=Path)
    verify.add_argument("--manifest", type=Path, required=True)
    verify.add_argument("--quiet", action="store_true")
    verify.set_defaults(handler=cmd_verify)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    args = build_parser().parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
