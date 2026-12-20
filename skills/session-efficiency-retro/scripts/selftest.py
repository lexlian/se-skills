#!/usr/bin/env python3
"""Self-test and deterministic demo fixture generator for session_retro.py.

Usage:
  python3 scripts/selftest.py                 # run assertions against a tiny fixture
  python3 scripts/selftest.py --write-demo DIR # write demo store/export/previous/stage map
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_retro as sr  # noqa: E402


def _ms(iso: str) -> int:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def create_schema(con: sqlite3.Connection) -> None:
    con.executescript(
        """
        CREATE TABLE session_v2 (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            parent_id TEXT,
            directory TEXT,
            title TEXT,
            time_created INTEGER,
            time_updated INTEGER,
            time_busy INTEGER,
            time_idle INTEGER
        );
        CREATE TABLE session_message (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            type TEXT NOT NULL,
            time_created INTEGER,
            data TEXT NOT NULL
        );
        CREATE TABLE session_part (
            message_id TEXT NOT NULL,
            session_id TEXT NOT NULL,
            ordinal INTEGER NOT NULL,
            data TEXT NOT NULL
        );
        """
    )


def add_session(
    con: sqlite3.Connection,
    sid: str,
    project_id: str,
    *,
    title: str,
    created_ms: int,
    parent_id: Optional[str] = None,
    directory: str = "/repo",
    time_busy: int = 0,
) -> None:
    con.execute(
        "INSERT INTO session_v2 (id, project_id, parent_id, directory, title, time_created, time_updated, time_busy, time_idle) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (sid, project_id, parent_id, directory, title, created_ms, created_ms + 3_600_000, time_busy, 0),
    )


def add_user_message(con: sqlite3.Connection, mid: str, sid: str, created_ms: int) -> None:
    con.execute(
        "INSERT INTO session_message (id, session_id, type, time_created, data) VALUES (?, ?, 'user', ?, ?)",
        (mid, sid, created_ms, json.dumps({"time": {"created": created_ms}, "text": "demo task"})),
    )


def add_compaction(con: sqlite3.Connection, mid: str, sid: str, created_ms: int) -> None:
    con.execute(
        "INSERT INTO session_message (id, session_id, type, time_created, data) VALUES (?, ?, 'compaction', ?, ?)",
        (mid, sid, created_ms, json.dumps({"status": "completed", "reason": "auto", "summary": "compacted"})),
    )


def add_step(
    con: sqlite3.Connection,
    mid: str,
    sid: str,
    created_ms: int,
    completed_ms: int,
    tools: Sequence[Dict[str, Any]] = (),
) -> None:
    """Add one completed assistant step; tool specs default to existing in both stores."""
    inline_content: List[Dict[str, Any]] = []
    part_rows: List[Dict[str, Any]] = []
    for index, tool in enumerate(tools):
        name = tool.get("name", "?")
        status = tool.get("status", "completed")
        inp = tool.get("input") or {}
        err = tool.get("error")
        inline_state: Dict[str, Any] = {"status": status, "input": inp}
        if err:
            inline_state["error"] = err if isinstance(err, dict) else {"message": str(err)}
        if not tool.get("part_only"):
            inline_content.append(
                {
                    "type": "tool",
                    "id": f"call_{mid}_{index}",
                    "name": name,
                    "state": inline_state,
                }
            )
        if not tool.get("inline_only"):
            part_data: Dict[str, Any] = {
                "type": "tool",
                "id": f"call_{mid}_{index}",
                "name": name,
                "state": inline_state,
            }
            if tool.get("ran") is not None or tool.get("completed") is not None:
                part_data["time"] = {
                    "created": created_ms,
                    "ran": tool.get("ran"),
                    "completed": tool.get("completed"),
                }
            part_rows.append(part_data)
    data = {
        "agent": "build",
        "model": "demo/model",
        "time": {"created": created_ms, "completed": completed_ms},
        "content": inline_content,
    }
    con.execute(
        "INSERT INTO session_message (id, session_id, type, time_created, data) VALUES (?, ?, 'assistant', ?, ?)",
        (mid, sid, created_ms, json.dumps(data)),
    )
    for ordinal, part_data in enumerate(part_rows):
        con.execute(
            "INSERT INTO session_part (message_id, session_id, ordinal, data) VALUES (?, ?, ?, ?)",
            (mid, sid, ordinal, json.dumps(part_data)),
        )


def demo_stage_map() -> Dict[str, Any]:
    return {
        "by_id": {},
        "by_title": {},
        "rules": [
            {"title_prefix": "Comp ", "stage": "Design-code reconciliation"},
            {"title_prefix": "Product - ", "stage": "Product/UI"},
            {"title_prefix": "PR - ", "title_contains": "UI", "stage": "Product/UI"},
            {"title_prefix": "Refactor - ", "stage": "Refactoring"},
            {"title_prefix": "Release - ", "stage": "Release / infra / tooling"},
        ],
        "default": "Uncategorized",
    }


def build_demo_store(path: Path) -> None:
    """Write a realistic multi-project demo OpenCode v2 store."""
    if path.exists():
        path.unlink()
    con = sqlite3.connect(str(path))
    create_schema(con)
    project_root = path.parent / "demo-project"
    worktree = path.parent / "ui-worktree"
    root_dir = str(project_root)
    project = "proj_demo"

    # R1: Product/UI session with 2 subagents, repeated shell probe, question wait, skill, compaction.
    r1 = _ms("2026-12-01T09:00:00Z")
    add_session(con, "ses_demo_ui1", project, title="Product - Dashboard layout refresh", created_ms=r1, directory=root_dir, time_busy=9_999_999_999)
    add_session(con, "ses_demo_ui1_sub1", project, title="UI token audit subagent", created_ms=r1 + 600_000, parent_id="ses_demo_ui1", directory=str(worktree))
    add_session(con, "ses_demo_ui1_sub2", project, title="Screen manifest check subagent", created_ms=r1 + 700_000, parent_id="ses_demo_ui1", directory=root_dir)
    add_user_message(con, "m_demo_ui1_user", "ses_demo_ui1", r1 + 1_000)
    add_step(con, "m_demo_ui1_1", "ses_demo_ui1", r1 + 10_000, r1 + 30_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r1 + 11_000, "completed": r1 + 13_000},
        {"name": "read", "input": {"path": "AGENTS.md"}, "ran": r1 + 13_000, "completed": r1 + 14_500},
    ])
    add_compaction(con, "m_demo_ui1_compact", "ses_demo_ui1", r1 + 55_000)
    add_step(con, "m_demo_ui1_2", "ses_demo_ui1", r1 + 60_000, r1 + 75_000, [
        {"name": "skill", "input": {"id": "webapp-testing"}, "inline_only": True},
    ])
    add_step(con, "m_demo_ui1_3", "ses_demo_ui1", r1 + 120_000, r1 + 130_000, [
        {"name": "shell", "input": {"command": "node scripts/check-web-docs.mjs"}, "ran": r1 + 120_500, "completed": r1 + 125_500},
    ])
    add_step(con, "m_demo_ui1_4", "ses_demo_ui1", r1 + 200_000, r1 + 212_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r1 + 201_000, "completed": r1 + 203_000},
        {"name": "grep", "input": {"pattern": "SCREENS"}},
        {"name": "read", "input": {"path": "packages/web/src/screens.ts"}},
    ])
    add_step(con, "m_demo_ui1_sub1_1", "ses_demo_ui1_sub1", r1 + 700_000, r1 + 708_000, [
        {"name": "question", "input": {"questions": [{"question": "Which screens?"}, {"question": "Which theme?"}]},
         "ran": r1 + 701_000, "completed": r1 + 881_000},
    ])
    add_step(con, "m_demo_ui1_sub1_2", "ses_demo_ui1_sub1", r1 + 900_000, r1 + 907_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r1 + 900_500, "completed": r1 + 902_000},
    ])
    add_step(con, "m_demo_ui1_sub2_1", "ses_demo_ui1_sub2", r1 + 950_000, r1 + 956_000, [
        {"name": "read", "input": {"path": "docs/web-sync-tool.md"}},
    ])

    # R2: Design-code reconciliation, matched by the title-prefix rule.
    r2 = _ms("2026-12-02T09:00:00Z")
    add_session(con, "ses_demo_recon", project, title="Comp 01 - Cache design reconciliation", created_ms=r2, directory=root_dir)
    add_session(con, "ses_demo_recon_sub", project, title="Cache claim inventory subagent", created_ms=r2 + 300_000, parent_id="ses_demo_recon", directory=root_dir)
    add_step(con, "m_demo_recon_1", "ses_demo_recon", r2 + 10_000, r2 + 20_000, [
        {"name": "read", "input": {"path": "docs/design/cache.md"}},
        {"name": "grep", "input": {"pattern": "cache"}},
    ])
    add_step(con, "m_demo_recon_2", "ses_demo_recon", r2 + 30_000, r2 + 38_000, [
        {"name": "shell", "input": {"command": "sed -n '1,120p' docs/design/cache.md"}, "ran": r2 + 30_500, "completed": r2 + 31_500},
    ])
    add_step(con, "m_demo_recon_sub_1", "ses_demo_recon_sub", r2 + 400_000, r2 + 405_000, [
        {"name": "read", "input": {"path": "packages/cache/src/index.ts"}},
    ])

    # R3: Refactoring, added after the previous snapshot window.
    r3 = _ms("2026-12-06T09:00:00Z")
    add_session(con, "ses_demo_refactor", project, title="Refactor - Billing helper cleanup", created_ms=r3, directory=root_dir)
    add_session(con, "ses_demo_refactor_sub1", project, title="Billing symbol map subagent", created_ms=r3 + 300_000, parent_id="ses_demo_refactor", directory=root_dir)
    add_session(con, "ses_demo_refactor_sub2", project, title="Billing test runner subagent", created_ms=r3 + 400_000, parent_id="ses_demo_refactor", directory=root_dir)
    add_compaction(con, "m_demo_refactor_compact", "ses_demo_refactor", r3 + 90_000)
    add_step(con, "m_demo_refactor_1", "ses_demo_refactor", r3 + 10_000, r3 + 30_000, [
        {"name": "shell", "input": {"command": "rg -n billing packages"}, "ran": r3 + 11_000, "completed": r3 + 15_000},
        {"name": "read", "input": {"path": "packages/billing/src/index.ts"}},
    ])
    add_step(con, "m_demo_refactor_2", "ses_demo_refactor", r3 + 40_000, r3 + 55_000, [
        {"name": "skill", "input": {"id": "refactor-programme"}},
    ])
    add_step(con, "m_demo_refactor_3", "ses_demo_refactor", r3 + 60_000, r3 + 72_000, [
        {"name": "shell", "input": {"command": "git diff --stat"}, "ran": r3 + 60_500, "completed": r3 + 61_500},
    ])
    add_step(con, "m_demo_refactor_sub1_1", "ses_demo_refactor_sub1", r3 + 500_000, r3 + 510_000, [
        {"name": "question", "input": {"questions": [{"question": "Delete adapters?"}]},
         "ran": r3 + 501_000, "completed": r3 + 591_000},
    ])
    add_step(con, "m_demo_refactor_sub1_2", "ses_demo_refactor_sub1", r3 + 600_000, r3 + 608_000, [
        {"name": "shell", "input": {"command": "git diff --stat"}, "ran": r3 + 600_500, "completed": r3 + 601_500},
    ])
    add_step(con, "m_demo_refactor_sub2_1", "ses_demo_refactor_sub2", r3 + 700_000, r3 + 707_000, [
        {"name": "edit", "input": {"path": "packages/billing/src/index.ts"}},
        {"name": "shell", "input": {"command": "bun run test:unit"}, "ran": r3 + 701_000, "completed": r3 + 723_000},
    ])

    # R4: second Product/UI root.
    r4 = _ms("2026-12-08T09:00:00Z")
    add_session(con, "ses_demo_ui2", project, title="PR - Web UI follow-up", created_ms=r4, directory=root_dir)
    add_session(con, "ses_demo_ui2_sub1", project, title="Contrast probe subagent", created_ms=r4 + 200_000, parent_id="ses_demo_ui2", directory=root_dir)
    add_session(con, "ses_demo_ui2_sub2", project, title="Web layout verifier subagent", created_ms=r4 + 300_000, parent_id="ses_demo_ui2", directory=root_dir)
    add_step(con, "m_demo_ui2_1", "ses_demo_ui2", r4 + 10_000, r4 + 28_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r4 + 11_000, "completed": r4 + 13_000},
        {"name": "read", "input": {"path": "packages/web/src/App.tsx"}},
    ])
    add_step(con, "m_demo_ui2_2", "ses_demo_ui2", r4 + 40_000, r4 + 52_000, [
        {"name": "shell", "input": {"command": "node scripts/check-web-docs.mjs"}, "ran": r4 + 40_500, "completed": r4 + 44_500},
    ])
    add_step(con, "m_demo_ui2_sub1_1", "ses_demo_ui2_sub1", r4 + 400_000, r4 + 408_000, [
        {"name": "question", "input": {"questions": [{"question": "Keep dark theme?"}]},
         "ran": r4 + 401_000, "completed": r4 + 521_000},
    ])
    add_step(con, "m_demo_ui2_sub2_1", "ses_demo_ui2_sub2", r4 + 500_000, r4 + 508_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r4 + 500_500, "completed": r4 + 502_500},
    ])
    add_step(con, "m_demo_ui2_3", "ses_demo_ui2", r4 + 600_000, r4 + 609_000, [
        {"name": "read", "input": {"path": "docs/web-sync-tool.md"}},
    ])

    # R5: release audit with a hallucinated tool-name error.
    r5 = _ms("2026-12-11T09:00:00Z")
    add_session(con, "ses_demo_release", project, title="Release - Packaging audit", created_ms=r5, directory=root_dir)
    add_session(con, "ses_demo_release_sub", project, title="Bundle exposure subagent", created_ms=r5 + 300_000, parent_id="ses_demo_release", directory=root_dir)
    add_step(con, "m_demo_release_1", "ses_demo_release", r5 + 10_000, r5 + 22_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r5 + 11_000, "completed": r5 + 13_000},
        {"name": "shell", "input": {"command": "bun run build"}, "ran": r5 + 13_000, "completed": r5 + 38_000},
    ])
    add_step(con, "m_demo_release_2", "ses_demo_release", r5 + 40_000, r5 + 50_000, [
        {"name": "cat", "input": {"path": "docs/README.md"}, "status": "error", "error": {"type": "tool.execution", "message": "No tool named cat is currently available"}},
    ])
    add_step(con, "m_demo_release_3", "ses_demo_release", r5 + 60_000, r5 + 69_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r5 + 60_500, "completed": r5 + 62_500},
    ])
    add_step(con, "m_demo_release_sub_1", "ses_demo_release_sub", r5 + 400_000, r5 + 407_000, [
        {"name": "shell", "input": {"command": "git status --short"}, "ran": r5 + 400_500, "completed": r5 + 402_500},
    ])

    # Active session and its child: must be excluded explicitly by the caller.
    active = _ms("2026-12-13T09:00:00Z")
    add_session(con, "ses_active", project, title="Active retro session", created_ms=active, directory=root_dir)
    add_session(con, "ses_active_sub", project, title="Active retro subagent", created_ms=active + 60_000, parent_id="ses_active", directory=root_dir)
    add_step(con, "m_active_1", "ses_active", active + 1_000, active + 401_000, [
        {"name": "shell", "input": {"command": "git status --short"}},
        {"name": "read", "input": {"path": "AGENTS.md"}},
        {"name": "read", "input": {"path": "README.md"}},
    ])
    add_step(con, "m_active_sub_1", "ses_active_sub", active + 60_000, active + 360_000, [
        {"name": "grep", "input": {"pattern": "retro"}},
    ])

    # Title-excluded noise root.
    noise = _ms("2026-12-04T09:00:00Z")
    add_session(con, "ses_noise", project, title="Noise test session", created_ms=noise, directory=root_dir)
    add_step(con, "m_noise_1", "ses_noise", noise + 1_000, noise + 60_000, [{"name": "read"}])

    # Another project, even with the same directory: project_id filter must win.
    other = _ms("2026-12-07T09:00:00Z")
    add_session(con, "ses_other", "proj_other", title="Product - Other project", created_ms=other, directory=root_dir)
    add_step(con, "m_other_1", "ses_other", other + 1_000, other + 500_000, [
        {"name": "shell", "input": {"command": "git status --short"}},
        {"name": "read"},
        {"name": "read"},
    ])
    con.commit()
    con.close()


def build_export_from_store(db_path: Path, stage_map: Dict[str, Any], out_path: Path) -> None:
    args = argparse.Namespace(
        db=str(db_path),
        project_id="proj_demo",
        exclude_session=["ses_active"],
        exclude_title=["Noise test session"],
        since=None,
        until=None,
    )
    export = sr.load_opencode_export(args)
    payload = {
        "schema_version": export["schema_version"],
        "source": {
            "adapter": "export",
            "store": "demo-export.json",
            "project_id": "proj_demo",
            "generated_at": "2026-12-13T00:00:00Z",
        },
        "scope": export["scope"],
        "sessions": export["sessions"],
        "messages": export["messages"],
        "user_messages": export["user_messages"],
        "compactions": export["compactions"],
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_demo_bundle(directory: Path) -> Dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    db_path = directory / "demo-opencode.db"
    stage_path = directory / "stage-map.json"
    prev_path = directory / "previous.json"
    export_path = directory / "demo-export.json"
    build_demo_store(db_path)
    stage_map = demo_stage_map()
    stage_path.write_text(json.dumps(stage_map, indent=2) + "\n", encoding="utf-8")
    build_export_from_store(db_path, stage_map, export_path)
    # Previous snapshot: only roots created before 2026-12-04.
    prev_args = argparse.Namespace(
        db=str(db_path),
        project_id="proj_demo",
        exclude_session=["ses_active"],
        exclude_title=["Noise test session"],
        since=None,
        until="2026-12-04",
    )
    prev_export = sr.load_opencode_export(prev_args)
    prev_snapshot = sr.analyze_export(prev_export, stage_map, top_n=10)
    prev_path.write_text(json.dumps(prev_snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"db": db_path, "stage_map": stage_path, "previous": prev_path, "export": export_path}


def run_tests() -> int:
    passed = 0

    def check(condition: bool, label: str) -> None:
        nonlocal passed
        if not condition:
            raise AssertionError(f"FAIL: {label}")
        passed += 1
        print(f"ok {passed:02d} - {label}")

    with tempfile.TemporaryDirectory(prefix="session-retro-selftest-") as tmp:
        tmp_path = Path(tmp)
        files = build_demo_bundle(tmp_path)
        stage_map = sr.load_stage_map(str(files["stage_map"]))
        args = argparse.Namespace(
            db=str(files["db"]),
            project_id="proj_demo",
            exclude_session=["ses_active"],
            exclude_title=["Noise test session"],
            since=None,
            until=None,
        )
        export = sr.load_opencode_export(args)
        snapshot = sr.analyze_export(export, stage_map, top_n=10)
        m = snapshot["metrics"]

        check(m["roots"] == 5 and m["subagents"] == 8 and m["sessions"] == 13, "project filter + exclusions give 5 roots / 8 subagents")
        check(snapshot["scope"]["excluded_sessions_count"] == 3, "excluding active root and title excludes descendants too")
        check(m["steps"] == 25 and m["tool_calls"] == 33, "completed steps and union tool counts match fixture")
        check(m["model_ms"] == 266_000, "model time is completed - created and ignores huge time_busy")
        check(abs(m["tools_per_step"] - 1.32) < 1e-9, "tools per step")
        check(abs(m["single_tool_share_pct"] - 72.0) < 1e-9, "single-tool step share")
        check(m["question_calls"] == 3 and m["timed_question_calls"] == 3, "question calls and timed rows")
        check(abs(m["question_total_seconds"] - 390.0) < 1e-9, "question wait sums timed tool duration")
        check(abs(m["question_mean_seconds"] - 130.0) < 1e-9 and abs(m["question_p50_seconds"] - 120.0) < 1e-9, "question mean and p50")
        check(m["compactions"] == 2 and abs(m["compactions_per_100_steps"] - 8.0) < 1e-9, "compaction signals")
        check(m["explicit_skill_calls"] == 2 and m["skill_roots"] == 2, "inline-only skill call is counted")
        check(m["tool_errors"] == 1 and abs(m["tool_error_rate_pct"] - 3.03) < 0.011, "tool error signal")
        check(m["shell_calls"] == 16 and m["repeated_shell_calls"] == 12 and abs(m["repeated_shell_share_pct"] - 75.0) < 0.1, "repeated exact shell command signal")
        check(m["low_step_subagents_lt20"] == 8, "low-step subagent count")
        check(snapshot["batching"]["histogram"] == [
            {"tools": 1, "steps": 18, "share_pct": 72.0},
            {"tools": 2, "steps": 6, "share_pct": 24.0},
            {"tools": 3, "steps": 1, "share_pct": 4.0},
        ], "tools-per-step histogram")
        check(all(t["calls"] for t in snapshot["tools"]) and snapshot["tools"][0]["name"] == "shell", "top tool mix")
        stages = {s["stage"]: s for s in snapshot["stages"]}
        check(stages["Product/UI"]["roots"] == 2 and stages["Product/UI"]["steps"] == 12, "stage map rules assign roots and subagents")
        check(stages["Refactoring"]["roots"] == 1 and stages["Design-code reconciliation"]["steps"] == 3, "multiple stage rules apply")
        check(snapshot["unmapped_titles"] == [], "no unmapped titles in demo stage map")
        edits = snapshot["harness_edits"]
        ids = [e["id"] for e in edits]
        check(ids[0] == "batching" and "repeated-shell" in ids[:3] and "question-blocking" in ids[:4], "ranked harness edits favour batching, repeated shell and question blocking")
        check({"compaction-churn", "tool-errors"} <= set(ids), "compaction and error rules trigger")
        check(all(e["proof_metric"] and e["target"] and e["validation"] for e in edits), "every harness edit has a proof metric, target and validation")

        # Normalized export path must produce identical metrics.
        export_snapshot = sr.analyze_export(sr.load_normalized_export(files["export"]), stage_map, top_n=10)
        for key in ("roots", "subagents", "sessions", "steps", "tool_calls", "tools_per_step", "single_tool_share_pct", "model_ms", "question_calls", "question_total_seconds", "compactions", "explicit_skill_calls", "tool_errors", "shell_calls", "repeated_shell_calls"):
            check(export_snapshot["metrics"][key] == snapshot["metrics"][key], f"normalized export keeps metric {key}")

        # Previous snapshot comparison.
        previous = json.loads(files["previous"].read_text(encoding="utf-8"))
        comparison = sr.compare_snapshots(previous, snapshot)
        check(previous["metrics"]["roots"] == 2 and previous["metrics"]["steps"] == 10, "previous snapshot window has two earlier roots")
        check(comparison["new_roots"]["count"] == 3, "comparison identifies three new roots")
        step_delta = next(r["delta"] for r in comparison["metrics"] if r["metric"] == "steps")
        check(step_delta == 15, "comparison computes step delta")

        # Stage-map default + unmapped title detection.
        mini_export = {
            "schema_version": 1,
            "source": {"adapter": "export", "store": "mini"},
            "scope": {},
            "sessions": [{"id": "s1", "parent_id": None, "title": "Unmapped", "created_ms": 1, "updated_ms": 2}],
            "messages": [{"id": "m1", "session_id": "s1", "created_ms": 1, "completed_ms": 2, "tools": []}],
            "user_messages": [],
            "compactions": [],
        }
        mini = sr.analyze_export(mini_export, {"by_title": {}, "rules": [], "default": "Uncategorized"}, 5)
        check(mini["stages"][0]["stage"] == "Uncategorized" and mini["unmapped_titles"] == ["Unmapped"], "unmapped root titles are surfaced")

        # CLI integration: list projects, write snapshot/report, diff compare.
        list_out = io.StringIO()
        with contextlib.redirect_stdout(list_out):
            raise_code = sr.main(["--list-projects", "--db", str(files["db"])])
        check(raise_code == 0 and "proj_demo" in list_out.getvalue() and "proj_other" in list_out.getvalue(), "--list-projects lists both projects")
        out_snap = tmp_path / "out" / "snapshot.json"
        out_report = tmp_path / "out" / "report.md"
        cli_out = io.StringIO()
        with contextlib.redirect_stdout(cli_out):
            code = sr.main([
                "--db", str(files["db"]),
                "--project-id", "proj_demo",
                "--exclude-session", "ses_active",
                "--exclude-title", "Noise test session",
                "--stage-map", str(files["stage_map"]),
                "--compare", str(files["previous"]),
                "--out", str(out_snap),
                "--report", str(out_report),
                "--suggestions", "5",
            ])
        written = json.loads(out_snap.read_text(encoding="utf-8"))
        report_text = out_report.read_text(encoding="utf-8")
        check(code == 0 and written["metrics"]["steps"] == 25, "CLI writes snapshot JSON")
        check("Comparison" not in report_text and "Compared with snapshot" in report_text, "report renders previous snapshot delta")
        check("## Ranked harness edit candidates" in report_text and "## Reproduction" in report_text, "report has candidates and reproduction")
        check(len(written["harness_edits"]) == 5 and written["harness_edits"][0]["rank"] == 1, "CLI respects --suggestions cap")
        check("time_busy" in report_text or "`time_busy`" in report_text, "report states non-effort columns are ignored")

    print(f"\n{passed} checks passed")
    return 0


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-demo", metavar="DIR", help="write deterministic demo fixture bundle and exit")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if args.write_demo:
        out = Path(args.write_demo).expanduser()
        paths = build_demo_bundle(out)
        print(json.dumps({k: str(v) for k, v in paths.items()}, indent=2))
        return 0
    return run_tests()


if __name__ == "__main__":
    raise SystemExit(main())
