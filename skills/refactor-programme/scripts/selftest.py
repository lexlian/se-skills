#!/usr/bin/env python3
"""Deterministic self-tests for refactor_probe.py (no external tools)."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).with_name("refactor_probe.py")
PASSED = 0
FAILED = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  ok  {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name}: {detail}")


def run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def make_repo(root: Path) -> Path:
    repo = root / "repo"
    (repo / "packages" / "identity" / "src").mkdir(parents=True)
    (repo / "docs" / "refactor").mkdir(parents=True)
    (repo / "packages" / "identity" / "src" / "keys.ts").write_text(
        "export const key = 1\nconst second = 2\nconst third = 3\n",
        encoding="utf-8",
    )
    (repo / "docs" / "refactor" / "notes.md").write_text("# Notes\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=repo, check=True)
    return repo


def gate_cmd(code: int, output: str) -> str:
    return f"{shlex.quote(sys.executable)} -c {shlex.quote(f'print({output!r}); raise SystemExit({code})')}"


def test_baseline(repo: Path, root: Path) -> None:
    before = root / "before.json"
    after = root / "after.json"
    count = root / "count.txt"
    count.write_text("10 passed\n", encoding="utf-8")
    gate_script = root / "gate.py"
    gate_script.write_text(
        "import sys\n"
        "value = open(sys.argv[1]).read().strip()\n"
        "print(value)\n"
        "raise SystemExit(1 if value.startswith('FAIL') else 0)\n",
        encoding="utf-8",
    )
    print_count = f"{shlex.quote(sys.executable)} {shlex.quote(str(gate_script))} {shlex.quote(str(count))}"
    result = run([
        "baseline", "capture", "--repo", str(repo), "--out", str(before),
        "--label", "before", "--gate", f"test={print_count}",
        "--gate", f"build={gate_cmd(0, 'built')}", "--json",
    ])
    check("capture passing gates exits 0", result.returncode == 0, result.stderr)
    doc = json.loads(before.read_text())
    check("capture records kind/schema", doc["kind"] == "refactor-baseline" and doc["schema_version"] == 1)
    check("capture records git commit", bool(doc["git"]["commit"]))
    check("capture records gate outcome", doc["gates"][0]["exit_code"] == 0 and "10 passed" in doc["gates"][0]["stdout_tail"])
    check("capture records dirty tree", doc["git"]["dirty"] == [], str(doc["git"]["dirty"]))

    failed_out = root / "failed.json"
    result = run([
        "baseline", "capture", "--repo", str(repo), "--out", str(failed_out),
        "--gate", f"test={gate_cmd(7, 'bad')}",
    ])
    check("capture failing gate writes baseline and exits 1", result.returncode == 1 and failed_out.exists(), result.stderr)
    check("failing baseline records exit code", json.loads(failed_out.read_text())["gates"][0]["exit_code"] == 7)

    result = run(["baseline", "capture", "--repo", str(repo), "--out", str(before)])
    check("capture without gates is usage error 2", result.returncode == 2)
    result = run(["baseline", "capture", "--repo", str(repo), "--out", str(before), "--gate", "novalue"])
    check("malformed gate is usage error 2", result.returncode == 2)

    count.write_text("12 passed\n", encoding="utf-8")
    result = run([
        "baseline", "capture", "--repo", str(repo), "--out", str(after),
        "--gate", f"test={print_count}",
        "--gate", f"build={gate_cmd(0, 'built')}",
        "--gate", f"extra={gate_cmd(0, 'extra')}",
    ])
    check("after capture exits 0", result.returncode == 0, result.stderr)

    result = run(["baseline", "compare", str(before), str(after), "--json"])
    payload = json.loads(result.stdout)
    check("compare equivalent passes even when output counts change", result.returncode == 0 and payload["equivalent"], result.stderr)
    test_row = next(row for row in payload["gates"] if row["name"] == "test")
    check("compare reports output changed without failing", test_row["output_changed"] is True and test_row["status"] == "equivalent")
    check("compare reports added gates", payload["added"] == ["extra"])

    regressed = root / "regressed.json"
    count.write_text("FAIL 1\n", encoding="utf-8")
    run([
        "baseline", "capture", "--repo", str(repo), "--out", str(regressed),
        "--gate", f"test={print_count}",
        "--gate", f"build={gate_cmd(0, 'built')}",
    ])
    result = run(["baseline", "compare", str(before), str(regressed)])
    check("compare fails on regression", result.returncode == 1 and "regressed" in result.stdout)

    changed = root / "changed.json"
    run([
        "baseline", "capture", "--repo", str(repo), "--out", str(changed),
        "--gate", f"test={gate_cmd(0, '10 passed')}",
        "--gate", f"build={gate_cmd(0, 'other')}",
    ])
    result = run(["baseline", "compare", str(before), str(changed)])
    check("compare fails when gate command changes", result.returncode == 1 and "command-changed" in result.stdout, result.stdout + result.stderr)

    missing = root / "missing.json"
    run([
        "baseline", "capture", "--repo", str(repo), "--out", str(missing),
        "--gate", f"build={gate_cmd(0, 'built')}",
    ])
    result = run(["baseline", "compare", str(before), str(missing)])
    check("compare fails when gate missing", result.returncode == 1 and "missing" in result.stdout)

    result = run(["baseline", "compare", str(root / "nope.json"), str(after)])
    check("compare missing file is input error 2", result.returncode == 2)

    result = run(["baseline", "compare", str(failed_out), str(after)])
    check("compare rejects non-green baseline", result.returncode == 1 and "baseline-not-green" in result.stdout)


def test_evidence(repo: Path, root: Path) -> None:
    doc = repo / "docs" / "refactor" / "brief.md"
    doc.write_text(
        "# Findings\n\n"
        "Evidence: `packages/identity/src/keys.ts:1` and `identity/src/keys.ts:2-3`;\n"
        "also `keys.ts:1,3` (en dash range `packages/identity/src/keys.ts:1–2`).\n\n"
        "```markdown\n"
        "Not a real citation in a fence: missing/file.ts:999\n"
        "```\n\n"
        "Unresolved example: `packages/identity/src/nope.ts:4`\n",
        encoding="utf-8",
    )
    result = run(["evidence", "check", "--repo", str(repo), "--doc", str(doc), "--json"])
    payload = json.loads(result.stdout)
    check("evidence finds all real citations incl short and en-dash", payload["total"] == 5, str(payload["total"]))
    check("evidence reports stale missing file", result.returncode == 1 and payload["stale"] == 1, str(payload))
    stale = [entry for entry in payload["citations"] if entry.get("problem")]
    check("stale entry names missing file", stale[0]["raw_path"] == "packages/identity/src/nope.ts" and "not found" in stale[0]["problem"])

    valid_doc = repo / "docs" / "refactor" / "valid.md"
    valid_doc.write_text(
        "Evidence at `packages/identity/src/keys.ts:1-2`.\n",
        encoding="utf-8",
    )
    result = run(["evidence", "check", "--repo", str(repo), "--doc", str(valid_doc)])
    check("valid evidence check exits 0", result.returncode == 0 and "1/1 citations resolve" in result.stdout, result.stdout + result.stderr)

    snapshot = root / "evidence.json"
    result = run([
        "evidence", "snapshot", "--repo", str(repo), "--doc", str(valid_doc),
        "--out", str(snapshot), "--json",
    ])
    snap = json.loads(snapshot.read_text())
    citation = snap["citations"][0]
    check("evidence snapshot exits 0 and captures lines", result.returncode == 0 and citation["lines"] == [1, 2])
    check("evidence snapshot keeps verbatim text", citation["text"]["2"] == "const second = 2")
    check("evidence snapshot records hash", len(citation["sha256"]) == 64)

    out_of_range = repo / "docs" / "refactor" / "stale.md"
    out_of_range.write_text("`packages/identity/src/keys.ts:99`\n", encoding="utf-8")
    result = run(["evidence", "check", "--repo", str(repo), "--doc", str(out_of_range)])
    check("out-of-range line is stale and exits 1", result.returncode == 1 and "out of range" in (result.stdout + result.stderr), result.stdout + result.stderr)
    result = run(["evidence", "check", "--repo", str(repo), "--doc", str(root / "missing.md")])
    check("missing document is input error 2", result.returncode == 2)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="refactor-probe-selftest-") as tmp:
        root = Path(tmp)
        repo = make_repo(root)
        print("baseline capture/compare")
        test_baseline(repo, root)
        print("evidence check/snapshot")
        test_evidence(repo, root)
    print(f"\n{PASSED} checks passed, {FAILED} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
