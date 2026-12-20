# Repository instructions

- Python 3.14 (see `environment.yml`). Keep runtime code standard-library only
  and do not add third-party dependencies without a real import that needs one.
- Run tests with `conda run -n sample-metrics python -m unittest discover -s tests`.
- Generate the parity artifact with
  `conda run -n sample-metrics python scripts/generate_report.py --out report.json`.
- The deterministic baseline is in `baseline/report.json` (hash in
  `baseline/report.sha256`); the captured conda inventory is in `inventory/`.
