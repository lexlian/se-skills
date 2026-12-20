#!/usr/bin/env python3
"""Plan the smallest verification set for a change, and check its record.

The skill is repository-neutral: every repository describes its own commands
and escalation triggers once in `.change-verification.json`. This tool never
runs a check and never edits a repository. It makes two deterministic parts of
the workflow repeatable:

  plan   select the checks that match changed paths or explicit risk flags,
         show the proof that is required, and list expensive gates that were
         deliberately not selected.
  check  validate a structured verification record and reject contradictions
         such as `verified` with a failed or missing required check.

Exit codes: 0 success/valid, 1 invalid record, 2 usage/profile/load error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA_VERSION = 1
COST_ORDER = {"targeted": 0, "package": 1, "full": 2}
VALID_MODES = ("change", "bugfix", "refactor", "docs")
VALID_RESULTS = ("pass", "fail", "not-run", "skipped", "not-applicable")
VALID_PROOF_KINDS = (
    "failing-test",
    "repro+regression",
    "characterization",
    "doc-check",
    "contract-check",
    "build-check",
    "static-check",
    "other",
)
PROFILE_NAME = ".change-verification.json"
USAGE = (
    "usage:\n"
    "  verify_plan.py plan --repo DIR [--profile FILE] --changed PATH ...\n"
    "       [--flag FLAG ...] [--mode change|bugfix|refactor|docs] [--json]\n"
    "  verify_plan.py check RECORD.json [--json]\n"
)

PROOF_TEXT = {
    "change": (
        "Write or confirm a behavior proof that fails on the current code and "
        "passes after the change. Run it against the unfixed tree when feasible."
    ),
    "bugfix": (
        "Run a one-command reproduction against the unfixed tree, then encode "
        "the same case as a regression test. Prove the test fails before the "
        "fix and passes after it; keep the issue ID in the record."
    ),
    "refactor": (
        "Name the characterization test, contract check, byte comparison or "
        "benchmark that proves behavior is unchanged, and run it before and "
        "after the move."
    ),
    "docs": (
        "Prove the changed documentation with the repository's doc/link/example "
        "check, and check claims against shipped state, surfaces and links "
        "(see references/docs-change-checklist.md). Add a behavior test only "
        "when code, samples or a contract moved."
    ),
}

RECORD_KEYS = {
    "schema_version",
    "change",
    "mode",
    "status",
    "issue",
    "proof",
    "checks",
    "not_verified",
    "residual_risk",
    "next_step",
}


class UsageError(Exception):
    """Invalid CLI arguments or unreadable input."""


class ProfileError(Exception):
    """Malformed or missing verification profile."""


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
    """Translate a small, documented path glob to an anchored regex.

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


def _require_string(value: Any, where: str, errors: List[str], allow_empty: bool = False) -> None:
    if not isinstance(value, str) or (not allow_empty and value.strip() == ""):
        errors.append(f"{where} must be a {'string' if allow_empty else 'non-empty string'}")


def validate_profile(profile: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(profile, dict):
        return ["profile must be a JSON object"]
    if profile.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"profile.schema_version must be {SCHEMA_VERSION}")
    if "project" in profile and not isinstance(profile["project"], str):
        errors.append("profile.project must be a string")
    checks = profile.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("profile.checks must be a non-empty list")
        return errors
    seen: set[str] = set()
    for index, check in enumerate(checks):
        where = f"profile.checks[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{where} must be an object")
            continue
        check_id = check.get("id")
        if not isinstance(check_id, str) or check_id.strip() == "":
            errors.append(f"{where}.id must be a non-empty string")
        elif check_id in seen:
            errors.append(f"{where}.id duplicate: {check_id}")
        else:
            seen.add(check_id)
        _require_string(check.get("command"), f"{where}.command", errors)
        if check.get("cost") not in COST_ORDER:
            errors.append(f"{where}.cost must be one of targeted|package|full")
        if "kind" in check and (not isinstance(check["kind"], str) or check["kind"].strip() == ""):
            errors.append(f"{where}.kind must be a non-empty string")
        if "proves" in check and not isinstance(check["proves"], str):
            errors.append(f"{where}.proves must be a string")
        when = check.get("when")
        if when is not None:
            if not isinstance(when, dict):
                errors.append(f"{where}.when must be an object")
                continue
            unknown = set(when) - {"paths", "flags", "always"}
            if unknown:
                errors.append(f"{where}.when has unknown field(s): {', '.join(sorted(unknown))}")
            for field in ("paths", "flags"):
                if field in when:
                    values = when[field]
                    if not isinstance(values, list) or any(
                        not isinstance(item, str) or item.strip() == "" for item in values
                    ):
                        errors.append(f"{where}.when.{field} must be a list of non-empty strings")
            if "always" in when and not isinstance(when["always"], bool):
                errors.append(f"{where}.when.always must be a boolean")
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
                    if not isinstance(layer.get(key), str) or layer[key].strip() == "":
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


def match_check(
    check: Dict[str, Any], changed: Sequence[str], flags: Iterable[str]
) -> Optional[str]:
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


def build_plan(
    profile: Dict[str, Any],
    changed: Sequence[str],
    flags: Sequence[str],
    mode: str,
    profile_path: Path,
) -> Dict[str, Any]:
    if mode not in VALID_MODES:
        raise UsageError(f"unknown mode: {mode}")
    normalized_changed = sorted(dict.fromkeys(changed))
    normalized_flags = sorted({flag.lower() for flag in flags if flag.strip()})
    checks = profile["checks"]
    selected: List[Dict[str, Any]] = []
    not_selected: List[Dict[str, Any]] = []
    for order, check in enumerate(checks):
        reason = match_check(check, normalized_changed, normalized_flags)
        item = {
            "id": check["id"],
            "command": check["command"],
            "kind": check.get("kind", "check"),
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
                    "cost": check["cost"],
                    "reason": "no changed path or risk flag matched",
                }
            )
    selected.sort(key=lambda item: (COST_ORDER[item["cost"]], item.pop("_order")))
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
        "proof": {
            "requirement": PROOF_TEXT[mode],
            "kinds": list(VALID_PROOF_KINDS),
        },
        "verdict_rule": (
            "Verification: verified only when every selected/proof check passes; "
            "otherwise Verification: not verified with the failing or unrun "
            "requirement, residual risk and next step."
        ),
        "layers": profile.get("layers", []),
    }


def format_plan(plan: Dict[str, Any]) -> str:
    title = plan["project"] or "repository"
    lines = [
        f"Verification plan: {title} ({plan['mode']} mode)",
        f"Profile: {plan['profile']}",
        f"Changed: {', '.join(plan['changed']) if plan['changed'] else '(none)'}",
        f"Risk flags: {', '.join(plan['flags']) if plan['flags'] else '(none)'}",
        "",
        "Selected checks (cheapest first):",
    ]
    if plan["selected"]:
        for item in plan["selected"]:
            lines.append(f"- [{item['id']}] ({item['cost']}) {item['command']}")
            lines.append(f"    why: {item['reason']}")
            if item["proves"]:
                lines.append(f"    proves: {item['proves']}")
    else:
        lines.append("- (none matched; inspect the profile and pass any missing risk flags)")
    lines.append("")
    lines.append("Not selected by this change:")
    if plan["not_selected"]:
        for item in plan["not_selected"]:
            lines.append(f"- [{item['id']}] ({item['cost']}) {item['command']} — {item['reason']}")
    else:
        lines.append("- (none)")
    if plan["layers"]:
        lines.append("")
        lines.append("Layer map:")
        for layer in plan["layers"]:
            lines.append(f"- {layer['name']}: {layer['when']} -> {layer['check']}")
    lines.extend(
        [
            "",
            f"Proof: {plan['proof']['requirement']}",
            f"Verdict rule: {plan['verdict_rule']}",
        ]
    )
    return "\n".join(lines) + "\n"


def _non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _string_list(value: Any, where: str, errors: List[str], required: bool = True) -> None:
    if value is None and not required:
        return
    if not isinstance(value, list):
        errors.append(f"{where} must be a list")
        return
    for index, item in enumerate(value):
        if not _non_empty_string(item):
            errors.append(f"{where}[{index}] must be a non-empty string")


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
    if mode == "bugfix" and not _non_empty_string(record.get("issue")):
        errors.append("issue is required when mode is bugfix")
    if "issue" in record and record["issue"] is not None and not _non_empty_string(record["issue"]):
        errors.append("issue must be a non-empty string when present")

    proof = record.get("proof")
    if not isinstance(proof, dict):
        errors.append("proof must be an object")
        proof = {}
    proof_kind = proof.get("kind")
    if proof_kind not in VALID_PROOF_KINDS:
        errors.append(f"proof.kind must be one of {'|'.join(VALID_PROOF_KINDS)}")
    if not _non_empty_string(proof.get("evidence")):
        errors.append("proof.evidence must be a non-empty string")

    checks = record.get("checks")
    if not isinstance(checks, list):
        errors.append("checks must be a list")
        checks = []
    seen: set[str] = set()
    pass_count = 0
    for index, check in enumerate(checks):
        where = f"checks[{index}]"
        if not isinstance(check, dict):
            errors.append(f"{where} must be an object")
            continue
        check_id = check.get("id")
        if not _non_empty_string(check_id):
            errors.append(f"{where}.id must be a non-empty string")
        elif check_id in seen:
            errors.append(f"{where}.id duplicate: {check_id}")
        else:
            seen.add(check_id)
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

    _string_list(record.get("not_verified"), "not_verified", errors)
    _string_list(record.get("residual_risk"), "residual_risk", errors)
    residual = record.get("residual_risk")
    if not isinstance(residual, list):
        errors.append("residual_risk must be present as a list (use [] for none)")

    if status == "verified":
        if isinstance(record.get("not_verified"), list) and len(record["not_verified"]) > 0:
            errors.append("a verified record must not list not_verified items")
        if pass_count == 0:
            errors.append("a verified record needs at least one passing check")
        if not _non_empty_string(proof.get("command")):
            errors.append("proof.command is required for a verified record")
        if not _non_empty_string(proof.get("after")):
            errors.append("proof.after is required for a verified record")
        if proof_kind in ("failing-test", "repro+regression", "characterization"):
            if not _non_empty_string(proof.get("before")):
                errors.append(f"proof.before is required for proof.kind {proof_kind}")
        if mode == "bugfix":
            if proof_kind != "repro+regression":
                errors.append("bugfix verified records must use proof.kind 'repro+regression'")
            if not _non_empty_string(proof.get("before")):
                errors.append("proof.before is required for a bugfix record")
            if not _non_empty_string(proof.get("after")):
                errors.append("proof.after is required for a bugfix record")
            if not _non_empty_string(proof.get("command")):
                errors.append("proof.command is required for a bugfix record")
    elif status == "not verified":
        nv = record.get("not_verified")
        if not isinstance(nv, list) or len(nv) == 0:
            errors.append("a not verified record must name at least one failed or unrun requirement in not_verified")
        if not _non_empty_string(record.get("next_step")):
            errors.append("a not verified record must include a non-empty next_step")
    if "next_step" in record and record["next_step"] is not None and not isinstance(record["next_step"], str):
        errors.append("next_step must be a string when present")
    return errors


def format_check(errors: List[str], record: Optional[Dict[str, Any]]) -> str:
    if not errors:
        status = record.get("status") if record else ""
        return f"valid verification record ({status})\n"
    return "invalid verification record:\n" + "\n".join(f"- {error}" for error in errors) + "\n"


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
    plan = build_plan(profile, changed, list(args.flag or []), args.mode, profile_path)
    if args.json:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        print(format_plan(plan), end="")
    return 0


def command_check(args: argparse.Namespace) -> int:
    path = Path(args.record)
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise UsageError(f"cannot read record {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise UsageError(f"invalid JSON in record {path}: {exc}") from exc
    errors = validate_record(record)
    if args.json:
        payload = {
            "valid": not errors,
            "errors": errors,
            "status": record.get("status") if isinstance(record, dict) else None,
            "mode": record.get("mode") if isinstance(record, dict) else None,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(format_check(errors, record if isinstance(record, dict) else None), end="")
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verify_plan.py", add_help=True)
    sub = parser.add_subparsers(dest="command")

    plan = sub.add_parser("plan", help="select verification checks for a change")
    plan.add_argument("--repo", default=".", help="repository root (default: cwd)")
    plan.add_argument("--profile", help=f"profile file (default: REPO/{PROFILE_NAME})")
    plan.add_argument("--changed", action="append", default=[], help="changed repo-relative path (repeatable)")
    plan.add_argument("--changed-file", help="file listing one changed path per line")
    plan.add_argument("--flag", action="append", default=[], help="risk flag, e.g. contract, config, shared-seam (repeatable)")
    plan.add_argument("--mode", choices=VALID_MODES, default="change")
    plan.add_argument("--json", action="store_true")

    check = sub.add_parser("check", help="validate a verification record JSON file")
    check.add_argument("record", help="verification record JSON")
    check.add_argument("--json", action="store_true")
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
        return command_check(args)
    except (UsageError, ProfileError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
