"""Tests for sample_metrics.metrics."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from sample_metrics.metrics import moving_average, summarize  # noqa: E402


class MovingAverageTests(unittest.TestCase):
    def test_moving_average_basic(self) -> None:
        self.assertEqual(moving_average([1.0, 2.0, 3.0, 4.0], 2), [1.5, 2.5, 3.5])

    def test_window_larger_than_input_returns_empty(self) -> None:
        self.assertEqual(moving_average([1.0, 2.0], 3), [])

    def test_non_positive_window_rejected(self) -> None:
        with self.assertRaises(ValueError):
            moving_average([1.0], 0)


class SummarizeTests(unittest.TestCase):
    def test_summarize_values(self) -> None:
        self.assertEqual(
            summarize([1.0, 2.0, 6.0]),
            {"count": 3, "min": 1.0, "max": 6.0, "mean": 3.0},
        )

    def test_summarize_empty(self) -> None:
        self.assertEqual(
            summarize([]),
            {"count": 0, "min": 0.0, "max": 0.0, "mean": 0.0},
        )


if __name__ == "__main__":
    unittest.main()
