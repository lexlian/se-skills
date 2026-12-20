#!/usr/bin/env python3
"""Plan design checks for a UI change and validate its design-change record.

The skill is repository-neutral: each repository describes its architecture,
design sources, shared-fact owners and real checks once in
`.ui-design-change.json`. This tool never runs a project command and never
edits a repository. It makes two deterministic parts repeatable:

  plan   show the three design gates and their sources, select matching checks
         cheapest-first from the profile, show shared-fact owners, and list
         profile gaps or expensive checks deliberately not selected.
  check  validate a structured design-change record (JSON or Markdown) and
         reject contradictions such as `verified` with a blocked gate, missing
         gate mapping, a failed check, or missing not-verified/next-step fields.
  profile show a profile doctor report (sources, owners, layers, reachability,
         gate coverage, commands) or scaffold a starter profile (`init`).

Exit codes: 0 success/valid, 1 invalid record/doctor finding, 2 usage/profile/load error.
"""

from __future__ import annotations

import argparse
import glob as globlib
import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = 1
COST_ORDER = {"targeted": 0, "package": 1, "full": 2}
VALID_MODES = ("design", "mockup", "token", "copy", "a11y")
VALID_GATE_IDS = ("information_model", "design_source", "style_consistency")
VALID_CHECK_GATES = VALID_GATE_IDS + ("cross-cutting",)
VALID_RESULTS = ("pass", "fail", "not-run", "skipped", "not-applicable")
VALID_SYNC_DIRECTIONS = ("app->mockup", "mockup->app", "bidirectional")
VALID_GATE_VERDICTS = {
    "information_model": ("compliant", "blocked", "not_assessed"),
    "design_source": ("updated", "not_applicable", "blocked", "not_assessed"),
    "style_consistency": (
        "consistent",
        "changed_with_contract",
        "not_applicable",
        "blocked",
        "not_assessed",
    ),
}
GATE_LABELS = {
    "information_model": "Information model",
    "design_source": "Mock-up and design source",
    "style_consistency": "Style consistency",
}
GATE_QUESTIONS = {
    "information_model": (
        "Does every affected screen, field, action and state map to "
        "architecture-owned entities, ownership, capabilities and API operations?"
    ),
    "design_source": (
        "Did the mock-up/design source, screen manifest/IA and owning docs move "
        "with the change using the right owner and sync direction?"
    ),
    "style_consistency": (
        "Does the change reuse the recorded tokens, primitives, themes and states "
        "instead of adding a local dialect?"
    ),
}
PROFILE_NAME = ".ui-design-change.json"
USAGE = (
    "usage:\n"
    "  design_plan.py plan --repo DIR [--profile FILE] --changed PATH ...\n"
    "       [--flag FLAG ...] [--mode design|mockup|token|copy|a11y] [--json]\n"
    "  design_plan.py check RECORD [--format auto|json|md] [--plan PLAN.json] [--json]\n"
    "  design_plan.py profile --repo DIR [--profile FILE] [--json]\n"
    "  design_plan.py profile init --repo DIR [--profile FILE] [--force]\n"
)
VALID_RECORD_FORMATS = ("auto", "json", "md")
PROOF_TEXT = {
    "design": (
        "Map every affected screen, region, field, action and state to "
        "architecture-owned entities, ownership, capabilities and API operations; "
        "update the mock-up/design source and style contract; run the selected "
        "checks and record all three gates."
    ),
    "mockup": (
        "Confirm the mock-up/design-source change still matches the architecture/API "
        "model and recorded style contract; update the owning mock-up, specimen and "
        "design/IA doc; run mock-up/doc checks without claiming shipped app UI changed."
    ),
    "token": (
        "Prove the token/theme/shared-component change updates every affected theme "
        "block, mock-up/specimen and design-system doc, and preserves style, a11y and "
        "touched-screen consistency."
    ),
    "copy": (
        "Confirm the copy/label/state change matches architecture/API facts; update "
        "the single copy owner, mock-up and docs; run style/doc checks for affected "
        "surfaces."
    ),
    "a11y": (
        "Prove the accessibility or responsive change with targeted component checks, "
        "a11y checks and a browser walk when the flow warrants; update the design "
        "contract if a rule changed."
    ),
}
VERDICT_RULE = (
    "Verification: verified only when all three design gates pass (information "
    "model compliant; mock-up/design source updated or explicitly not applicable; "
    "style consistency confirmed) and every required check passes; otherwise "
    "Verification: not verified with the gate/check gap, residual risk and next step."
)


class UsageError(Exception):
    """Invalid CLI arguments or unreadable input."""


class ProfileError(Exception):
    """Malformed or missing design-change profile."""


def normalize_relpath(path: str, repo: Path) -> str:
    """Normalize a changed path to POSIX form relative to `repo`."""
    raw = path.strip().replace("\\", "/")
    if raw == "":
        raise UsageError("empty changed path")
    candidate = Path(raw)
    if candidate.is_absolute():
        try:
            raw = str(candidate.resolve().relative_to(repo.resolve()))
        except ValueError as exc:
            raise UsageError(f"changed path is outside the repository: {path}") from exc
    else:
        while raw.startswith("./"):
            raw = raw[2:]
        parts: List[str] = []
        for part in raw.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                raise UsageError(f"changed path escapes repository: {path}")
            parts.append(part)
        raw = "/".join(parts)
    if raw == "":
        raise UsageError(f"empty changed path: {path}")
    return raw


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate the documented path-glob subset to an anchored regex.

    `**` spans directories, `*` and `?` stay within one path segment. A leading
    `**/` also matches files at the repository root.
    """
    pat = pattern.strip().replace("\\", "/")
    while pat.startswith("./"):
        pat = pat[2:]
    out: List[str] = ["^"]
    index = 0
    while index < len(pat):
        char = pat[index]
        if char == "*":
            if index + 1 < len(pat) and pat[index + 1] == "*":
                if index + 2 < len(pat) and pat[index + 2] == "/":
                    out.append("(?:.*/)?")
                    index += 3
                else:
                    out.append(".*")
                    index += 2
                continue
            out.append("[^/]*")
            index += 1
            continue
        if char == "?":
            out.append("[^/]")
            index += 1
            continue
        out.append(re.escape(char))
        index += 1
    out.append("$")
    return re.compile("".join(out))


def path_matches(pattern: str, path: str) -> bool:
    return bool(glob_to_regex(pattern).match(path))


def _is_repo_relative_pattern(value: str) -> bool:
    text = value.strip().replace("\\", "/")
    if text == "" or text.startswith("/"):
        return False
    while text.startswith("./"):
        text = text[2:]
    if text == "":
        return False
    return ".." not in text.split("/")


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _require_string(value: Any, where: str, errors: List[str], allow_empty: bool = False) -> None:
    if not isinstance(value, str) or (not allow_empty and value.strip() == ""):
        errors.append(f"{where} must be a {'string' if allow_empty else 'non-empty string'}")


def _string_list(value: Any, where: str, errors: List[str], required: bool = True) -> None:
    if value is None and not required:
        return
    if not isinstance(value, list):
        errors.append(f"{where} must be a list")
        return
    for index, item in enumerate(value):
        if not _non_empty_string(item):
            errors.append(f"{where}[{index}] must be a non-empty string")


def _validate_when(when: Any, where: str, errors: List[str]) -> None:
    if when is None:
        return
    if not isinstance(when, dict):
        errors.append(f"{where} must be an object")
        return
    unknown = set(when) - {"paths", "flags", "always"}
    if unknown:
        errors.append(f"{where} has unknown field(s): {', '.join(sorted(unknown))}")
    for field in ("paths", "flags"):
        if field in when:
            values = when[field]
            if not isinstance(values, list) or any(not _non_empty_string(item) for item in values):
                errors.append(f"{where}.{field} must be a list of non-empty strings")
            elif field == "paths":
                for pattern in values:
                    if not _is_repo_relative_pattern(pattern):
                        errors.append(f"{where}.paths contains a non repo-relative pattern: {pattern}")
    if "always" in when and not isinstance(when["always"], bool):
        errors.append(f"{where}.always must be a boolean")


def validate_profile(profile: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(profile, dict):
        return ["profile must be a JSON object"]
    if profile.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"profile.schema_version must be {SCHEMA_VERSION}")
    if "project" in profile and not isinstance(profile["project"], str):
        errors.append("profile.project must be a string")

    gates = profile.get("gates")
    if not isinstance(gates, dict):
        errors.append("profile.gates must be an object with information_model, design_source and style_consistency")
    else:
        unknown = set(gates) - set(VALID_GATE_IDS)
        if unknown:
            errors.append(f"profile.gates has unknown gate(s): {', '.join(sorted(unknown))}")
        for gate_id in VALID_GATE_IDS:
            where = f"profile.gates.{gate_id}"
            gate = gates.get(gate_id)
            if not isinstance(gate, dict):
                errors.append(f"{where} must be an object")
                continue
            unknown_gate_fields = set(gate) - {"sources", "notes"}
            if unknown_gate_fields:
                errors.append(f"{where} has unknown field(s): {', '.join(sorted(unknown_gate_fields))}")
            sources = gate.get("sources")
            if not isinstance(sources, list) or not sources:
                errors.append(f"{where}.sources must be a non-empty list")
            else:
                for index, source in enumerate(sources):
                    if not _non_empty_string(source):
                        errors.append(f"{where}.sources[{index}] must be a non-empty string")
                    elif not _is_repo_relative_pattern(source):
                        errors.append(f"{where}.sources contains a non repo-relative path: {source}")
            if "notes" in gate and gate["notes"] is not None and not isinstance(gate["notes"], str):
                errors.append(f"{where}.notes must be a string when present")

    owners = profile.get("owners")
    if owners is not None:
        if not isinstance(owners, list):
            errors.append("profile.owners must be a list")
        else:
            seen_facts: set[str] = set()
            for index, owner in enumerate(owners):
                where = f"profile.owners[{index}]"
                if not isinstance(owner, dict):
                    errors.append(f"{where} must be an object")
                    continue
                unknown_owner_fields = set(owner) - {"fact", "source", "mirrors", "sync", "notes"}
                if unknown_owner_fields:
                    errors.append(f"{where} has unknown field(s): {', '.join(sorted(unknown_owner_fields))}")
                fact = owner.get("fact")
                if not _non_empty_string(fact):
                    errors.append(f"{where}.fact must be a non-empty string")
                elif fact in seen_facts:
                    errors.append(f"{where}.fact duplicate: {fact}")
                else:
                    seen_facts.add(fact)
                source = owner.get("source")
                if not _non_empty_string(source):
                    errors.append(f"{where}.source must be a non-empty string")
                elif not _is_repo_relative_pattern(source):
                    errors.append(f"{where}.source must be repo-relative: {source}")
                mirrors = owner.get("mirrors")
                if mirrors is not None:
                    _string_list(mirrors, f"{where}.mirrors", errors)
                    if isinstance(mirrors, list):
                        for mirror in mirrors:
                            if _non_empty_string(mirror) and not _is_repo_relative_pattern(mirror):
                                errors.append(f"{where}.mirrors contains a non repo-relative path: {mirror}")
                sync = owner.get("sync")
                if sync is not None:
                    if not isinstance(sync, dict):
                        errors.append(f"{where}.sync must be an object")
                    else:
                        unknown_sync = set(sync) - {"direction", "command", "check"}
                        if unknown_sync:
                            errors.append(f"{where}.sync has unknown field(s): {', '.join(sorted(unknown_sync))}")
                        if sync.get("direction") not in VALID_SYNC_DIRECTIONS:
                            errors.append(
                                f"{where}.sync.direction must be one of {'|'.join(VALID_SYNC_DIRECTIONS)}"
                            )
                        _require_string(sync.get("command"), f"{where}.sync.command", errors)
                        if "check" in sync and sync["check"] is not None:
                            _require_string(sync["check"], f"{where}.sync.check", errors)
                if "notes" in owner and owner["notes"] is not None and not isinstance(owner["notes"], str):
                    errors.append(f"{where}.notes must be a string when present")

    checks = profile.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("profile.checks must be a non-empty list")
        return errors
    seen_ids: set[str] = set()
    for index, check in enumerate(checks):
        where = f"profile.checks[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{where} must be an object")
            continue
        check_id = check.get("id")
        if not _non_empty_string(check_id):
            errors.append(f"{where}.id must be a non-empty string")
        elif check_id in seen_ids:
            errors.append(f"{where}.id duplicate: {check_id}")
        else:
            seen_ids.add(check_id)
        _require_string(check.get("command"), f"{where}.command", errors)
        gate = check.get("gate")
        if gate not in VALID_CHECK_GATES:
            errors.append(f"{where}.gate must be one of {'|'.join(VALID_CHECK_GATES)}")
        if check.get("cost") not in COST_ORDER:
            errors.append(f"{where}.cost must be one of targeted|package|full")
        if "kind" in check and not _non_empty_string(check["kind"]):
            errors.append(f"{where}.kind must be a non-empty string")
        if "proves" in check and not isinstance(check["proves"], str):
            errors.append(f"{where}.proves must be a string")
        _validate_when(check.get("when"), f"{where}.when", errors)

    layers = profile.get("layers")
    if layers is not None:
        if not isinstance(layers, list):
            errors.append("profile.layers must be a list")
        else:
            for index, layer in enumerate(layers):
                if not isinstance(layer, dict):
                    errors.append(f"profile.layers[{index}] must be an object")
                    continue
                for key in ("name", "when", "check"):
                    if not _non_empty_string(layer.get(key)):
                        errors.append(f"profile.layers[{index}].{key} must be a non-empty string")
    return errors


def load_profile(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise ProfileError(
            f"profile not found: {path}. Create {PROFILE_NAME} for this repository "
            "(see references/repo-profile.md) or pass --profile."
        )
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProfileError(f"invalid JSON in profile {path}: {exc}") from exc
    errors = validate_profile(profile)
    if errors:
        raise ProfileError("invalid profile: " + "; ".join(errors))
    return profile


def match_check(check: Dict[str, Any], changed: Sequence[str], flags: Iterable[str]) -> Optional[str]:
    """Return a match reason when a check applies, else None."""
    when = check.get("when") or {}
    if when.get("always") is True:
        return "always selected by profile"
    flag_set = {flag.lower() for flag in flags}
    for path in changed:
        for pattern in when.get("paths", []):
            if path_matches(pattern, path):
                return f"path {path} matched {pattern}"
    for flag in when.get("flags", []):
        if flag.lower() in flag_set:
            return f"risk flag {flag.lower()} selected"
    return None


def source_exists(repo: Path, spec: str) -> bool:
    """Return True when a repo-relative source path or glob exists."""
    text = spec.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    if any(char in text for char in "*?["):
        pattern = str(repo / text)
        return any(Path(match).exists() for match in globlib.glob(pattern, recursive=True))
    return (repo / text).exists()


def _package_scripts(repo: Path) -> Dict[str, str]:
    manifest = repo / "package.json"
    if not manifest.is_file():
        return {}
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if not isinstance(scripts, dict):
        return {}
    return {key: value for key, value in scripts.items() if isinstance(key, str) and isinstance(value, str)}


def _make_targets(repo: Path, filename: str) -> set[str]:
    path = repo / filename
    if not path.is_file():
        return set()
    targets: set[str] = set()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return targets
    pattern = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\s+[^:=]*)?:(?!=)")
    for line in lines:
        if line.startswith(("\t", " ", "#")):
            continue
        match = pattern.match(line)
        if match:
            targets.add(match.group(1))
    return targets


def _strip_command_prefix(tokens: List[str]) -> List[str]:
    index = 0
    while index < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[index]):
        index += 1
    return tokens[index:]


def static_command_check(repo: Path, command: str) -> Dict[str, Any]:
    """Check a profile command against statically discoverable repo facts.

    Returns `status` = ok | missing | unverified and a human-readable detail.
    It never executes the command.
    """
    result: Dict[str, Any] = {"command": command, "status": "unverified", "detail": ""}
    try:
        tokens = _strip_command_prefix(shlex.split(command))
    except ValueError as exc:
        result.update(status="missing", detail=f"cannot parse command: {exc}")
        return result
    if not tokens:
        result.update(status="missing", detail="empty command")
        return result
    head = tokens[0]
    scripts = _package_scripts(repo)

    def check_script_name(name: str, manager: str) -> Dict[str, Any]:
        if not scripts:
            return {"command": command, "status": "unverified", "detail": "no package.json scripts map"}
        if name in scripts:
            return {"command": command, "status": "ok", "detail": f"package.json script `{name}` exists"}
        return {
            "command": command,
            "status": "missing",
            "detail": f"{manager} script `{name}` is not defined in package.json",
        }

    def check_local_file(value: str) -> Optional[Dict[str, Any]]:
        if value.startswith("-") or value in ("-m", "-c"):
            return None
        if value.startswith(("http://", "https://", "-")):
            return None
        looks_like_file = value.endswith((".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".sh")) or "/" in value
        if not looks_like_file:
            return None
        candidate = Path(value)
        target = candidate if candidate.is_absolute() else repo / candidate
        if target.exists():
            return {"command": command, "status": "ok", "detail": f"local path `{value}` exists"}
        return {"command": command, "status": "missing", "detail": f"local path `{value}` does not exist"}

    if head in ("npm", "pnpm", "yarn", "bun"):
        if len(tokens) >= 2 and tokens[1] == "run":
            if len(tokens) >= 3:
                return check_script_name(tokens[2], head)
            return {"command": command, "status": "missing", "detail": f"{head} run needs a script name"}
        if len(tokens) >= 2 and tokens[1] in ("test", "start"):
            if not scripts:
                return result
            return check_script_name(tokens[1], head)
        if len(tokens) >= 2 and tokens[1].startswith("--"):
            # e.g. pnpm --filter pkg build: cannot statically resolve safely.
            return {"command": command, "status": "unverified", "detail": "package-manager flags require execution to verify"}
        if len(tokens) >= 2:
            file_result = check_local_file(tokens[1])
            if file_result is not None:
                return file_result
            return check_script_name(tokens[1], head)
        return result
    if head in ("node", "bun", "deno"):
        for token in tokens[1:]:
            if token.startswith("-"):
                continue
            file_result = check_local_file(token)
            if file_result is not None:
                return file_result
            result.update(status="unverified", detail="no local script path found")
            return result
        return result
    if head in ("python", "python3"):
        if len(tokens) >= 2 and tokens[1] == "-m":
            return result
        for token in tokens[1:]:
            if token.startswith("-"):
                continue
            file_result = check_local_file(token)
            if file_result is not None:
                return file_result
            result.update(status="unverified", detail="python module or inline command is not statically checkable")
            return result
        return result
    if head in ("bash", "sh", "zsh"):
        for token in tokens[1:]:
            if token.startswith("-"):
                continue
            file_result = check_local_file(token)
            if file_result is not None:
                return file_result
            break
        return result
    if head in ("make", "just"):
        tokens_after = [token for token in tokens[1:] if not token.startswith("-") and "=" not in token]
        if not tokens_after:
            return {"command": command, "status": "ok", "detail": f"{head} default target (not statically listed)"}
        target = tokens_after[0]
        targets = _make_targets(repo, "Makefile" if head == "make" else "justfile")
        if not targets:
            return {"command": command, "status": "unverified", "detail": f"no {head} file/targets found"}
        if target in targets:
            return {"command": command, "status": "ok", "detail": f"{head} target `{target}` exists"}
        return {"command": command, "status": "missing", "detail": f"{head} target `{target}` is not declared"}
    file_result = check_local_file(head)
    if file_result is not None:
        return file_result
    if head in ("pytest", "vitest", "tsc", "ruff", "mypy", "oxlint", "eslint", "go", "cargo", "python3"):
        return result
    return result


def sample_path_from_pattern(pattern: str) -> str:
    """Turn a documented path glob into one concrete repo-relative sample."""
    text = pattern.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    text = text.replace("**/", "sample/").replace("**", "sample/file")
    text = text.replace("*", "sample").replace("?", "a")
    return text or "sample"


def doctor_profile(repo: Path, profile: Dict[str, Any], profile_path: Path) -> Dict[str, Any]:
    """Validate a loaded profile beyond schema: sources, owners, layers, coverage, commands."""
    errors: List[str] = list(validate_profile(profile))
    warnings: List[str] = []
    command_results: List[Dict[str, Any]] = []
    if errors:
        return {
            "schema_version": SCHEMA_VERSION,
            "profile": str(profile_path),
            "valid": False,
            "errors": errors,
            "warnings": warnings,
            "command_checks": command_results,
            "gates": [],
            "owners": [],
        }

    checks = profile["checks"]
    check_ids = {check["id"] for check in checks}
    known_gates = list(VALID_GATE_IDS)

    for gate_id in VALID_GATE_IDS:
        gate = profile["gates"][gate_id]
        for source in gate["sources"]:
            if not source_exists(repo, source):
                errors.append(f"gate {gate_id}: source not found: {source}")

    owners = profile.get("owners", [])
    for owner in owners:
        fact = owner["fact"]
        if not source_exists(repo, owner["source"]):
            errors.append(f"owner {fact}: source not found: {owner['source']}")
        for mirror in owner.get("mirrors", []):
            if not source_exists(repo, mirror):
                errors.append(f"owner {fact}: mirror not found: {mirror}")
        sync = owner.get("sync")
        if isinstance(sync, dict):
            for field in ("command", "check"):
                command = sync.get(field)
                if isinstance(command, str) and command.strip():
                    result = static_command_check(repo, command)
                    result["where"] = f"owner {fact}.sync.{field}"
                    command_results.append(result)
                    if result["status"] == "missing":
                        errors.append(f"owner {fact}.sync.{field}: {result['detail']}")

    seen_commands: Dict[str, str] = {}
    reachable: Dict[str, bool] = {}
    for check in checks:
        check_id = check["id"]
        when = check.get("when") or {}
        has_condition = bool(when.get("paths") or when.get("flags")) or when.get("always") is True
        if not has_condition:
            errors.append(
                f"check {check_id} can never match: add when.paths, when.flags or when.always: true"
            )
            reachable[check_id] = False
        else:
            probe_paths = [sample_path_from_pattern(pattern) for pattern in when.get("paths", [])]
            probe_flags = list(when.get("flags", []))
            matched = False
            if when.get("always") is True:
                matched = True
            elif probe_paths and match_check(check, probe_paths, []) is not None:
                matched = True
            elif probe_flags and match_check(check, [], probe_flags) is not None:
                matched = True
            if not matched:
                # Last-resort check of path globs themselves.
                matched = any(
                    path_matches(pattern, sample_path_from_pattern(pattern))
                    for pattern in when.get("paths", [])
                ) and bool(when.get("paths"))
            if not matched:
                errors.append(f"check {check_id} declares match conditions but none can select it")
            reachable[check_id] = matched
        command = check["command"]
        result = static_command_check(repo, command)
        result["where"] = f"check {check_id}"
        command_results.append(result)
        if result["status"] == "missing":
            errors.append(f"check {check_id}: {result['detail']}")
        if command in seen_commands and seen_commands[command] != check_id:
            warnings.append(f"checks {seen_commands[command]} and {check_id} share command `{command}`")
        else:
            seen_commands[command] = check_id

    layers = profile.get("layers") or []
    for index, layer in enumerate(layers):
        name = layer.get("name", f"layers[{index}]")
        raw_ids = layer.get("check", "")
        tokens = [part.strip() for part in re.split(r"[,\s]+", raw_ids) if part.strip()]
        for token in tokens:
            if token not in check_ids:
                errors.append(f"layer {name}: references unknown check `{token}`")

    gates_out: List[Dict[str, Any]] = []
    for gate_id in VALID_GATE_IDS:
        gate_checks = [check for check in checks if check["gate"] == gate_id]
        check_list = [check["id"] for check in gate_checks]
        if not check_list:
            errors.append(f"gate {gate_id}: no checks defined in profile")
        path_checks = [
            check["id"]
            for check in gate_checks
            if (check.get("when") or {}).get("always") is True or (check.get("when") or {}).get("paths")
        ]
        flag_only = [check["id"] for check in gate_checks if check["id"] not in path_checks]
        if gate_checks and not path_checks:
            warnings.append(
                f"gate {gate_id}: checks {', '.join(check_list)} are reachable only through risk flags"
            )
        elif flag_only:
            warnings.append(
                f"gate {gate_id}: checks {', '.join(flag_only)} are reachable only through risk flags"
            )
        gates_out.append(
            {
                "id": gate_id,
                "check_ids": check_list,
                "path_checks": path_checks,
                "flag_only_checks": flag_only,
                "probes": [
                    {"check": check["id"], "reachable": reachable.get(check["id"], False)}
                    for check in gate_checks
                ],
            }
        )
    for check in checks:
        if not (check.get("proves") or "").strip():
            warnings.append(f"check {check['id']}: no `proves` statement")
    return {
        "schema_version": SCHEMA_VERSION,
        "profile": str(profile_path),
        "project": profile.get("project", ""),
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "command_checks": command_results,
        "gates": gates_out,
        "owners": owners,
        "check_count": len(checks),
        "layer_count": len(layers),
        "known_gates": known_gates,
    }


def format_doctor(report: Dict[str, Any]) -> str:
    title = report.get("project") or "repository"
    lines = [
        f"Design-change profile doctor: {title}",
        f"Profile: {report['profile']}",
        f"Status: {'ok' if report['valid'] else 'invalid'}",
        "",
        "Gates:",
    ]
    if report["gates"]:
        for gate in report["gates"]:
            checks = ", ".join(gate["check_ids"]) or "(none)"
            lines.append(f"- {gate['id']}: checks {checks}")
            if gate["flag_only_checks"]:
                lines.append(
                    f"    flag-only: {', '.join(gate['flag_only_checks'])}"
                )
    else:
        lines.append("- (not evaluated: schema errors)")
    lines.append("")
    lines.append("Commands:")
    if report["command_checks"]:
        for item in report["command_checks"]:
            where = item.get("where", "")
            prefix = f"{where}: " if where else ""
            lines.append(f"- [{item['status']}] {prefix}`{item['command']}` — {item['detail']}")
    else:
        lines.append("- (none)")
    lines.append("")
    lines.append("Errors:")
    if report["errors"]:
        lines.extend(f"- {error}" for error in report["errors"])
    else:
        lines.append("- none")
    lines.append("")
    lines.append("Warnings:")
    if report["warnings"]:
        lines.extend(f"- {warning}" for warning in report["warnings"])
    else:
        lines.append("- none")
    return "\n".join(lines) + "\n"


_IGNORED_SCAN_DIRS = {".git", "node_modules", "lib", "dist", "build", "coverage", ".next", ".venv", "vendor"}


def _first_existing(repo: Path, candidates: Sequence[str]) -> List[str]:
    found: List[str] = []
    for candidate in candidates:
        if any(char in candidate for char in "*?["):
            matches = sorted(globlib.glob(str(repo / candidate), recursive=True))
            for match in matches:
                try:
                    rel = Path(match).resolve().relative_to(repo.resolve()).as_posix()
                except ValueError:
                    continue
                if any(part in _IGNORED_SCAN_DIRS for part in Path(rel).parts):
                    continue
                if (repo / rel).is_file() and rel not in found:
                    found.append(rel)
        elif (repo / candidate).exists() and candidate not in found:
            found.append(candidate)
    return found


def _detect_package_manager(repo: Path) -> str:
    if (repo / "pnpm-lock.yaml").is_file():
        return "pnpm"
    if (repo / "bun.lock").is_file() or (repo / "bun.lockb").is_file():
        return "bun"
    if (repo / "yarn.lock").is_file():
        return "yarn"
    return "npm"


def _starter_check(name: str, command: str, manager: str = "") -> Dict[str, Any]:
    lower = name.lower()
    if lower in ("verify:all", "verify", "all", "check"):
        cost = "full"
    elif lower.startswith(("test", "typecheck", "lint", "verify")):
        cost = "package" if lower.startswith("verify") else "targeted"
    else:
        cost = "targeted"
    if any(token in lower for token in ("model", "contract", "schema", "openapi")):
        gate = "information_model"
        kind = "model"
        when = {"paths": ["**/openapi.*", "**/domain-model.*", "src/**", "packages/**"], "flags": ["model", "contract", "schema"]}
    elif any(token in lower for token in ("mockup", "design", "ia")):
        gate = "design_source"
        kind = "mockup"
        when = {"paths": ["docs/mockups/**", "docs/design/**", "**/manifest.json"], "flags": ["mockup", "design-source"]}
    elif any(token in lower for token in ("style", "theme", "token", "a11y", "lint")):
        gate = "style_consistency"
        kind = "style"
        when = {"paths": ["src/**", "styles/**", "packages/**", "docs/mockups/**"], "flags": ["style", "tokens", "theme", "a11y"]}
    elif any(token in lower for token in ("doc", "link")):
        gate = "design_source"
        kind = "docs"
        when = {"paths": ["docs/**", "README.md"], "flags": ["docs"]}
    elif lower.startswith("typecheck"):
        gate = "cross-cutting"
        kind = "typecheck"
        when = {"paths": ["src/**", "packages/**", "scripts/**"], "flags": ["typecheck"]}
    elif lower.startswith("lint"):
        gate = "cross-cutting"
        kind = "lint"
        when = {"paths": ["src/**", "packages/**", "scripts/**"], "flags": ["lint"]}
    elif lower in ("verify:all", "verify", "all", "check"):
        gate = "cross-cutting"
        kind = "aggregate"
        when = {"flags": ["shared-seam", "full", "release", "theme-contract", "manifest-contract"]}
    else:
        gate = "cross-cutting"
        kind = "test"
        when = {"paths": ["src/**", "tests/**", "packages/**"], "flags": ["test"]}
    return {
        "id": re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-") or "check",
        "command": command,
        "kind": kind,
        "gate": gate,
        "cost": cost,
        "proves": f"starter mapping for `{name}`; replace with the real invariant this check proves",
        "when": when,
    }


def scaffold_profile(repo: Path) -> Dict[str, Any]:
    """Build a starter profile from docs and commands discovered in `repo`."""
    model_sources = _first_existing(
        repo,
        [
            "docs/architecture.md",
            "docs/architecture/*.md",
            "docs/domain-model.json",
            "docs/domain-model.md",
            "docs/domain-model.yaml",
            "docs/openapi.json",
            "docs/openapi.yaml",
            "docs/information-architecture.md",
            "docs/ia.md",
            "**/manifest.json",
        ],
    ) or ["docs/architecture.md"]
    design_sources = _first_existing(
        repo,
        [
            "docs/mockups/*.html",
            "docs/mockups/*.svg",
            "docs/information-architecture.md",
            "docs/ia.md",
            "docs/design/*.md",
            "docs/design/README.md",
            "**/manifest.json",
        ],
    ) or ["docs/mockups"]
    style_sources = _first_existing(
        repo,
        [
            "docs/design-system.md",
            "docs/design-system/*.md",
            "src/styles/tokens.css",
            "styles/tokens.css",
            "src/**/*.css",
            "packages/**/*.css",
            "templates/_components.html",
        ],
    ) or ["docs/design-system.md"]
    gates = {
        "information_model": {
            "sources": model_sources,
            "notes": "TODO: architecture, domain model, API contract and IA/screen manifest sources.",
        },
        "design_source": {
            "sources": design_sources,
            "notes": "TODO: mock-up/design source, IA and screen manifest owner and sync direction.",
        },
        "style_consistency": {
            "sources": style_sources,
            "notes": "TODO: design system, tokens/themes and shared primitive sources.",
        },
    }
    owners: List[Dict[str, Any]] = []
    tokens = _first_existing(repo, ["src/styles/tokens.css", "styles/tokens.css", "src/**/tokens.css", "packages/**/tokens.css"])
    mockups = _first_existing(repo, ["docs/mockups/*.html", "docs/mockups/*.svg"])
    if tokens:
        owner: Dict[str, Any] = {"fact": "tokens", "source": tokens[0]}
        if mockups:
            owner["mirrors"] = mockups
        owners.append(owner)
    manifest = _first_existing(repo, ["src/ui/manifest.json", "**/manifest.json"])
    if manifest:
        owner = {"fact": "screen manifest and IA", "source": manifest[0]}
        ia = _first_existing(repo, ["docs/information-architecture.md", "docs/ia.md"])
        if ia:
            owner["mirrors"] = ia
        owners.append(owner)

    checks: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    manager = _detect_package_manager(repo)
    for name, body in sorted(_package_scripts(repo).items()):
        lower = name.lower()
        if not (
            lower.startswith(("test", "typecheck", "lint", "verify", "check", "docs"))
            or lower in ("all",)
            or any(token in lower for token in ("model", "contract", "mockup", "style", "a11y", "docs"))
        ):
            continue
        if lower in ("serve", "admin", "doctor", "keys", "config"):
            continue
        starter = _starter_check(name, f"{manager} run {name}", manager)
        if starter["id"] in seen_ids:
            continue
        seen_ids.add(starter["id"])
        checks.append(starter)
    if not checks:
        for target in sorted(_make_targets(repo, "Makefile")):
            lower = target.lower()
            if any(token in lower for token in ("test", "check", "verify", "lint", "build", "docs")):
                starter = _starter_check(target, f"make {target}")
                if starter["id"] not in seen_ids:
                    seen_ids.add(starter["id"])
                    checks.append(starter)
    if not checks:
        for candidate in _first_existing(repo, ["scripts/verify_*.py", "scripts/check_*.py", "scripts/*verify*.ts", "scripts/*verify*.mjs"]):
            name = Path(candidate).stem
            command = f"python3 {candidate}" if candidate.endswith(".py") else f"node {candidate}"
            starter = _starter_check(name, command)
            if starter["id"] not in seen_ids:
                seen_ids.add(starter["id"])
                checks.append(starter)
    return {
        "schema_version": SCHEMA_VERSION,
        "project": repo.name,
        "gates": gates,
        "owners": owners,
        "checks": checks,
        "layers": [],
    }


def build_plan(
    profile: Dict[str, Any],
    changed: Sequence[str],
    flags: Sequence[str],
    mode: str,
    profile_path: Path,
    repo: Path,
) -> Dict[str, Any]:
    if mode not in VALID_MODES:
        raise UsageError(f"unknown mode: {mode}")
    normalized_changed = sorted(dict.fromkeys(changed))
    normalized_flags = sorted({flag.lower() for flag in flags if flag.strip()})
    selected: List[Dict[str, Any]] = []
    not_selected: List[Dict[str, Any]] = []
    for order, check in enumerate(profile["checks"]):
        reason = match_check(check, normalized_changed, normalized_flags)
        item = {
            "id": check["id"],
            "command": check["command"],
            "kind": check.get("kind", "check"),
            "gate": check["gate"],
            "cost": check["cost"],
            "proves": check.get("proves", ""),
        }
        if reason is not None:
            item["reason"] = reason
            item["_order"] = order
            selected.append(item)
        else:
            not_selected.append(
                {
                    "id": check["id"],
                    "command": check["command"],
                    "kind": check.get("kind", "check"),
                    "gate": check["gate"],
                    "cost": check["cost"],
                    "reason": "no changed path or risk flag matched",
                }
            )
    selected.sort(key=lambda item: (COST_ORDER[item["cost"]], item["_order"]))
    for item in selected:
        item.pop("_order")

    profile_gaps: List[str] = []
    gates_out: List[Dict[str, Any]] = []
    for gate_id in VALID_GATE_IDS:
        gate = profile["gates"][gate_id]
        missing_sources = [source for source in gate["sources"] if not source_exists(repo, source)]
        for source in missing_sources:
            profile_gaps.append(f"gate {gate_id}: source not found: {source}")
        if not any(check.get("gate") == gate_id for check in profile["checks"]):
            profile_gaps.append(f"gate {gate_id}: no checks defined in profile")
        gates_out.append(
            {
                "id": gate_id,
                "label": GATE_LABELS[gate_id],
                "question": GATE_QUESTIONS[gate_id],
                "sources": list(gate["sources"]),
                "missing_sources": missing_sources,
                "selected_checks": [item["id"] for item in selected if item["gate"] == gate_id],
                "notes": gate.get("notes", ""),
            }
        )
    owners = profile.get("owners", [])
    for owner in owners:
        fact = owner["fact"]
        if not source_exists(repo, owner["source"]):
            profile_gaps.append(f"owner {fact}: source not found: {owner['source']}")
        for mirror in owner.get("mirrors", []):
            if not source_exists(repo, mirror):
                profile_gaps.append(f"owner {fact}: mirror not found: {mirror}")
    if not selected:
        profile_gaps.append(
            "no checks matched this change; pass the right risk flags or add a profile rule"
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "project": profile.get("project", ""),
        "profile": str(profile_path),
        "mode": mode,
        "changed": normalized_changed,
        "flags": normalized_flags,
        "selected": selected,
        "not_selected": not_selected,
        "escalated": any(item["cost"] == "full" for item in selected),
        "gates": gates_out,
        "owners": owners,
        "profile_gaps": profile_gaps,
        "proof": {"requirement": PROOF_TEXT[mode]},
        "verdict_rule": VERDICT_RULE,
        "layers": profile.get("layers", []),
    }


def format_plan(plan: Dict[str, Any]) -> str:
    title = plan["project"] or "repository"
    lines = [
        f"UI design change plan: {title} ({plan['mode']} mode)",
        f"Profile: {plan['profile']}",
        f"Changed: {', '.join(plan['changed']) if plan['changed'] else '(none)'}",
        f"Risk flags: {', '.join(plan['flags']) if plan['flags'] else '(none)'}",
        "",
        "Design gates:",
    ]
    for gate in plan["gates"]:
        lines.append(f"- {gate['id']} — {gate['label']}")
        lines.append(f"    question: {gate['question']}")
        lines.append(f"    sources: {', '.join(gate['sources'])}")
        selected = gate["selected_checks"]
        if selected:
            lines.append(f"    selected checks: {', '.join(selected)}")
        else:
            lines.append(
                "    selected checks: (none selected for this change; record gate evidence "
                "or pass the right risk flag)"
            )
        if gate.get("notes"):
            lines.append(f"    notes: {gate['notes']}")

    lines.append("")
    lines.append("Shared-fact owners:")
    if plan["owners"]:
        for owner in plan["owners"]:
            lines.append(f"- {owner['fact']}: {owner['source']}")
            if owner.get("mirrors"):
                lines.append(f"    mirrors: {', '.join(owner['mirrors'])}")
            sync = owner.get("sync")
            if sync:
                check_part = f"; check `{sync['check']}`" if sync.get("check") else ""
                lines.append(
                    f"    sync: {sync['direction']} via `{sync['command']}`{check_part}"
                )
            if owner.get("notes"):
                lines.append(f"    notes: {owner['notes']}")
    else:
        lines.append("- (none declared)")

    lines.append("")
    lines.append("Selected checks (cheapest first):")
    if plan["selected"]:
        for item in plan["selected"]:
            lines.append(
                f"- [{item['id']}] ({item['cost']}, gate {item['gate']}) {item['command']}"
            )
            lines.append(f"    why: {item['reason']}")
            if item["proves"]:
                lines.append(f"    proves: {item['proves']}")
    else:
        lines.append("- (none matched; inspect the profile and pass any missing risk flags)")

    lines.append("")
    lines.append("Not selected by this change:")
    if plan["not_selected"]:
        for item in plan["not_selected"]:
            lines.append(
                f"- [{item['id']}] ({item['cost']}, gate {item['gate']}) "
                f"{item['command']} — {item['reason']}"
            )
    else:
        lines.append("- (none)")

    if plan["layers"]:
        lines.append("")
        lines.append("Layer map:")
        for layer in plan["layers"]:
            lines.append(f"- {layer['name']}: {layer['when']} -> {layer['check']}")

    lines.append("")
    lines.append("Profile gaps / warnings:")
    if plan["profile_gaps"]:
        for gap in plan["profile_gaps"]:
            lines.append(f"- {gap}")
    else:
        lines.append("- none")
    lines.append("")
    lines.append(f"Proof requirement: {plan['proof']['requirement']}")
    lines.append(f"Verdict rule: {plan['verdict_rule']}")
    return "\n".join(lines) + "\n"


def _validate_gates(record: Dict[str, Any], errors: List[str]) -> Dict[str, str]:
    verdicts: Dict[str, str] = {}
    gates = record.get("gates")
    if not isinstance(gates, dict):
        errors.append(
            "gates must be an object with information_model, design_source and style_consistency"
        )
        return verdicts
    unknown = set(gates) - set(VALID_GATE_IDS)
    if unknown:
        errors.append(f"gates has unknown gate(s): {', '.join(sorted(unknown))}")
    for gate_id in VALID_GATE_IDS:
        where = f"gates.{gate_id}"
        gate = gates.get(gate_id)
        if not isinstance(gate, dict):
            errors.append(f"{where} must be an object")
            continue
        verdict = gate.get("verdict")
        allowed = VALID_GATE_VERDICTS[gate_id]
        if verdict not in allowed:
            errors.append(f"{where}.verdict must be one of {'|'.join(allowed)}")
        else:
            verdicts[gate_id] = verdict
        if not _non_empty_string(gate.get("evidence")):
            errors.append(f"{where}.evidence must be a non-empty string")
        if "mapping" in gate and gate["mapping"] is not None and not isinstance(gate["mapping"], str):
            errors.append(f"{where}.mapping must be a string when present")
        if gate_id == "information_model" and verdict == "compliant":
            if not _non_empty_string(gate.get("mapping")):
                errors.append(
                    "gates.information_model.mapping must be a non-empty string when verdict is compliant"
                )
    return verdicts


def validate_record(record: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(record, dict):
        return ["record must be a JSON object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    if not _non_empty_string(record.get("change")):
        errors.append("change must be a non-empty string")
    mode = record.get("mode")
    if mode not in VALID_MODES:
        errors.append(f"mode must be one of {'|'.join(VALID_MODES)}")
    status = record.get("status")
    if status not in ("verified", "not verified"):
        errors.append("status must be exactly 'verified' or 'not verified'")
    if "issue" in record and record["issue"] is not None and not _non_empty_string(record["issue"]):
        errors.append("issue must be a non-empty string when present")

    verdicts = _validate_gates(record, errors)

    checks = record.get("checks")
    if not isinstance(checks, list):
        errors.append("checks must be a list")
        checks = []
    seen_ids: set[str] = set()
    pass_count = 0
    for index, check in enumerate(checks):
        where = f"checks[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{where} must be an object")
            continue
        check_id = check.get("id")
        if not _non_empty_string(check_id):
            errors.append(f"{where}.id must be a non-empty string")
        elif check_id in seen_ids:
            errors.append(f"{where}.id duplicate: {check_id}")
        else:
            seen_ids.add(check_id)
        if not _non_empty_string(check.get("command")):
            errors.append(f"{where}.command must be a non-empty string")
        result = check.get("result")
        if result not in VALID_RESULTS:
            errors.append(f"{where}.result must be one of {'|'.join(VALID_RESULTS)}")
        if result == "pass":
            pass_count += 1
        if result in ("skipped", "not-applicable"):
            if not _non_empty_string(check.get("reason")):
                errors.append(f"{where}.reason must explain a {result} check")
        elif result in VALID_RESULTS:
            if not _non_empty_string(check.get("evidence")):
                errors.append(f"{where}.evidence must be a non-empty string for result {result}")
        if status == "verified" and result not in ("pass", "not-applicable"):
            errors.append(f"{where}.result must be pass or not-applicable for a verified record")

    nv = record.get("not_verified")
    _string_list(nv, "not_verified", errors)
    rr = record.get("residual_risk")
    _string_list(rr, "residual_risk", errors)
    if "next_step" in record and record["next_step"] is not None and not isinstance(record["next_step"], str):
        errors.append("next_step must be a string when present")

    if status == "verified":
        if verdicts.get("information_model") != "compliant":
            errors.append("a verified record requires gates.information_model.verdict 'compliant'")
        if verdicts.get("design_source") not in ("updated", "not_applicable"):
            errors.append(
                "a verified record requires gates.design_source.verdict 'updated' or 'not_applicable'"
            )
        if verdicts.get("style_consistency") not in (
            "consistent",
            "changed_with_contract",
            "not_applicable",
        ):
            errors.append(
                "a verified record requires gates.style_consistency.verdict "
                "'consistent', 'changed_with_contract' or 'not_applicable'"
            )
        if isinstance(nv, list) and len(nv) > 0:
            errors.append("a verified record must not list not_verified items")
        if pass_count == 0:
            errors.append("a verified record needs at least one passing check")
    elif status == "not verified":
        if not isinstance(nv, list) or len(nv) == 0:
            errors.append(
                "a not verified record must name at least one failed, unrun or blocked requirement in not_verified"
            )
        if not _non_empty_string(record.get("next_step")):
            errors.append("a not verified record must include a non-empty next_step")
    return errors


def format_check(errors: List[str], record: Optional[Dict[str, Any]]) -> str:
    if not errors:
        status = record.get("status") if record else ""
        return f"valid design-change record ({status})\n"
    return "invalid design-change record:\n" + "\n".join(f"- {error}" for error in errors) + "\n"


MD_LABELS = {
    "change": "change",
    "issue": "issue",
    "mode": "mode",
    "information model": "information_model",
    "mock-up": "design_source",
    "mockup": "design_source",
    "mock-up and design source": "design_source",
    "design source": "design_source",
    "mock-up / design source": "design_source",
    "design source / mock-up": "design_source",
    "style": "style_consistency",
    "checks": "checks",
    "not verified": "not_verified",
    "residual risk": "residual_risk",
    "next step": "next_step",
}
MD_CHECK_RE = re.compile(
    r"^[-*]\s+\[([^\]]+)\]\s+(.+?)\s*(?:->|→)\s*"
    r"(pass|fail|not-run|skipped|not-applicable)\s*"
    r"(?:\(([^)]*)\))?\s*:\s*(.*)$",
    re.IGNORECASE,
)


def _md_inline(lines: Sequence[str]) -> str:
    return " ".join(line.strip() for line in lines if line.strip()).strip()


def _md_bullets(lines: Sequence[str], label: str, errors: List[str]) -> List[str]:
    items: List[str] = []
    inline: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower() in ("none", "none."):
            continue
        if stripped.startswith(("- ", "* ")):
            item = stripped[2:].strip()
            if item:
                items.append(item)
        elif not items and not inline:
            inline.append(stripped)
        else:
            # Continuation of the previous bullet or malformed list item.
            if items:
                items[-1] = f"{items[-1]} {stripped}".strip()
            else:
                errors.append(f"{label} section contains a non-bullet line: {stripped}")
    if inline and not items:
        items.extend(inline)
    return items


def parse_markdown_record(text: str) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """Parse the human Markdown verdict record into the JSON record shape."""
    errors: List[str] = []
    lines = text.splitlines()
    status: Optional[str] = None
    sections: Dict[str, List[str]] = {}
    current: Optional[str] = None
    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            continue
        verification = re.match(r"^\s*Verification\s*:\s*(.*?)\s*$", line)
        if verification:
            value = verification.group(1)
            if value not in ("verified", "not verified"):
                errors.append(
                    "Verification line must be exactly `Verification: verified` or `Verification: not verified`"
                )
            elif status is not None and status != value:
                errors.append("record has conflicting Verification lines")
            else:
                status = value
            current = None
            continue
        softer = re.match(r"^\s*(Verdict|Status|Result)\s*:", line, re.IGNORECASE)
        if softer:
            errors.append(
                f"unsupported `{softer.group(1)}:` line; replace it with the exact `Verification: verified|not verified` line"
            )
            current = None
            continue
        label = re.match(r"^([A-Za-z][A-Za-z0-9 /-]*):\s*(.*)$", line)
        if label and label.group(1).strip().lower() in MD_LABELS:
            current = MD_LABELS[label.group(1).strip().lower()]
            sections.setdefault(current, [])
            if label.group(2).strip():
                sections[current].append(label.group(2))
            continue
        if current is not None:
            sections[current].append(line)

    if status is None and not any("Verification line" in error for error in errors):
        errors.append(
            "missing exact standalone `Verification: verified` or `Verification: not verified` line"
        )
    required = {
        "change": "Change",
        "information_model": "Information model",
        "design_source": "Mock-up",
        "style_consistency": "Style",
        "checks": "Checks",
        "residual_risk": "Residual risk",
    }
    for key, label in required.items():
        if key not in sections:
            errors.append(f"missing required `{label}:` field")

    change_text = _md_inline(sections.get("change", []))
    mode = _md_inline(sections.get("mode", [])) or "design"
    issue = _md_inline(sections.get("issue", [])) or None
    info_text = _md_inline(sections.get("information_model", []))
    design_text = _md_inline(sections.get("design_source", []))
    style_text = _md_inline(sections.get("style_consistency", []))
    info_lower = info_text.lower()
    design_lower = design_text.lower()
    style_lower = style_text.lower()

    if re.search(r"\bblocked\b", info_lower):
        info_verdict = "blocked"
    elif re.search(r"\bnot assessed\b|\bunassessed\b|\bnot_assessed\b", info_lower):
        info_verdict = "not_assessed"
    else:
        info_verdict = "compliant"
    if re.search(r"\bnot applicable\b|\bn/a\b", design_lower):
        design_verdict = "not_applicable"
    elif re.search(r"\bblocked\b", design_lower):
        design_verdict = "blocked"
    elif re.search(r"\bnot assessed\b|\bunassessed\b|\bnot updated\b|\bnot changed\b|\bnot touched\b|\bwaiting\b|\bwaits on\b", design_lower):
        design_verdict = "not_assessed"
    else:
        design_verdict = "updated"
    if re.search(r"changed[_ ]with[_ ]contract|\bcontract change\b", style_lower):
        style_verdict = "changed_with_contract"
    elif re.search(r"\bnot applicable\b|\bn/a\b", style_lower):
        style_verdict = "not_applicable"
    elif re.search(r"\bblocked\b", style_lower):
        style_verdict = "blocked"
    elif re.search(r"\bnot assessed\b|\bunassessed\b|\bnot_assessed\b", style_lower):
        style_verdict = "not_assessed"
    else:
        style_verdict = "consistent"

    checks: List[Dict[str, Any]] = []
    for line in sections.get("checks", []):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower() in ("none", "(none)", "- none", "- (none)"):
            continue
        match = MD_CHECK_RE.match(stripped)
        if not match:
            errors.append(
                "Checks line must be `- [id] `command` -> pass|fail|not-run|skipped|not-applicable: evidence`: "
                + stripped
            )
            continue
        check_id, command, result, modifier, evidence = match.groups()
        if modifier and modifier.strip():
            evidence = f"{modifier.strip()}: {evidence}"
        command = command.strip()
        if len(command) >= 2 and command.startswith("`") and command.endswith("`"):
            command = command[1:-1].strip()
        result = result.lower()
        check: Dict[str, Any] = {
            "id": check_id.strip(),
            "command": command,
            "result": result,
        }
        if result in ("skipped", "not-applicable"):
            check["reason"] = evidence.strip()
        else:
            check["evidence"] = evidence.strip()
        checks.append(check)

    not_verified = _md_bullets(sections.get("not_verified", []), "Not verified", errors)
    residual_lines = sections.get("residual_risk", [])
    residual_inline = _md_inline(residual_lines)
    if not residual_lines:
        residual_risk: List[str] = []
    elif residual_inline.lower() in ("none", "none."):
        residual_risk = []
    else:
        residual_risk = _md_bullets(residual_lines, "Residual risk", errors)
        if not residual_risk and residual_inline:
            residual_risk = [residual_inline]
    next_step = _md_inline(sections.get("next_step", []))

    record: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "change": change_text,
        "mode": mode,
        "status": status if status is not None else "",
        "gates": {
            "information_model": {
                "verdict": info_verdict,
                "mapping": info_text if info_verdict == "compliant" else "",
                "evidence": info_text,
            },
            "design_source": {"verdict": design_verdict, "evidence": design_text},
            "style_consistency": {"verdict": style_verdict, "evidence": style_text},
        },
        "checks": checks,
        "not_verified": not_verified,
        "residual_risk": residual_risk,
    }
    if issue:
        record["issue"] = issue
    if next_step:
        record["next_step"] = next_step
    return record, sorted(dict.fromkeys(errors), key=errors.index)


def parse_record_text(text: str, fmt: str) -> Tuple[Optional[Dict[str, Any]], List[str], str]:
    """Parse a record as JSON or Markdown; `fmt` is auto/json/md."""
    stripped = text.strip()
    if fmt == "auto":
        fmt = "json" if stripped.startswith("{") else "md"
    if fmt == "json":
        try:
            record = json.loads(text)
        except json.JSONDecodeError as exc:
            return None, [f"invalid JSON in record: {exc}"], "json"
        return record, [], "json"
    record, parse_errors = parse_markdown_record(text)
    return record, parse_errors, "md"


def validate_record_against_plan(record: Dict[str, Any], plan: Any) -> List[str]:
    """Cross-check a record's checks against `design_plan.py plan --json` output."""
    errors: List[str] = []
    if not isinstance(plan, dict) or not isinstance(plan.get("selected"), list):
        return ["plan file must be `design_plan.py plan --json` output with a selected[] list"]
    selected = {
        item.get("id"): item for item in plan.get("selected", []) if isinstance(item, dict) and item.get("id")
    }
    not_selected = {
        item.get("id"): item for item in plan.get("not_selected", []) if isinstance(item, dict) and item.get("id")
    }
    record_checks = record.get("checks") if isinstance(record.get("checks"), list) else []
    seen: Dict[str, Dict[str, Any]] = {}
    for check in record_checks:
        if isinstance(check, dict) and isinstance(check.get("id"), str):
            seen.setdefault(check["id"], check)
    for check_id, item in selected.items():
        if check_id not in seen:
            errors.append(
                f"plan-selected check `{check_id}` (`{item.get('command', '')}`) is missing from the record Checks"
            )
        elif seen[check_id].get("command") != item.get("command"):
            errors.append(
                f"check `{check_id}` command `{seen[check_id].get('command')}` does not match plan command `{item.get('command')}`"
            )
    for check_id, check in seen.items():
        if check_id in not_selected and check.get("result") in ("pass", "fail"):
            errors.append(
                f"check `{check_id}` (`{not_selected[check_id].get('command', '')}`) was explicitly not selected "
                "by the plan for this change; rerun with the matching path/risk flag or remove the claim"
            )
    return errors


def read_changed_files(path: Path) -> List[str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UsageError(f"cannot read changed-file list {path}: {exc}") from exc
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def profile_path_for(repo: Path, explicit: Optional[str]) -> Path:
    if explicit:
        candidate = Path(explicit)
        return candidate if candidate.is_absolute() else repo / candidate
    return repo / PROFILE_NAME


def command_plan(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        raise UsageError(f"repository directory not found: {repo}")
    profile_path = profile_path_for(repo, args.profile)
    profile = load_profile(profile_path)
    raw_changed = list(args.changed or [])
    if args.changed_file:
        raw_changed.extend(read_changed_files(Path(args.changed_file)))
    if not raw_changed:
        raise UsageError("at least one --changed PATH or --changed-file FILE is required")
    changed = [normalize_relpath(path, repo) for path in raw_changed]
    plan = build_plan(profile, changed, list(args.flag or []), args.mode, profile_path, repo)
    if args.json:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        print(format_plan(plan), end="")
    return 0


def _load_plan_file(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise UsageError(f"cannot read plan {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise UsageError(f"invalid JSON in plan {path}: {exc}") from exc


def command_check(args: argparse.Namespace) -> int:
    path = Path(args.record)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UsageError(f"cannot read record {path}: {exc}") from exc
    fmt = getattr(args, "format", "auto")
    if fmt == "auto" and path.suffix.lower() in (".md", ".markdown"):
        fmt = "md"
    elif fmt == "auto" and path.suffix.lower() == ".json":
        fmt = "json"
    record, errors, detected = parse_record_text(text, fmt)
    if detected == "json" and errors and not isinstance(record, dict):
        raise UsageError(errors[0])
    if isinstance(record, dict):
        errors = list(errors) + validate_record(record)
        plan_file = getattr(args, "plan", None)
        if plan_file:
            errors.extend(validate_record_against_plan(record, _load_plan_file(Path(plan_file))))
    elif record is not None:
        errors = list(errors) + validate_record(record)
    errors = list(dict.fromkeys(errors))
    if args.json:
        payload = {
            "valid": not errors,
            "format": detected,
            "errors": errors,
            "status": record.get("status") if isinstance(record, dict) else None,
            "mode": record.get("mode") if isinstance(record, dict) else None,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(format_check(errors, record if isinstance(record, dict) else None), end="")
    return 1 if errors else 0


def command_profile(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        raise UsageError(f"repository directory not found: {repo}")
    profile_path = profile_path_for(repo, args.profile)
    if getattr(args, "profile_command", None) == "init":
        if profile_path.exists() and not args.force:
            raise UsageError(
                f"profile already exists: {profile_path}; pass --force to overwrite it"
            )
        profile = scaffold_profile(repo)
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        profile_path.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        payload = {
            "created": str(profile_path),
            "project": profile["project"],
            "sources": {gate_id: gate["sources"] for gate_id, gate in profile["gates"].items()},
            "owners": len(profile["owners"]),
            "checks": [check["command"] for check in profile["checks"]],
            "warnings": (
                []
                if profile["checks"]
                else ["no repo check commands were detected; add real repo commands before planning"]
            ),
        }
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(f"created starter profile: {payload['created']}")
            for gate_id, sources in payload["sources"].items():
                print(f"- gate {gate_id}: {', '.join(sources)}")
            print(f"- owners: {payload['owners']}")
            print(f"- checks: {len(payload['checks'])}")
            for warning in payload["warnings"]:
                print(f"warning: {warning}")
            print("Next: edit TODO notes, confirm sources/checks, then run `design_plan.py profile --repo .`")
        return 0
    if not profile_path.is_file():
        raise ProfileError(
            f"profile not found: {profile_path}. Create {PROFILE_NAME} for this repository "
            "(see references/repo-profile.md), run `profile init --repo .`, or pass --profile."
        )
    try:
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProfileError(f"invalid JSON in profile {profile_path}: {exc}") from exc
    report = doctor_profile(repo, profile, profile_path)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_doctor(report), end="")
    return 0 if report["valid"] and not report["errors"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="design_plan.py", add_help=True)
    sub = parser.add_subparsers(dest="command")

    plan = sub.add_parser("plan", help="show design gates and select checks for a UI change")
    plan.add_argument("--repo", default=".", help="repository root (default: cwd)")
    plan.add_argument("--profile", help=f"profile file (default: REPO/{PROFILE_NAME})")
    plan.add_argument("--changed", action="append", default=[], help="changed repo-relative path (repeatable)")
    plan.add_argument("--changed-file", help="file listing one changed path per line")
    plan.add_argument(
        "--flag",
        action="append",
        default=[],
        help="risk flag, e.g. model, screen, tokens, theme, a11y, shared-seam (repeatable)",
    )
    plan.add_argument("--mode", choices=VALID_MODES, default="design")
    plan.add_argument("--json", action="store_true")

    check = sub.add_parser("check", help="validate a design-change record (JSON or Markdown)")
    check.add_argument("record", help="design-change record file (.json or .md)")
    check.add_argument("--format", choices=VALID_RECORD_FORMATS, default="auto")
    check.add_argument("--plan", help="plan JSON from `design_plan.py plan --json` to cross-check checks")
    check.add_argument("--json", action="store_true")

    profile = sub.add_parser("profile", help="doctor a design-change profile")
    profile.add_argument("--repo", default=".", help="repository root (default: cwd)")
    profile.add_argument("--profile", help=f"profile file (default: REPO/{PROFILE_NAME})")
    profile.add_argument("--json", action="store_true")
    profile_sub = profile.add_subparsers(dest="profile_command")
    init = profile_sub.add_parser("init", help="write a starter profile from detected docs and commands")
    init.add_argument("--repo", default=".", help="repository root (default: cwd)")
    init.add_argument("--profile", help=f"profile file (default: REPO/{PROFILE_NAME})")
    init.add_argument("--force", action="store_true", help="overwrite an existing profile")
    init.add_argument("--json", action="store_true")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        print(USAGE, file=sys.stderr, end="")
        return 2
    try:
        if args.command == "plan":
            return command_plan(args)
        if args.command == "profile":
            return command_profile(args)
        return command_check(args)
    except (UsageError, ProfileError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
