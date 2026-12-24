# Result Collections

Generated and historical outputs are consolidated below this directory.

Active output contracts retain their existing locations, including
`agent_batch/` and `webui/`. Reorganized historical collections include:

- `case-runs/`: bundles formerly mixed into `cases/`.
- `legacy-vigia-package/`: outputs formerly stored inside `vigia/results/`.
- `localized/`: the former `resultados/` tree.
- `reports/`: the former top-level report collection.
- `runtime/`: ignored runtime output formerly written to `vigia_output/`.
- `hack-ba/`, `zone38/`, `traces/`, `logs/`, and `batch/`: root-level output
  artifacts grouped by purpose.

The reorganization changes paths, not artifact contents. Existing hashes and
sealed payloads must not be regenerated merely because their container moved.
