#!/usr/bin/env python3
"""Capture and compare refactor baselines, and validate file:line evidence.

A refactor claims behaviour did not move. This helper makes two repetitive
parts of that claim repeatable without becoming a test runner:

  baseline capture   run the named gates once and record their exact outcomes
                     (commit, dirty files, exit code, output hashes and tails)
  baseline compare   compare two captures and fail if a previously passing gate
                     regressed, disappeared, or changed command
  evidence check     find every file:line citation in a findings Markdown doc
                     and verify the file and line range still exist
  evidence snapshot  write the cited lines verbatim for a review/audit snapshot

It never edits repository source and never judges prose. Commands in
`baseline capture` are executed with the system shell because gates are
normally pipelines (`pnpm test` or `bun run verify:all`).

Usage:
  python3 refactor_probe.py baseline capture --repo . --out /tmp/before.json \\
      --gate build="pnpm run build" --gate tests="pnpm test"
  python3 refactor_probe.py baseline compare /tmp/before.json /tmp/after.json
  python3 refactor_probe.py evidence check --repo . --doc docs/refactor/doc.md
  python3 refactor_probe.py evidence snapshot --repo . --doc docs/refactor/doc.md \\
      --out /tmp/evidence.json

Exit codes: 0 success/equivalent/valid, 1 failure/regression/stale evidence,
2 usage or input error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA_VERSION = 1
BASELINE_KIND = "refactor-baseline"
EVIDENCE_KIND = "refactor-evidence"
TAIL_LINES = 20
SKIP_DIRS = {
    ".git",
    ".codegraph",
    ".beads",
    ".supercov",
    "coverage",
    "data",
    "dist",
    "lib",
    "node_modules",
    "vendor",
}
CITATION_RE = re.compile(
    r"(?P<path>(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.(?:ts|tsx|js|mjs|cjs|json|md|yaml|yml|toml|py|sh|go|rs|css|html|txt|cfg|ini))"
    r":(?P<lines>\d+(?:[-–]\d+)?(?:,\d+(?:[-–]\d+)?)*)"
)


class InputError(Exception):
    """Malformed CLI input or unreadable file."""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def run_git(repo: Path, args: Sequence[str]) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repo,
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return decode(result.stdout).strip()


def git_facts(repo: Path) -> Dict[str, Any]:
    commit = run_git(repo, ["rev-parse", "HEAD"])
    branch = run_git(repo, ["branch", "--show-current"])
    status = run_git(repo, ["status", "--porcelain=v1"])
    dirty: List[str] = []
    if status:
        for line in status.splitlines():
            if len(line) >= 4:
                dirty.append(line[3:])
    return {"commit": commit, "branch": branch or None, "dirty": dirty}


def parse_gate(text: str) -> Tuple[str, str]:
    if "=" not in text:
        raise InputError(f"--gate must be NAME=COMMAND, got: {text}")
    name, command = text.split("=", 1)
    name = name.strip()
    command = command.strip()
    if not name or not command:
        raise InputError(f"--gate needs a non-empty name and command: {text}")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", name):
        raise InputError(f"gate name must be letters, digits, _, ., : or -: {name}")
    return name, command


def parse_gates(values: Optional[Sequence[str]]) -> List[Tuple[str, str]]:
    gates: List[Tuple[str, str]] = []
    seen = set()
    for value in values or []:
        name, command = parse_gate(value)
        if name in seen:
            raise InputError(f"duplicate gate name: {name}")
        seen.add(name)
        gates.append((name, command))
    if not gates:
        raise InputError("at least one --gate NAME=COMMAND is required")
    return gates


def resolve_repo(value: str) -> Path:
    repo = Path(value).expanduser().resolve()
    if not repo.is_dir():
        raise InputError(f"repository directory not found: {value}")
    return repo


def capture_gate(repo: Path, name: str, command: str) -> Dict[str, Any]:
    started = datetime.now(timezone.utc)
    try:
        result = subprocess.run(
            command,
            cwd=repo,
            shell=True,
            capture_output=True,
            check=False,
        )
        exit_code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except OSError as exc:
        exit_code = 127
        stdout = b""
        stderr = str(exc).encode("utf-8", errors="replace")
    duration = (datetime.now(timezone.utc) - started).total_seconds()
    stdout_lines = decode(stdout).splitlines()
    stderr_lines = decode(stderr).splitlines()
    return {
        "name": name,
        "command": command,
        "exit_code": exit_code,
        "duration_s": round(duration, 3),
        "stdout_sha256": sha256_bytes(stdout),
        "stderr_sha256": sha256_bytes(stderr),
        "stdout_lines": len(stdout_lines),
        "stderr_lines": len(stderr_lines),
        "stdout_tail": stdout_lines[-TAIL_LINES:],
        "stderr_tail": stderr_lines[-TAIL_LINES:],
    }


def cmd_baseline_capture(args: argparse.Namespace) -> int:
    repo = resolve_repo(args.repo)
    gates = parse_gates(args.gate)
    results = [capture_gate(repo, name, command) for name, command in gates]
    document = {
        "schema_version": SCHEMA_VERSION,
        "kind": BASELINE_KIND,
        "captured_at": utc_now(),
        "label": args.label,
        "repo": str(repo),
        "git": git_facts(repo),
        "gates": results,
    }
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    failed = [gate for gate in results if gate["exit_code"] != 0]
    if args.json:
        print(json.dumps({"out": str(out), "gates": [
            {"name": gate["name"], "exit_code": gate["exit_code"], "duration_s": gate["duration_s"]}
            for gate in results
        ], "ok": not failed}, indent=2))
    else:
        for gate in results:
            status = "PASS" if gate["exit_code"] == 0 else f"FAIL({gate['exit_code']})"
            print(f"  {gate['name']}: {status} in {gate['duration_s']}s")
        print(f"wrote baseline: {out}")
        if failed:
            print("ERROR: baseline is not green; fix or isolate the failing gate before refactoring.", file=sys.stderr)
    return 0 if not failed else 1


def load_baseline(path: str) -> Dict[str, Any]:
    target = Path(path).expanduser()
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise InputError(f"baseline not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(document, dict) or document.get("kind") != BASELINE_KIND:
        raise InputError(f"{path} is not a {BASELINE_KIND} document")
    if document.get("schema_version") != SCHEMA_VERSION:
        raise InputError(f"{path}: unsupported schema_version {document.get('schema_version')!r}")
    gates = document.get("gates")
    if not isinstance(gates, list) or not gates:
        raise InputError(f"{path}: gates must be a non-empty list")
    for index, gate in enumerate(gates):
        if not isinstance(gate, dict) or not isinstance(gate.get("name"), str):
            raise InputError(f"{path}: gates[{index}] is malformed")
        if not isinstance(gate.get("exit_code"), int):
            raise InputError(f"{path}: gates[{index}].exit_code must be an integer")
    return document


def cmd_baseline_compare(args: argparse.Namespace) -> int:
    before = load_baseline(args.before)
    after = load_baseline(args.after)
    before_by_name = {gate["name"]: gate for gate in before["gates"]}
    after_by_name = {gate["name"]: gate for gate in after["gates"]}
    rows: List[Dict[str, Any]] = []
    failures: List[str] = []

    for name, old in before_by_name.items():
        new = after_by_name.get(name)
        if new is None:
            failures.append(f"{name}: gate missing from after baseline")
            rows.append({
                "name": name,
                "before_exit": old["exit_code"],
                "after_exit": None,
                "status": "missing",
                "output_changed": False,
                "command_changed": False,
            })
            continue
        command_changed = old.get("command") != new.get("command")
        output_changed = (
            old.get("stdout_sha256") != new.get("stdout_sha256")
            or old.get("stderr_sha256") != new.get("stderr_sha256")
        )
        if old["exit_code"] != 0:
            status = "baseline-not-green"
            failures.append(f"{name}: before baseline exited {old['exit_code']} (baseline must be green)")
        elif new["exit_code"] != 0:
            status = "regressed"
            failures.append(f"{name}: passed before, now exits {new['exit_code']}")
        elif command_changed:
            status = "command-changed"
            failures.append(f"{name}: command changed between captures")
        else:
            status = "equivalent"
        rows.append({
            "name": name,
            "before_exit": old["exit_code"],
            "after_exit": new["exit_code"],
            "status": status,
            "output_changed": bool(output_changed),
            "command_changed": bool(command_changed),
        })

    added = [name for name in after_by_name if name not in before_by_name]
    for name in added:
        gate = after_by_name[name]
        rows.append({
            "name": name,
            "before_exit": None,
            "after_exit": gate["exit_code"],
            "status": "added",
            "output_changed": True,
            "command_changed": True,
        })

    payload = {
        "schema_version": SCHEMA_VERSION,
        "equivalent": not failures,
        "gates": rows,
        "added": added,
        "failures": failures,
        "git": {
            "before": before.get("git"),
            "after": after.get("git"),
        },
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for row in rows:
            after_text = "—" if row["after_exit"] is None else str(row["after_exit"])
            changed = " (output changed)" if row["output_changed"] and row["status"] == "equivalent" else ""
            print(f"  {row['name']}: before={row['before_exit']} after={after_text} {row['status']}{changed}")
        if added:
            print(f"added gates: {', '.join(added)}")
        if failures:
            print("ERROR: baseline comparison failed:", file=sys.stderr)
            for failure in failures:
                print(f"  - {failure}", file=sys.stderr)
        else:
            print("✓ baseline equivalent: every pre-existing gate still passes with the same command.")
    return 0 if not failures else 1


def walk_repo(repo: Path) -> List[str]:
    files: List[str] = []
    for path in repo.rglob("*"):
        try:
            rel = path.relative_to(repo)
        except ValueError:
            continue
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if path.is_file() and not path.is_symlink():
            files.append(rel.as_posix())
    return files


def resolve_citation_path(repo: Path, raw_path: str, all_files: Sequence[str]) -> Tuple[Optional[str], Optional[str]]:
    normalized = raw_path
    while normalized.startswith("./"):
        normalized = normalized[2:]
    candidates = [normalized, f"packages/{normalized}", f"docs/{normalized}"]
    for candidate in candidates:
        if (repo / candidate).is_file():
            return candidate, None
    suffix = "/" + normalized
    matches = [file for file in all_files if file.endswith(suffix)]
    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        return None, f"ambiguous path matches {len(matches)} files"
    return None, "file not found"


def parse_line_spec(spec: str) -> List[int]:
    lines: List[int] = []
    for piece in spec.split(","):
        piece = piece.strip()
        if not piece:
            continue
        if any(sep in piece for sep in ("-", "–", "—")):
            bounds = re.split(r"[-–—]", piece)
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise InputError(f"malformed line range: {piece}")
            start, end = int(bounds[0]), int(bounds[1])
            if start <= 0 or end < start:
                raise InputError(f"malformed line range: {piece}")
            lines.extend(range(start, end + 1))
        elif piece.isdigit():
            number = int(piece)
            if number <= 0:
                raise InputError(f"line numbers are 1-based: {piece}")
            lines.append(number)
        else:
            raise InputError(f"malformed line selector: {piece}")
    return lines


def extract_citations(repo: Path, doc: Path) -> List[Dict[str, Any]]:
    try:
        raw_doc = Path(doc).expanduser()
        text = raw_doc.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise InputError(f"document not found: {doc}") from exc
    except OSError as exc:
        raise InputError(f"cannot read document {doc}: {exc}") from exc

    all_files = walk_repo(repo)
    citations: List[Dict[str, Any]] = []
    in_fence = False
    for line_no, source_line in enumerate(text.splitlines(), start=1):
        stripped = source_line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in CITATION_RE.finditer(source_line):
            raw_path = match.group("path")
            spec = match.group("lines")
            try:
                numbers = parse_line_spec(spec)
            except InputError as exc:
                citations.append({
                    "citation": match.group(0),
                    "doc_line": line_no,
                    "raw_path": raw_path,
                    "path": None,
                    "lines": [],
                    "problem": str(exc),
                })
                continue
            resolved, problem = resolve_citation_path(repo, raw_path, all_files)
            entry: Dict[str, Any] = {
                "citation": match.group(0),
                "doc_line": line_no,
                "raw_path": raw_path,
                "path": resolved,
                "lines": numbers,
                "problem": problem,
            }
            if resolved is not None:
                content = (repo / resolved).read_text(encoding="utf-8", errors="replace").splitlines()
                out_of_range = [number for number in numbers if number < 1 or number > len(content)]
                if out_of_range:
                    entry["problem"] = (
                        f"line {out_of_range[0]} out of range "
                        f"({resolved} has {len(content)} lines)"
                    )
                else:
                    entry["text"] = {str(number): content[number - 1] for number in numbers}
                    entry["sha256"] = sha256_bytes(
                        "\n".join(content[number - 1] for number in numbers).encode("utf-8")
                    )
            citations.append(entry)
    return citations


def evidence_payload(repo: Path, doc: str) -> Dict[str, Any]:
    citations = extract_citations(repo, Path(doc))
    stale = [entry for entry in citations if entry.get("problem")]
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": EVIDENCE_KIND,
        "generated_at": utc_now(),
        "doc": doc,
        "citations": citations,
        "total": len(citations),
        "valid": len(citations) - len(stale),
        "stale": len(stale),
    }


def cmd_evidence_check(args: argparse.Namespace) -> int:
    repo = resolve_repo(args.repo)
    payload = evidence_payload(repo, args.doc)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if payload["total"] == 0:
            print(f"no file:line citations found in {args.doc}")
        for entry in payload["citations"]:
            if entry.get("problem"):
                print(f"  ✗ {entry['citation']} (doc line {entry['doc_line']}): {entry['problem']}")
        if payload["stale"] == 0:
            print(f"✓ {payload['valid']}/{payload['total']} citations resolve: {args.doc}")
        else:
            print(f"✗ {payload['stale']}/{payload['total']} citations are stale or malformed: {args.doc}", file=sys.stderr)
    return 0 if payload["stale"] == 0 else 1


def cmd_evidence_snapshot(args: argparse.Namespace) -> int:
    repo = resolve_repo(args.repo)
    payload = evidence_payload(repo, args.doc)
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps({"out": str(out), "total": payload["total"], "valid": payload["valid"], "stale": payload["stale"]}, indent=2))
    else:
        print(f"wrote evidence snapshot: {out} ({payload['valid']}/{payload['total']} valid)")
    return 0 if payload["stale"] == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    baseline = sub.add_parser("baseline", help="capture or compare baseline gates")
    baseline_sub = baseline.add_subparsers(dest="baseline_command", required=True)

    capture = baseline_sub.add_parser("capture", help="run gates and write a baseline JSON")
    capture.add_argument("--repo", required=True)
    capture.add_argument("--out", required=True)
    capture.add_argument("--gate", action="append", required=True, metavar="NAME=COMMAND")
    capture.add_argument("--label", default=None)
    capture.add_argument("--json", action="store_true")
    capture.set_defaults(func=cmd_baseline_capture)

    compare = baseline_sub.add_parser("compare", help="compare before/after baseline JSON")
    compare.add_argument("before")
    compare.add_argument("after")
    compare.add_argument("--json", action="store_true")
    compare.set_defaults(func=cmd_baseline_compare)

    evidence = sub.add_parser("evidence", help="validate or snapshot file:line citations")
    evidence_sub = evidence.add_subparsers(dest="evidence_command", required=True)

    check = evidence_sub.add_parser("check", help="validate citations in a findings document")
    check.add_argument("--repo", required=True)
    check.add_argument("--doc", required=True)
    check.add_argument("--json", action="store_true")
    check.set_defaults(func=cmd_evidence_check)

    snapshot = evidence_sub.add_parser("snapshot", help="write cited lines verbatim to JSON")
    snapshot.add_argument("--repo", required=True)
    snapshot.add_argument("--doc", required=True)
    snapshot.add_argument("--out", required=True)
    snapshot.add_argument("--json", action="store_true")
    snapshot.set_defaults(func=cmd_evidence_snapshot)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
