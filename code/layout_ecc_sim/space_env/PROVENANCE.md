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

## Deliberate local extensions after vendoring

2026-12-12, phase-1 proton/damage work in `seu_platform`:

- added `orbit_seu/spenvis_table.py` for documented UNIRAD/SPENVIS structured tables;
- added `orbit_seu/damage.py` for first-order proton electronic TID and table-driven NIEL integration;
- added `orbit_seu/solar_event.py` for event-level solar-proton SEU integration;
- added `orbit_seu/ae9ap9_preflight.py` for external IRENE package validation;
- added `orbit_seu/nom_api.py` for the documented ESA NOM REST boundary and CREME96-SEP proton-spectrum extraction;
- extended `orbit_seu/mission.py`, `device.py` and `rates.py` for explicit solar proton flux/fluence components, per-domain proton sigma tables, accurate environment limitation notes, and explicit rejection of ambiguous mixed LET/proton single-table configurations;
- hardened user-facing proton/solar/damage table ingestion so malformed non-comment rows fail with file/line provenance, and added support-aware closed-endpoint table integration that does not leak outside the measured table range.

These are local `seu_platform` extensions, not claims that the upstream `tcas` copy contains them.
