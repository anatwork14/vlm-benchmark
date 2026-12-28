# Contributing

Start with the [protocol](docs/protocol.vi.md) and [dataset card](data/README.md). Suggest a source by URL and revision, without uploading raw documents. Explain its permitted uses, available labels, language coverage and leakage checks.

For code changes, include a synthetic regression test, expected counts and any changes to denominators. Run `python -m unittest discover -s tests -v` and the README smoke commands in a new directory. A metric definition change requires a scorer version change and a migration note. Do not commit credentials, third-party data, raw predictions or model weights. Review staged files before pushing.
