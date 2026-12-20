#!/usr/bin/env python3
"""Generate a deterministic JSON artifact used for migration parity checks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from sample_metrics import moving_average, summarize  # noqa: E402


def build_report() -> dict[str, object]:
    series = [1.0, 2.5, 2.5, 4.0, 5.5, 5.5, 8.0]
    return {
        "moving_average_window_3": moving_average(series, 3),
        "summary": summarize(series),
        "series": series,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    payload = json.dumps(build_report(), indent=2, sort_keys=True) + "\n"
    args.out.write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
