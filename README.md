# sha256-manifest-tool

A stdlib-only tool that records SHA-256 digests for every file below a
directory and later checks the tree against that record. Manifests are plain
text (`<digest>  <path>`), so they can be reviewed, diffed, and compared with
`sha256sum -c` during a transfer review.

```
python -m manifest_tool build src/ --out manifest.txt
python -m manifest_tool verify src/ --manifest manifest.txt
```

Pass `--ignore '*.tmp'` to the build subcommand, repeated as needed, to leave
scratch files out of the manifest.

Exit status is 0 when every recorded file matches, 1 when files changed,
disappeared, or appeared, and 2 on usage or manifest parse errors. Tests run
with `python -m unittest discover -s tests`.
