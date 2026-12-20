#!/usr/bin/env python3
"""Evidence-based efficiency retrospective for coding-agent sessions.

Built-in adapters:
  * opencode  read-only reader for the OpenCode v2 SQLite store
  * export    a normalized schema_version=1 JSON export from any harness

Only the Python standard library is required. The analyzer is a report, never
a gate: it measures and proposes candidate harness edits, then leaves editing
AGENTS.md or adding scripts to the agent/owner.

Metric semantics for the OpenCode adapter:
  * select by project_id, never directory (worktrees live elsewhere);
  * use only session_v2, session_message and session_part;
  * completed assistant steps only: model time = completed - created;
  * tools per message = max(inline content[] tools, session_part tools), never
    the sum (the same call is normally stored in both places);
  * never read time_busy / time_idle / time_suspended;
  * tool timing comes from session_part rows' time.ran -> time.completed.

See references/adapter-contract.md for the portable export schema and
references/metrics-and-signals.md for how to read the numbers.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCHEMA_VERSION = 1
DEFAULT_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"
SHELL_TOOLS = {"shell", "bash"}
ERROR_STATUSES = {"error", "failed", "failure", "aborted"}
TARGET_TOOLS_PER_STEP = 1.6

DISPLAY_METRICS: Sequence[Tuple[str, str, int]] = (
    ("roots", "Root sessions", 0),
    ("subagents", "Subagent sessions", 0),
    ("sessions", "Sessions in scope", 0),
    ("steps", "Completed assistant steps", 0),
    ("tool_calls", "Tool calls (union)", 0),
    ("tools_per_step", "Tools / step", 2),
    ("single_tool_share_pct", "Single-tool steps %", 1),
    ("multi_tool_share_pct", "Multi-tool steps %", 1),
    ("model_hours", "Model hours", 2),
    ("user_turns", "User messages", 0),
    ("explicit_skill_calls", "Explicit skill calls", 0),
    ("skill_roots", "Roots using a skill", 0),
    ("question_calls", "Question calls", 0),
    ("question_total_seconds", "Question blocking seconds", 1),
    ("compactions", "Compactions", 0),
    ("tool_errors", "Tool errors", 0),
    ("tool_error_rate_pct", "Tool error rate %", 2),
    ("repeated_shell_share_pct", "Repeated shell calls %", 1),
    ("low_step_subagents_lt20", "Subagents < 20 steps", 0),
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_time_arg(value: str, *, end_of_day: bool = False) -> int:
    """Parse YYYY-MM-DD or ISO-8601 into epoch milliseconds (UTC)."""
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        dt = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if end_of_day:
            dt = dt + timedelta(days=1)
        return int(dt.timestamp() * 1000)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def ms_date(ms: Optional[int]) -> str:
    if not isinstance(ms, (int, float)):
        return "?"
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def pct(part: float, whole: float) -> float:
    return (100.0 * part / whole) if whole else 0.0


def chunks(values: Sequence[str], size: int = 400) -> Iterable[Sequence[str]]:
    for i in range(0, len(values), size):
        yield values[i : i + size]


def input_dict(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        if isinstance(raw.get("input"), dict):
            return raw["input"]
        if isinstance(raw.get("state"), dict) and isinstance(raw["state"].get("input"), dict):
            return raw["state"]["input"]
    return {}


def extract_skill_name(data: Dict[str, Any]) -> Optional[str]:
    for key in ("id", "name", "skill", "skill_name", "command"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def normalize_tool(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Reduce any adapter's tool record to the fields the analyzer reads."""
    name = raw.get("name")
    if not isinstance(name, str) or not name:
        tool = raw.get("tool")
        if isinstance(tool, dict):
            name = tool.get("name")
    name = name if isinstance(name, str) and name else "?"
    state = raw.get("state") if isinstance(raw.get("state"), dict) else {}
    inp = input_dict(raw)
    if not inp and isinstance(raw.get("input"), dict):
        inp = raw["input"]

    status = raw.get("status") or state.get("status") or "completed"
    raw_error = raw.get("error") if "error" in raw else state.get("error")
    error_flag = bool(raw_error) or str(status).lower() in ERROR_STATUSES

    command = raw.get("command")
    if not isinstance(command, str):
        command = inp.get("command") if isinstance(inp.get("command"), str) else None
    if isinstance(command, str):
        command = " ".join(command.split())[:300]

    skill = raw.get("skill")
    if not isinstance(skill, str) and name.lower() == "skill":
        skill = extract_skill_name(inp)
    if not isinstance(skill, str):
        skill = None

    qcount = raw.get("question_count")
    if not isinstance(qcount, int) and name.lower() == "question":
        questions = inp.get("questions")
        qcount = len(questions) if isinstance(questions, list) else (1 if inp.get("question") else 1)

    ran = raw.get("ran_ms")
    completed = raw.get("completed_ms")
    t = raw.get("time") if isinstance(raw.get("time"), dict) else state.get("time")
    if isinstance(t, dict):
        if not isinstance(ran, (int, float)):
            ran = t.get("ran")
        if not isinstance(completed, (int, float)):
            completed = t.get("completed")

    out: Dict[str, Any] = {
        "name": name,
        "status": str(status),
        "error": error_flag,
    }
    if isinstance(ran, (int, float)):
        out["ran_ms"] = int(ran)
    if isinstance(completed, (int, float)):
        out["completed_ms"] = int(completed)
    if command:
        out["command"] = command
    if skill:
        out["skill"] = skill
    if isinstance(qcount, int):
        out["question_count"] = qcount
    return out


def normalize_session(raw: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(raw, dict) or not raw.get("id"):
        raise ValueError("normalized session rows need an id")
    return {
        "id": str(raw["id"]),
        "parent_id": str(raw["parent_id"]) if raw.get("parent_id") else None,
        "title": str(raw.get("title") or ""),
        "created_ms": int(raw.get("created_ms") or 0),
        "updated_ms": int(raw.get("updated_ms") or raw.get("created_ms") or 0),
    }


def normalize_message(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict) or not raw.get("id") or not raw.get("session_id"):
        raise ValueError("normalized assistant messages need id and session_id")
    completed = raw.get("completed_ms")
    created = raw.get("created_ms")
    if not isinstance(created, (int, float)) or not isinstance(completed, (int, float)):
        return None
    tools = raw.get("tools") if isinstance(raw.get("tools"), list) else []
    return {
        "id": str(raw["id"]),
        "session_id": str(raw["session_id"]),
        "created_ms": int(created),
        "completed_ms": int(completed),
        "tools": [normalize_tool(t) for t in tools if isinstance(t, dict)],
    }


def load_normalized_export(path: Path) -> Dict[str, Any]:
    raw = json.loads(path.expanduser().read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("normalized export must be a JSON object")
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"unsupported schema_version {raw.get('schema_version')!r}; expected {SCHEMA_VERSION}"
        )
    if not isinstance(raw.get("sessions"), list) or not isinstance(raw.get("messages"), list):
        raise ValueError("normalized export needs sessions[] and messages[]")
    sessions = [normalize_session(s) for s in raw["sessions"]]
    messages: List[Dict[str, Any]] = []
    incomplete = 0
    for m in raw["messages"]:
        normalized = normalize_message(m)
        if normalized is None:
            incomplete += 1
            continue
        messages.append(normalized)

    user_messages = raw.get("user_messages") or raw.get("turns") or []
    compactions = raw.get("compactions") or []
    scope = raw.get("scope") if isinstance(raw.get("scope"), dict) else {}
    notes = raw.get("adapter_notes") if isinstance(raw.get("adapter_notes"), dict) else {}
    if incomplete:
        notes = dict(notes)
        notes["incomplete_messages_ignored"] = incomplete
    source = raw.get("source") if isinstance(raw.get("source"), dict) else {}
    return {
        "schema_version": SCHEMA_VERSION,
        "source": {
            "adapter": source.get("adapter") or "export",
            "store": source.get("store") or str(path),
            "project_id": source.get("project_id"),
            "generated_at": source.get("generated_at") or utc_now_iso(),
        },
        "scope": scope,
        "adapter_notes": notes,
        "sessions": sessions,
        "messages": messages,
        "user_messages": user_messages if isinstance(user_messages, list) else [],
        "compactions": compactions if isinstance(compactions, list) else [],
    }


def list_opencode_projects(db_path: Path) -> List[Dict[str, Any]]:
    if not db_path.exists():
        raise FileNotFoundError(f"OpenCode store not found at {db_path}")
    con = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            """
            SELECT project_id,
                   SUM(CASE WHEN parent_id IS NULL THEN 1 ELSE 0 END) AS roots,
                   COUNT(*) AS sessions,
                   MAX(time_updated) AS updated_ms
            FROM session_v2
            GROUP BY project_id
            ORDER BY updated_ms DESC
            """
        ).fetchall()
        return [
            {
                "project_id": r["project_id"],
                "roots": int(r["roots"] or 0),
                "sessions": int(r["sessions"] or 0),
                "updated_ms": int(r["updated_ms"] or 0),
            }
            for r in rows
        ]
    finally:
        con.close()


def _opencode_tool(obj: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(obj, dict):
        return None
    return normalize_tool(obj)


def load_opencode_export(args: argparse.Namespace) -> Dict[str, Any]:
    db_path = Path(args.db).expanduser()
    if not db_path.exists():
        raise FileNotFoundError(f"OpenCode store not found at {db_path}; expected a read-only SQLite file")
    project_id = args.project_id
    if not project_id:
        raise ValueError(
            "--project-id is required for the OpenCode adapter (use --list-projects to inspect ids); "
            "selecting by directory is wrong because worktree sessions live outside the repo"
        )

    con = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        session_rows = con.execute(
            "SELECT id, parent_id, title, time_created, time_updated, directory "
            "FROM session_v2 WHERE project_id = ? ORDER BY time_created",
            (project_id,),
        ).fetchall()
        if not session_rows:
            raise ValueError(f"no sessions found for project_id {project_id!r}")

        all_sessions: Dict[str, Dict[str, Any]] = {}
        for row in session_rows:
            all_sessions[str(row["id"])] = {
                "id": str(row["id"]),
                "parent_id": str(row["parent_id"]) if row["parent_id"] else None,
                "title": str(row["title"] or ""),
                "created_ms": int(row["time_created"] or 0),
                "updated_ms": int(row["time_updated"] or 0),
                "directory": str(row["directory"] or ""),
            }

        requested_exclude_ids: List[str] = []
        for item in args.exclude_session or []:
            requested_exclude_ids.extend(x.strip() for x in str(item).split(",") if x.strip())
        exclude_titles = {str(x) for x in (args.exclude_title or []) if str(x)}
        excluded: Set[str] = {sid for sid in requested_exclude_ids if sid in all_sessions}
        missing_exclude_ids = sorted(set(requested_exclude_ids) - excluded)
        for sid, row in all_sessions.items():
            if row["title"] in exclude_titles:
                excluded.add(sid)
        # Excluding a session also excludes its descendants (e.g. an active root and its subagents).
        changed = True
        while changed:
            changed = False
            for sid, row in all_sessions.items():
                if sid not in excluded and row["parent_id"] in excluded:
                    excluded.add(sid)
                    changed = True

        def root_of(sid: str) -> str:
            seen: Set[str] = set()
            cur = sid
            while True:
                if cur in seen:
                    return cur
                seen.add(cur)
                row = all_sessions.get(cur)
                if not row or not row["parent_id"] or row["parent_id"] not in all_sessions:
                    return cur
                cur = row["parent_id"]

        included_initial = [sid for sid in all_sessions if sid not in excluded]
        since_ms = parse_time_arg(args.since) if args.since else None
        until_ms = parse_time_arg(args.until, end_of_day=True) if args.until else None
        candidate_roots = {root_of(sid) for sid in included_initial}
        selected_roots: Set[str] = set()
        for rid in candidate_roots:
            created = all_sessions[rid]["created_ms"]
            if since_ms is not None and created < since_ms:
                continue
            if until_ms is not None and created >= until_ms:
                continue
            selected_roots.add(rid)
        included_ids = sorted(
            (sid for sid in included_initial if root_of(sid) in selected_roots),
            key=lambda sid: all_sessions[sid]["created_ms"],
        )
        window_excluded = len(included_initial) - len(included_ids)
        scoped_sessions = [all_sessions[sid] for sid in included_ids]
        sessions_out = [
            {
                "id": s["id"],
                "parent_id": s["parent_id"],
                "title": s["title"],
                "created_ms": s["created_ms"],
                "updated_ms": s["updated_ms"],
            }
            for s in scoped_sessions
        ]

        messages: List[Dict[str, Any]] = []
        user_messages: List[Dict[str, Any]] = []
        compactions: List[Dict[str, Any]] = []
        incomplete_messages = 0
        inline_chosen = 0
        part_chosen = 0
        if included_ids:
            # Tool parts, grouped by message. These carry timing; inline content does not.
            parts_by_message: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
            for chunk in chunks(included_ids):
                marks = ",".join("?" for _ in chunk)
                rows = con.execute(
                    f"SELECT message_id, session_id, data FROM session_part "
                    f"WHERE session_id IN ({marks}) AND json_extract(data, '$.type') = 'tool'",
                    tuple(chunk),
                ).fetchall()
                for row in rows:
                    try:
                        data = json.loads(row["data"])
                    except (TypeError, json.JSONDecodeError):
                        continue
                    tool = _opencode_tool(data)
                    if tool is not None:
                        parts_by_message[(str(row["session_id"]), str(row["message_id"]))].append(tool)

            for chunk in chunks(included_ids):
                marks = ",".join("?" for _ in chunk)
                msg_rows = con.execute(
                    f"SELECT id, session_id, data FROM session_message "
                    f"WHERE session_id IN ({marks}) AND type = 'assistant'",
                    tuple(chunk),
                ).fetchall()
                for row in msg_rows:
                    sid = str(row["session_id"])
                    mid = str(row["id"])
                    try:
                        data = json.loads(row["data"])
                    except (TypeError, json.JSONDecodeError):
                        continue
                    if not isinstance(data, dict):
                        continue
                    time = data.get("time") if isinstance(data.get("time"), dict) else {}
                    created = time.get("created")
                    completed = time.get("completed")
                    if not isinstance(created, (int, float)) or not isinstance(completed, (int, float)):
                        incomplete_messages += 1
                        continue
                    inline_tools: List[Dict[str, Any]] = []
                    content = data.get("content")
                    if isinstance(content, list):
                        for part in content:
                            if isinstance(part, dict) and str(part.get("type", "")).startswith("tool"):
                                tool = _opencode_tool(part)
                                if tool is not None:
                                    inline_tools.append(tool)
                    part_tools = parts_by_message.get((sid, mid), [])
                    # The same call normally exists in both stores. Count the larger list, never sum.
                    if len(part_tools) >= len(inline_tools):
                        chosen = part_tools
                        if part_tools:
                            part_chosen += 1
                    else:
                        chosen = inline_tools
                        inline_chosen += 1
                    messages.append(
                        {
                            "id": mid,
                            "session_id": sid,
                            "created_ms": int(created),
                            "completed_ms": int(completed),
                            "tools": chosen,
                        }
                    )
                turn_rows = con.execute(
                    f"SELECT id, session_id, time_created FROM session_message "
                    f"WHERE session_id IN ({marks}) AND type = 'user'",
                    tuple(chunk),
                ).fetchall()
                for row in turn_rows:
                    user_messages.append(
                        {
                            "id": str(row["id"]),
                            "session_id": str(row["session_id"]),
                            "created_ms": int(row["time_created"] or 0),
                        }
                    )
                compact_rows = con.execute(
                    f"SELECT id, session_id, time_created FROM session_message "
                    f"WHERE session_id IN ({marks}) AND type = 'compaction'",
                    tuple(chunk),
                ).fetchall()
                for row in compact_rows:
                    compactions.append(
                        {
                            "id": str(row["id"]),
                            "session_id": str(row["session_id"]),
                            "created_ms": int(row["time_created"] or 0),
                        }
                    )
        excluded_out = sorted(excluded)
        scope = {
            "since": args.since,
            "until": args.until,
            "exclude_sessions": requested_exclude_ids,
            "exclude_titles": sorted(exclude_titles),
            "excluded_sessions_count": len(excluded_out),
            "excluded_sessions": excluded_out,
            "missing_exclude_ids": missing_exclude_ids,
            "window_excluded_sessions": window_excluded,
        }
        notes = {
            "incomplete_messages_ignored": incomplete_messages,
            "messages_using_part_tools": part_chosen,
            "messages_using_inline_tools": inline_chosen,
        }
        return {
            "schema_version": SCHEMA_VERSION,
            "source": {
                "adapter": "opencode",
                "store": str(db_path.resolve()),
                "project_id": project_id,
                "generated_at": utc_now_iso(),
            },
            "scope": scope,
            "adapter_notes": notes,
            "sessions": sessions_out,
            "messages": messages,
            "user_messages": user_messages,
            "compactions": compactions,
        }
    finally:
        con.close()


def load_stage_map(path: Optional[str]) -> Optional[Dict[str, Any]]:
    if not path:
        return None
    data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("stage map must be a JSON object")
    for key in ("by_id", "by_title"):
        if key in data and not isinstance(data[key], dict):
            raise ValueError(f"stage map {key} must be an object")
    if "rules" in data and not isinstance(data["rules"], list):
        raise ValueError("stage map rules must be a list")
    return data


def resolve_stage(session: Dict[str, Any], stage_map: Optional[Dict[str, Any]]) -> Tuple[str, bool]:
    if stage_map is None:
        return "All sessions", True
    by_id = stage_map.get("by_id") or {}
    by_title = stage_map.get("by_title") or {}
    if session["id"] in by_id:
        return str(by_id[session["id"]]), True
    title = session.get("title") or ""
    if title in by_title:
        return str(by_title[title]), True
    for rule in stage_map.get("rules") or []:
        if not isinstance(rule, dict):
            continue
        ok = True
        if "id" in rule and session["id"] != rule["id"]:
            ok = False
        if "title_equals" in rule and title != rule["title_equals"]:
            ok = False
        if "title_prefix" in rule and not title.startswith(str(rule["title_prefix"])):
            ok = False
        if "title_contains" in rule and str(rule["title_contains"]) not in title:
            ok = False
        if ok:
            return str(rule.get("stage") or "Uncategorized"), True
    return str(stage_map.get("default") or "Uncategorized"), False


def empty_session_stats() -> Dict[str, Any]:
    return {
        "turns": 0,
        "steps": 0,
        "model_ms": 0,
        "tools": 0,
        "zero": 0,
        "single": 0,
        "multi": 0,
        "tool_counts": Counter(),
        "errors": 0,
        "error_tools": Counter(),
        "skills": Counter(),
        "skill_calls": 0,
        "questions": 0,
        "timed_questions": 0,
        "question_ms": 0,
        "question_waits": [],
        "shell_calls": 0,
        "compactions": 0,
    }


def analyze_export(export: Dict[str, Any], stage_map: Optional[Dict[str, Any]], top_n: int) -> Dict[str, Any]:
    sessions = {s["id"]: s for s in export.get("sessions", [])}
    if not sessions:
        raise ValueError("no sessions in selected scope")
    children: Dict[str, List[str]] = defaultdict(list)
    for s in sessions.values():
        if s.get("parent_id"):
            log_parent = s["parent_id"]
            if log_parent in sessions:
                children[log_parent].append(s["id"])

    root_of: Dict[str, str] = {}
    for sid in sessions:
        seen: Set[str] = set()
        cur = sid
        while sessions[cur].get("parent_id") and sessions[cur]["parent_id"] in sessions:
            if cur in seen:
                break
            seen.add(cur)
            cur = sessions[cur]["parent_id"]
        root_of[sid] = cur

    def descendants(rid: str) -> List[str]:
        out: List[str] = []
        stack = list(children.get(rid, []))
        while stack:
            cur = stack.pop()
            out.append(cur)
            stack.extend(children.get(cur, []))
        return out

    child_ids = {s["id"] for s in sessions.values() if s.get("parent_id") in sessions}
    roots = sorted((s for s in sessions.values() if s["id"] not in child_ids), key=lambda s: (s.get("created_ms") or 0, s["id"]))
    session_stats: Dict[str, Dict[str, Any]] = {sid: empty_session_stats() for sid in sessions}
    global_tools: Counter = Counter()
    global_tool_ms: Counter = Counter()
    global_errors_by_tool: Counter = Counter()
    global_skills: Counter = Counter()
    skill_sessions: Dict[str, Set[str]] = defaultdict(set)
    skill_roots: Dict[str, Set[str]] = defaultdict(set)
    command_stats: Dict[str, Dict[str, Any]] = {}
    all_question_waits: List[int] = []

    for msg in export.get("messages", []):
        sid = msg["session_id"]
        if sid not in session_stats:
            continue
        stats = session_stats[sid]
        rid = root_of[sid]
        stats["steps"] += 1
        stats["model_ms"] += max(0, int(msg["completed_ms"]) - int(msg["created_ms"]))
        tools = msg.get("tools") or []
        count = len(tools)
        stats["tools"] += count
        if count == 0:
            stats["zero"] += 1
        elif count == 1:
            stats["single"] += 1
        else:
            stats["multi"] += 1
        for tool in tools:
            name = str(tool.get("name") or "?")
            stats["tool_counts"][name] += 1
            global_tools[name] += 1
            if tool.get("error"):
                stats["errors"] += 1
                stats["error_tools"][name] += 1
                global_errors_by_tool[name] += 1
            ran = tool.get("ran_ms")
            done = tool.get("completed_ms")
            if isinstance(ran, (int, float)) and isinstance(done, (int, float)) and done >= ran:
                global_tool_ms[name] += int(done - ran)
            lname = name.lower()
            if lname == "skill":
                skill_name = str(tool.get("skill") or "unknown")
                stats["skill_calls"] += 1
                stats["skills"][skill_name] += 1
                global_skills[skill_name] += 1
                skill_sessions[skill_name].add(sid)
                skill_roots[skill_name].add(rid)
            elif lname in SHELL_TOOLS:
                stats["shell_calls"] += 1
                cmd = tool.get("command")
                if isinstance(cmd, str) and cmd.strip():
                    key = " ".join(cmd.split())[:200]
                    entry = command_stats.setdefault(key, {"calls": 0, "sessions": set(), "roots": set()})
                    entry["calls"] += 1
                    entry["sessions"].add(sid)
                    entry["roots"].add(rid)
            elif lname == "question":
                stats["questions"] += 1
                if isinstance(ran, (int, float)) and isinstance(done, (int, float)) and done >= ran:
                    wait = int(max(0, done - ran))
                    stats["timed_questions"] += 1
                    stats["question_ms"] += wait
                    stats["question_waits"].append(wait)
                    all_question_waits.append(wait)

    for turn in export.get("user_messages", []):
        sid = str(turn.get("session_id") or "")
        if sid in session_stats:
            session_stats[sid]["turns"] += 1
    for compaction in export.get("compactions", []):
        sid = str(compaction.get("session_id") or "")
        if sid in session_stats:
            session_stats[sid]["compactions"] += 1

    rules_applied = bool(stage_map)

    def sum_stats(sids: Iterable[str]) -> Dict[str, Any]:
        total = empty_session_stats()
        for sid in sids:
            s = session_stats[sid]
            for key in (
                "turns",
                "steps",
                "model_ms",
                "tools",
                "zero",
                "single",
                "multi",
                "errors",
                "skill_calls",
                "questions",
                "timed_questions",
                "question_ms",
                "shell_calls",
                "compactions",
            ):
                total[key] += s[key]
            total["tool_counts"].update(s["tool_counts"])
            total["error_tools"].update(s["error_tools"])
            total["skills"].update(s["skills"])
            total["question_waits"].extend(s["question_waits"])
        return total

    root_stats: List[Dict[str, Any]] = []
    stage_stats: Dict[str, Dict[str, Any]] = {}
    unmapped_titles: Set[str] = set()
    for root in roots:
        rid = root["id"]
        r_sids = [rid] + descendants(rid)
        agg = sum_stats(r_sids)
        stage, matched = resolve_stage(root, stage_map)
        if not matched and rules_applied:
            unmapped_titles.add(root["title"])
        stage_bucket = stage_stats.setdefault(
            stage,
            {
                "stage": stage,
                "roots": 0,
                "subagents": 0,
                "sessions": 0,
                "stats": empty_session_stats(),
                "tool_counts": Counter(),
            },
        )
        stage_bucket["roots"] += 1
        stage_bucket["subagents"] += len(r_sids) - 1
        stage_bucket["sessions"] += len(r_sids)
        for key in (
            "turns",
            "steps",
            "model_ms",
            "tools",
            "zero",
            "single",
            "multi",
            "errors",
            "skill_calls",
            "questions",
            "timed_questions",
            "question_ms",
            "shell_calls",
            "compactions",
        ):
            stage_bucket["stats"][key] += agg[key]
        stage_bucket["tool_counts"].update(agg["tool_counts"])
        root_stats.append(
            {
                "id": rid,
                "title": root["title"],
                "stage": stage,
                "created_ms": root["created_ms"],
                "date": ms_date(root["created_ms"]),
                "subagents": len(r_sids) - 1,
                "sessions": len(r_sids),
                "steps": agg["steps"],
                "tool_calls": agg["tools"],
                "tools_per_step": round(agg["tools"] / agg["steps"], 2) if agg["steps"] else 0.0,
                "model_ms": agg["model_ms"],
                "model_hours": round(agg["model_ms"] / 3_600_000, 2),
                "single_tool_share_pct": round(pct(agg["single"], agg["steps"]), 1),
                "user_turns": agg["turns"],
                "skill_calls": agg["skill_calls"],
                "question_calls": agg["questions"],
                "question_seconds": round(agg["question_ms"] / 1000, 1),
                "compactions": agg["compactions"],
                "errors": agg["errors"],
                "stats": agg,
            }
        )

    total = empty_session_stats()
    for root in root_stats:
        agg = root["stats"]
        for key in (
            "turns",
            "steps",
            "model_ms",
            "tools",
            "zero",
            "single",
            "multi",
            "errors",
            "skill_calls",
            "questions",
            "timed_questions",
            "question_ms",
            "shell_calls",
            "compactions",
        ):
            total[key] += agg[key]
        total["tool_counts"].update(agg["tool_counts"])
        total["error_tools"].update(agg["error_tools"])
        total["skills"].update(agg["skills"])
        total["question_waits"].extend(agg["question_waits"])

    root_ids = {r["id"] for r in root_stats}
    roots_with_skill = 0
    for root in root_stats:
        if root["stats"]["skill_calls"] > 0:
            roots_with_skill += 1
    skill_rows = []
    for skill, calls in global_skills.most_common():
        skill_rows.append(
            {
                "skill": skill,
                "calls": calls,
                "sessions": len(skill_sessions.get(skill, set())),
                "roots": len(skill_roots.get(skill, set()) & root_ids),
            }
        )

    # Root and subagent model hours.
    root_only_ms = sum(session_stats[r["id"]]["model_ms"] for r in root_stats)
    subagent_ms = total["model_ms"] - root_only_ms

    question_waits = sorted(all_question_waits)
    q_p50 = statistics.median(question_waits) / 1000 if question_waits else 0.0
    q_mean = (sum(question_waits) / len(question_waits) / 1000) if question_waits else 0.0
    sessions_with_compaction = sum(1 for s in session_stats.values() if s["compactions"] > 0)
    low_step_subagents = 0
    for root in root_stats:
        for sid in descendants(root["id"]):
            if session_stats[sid]["steps"] < 20:
                low_step_subagents += 1

    repeated_commands = sorted(
        ((cmd, info) for cmd, info in command_stats.items() if info["calls"] >= 2),
        key=lambda kv: (-kv[1]["calls"], kv[0]),
    )
    repeated_calls = sum(info["calls"] for _, info in repeated_commands)
    shell_calls = total["shell_calls"]
    top_repeated = [
        {
            "command": cmd,
            "calls": info["calls"],
            "sessions": len(info["sessions"]),
            "roots": len(info["roots"]),
        }
        for cmd, info in repeated_commands[: top_n]
    ]
    unique_shell_calls = len(command_stats)

    stages_out: List[Dict[str, Any]] = []
    for bucket in stage_stats.values():
        agg = bucket["stats"]
        steps = agg["steps"]
        tool_calls = agg["tools"]
        stages_out.append(
            {
                "stage": bucket["stage"],
                "roots": bucket["roots"],
                "subagents": bucket["subagents"],
                "sessions": bucket["sessions"],
                "steps": steps,
                "tool_calls": tool_calls,
                "tools_per_step": round(tool_calls / steps, 2) if steps else 0.0,
                "single_tool_share_pct": round(pct(agg["single"], steps), 1),
                "model_ms": agg["model_ms"],
                "model_hours": round(agg["model_ms"] / 3_600_000, 2),
                "share_pct": round(pct(agg["model_ms"], total["model_ms"]), 1),
                "explicit_skill_calls": agg["skill_calls"],
                "question_calls": agg["questions"],
                "question_seconds": round(agg["question_ms"] / 1000, 1),
                "compactions": agg["compactions"],
                "tool_errors": agg["errors"],
                "top_tools": [
                    {"name": name, "calls": count}
                    for name, count in bucket["tool_counts"].most_common(6)
                ],
            }
        )
    stages_out.sort(key=lambda row: (-row["model_ms"], row["stage"]))

    tools_out = [
        {
            "name": name,
            "calls": calls,
            "share_pct": round(pct(calls, total["tools"]), 1),
            "total_ms": int(global_tool_ms.get(name, 0)),
            "errors": int(global_errors_by_tool.get(name, 0)),
        }
        for name, calls in global_tools.most_common(top_n)
    ]
    batching = []
    step_tool_counts: Counter = Counter()
    for msg in export.get("messages", []):
        if msg["session_id"] in session_stats:
            step_tool_counts[len(msg.get("tools") or [])] += 1
    for tool_count, count in sorted(step_tool_counts.items()):
        batching.append(
            {"tools": tool_count, "steps": count, "share_pct": round(pct(count, total["steps"]), 1)}
        )

    question_seconds_total = total["question_ms"] / 1000
    metrics: Dict[str, Any] = {
        "roots": len(root_stats),
        "subagents": len(sessions) - len(root_stats),
        "sessions": len(sessions),
        "steps": total["steps"],
        "tool_calls": total["tools"],
        "tools_per_step": round(total["tools"] / total["steps"], 2) if total["steps"] else 0.0,
        "zero_tool_share_pct": round(pct(total["zero"], total["steps"]), 1),
        "single_tool_share_pct": round(pct(total["single"], total["steps"]), 1),
        "multi_tool_share_pct": round(pct(total["multi"], total["steps"]), 1),
        "model_ms": total["model_ms"],
        "model_hours": round(total["model_ms"] / 3_600_000, 2),
        "root_model_hours": round(root_only_ms / 3_600_000, 2),
        "subagent_model_hours": round(subagent_ms / 3_600_000, 2),
        "user_turns": total["turns"],
        "explicit_skill_calls": total["skill_calls"],
        "skill_roots": roots_with_skill,
        "skill_roots_pct": round(pct(roots_with_skill, len(root_stats)), 1),
        "question_calls": total["questions"],
        "timed_question_calls": total["timed_questions"],
        "question_total_seconds": round(question_seconds_total, 1),
        "question_mean_seconds": round(q_mean, 1),
        "question_p50_seconds": round(q_p50, 1),
        "question_slow_over_60s": sum(1 for value in question_waits if value > 60_000),
        "compactions": total["compactions"],
        "sessions_with_compaction": sessions_with_compaction,
        "compactions_per_100_steps": round(pct(total["compactions"], total["steps"]), 2),
        "tool_errors": total["errors"],
        "tool_error_rate_pct": round(pct(total["errors"], total["tools"]), 2),
        "shell_calls": shell_calls,
        "unique_shell_commands": unique_shell_calls,
        "repeated_shell_calls": repeated_calls,
        "repeated_shell_share_pct": round(pct(repeated_calls, shell_calls), 1),
        "low_step_subagents_lt20": low_step_subagents,
    }

    root_ledger = []
    for row in sorted(root_stats, key=lambda r: (-r["model_ms"], r["title"])):
        root_ledger.append({k: v for k, v in row.items() if k != "stats" and k != "model_ms"})
        root_ledger[-1]["model_ms"] = row["model_ms"]

    scope = dict(export.get("scope") or {})
    scope.update(
        {
            "roots": len(root_stats),
            "subagents": len(sessions) - len(root_stats),
            "sessions": len(sessions),
            "date_start": ms_date(min((r["created_ms"] for r in root_stats), default=0)),
            "date_end": ms_date(max((r["created_ms"] for r in root_stats), default=0)),
            "excluded_sessions_count": scope.get("excluded_sessions_count", 0),
            "has_stage_map": stage_map is not None,
        }
    )

    snapshot: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now_iso(),
        "source": export.get("source") or {},
        "scope": scope,
        "adapter_notes": export.get("adapter_notes") or {},
        "metrics": metrics,
        "stages": stages_out,
        "tools": tools_out,
        "batching": {
            "tools_per_step": metrics["tools_per_step"],
            "target_tools_per_step": TARGET_TOOLS_PER_STEP,
            "histogram": batching,
        },
        "skills": skill_rows,
        "questions": {
            "calls": metrics["question_calls"],
            "timed_calls": metrics["timed_question_calls"],
            "total_seconds": metrics["question_total_seconds"],
            "mean_seconds": metrics["question_mean_seconds"],
            "p50_seconds": metrics["question_p50_seconds"],
            "slow_over_60s": metrics["question_slow_over_60s"],
        },
        "compactions": {
            "total": metrics["compactions"],
            "sessions_with_compaction": sessions_with_compaction,
            "per_100_steps": metrics["compactions_per_100_steps"],
        },
        "errors": {
            "total": metrics["tool_errors"],
            "rate_pct": metrics["tool_error_rate_pct"],
            "by_tool": [
                {"tool": name, "errors": int(count)}
                for name, count in global_errors_by_tool.most_common(top_n)
            ],
        },
        "shell_commands": {
            "total_calls": shell_calls,
            "unique_commands": unique_shell_calls,
            "repeated_calls": repeated_calls,
            "repeated_share_pct": metrics["repeated_shell_share_pct"],
            "top_repeated": top_repeated,
        },
        "roots": root_ledger,
        "unmapped_titles": sorted(unmapped_titles),
    }
    snapshot["harness_edits"] = build_harness_edits(snapshot)
    return snapshot


def build_harness_edits(snapshot: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Rule-based candidate harness edits, each with evidence and a proof metric."""
    m = snapshot["metrics"]
    edits: List[Dict[str, Any]] = []

    def add(
        edit_id: str,
        title: str,
        score: float,
        evidence: str,
        target: str,
        action: str,
        proof_metric: str,
        baseline: Any,
        target_value: str,
        validation: str,
        caution: Optional[str] = None,
    ) -> None:
        item: Dict[str, Any] = {
            "id": edit_id,
            "title": title,
            "score": round(score, 2),
            "evidence": evidence,
            "target": target,
            "action": action,
            "proof_metric": proof_metric,
            "baseline": baseline,
            "target_value": target_value,
            "validation": validation,
        }
        if caution:
            item["caution"] = caution
        edits.append(item)

    steps = m["steps"]
    tps = m["tools_per_step"]
    single = m["single_tool_share_pct"]
    if steps >= 20 and (tps < TARGET_TOOLS_PER_STEP or single >= 50):
        add(
            "batching",
            "Close the single-tool-step gap with a batching helper or stronger rule",
            100 + max(0.0, TARGET_TOOLS_PER_STEP - tps) * 100 + single * 0.6,
            f"{steps} completed steps; {m['tool_calls']} tool calls; {tps:.2f} tools/step; "
            f"{single:.1f}% of steps issued exactly one tool call; "
            f"{m['multi_tool_share_pct']:.1f}% issued two or more.",
            "AGENTS.md rule, or a helper under scripts/ referenced from AGENTS.md",
            "Inspect AGENTS.md and existing helpers first. If no batching rule exists, add one concise "
            "rule to batch independent read/shell probes and avoid adjacent single-shell steps. If a "
            "rule already exists, do not duplicate prose: build a deterministic helper or command map "
            "for the dominant repeated probe sequence and reference it.",
            "tools_per_step",
            tps,
            ">= 1.6 (and single-tool share < 50%)",
            "Re-run session_retro.py after at least 10 future roots or a comparable window and compare snapshots.",
            "Only batch calls whose arguments are already known; dependent calls must stay sequential.",
        )

    q = snapshot["questions"]
    q_calls = q["calls"]
    q_total = q["total_seconds"]
    q_mean = q["mean_seconds"]
    if q_calls > 0 and (q_mean >= 60 or q_total >= 300):
        add(
            "question-blocking",
            "Reduce question blocking by batching decisions with a recommendation",
            60 + min(80.0, q_mean / 2) + min(40.0, q_total / 120),
            f"{q_calls} question calls ({q['timed_calls']} timed) blocked {q_total / 60:.1f} min "
            f"total; mean {q_mean:.0f}s, p50 {q['p50_seconds']:.0f}s; "
            f"{q['slow_over_60s']} waited over 60s.",
            "AGENTS.md rule or task-start checklist in the relevant stage skill",
            "Batch decisions into one question call with a recommended default per option before "
            "starting. Keep irreversible or judgement-heavy choices open, but ask them together. "
            "Add this to AGENTS.md only if absent; otherwise put it in the task-start step of the "
            "matching skill/template and reference it.",
            "question_mean_seconds",
            q_mean,
            "< 60 s mean blocking per call (or fewer timed waits)",
            "Re-run session_retro.py on future questions; track calls, total blocked seconds and mean wait.",
            "Fewer calls with the same total wait is not a win; track both mean wait and total time.",
        )

    shell = snapshot["shell_commands"]
    top_repeated = shell.get("top_repeated") or []
    if shell["total_calls"] >= 10 and (
        shell["repeated_share_pct"] >= 10 or (top_repeated and top_repeated[0]["calls"] >= 5)
    ):
        top = top_repeated[0]
        add(
            "repeated-shell",
            "Replace the dominant repeated shell probe with one script",
            45 + shell["repeated_share_pct"] * 1.2 + min(40.0, top["calls"] * 4),
            f"{shell['total_calls']} shell calls; {shell['repeated_calls']} "
            f"({shell['repeated_share_pct']:.1f}%) repeat a previously issued command; top: "
            f"{top['command'][:90]!r} x{top['calls']} across {top['sessions']} sessions.",
            "script under scripts/ (or a skill helper) + one-line pointer in AGENTS.md/skill",
            "Wrap the dominant read-only probe sequence in a deterministic script that emits its "
            "summary in one tool call, with a small self-test. Prefer replacing repeated multi-command "
            "probes over wrapping one-off mutating commands.",
            "repeated_shell_share_pct",
            shell["repeated_share_pct"],
            f"< {max(0.0, shell['repeated_share_pct'] / 2):.1f}% (or fewer shell calls per root)",
            "Run the script's self-test, use it in the next matching tasks, then re-run the analyzer.",
            "Only wrap stable read-only probes; never hide state-changing commands behind a vague wrapper.",
        )

    roots = m["roots"]
    if roots >= 5 and (m["explicit_skill_calls"] == 0 or m["skill_roots_pct"] < 30):
        top_skills = ", ".join(f"{s['skill']} x{s['calls']}" for s in snapshot.get("skills", [])[:3]) or "none"
        add(
            "skill-discoverability",
            "Audit skill triggers/advertising before assuming skills are unused",
            35 + (30 - min(30.0, m["skill_roots_pct"])) * 0.8 + (10 if m["explicit_skill_calls"] == 0 else 0),
            f"{m['explicit_skill_calls']} explicit skill calls across {m['skill_roots']}/{roots} roots "
            f"({m['skill_roots_pct']:.1f}%); observed: {top_skills}. Explicit calls are a floor, not a census.",
            "harness skill config, SKILL.md description/triggers, or AGENTS.md task-to-skill map",
            "Check the active harness skill advertisement/hidden list and the matching skills' triggers. "
            "Tighten descriptions or add a short task-to-skill map so matching work invokes the skill; "
            "do not add a duplicate skill for a stage already covered.",
            "skill_roots_pct",
            m["skill_roots_pct"],
            ">= 30% of matching roots, or explicit invocation in the next 3 matching roots",
            "Verify the skill is actually advertised/triggered, then run a smoke invocation; track calls with outcomes.",
            "A skill created after the sessions cannot have historical calls; low count can also mean the method was used without invocation.",
        )

    comp = snapshot["compactions"]
    comp_sessions = comp["sessions_with_compaction"]
    comp_session_pct = pct(comp_sessions, m["sessions"])
    if comp["total"] >= 1 and (comp["per_100_steps"] >= 1.0 or comp_session_pct >= 20):
        add(
            "compaction-churn",
            "Reduce compaction churn and context reloads",
            30 + comp["per_100_steps"] * 6 + comp_session_pct * 0.2,
            f"{comp['total']} compactions in {comp_sessions}/{m['sessions']} sessions "
            f"({comp_session_pct:.1f}%); {comp['per_100_steps']:.2f} per 100 completed steps.",
            "skill/reference or scripts/ handoff helper",
            "Inspect the roots with the most compactions. Move broad exploration into bounded subagents, "
            "keep root context to decisions/diffs, and add a compact handoff helper or context-check step "
            "if compactions cluster in one workflow.",
            "compactions_per_100_steps",
            comp["per_100_steps"],
            "< 1.0 per 100 steps while preserving outcomes",
            "Re-run the analyzer and compare compactions per 100 steps and the affected stage's steps/root.",
            "Compaction can be healthy; treat it as cost only when it clusters in long or reworked sessions.",
        )

    if m["tool_calls"] >= 20 and m["tool_error_rate_pct"] >= 1.0:
        top_errors = snapshot["errors"].get("by_tool") or []
        top_text = ", ".join(f"{e['tool']} x{e['errors']}" for e in top_errors[:3])
        add(
            "tool-errors",
            "Remove avoidable tool errors",
            30 + m["tool_error_rate_pct"] * 3,
            f"{m['tool_errors']} tool errors in {m['tool_calls']} calls "
            f"({m['tool_error_rate_pct']:.2f}%); leaders: {top_text or 'unknown'}.",
            "AGENTS.md tool-name/argument note or harness validation/retry helper",
            "Document canonical tool names and required arguments for the failing tools, or add a "
            "small harness check/retry wrapper; encode deterministic argument rules in a test or gate.",
            "tool_error_rate_pct",
            m["tool_error_rate_pct"],
            "< 1.0%",
            "Re-run the analyzer and verify the failing invocation shape is handled or documented.",
        )

    stages = snapshot.get("stages") or []
    if roots >= 4 and stages and stages[0]["share_pct"] >= 45:
        top_stage = stages[0]
        avg_steps = top_stage["steps"] / top_stage["roots"] if top_stage["roots"] else 0
        tools_text = ", ".join(f"{t['name']} x{t['calls']}" for t in top_stage.get("top_tools", [])[:4])
        add(
            "stage-workflow",
            f"Extract a thin workflow for the dominant stage ({top_stage['stage']})",
            20 + top_stage["share_pct"] * 0.25,
            f"{top_stage['stage']} is {top_stage['model_hours']:.1f} model-h "
            f"({top_stage['share_pct']:.1f}% of total) across {top_stage['roots']} roots; "
            f"{avg_steps:.0f} steps/root average; top tools: {tools_text}.",
            "skill/reference command map plus a small script if a repeated probe is involved",
            "Extract a thin stage workflow over existing scripts/gates (inputs, command map, proof of done) "
            "and pilot it on the next matching root. Reuse existing skills before adding a new one; "
            "do not add a generic coding skill.",
            "steps_per_root_in_stage",
            round(avg_steps, 1),
            "Lower on like-for-like tasks in the next matching roots",
            "Use one frozen matching task or compare comparable roots; track explicit use and steps/root.",
            "Stage labels come from root titles, so compare like-for-like tasks rather than treating the label as precise accounting.",
        )

    edits.sort(key=lambda e: (-e["score"], e["id"]))
    for index, edit in enumerate(edits, start=1):
        edit["rank"] = index
    return edits


def compare_snapshots(previous: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
    prev_metrics = previous.get("metrics") or {}
    cur_metrics = current.get("metrics") or {}
    metric_rows = []
    for key, label, decimals in DISPLAY_METRICS:
        if key not in cur_metrics:
            continue
        prev_val = prev_metrics.get(key)
        cur_val = cur_metrics.get(key)
        delta = None
        if isinstance(prev_val, (int, float)) and isinstance(cur_val, (int, float)):
            delta = cur_val - prev_val
        metric_rows.append(
            {
                "metric": key,
                "label": label,
                "previous": prev_val,
                "current": cur_val,
                "delta": round(delta, decimals + 2) if isinstance(delta, (int, float)) else None,
            }
        )
    prev_stages = {s.get("stage"): s for s in previous.get("stages", []) if isinstance(s, dict)}
    cur_stages = {s.get("stage"): s for s in current.get("stages", []) if isinstance(s, dict)}
    stage_rows = []
    for stage in sorted(set(prev_stages) | set(cur_stages)):
        p = prev_stages.get(stage, {})
        c = cur_stages.get(stage, {})
        p_hours = float(p.get("model_hours") or 0)
        c_hours = float(c.get("model_hours") or 0)
        stage_rows.append(
            {
                "stage": stage,
                "previous_model_hours": round(p_hours, 2),
                "current_model_hours": round(c_hours, 2),
                "delta_model_hours": round(c_hours - p_hours, 2),
                "previous_share_pct": p.get("share_pct"),
                "current_share_pct": c.get("share_pct"),
            }
        )
    prev_root_ids = {r.get("id") for r in previous.get("roots", []) if isinstance(r, dict)}
    new_roots_raw = [r for r in current.get("roots", []) if r.get("id") not in prev_root_ids]
    return {
        "previous_generated_at": previous.get("generated_at"),
        "previous_source": previous.get("source"),
        "metrics": metric_rows,
        "stages": sorted(stage_rows, key=lambda r: (-r["current_model_hours"], r["stage"])),
        "new_roots": {
            "count": len(new_roots_raw),
            "model_hours": round(sum(float(r.get("model_hours") or 0) for r in new_roots_raw), 2),
            "steps": sum(int(r.get("steps") or 0) for r in new_roots_raw),
            "titles": [r.get("title") for r in new_roots_raw[:10]],
        },
    }


def md_escape(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def md_code(text: Any) -> str:
    return "`" + md_escape(text).replace("`", "'") + "`"


def fmt_value(value: Any, decimals: int) -> str:
    if value is None:
        return "—"
    if decimals == 0:
        return f"{int(round(float(value))):,}"
    return f"{float(value):,.{decimals}f}"


def fmt_delta(value: Any, decimals: int) -> str:
    if value is None:
        return "—"
    if decimals == 0:
        num = int(round(float(value)))
        return f"{num:+,}"
    return f"{float(value):+,.{decimals}f}"


def render_markdown(snapshot: Dict[str, Any], *, top: int = 10) -> str:
    lines: List[str] = []
    source = snapshot.get("source") or {}
    scope = snapshot.get("scope") or {}
    m = snapshot["metrics"]
    lines.append(f"# Session efficiency retrospective — {ms_date(int(datetime.now(timezone.utc).timestamp() * 1000))}")
    lines.append("")
    lines.append(f"**Generated:** {snapshot.get('generated_at')}")
    lines.append(
        f"**Source:** adapter {md_code(source.get('adapter') or '?')}; store {md_code(source.get('store') or '?')}; "
        f"project {md_code(source.get('project_id') or 'n/a')}"
    )
    lines.append(
        f"**Scope:** {scope.get('roots', m['roots'])} roots + {scope.get('subagents', m['subagents'])} subagents = "
        f"{scope.get('sessions', m['sessions'])} sessions ({scope.get('date_start', '?')} → {scope.get('date_end', '?')}); "
        f"{scope.get('excluded_sessions_count', 0)} excluded session(s); "
        f"{scope.get('window_excluded_sessions', 0)} outside the window; stage map: "
        f"{'yes' if scope.get('has_stage_map') else 'no (single bucket)'}."
    )
    lines.append("")
    lines.append(
        "**Metric semantics.** Completed assistant steps only; model time is completion minus creation; "
        "tool calls union inline and part storage per message (adapter responsibility); tool time exists "
        "only where timing is present. Session span and `time_busy`/`time_idle` are not agent effort. "
        "Explicit skill calls are a floor, not a census."
    )
    lines.append("")

    comparison = snapshot.get("comparison")
    lines.append("## Snapshot metrics")
    lines.append("")
    if comparison:
        lines.append(
            f"Compared with snapshot generated `{comparison.get('previous_generated_at')}` "
            f"({comparison.get('new_roots', {}).get('count', 0)} new roots, "
            f"{comparison.get('new_roots', {}).get('model_hours', 0):.2f} model-h, "
            f"{comparison.get('new_roots', {}).get('steps', 0):,} steps)."
        )
        lines.append("")
        lines.append("| Metric | Previous | Current | Delta |")
        lines.append("|---|---:|---:|---:|")
        decimals_by_key = {k: d for k, _, d in DISPLAY_METRICS}
        for row in comparison.get("metrics", []):
            d = decimals_by_key.get(row["metric"], 1)
            lines.append(
                f"| {row['label']} | {fmt_value(row['previous'], d)} | {fmt_value(row['current'], d)} | "
                f"{fmt_delta(row['delta'], d)} |"
            )
    else:
        lines.append("| Metric | Value |")
        lines.append("|---|---:|")
        for key, label, decimals in DISPLAY_METRICS:
            if key in m:
                lines.append(f"| {label} | {fmt_value(m[key], decimals)} |")
    lines.append("")
    lines.append(
        f"Model time split: root {m['root_model_hours']:.2f} h / subagents {m['subagent_model_hours']:.2f} h "
        f"({pct(m['subagent_model_hours'], m['model_hours']):.1f}% subagent)."
    )
    lines.append("")

    lines.append("## Stage breakdown")
    lines.append("")
    if snapshot.get("stages"):
        lines.append(
            "| Stage | Roots | Subagents | Steps | Tools | Tools/step | Single-tool % | Model-h | Share | Explicit skills | Question s | Compactions |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for s in snapshot["stages"]:
            lines.append(
                f"| {md_escape(s['stage'])} | {s['roots']} | {s['subagents']} | {s['steps']:,} | "
                f"{s['tool_calls']:,} | {s['tools_per_step']:.2f} | {s['single_tool_share_pct']:.1f} | "
                f"{s['model_hours']:.2f} | {s['share_pct']:.1f}% | {s['explicit_skill_calls']} | "
                f"{s['question_seconds']:.1f} | {s['compactions']} |"
            )
        lines.append("")
        for s in snapshot["stages"][:4]:
            tops = ", ".join(f"{t['name']} x{t['calls']:,}" for t in s.get("top_tools", [])[:4])
            if tops:
                lines.append(f"- **{md_escape(s['stage'])}** top tools: {tops}.")
            if comparison:
                match = next((x for x in comparison.get("stages", []) if x["stage"] == s["stage"]), None)
                if match:
                    lines.append(
                        f"  - vs previous: {match['delta_model_hours']:+.2f} model-h "
                        f"(share {match['previous_share_pct']}% → {match['current_share_pct']}%)."
                    )
    else:
        lines.append("No stages computed.")
    if snapshot.get("unmapped_titles"):
        lines.append("")
        lines.append("Unmapped root titles (fell to the stage-map default): " + ", ".join(
            md_code(t) for t in snapshot["unmapped_titles"]
        ))
    lines.append("")

    lines.append("## Tool use and batching")
    lines.append("")
    lines.append(
        f"**Batching:** {m['tools_per_step']:.2f} tools/step against target ≥ {TARGET_TOOLS_PER_STEP}; "
        f"{m['single_tool_share_pct']:.1f}% single-tool steps, {m['multi_tool_share_pct']:.1f}% multi-tool, "
        f"{m['zero_tool_share_pct']:.1f}% zero-tool."
    )
    lines.append("")
    lines.append("| Tools in step | Steps | Share |")
    lines.append("|---:|---:|---:|")
    for row in snapshot["batching"]["histogram"]:
        lines.append(f"| {row['tools']} | {row['steps']:,} | {row['share_pct']:.1f}% |")
    lines.append("")
    if snapshot.get("tools"):
        lines.append("| Tool | Calls | Share | Measured tool time ° | Errors |")
        lines.append("|---|---:|---:|---:|---:|")
        for tool in snapshot["tools"]:
            lines.append(
                f"| {md_code(tool['name'])} | {tool['calls']:,} | {tool['share_pct']:.1f}% | "
                f"{tool['total_ms'] / 1000:.1f} s | {tool['errors']} |"
            )
        lines.append("")
        lines.append("° measured from timed tool rows only; absent timing is not zero execution time.")
        lines.append("")

    lines.append("## Signals")
    lines.append("")
    q = snapshot["questions"]
    lines.append(
        f"- **Question blocking:** {q['calls']} calls, {q['timed_calls']} timed, "
        f"{q['total_seconds'] / 60:.1f} min total ({q['total_seconds']:.1f} s), mean {q['mean_seconds']:.1f} s, "
        f"p50 {q['p50_seconds']:.1f} s, {q['slow_over_60s']} over 60 s."
    )
    comp = snapshot["compactions"]
    lines.append(
        f"- **Compactions:** {comp['total']} across {comp['sessions_with_compaction']} sessions "
        f"({comp['per_100_steps']:.2f} per 100 steps)."
    )
    skills = snapshot.get("skills") or []
    skills_text = ", ".join(
        f"{md_code(s['skill'])} x{s['calls']} ({s['roots']} roots)" for s in skills[:8]
    ) or "none observed"
    lines.append(
        f"- **Explicit skill calls:** {m['explicit_skill_calls']} across {m['skill_roots']}/{m['roots']} roots "
        f"({m['skill_roots_pct']:.1f}%): {skills_text}. Floor, not a census."
    )
    errs = snapshot.get("errors") or {}
    err_text = ", ".join(f"{md_code(e['tool'])} x{e['errors']}" for e in errs.get("by_tool", [])[:5]) or "none"
    lines.append(
        f"- **Tool errors:** {m['tool_errors']} in {m['tool_calls']:,} calls "
        f"({m['tool_error_rate_pct']:.2f}%); leaders: {err_text}."
    )
    lines.append(
        f"- **Subagents:** {m['low_step_subagents_lt20']} did fewer than 20 completed steps."
    )
    shell = snapshot["shell_commands"]
    lines.append(
        f"- **Shell repetition:** {shell['repeated_calls']} of {shell['total_calls']} shell calls "
        f"({shell['repeated_share_pct']:.1f}%) repeat an exact command; "
        f"{shell['unique_commands']} unique command heads."
    )
    if shell.get("top_repeated"):
        lines.append("")
        lines.append("| Repeated shell command (first 200 chars) | Calls | Sessions | Roots |")
        lines.append("|---|---:|---:|---:|")
        for cmd in shell["top_repeated"][:8]:
            lines.append(
                f"| {md_code(cmd['command'][:140])} | {cmd['calls']} | {cmd['sessions']} | {cmd['roots']} |"
            )
    lines.append("")
    notes = snapshot.get("adapter_notes") or {}
    if notes:
        lines.append("**Adapter notes:** " + ", ".join(f"{k}={v}" for k, v in sorted(notes.items())))
        lines.append("")

    lines.append("## Ranked harness edit candidates")
    lines.append("")
    edits = snapshot.get("harness_edits") or []
    if not edits:
        lines.append("No rule-based candidate crossed its threshold; inspect the metrics and stage table for a judgement call.")
    for edit in edits:
        lines.append(f"### {edit['rank']}. {edit['title']}")
        lines.append("")
        lines.append(f"- **Evidence:** {edit['evidence']}")
        lines.append(f"- **Target:** {edit['target']}")
        lines.append(f"- **Candidate edit:** {edit['action']}")
        lines.append(
            f"- **Proof metric:** `{edit['proof_metric']}` baseline {edit['baseline']} → target {edit['target_value']}"
        )
        lines.append(f"- **Validation:** {edit['validation']}")
        if edit.get("caution"):
            lines.append(f"- **Caution:** {edit['caution']}")
        lines.append("")
    lines.append(
        "Before applying: check AGENTS.md, skills, scripts and gates for an existing home; prefer a "
        "deterministic script/gate to prose where possible; record the accepted edit and proof metric."
    )
    lines.append("")

    lines.append(f"## Top {min(top, len(snapshot.get('roots', [])))} root sessions")
    lines.append("")
    lines.append("| Root session | Stage | Date | Subagents | Steps | Tools/step | Model-h | Single-tool % |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|")
    for r in snapshot.get("roots", [])[:top]:
        lines.append(
            f"| {md_escape(r['title'])} | {md_escape(r['stage'])} | {r['date']} | {r['subagents']} | "
            f"{r['steps']:,} | {r['tools_per_step']:.2f} | {r['model_hours']:.2f} | "
            f"{r['single_tool_share_pct']:.1f} |"
        )
    lines.append("")

    lines.append("## Reproduction")
    lines.append("")
    adapter = source.get("adapter") or "opencode"
    if adapter == "opencode":
        lines.append("```bash")
        lines.append(
            f"python3 scripts/session_retro.py --adapter opencode --db {md_escape(source.get('store') or '<store>')} \\\n"
            f"  --project-id {md_escape(source.get('project_id') or '<project>')} \\\n"
            "  --exclude-session \"${OPENCODE_SESSION_ID:-}\" --stage-map stage-map.json \\\n"
            "  --out snapshot.json --report report.md"
        )
        lines.append("```")
    else:
        lines.append("```bash")
        lines.append(
            "python3 scripts/session_retro.py --adapter export --input export.json \\\n"
            "  --stage-map stage-map.json --out snapshot.json --report report.md"
        )
        lines.append("```")
    lines.append("")
    return "\n".join(lines)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evidence-based coding-agent session efficiency retrospective.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  session_retro.py --list-projects --db ~/.local/share/opencode/opencode.db\n"
            "  session_retro.py --project-id <id> --exclude-session \"$OPENCODE_SESSION_ID\" \\\n"
            "      --stage-map stage-map.json --compare previous.json --out snapshot.json --report report.md\n"
            "  session_retro.py --adapter export --input export.json --out snapshot.json\n"
        ),
    )
    parser.add_argument("--adapter", choices=("opencode", "export"), default="opencode")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="OpenCode SQLite store (read-only)")
    parser.add_argument("--input", help="normalized schema_version=1 JSON export (implies --adapter export)")
    parser.add_argument("--project-id", help="OpenCode project_id to scope (never filter by directory)")
    parser.add_argument("--list-projects", action="store_true", help="list OpenCode projects and exit")
    parser.add_argument(
        "--exclude-session",
        action="append",
        default=[],
        help="session id (or comma-separated ids) to exclude with descendants; repeatable",
    )
    parser.add_argument("--exclude-title", action="append", default=[], help="exact session title to exclude; repeatable")
    parser.add_argument("--since", help="include roots created on/after YYYY-MM-DD or ISO timestamp (UTC)")
    parser.add_argument("--until", help="include roots created up to YYYY-MM-DD (inclusive) or ISO timestamp")
    parser.add_argument("--stage-map", help="JSON stage map: by_id, by_title, rules, default")
    parser.add_argument("--compare", help="previous snapshot JSON to diff against")
    parser.add_argument("--out", help="write snapshot JSON here")
    parser.add_argument("--report", help="write Markdown report here")
    parser.add_argument("--json", action="store_true", help="print snapshot JSON to stdout")
    parser.add_argument("--top", type=int, default=10, help="top roots/tools/commands to show (default 10)")
    parser.add_argument("--suggestions", type=int, default=5, help="max ranked harness edits (default 5)")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    db_path = Path(args.db).expanduser()
    if args.list_projects:
        rows = list_opencode_projects(db_path)
        print(f"{'project_id':44} {'roots':>6} {'sessions':>8}  last_updated")
        for row in rows:
            print(
                f"{row['project_id']:44} {row['roots']:6d} {row['sessions']:8d}  {ms_date(row['updated_ms'])}"
            )
        return 0

    adapter = "export" if args.input else args.adapter
    if adapter == "export":
        if not args.input:
            raise ValueError("--adapter export needs --input PATH")
        export = load_normalized_export(Path(args.input))
    else:
        export = load_opencode_export(args)

    stage_map = load_stage_map(args.stage_map)
    snapshot = analyze_export(export, stage_map, top_n=max(1, args.top))

    # Clamp/edit the suggestion count without changing the raw candidate list too early.
    if args.suggestions < 1:
        snapshot["harness_edits"] = []
    else:
        edits = snapshot.get("harness_edits") or []
        for index, edit in enumerate(edits[: args.suggestions], start=1):
            edit["rank"] = index
        snapshot["harness_edits"] = edits[: args.suggestions]

    if args.compare:
        previous = json.loads(Path(args.compare).expanduser().read_text(encoding="utf-8"))
        if not isinstance(previous, dict) or "metrics" not in previous:
            raise ValueError("--compare file is not a session_retro snapshot (missing metrics)")
        snapshot["comparison"] = compare_snapshots(previous, snapshot)

    report = render_markdown(snapshot, top=max(1, args.top))
    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.report:
        report_path = Path(args.report).expanduser()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(snapshot, indent=2, ensure_ascii=False))
    elif args.report:
        print(f"wrote report: {Path(args.report).expanduser()}")
        if args.out:
            print(f"wrote snapshot: {Path(args.out).expanduser()}")
    else:
        print(report)
        if args.out:
            print(f"\nwrote snapshot: {Path(args.out).expanduser()}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)
    except Exception as exc:  # noqa: BLE001 - CLI boundary should print a clear error
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
