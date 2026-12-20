# sample-metrics

Small deterministic metrics package with no third-party runtime dependencies.

## Setup (conda)

```bash
conda env create -f environment.yml
conda activate sample-metrics
python -m unittest discover -s tests
```

## Usage

Generate the deterministic JSON report:

```bash
conda run -n sample-metrics python scripts/generate_report.py --out report.json
```

The migration baseline captured from the working conda environment lives in
`baseline/` and `inventory/`.
