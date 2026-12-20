#!/usr/bin/env python3
"""Rank lint/gate candidates by F (bugs caught) x E (static ease) x S (severity).

Input is a TSV on stdin (or a file argument) with five columns:

    id<TAB>frequency<TAB>ease<TAB>severity<TAB>name

Blank lines and lines starting with '#' are ignored. F/E/S must be integers
1..5 for ease/severity; frequency may be any non-negative integer.

Example:
    printf 'literal-allowlist\\t3\\t5\\t5\\tLiteral allowlist gate\\n' | score_candidates.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    id: str
    frequency: int
    ease: int
    severity: int
    name: str

    @property
    def score(self) -> int:
        return self.frequency * self.ease * self.severity

    @property
    def tier(self) -> int:
        # Quick wins: trivial to detect and high leverage.
        if self.ease >= 4 and self.score >= 60:
            return 1
        if self.ease <= 2 or self.score < 40:
            return 3
        return 2


def parse(lines: list[str]) -> tuple[list[Candidate], list[str]]:
    candidates: list[Candidate] = []
    errors: list[str] = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = [field.strip() for field in line.split("\t")]
        if len(fields) != 5:
            errors.append(f"line {number}: expected 5 tab-separated fields, got {len(fields)}")
            continue
        try:
            f, e, s = int(fields[1]), int(fields[2]), int(fields[3])
        except ValueError:
            errors.append(f"line {number}: F/E/S must be integers")
            continue
        if f < 0 or not 1 <= e <= 5 or not 1 <= s <= 5:
            errors.append(f"line {number}: F must be >= 0, E and S must be 1..5")
            continue
        candidates.append(Candidate(fields[0], f, e, s, fields[4]))
    return candidates, errors


def main() -> int:
    if len(sys.argv) > 2:
        print("usage: score_candidates.py [file.tsv]", file=sys.stderr)
        return 2
    if len(sys.argv) == 2:
        try:
            with open(sys.argv[1], encoding="utf-8") as handle:
                lines = handle.readlines()
        except OSError as error:
            print(f"cannot read {sys.argv[1]}: {error}", file=sys.stderr)
            return 2
    else:
        lines = sys.stdin.readlines()

    candidates, errors = parse(lines)
    for error in errors:
        print(f"# {error}", file=sys.stderr)
    if errors:
        return 2

    ranked = sorted(candidates, key=lambda c: (-c.score, c.id))
    print("| # | Rule | Tier | F | E | S | Score |")
    print("|---:|---|---:|---:|---:|---:|---:|")
    for index, candidate in enumerate(ranked, 1):
        print(
            f"| {index} | {candidate.name} | {candidate.tier} | {candidate.frequency} | "
            f"{candidate.ease} | {candidate.severity} | {candidate.score} |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
