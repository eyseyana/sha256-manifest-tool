# sha256-manifest-tool

A stdlib-only tool that records SHA-256 digests for every file below a
directory and later checks the tree against that record. Manifests are plain
text, one `<digest>  <path>` line per file, so a review can diff them.

```
python -m manifest_tool build src/ --out manifest.txt
```

Exit status is 0 when the build succeeds and 2 on usage errors.
