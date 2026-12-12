# space_env vendored copy provenance

This directory vendors the `orbit_seu` package and its small environment-data files into `seu_platform` so the desktop/web application can run without depending on a sibling checkout of the `tcas` repository.

Source:

- repository: `juwadeLone/tcas`
- path: `code/orbit_seu`
- commit: `369d6c958c028cfbb43cf8404dc8463fd4f76693`
- copied: 2026-12-12

Included:

- `orbit_seu/` Python package, including its local web UI assets;
- JSON mission examples;
- small environment/coefficient/spectrum files needed by the frozen configurations;
- SPENVIS-exported reference spectra already present in the source tree.

Excluded:

- large PDF documentation downloads under `env_data/downloads/`;
- generated output directories;
- test fixtures that belong to the source repository's own development workflow.

This is a provenance-preserving engineering copy, not a reimplementation claim. Future model changes should either be made here deliberately or re-vendored with an updated source commit and diff review.
