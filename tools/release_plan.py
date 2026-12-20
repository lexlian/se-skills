#!/usr/bin/env python3
"""Profile-driven release planner and release-record validator.

This tool is deliberately read-only: it selects and describes checks from a
release profile and validates a `.release-check.json` record. It NEVER
executes commands from a profile or a record.

Commands:
  plan     [--root DIR] [--profile FILE] [--format markdown|json]
  validate [RECORD] [--root DIR] [--profile FILE]

Exit codes:
  plan:      0 plan printed (gaps are listed), 2 usage/profile error
  validate:  0 valid `Release: ready` record
             1 `Release: not ready` (blocked claim or a not-ready record)
             2 malformed record/profile/usage

Required release categories: version, scope, build, verify, security, docs,
smoke, rollback. Any gap, failure, skip, not-run check or missing evidence
blocks `Release: ready`. Even a ready verdict requires human approval before
tag, push, publish or deploy.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
REQUIRED_CATEGORIES = (
    "version",
    "scope",
    "build",
    "verify",
    "security",
    "docs",
    "smoke",
    "rollback",
)
RECORD_STATUSES = ("pass", "fail", "skip", "not_run")
APPROVAL_REMINDER = (
    "Human approval is required before tag, push, publish or deploy."
)
NEXT_STEP = (
    "Run the selected checks manually, write .release-check.json, then run "
    "`release_plan.py validate .release-check.json`."
)


class ProfileError(Exception):
    """Raised when a profile cannot be loaded or is malformed."""


class RecordError(Exception):
    """Raised when a record is malformed (exit code 2)."""


def is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def nonempty_evidence(value: Any) -> bool:
    if is_nonempty_str(value):
        return True
    if isinstance(value, list) and value:
        return all(is_nonempty_str(item) for item in value)
    return False


def evidence_text(value: Any) -> str:
    if isinstance(value, list):
        return "; ".join(item.strip() for item in value)
    return str(value).strip()


def load_json(path: Path, what: str) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"{what} not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{what} is not valid JSON: {path}: {exc}") from exc


def validate_profile(doc: Any) -> list[str]:
    """Return structural errors for a release profile document."""
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["profile: must be a JSON object"]
    if doc.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"profile.schema_version must be {SCHEMA_VERSION} "
            f"(got {doc.get('schema_version')!r})"
        )
    if "name" in doc and not isinstance(doc["name"], str):
        errors.append("profile.name must be a string when present")
    categories = doc.get("categories")
    if not isinstance(categories, dict):
        errors.append("profile.categories must be an object")
        return errors
    for cat_name, cat in categories.items():
        where = f"profile.categories.{cat_name}"
        if not isinstance(cat_name, str) or not cat_name.strip():
            errors.append("profile.categories keys must be non-empty strings")
            continue
        if not isinstance(cat, dict):
            errors.append(f"{where} must be an object")
            continue
        checks = cat.get("checks", [])
        if not isinstance(checks, list):
            errors.append(f"{where}.checks must be a list")
            checks = []
        seen_ids: set[str] = set()
        for index, check in enumerate(checks):
            cwhere = f"{where}.checks[{index}]"
            if not isinstance(check, dict):
                errors.append(f"{cwhere} must be an object")
                continue
            check_id = check.get("id")
            if not is_nonempty_str(check_id):
                errors.append(f"{cwhere}.id must be a non-empty string")
            elif check_id in seen_ids:
                errors.append(f"{cwhere}.id duplicates '{check_id}' in this category")
            else:
                seen_ids.add(check_id)
            if not is_nonempty_str(check.get("command")):
                errors.append(f"{cwhere}.command must be a non-empty string")
            if "description" in check and not isinstance(check["description"], str):
                errors.append(f"{cwhere}.description must be a string when present")
        evidence = cat.get("evidence", [])
        if not isinstance(evidence, list) or not all(
            isinstance(item, str) and item.strip() for item in evidence
        ):
            errors.append(f"{where}.evidence must be a list of non-empty strings")
    return errors


def profile_gaps(profile: dict[str, Any]) -> list[str]:
    """Return required categories that are missing or empty in the profile."""
    gaps: list[str] = []
    categories = profile.get("categories", {})
    for name in REQUIRED_CATEGORIES:
        cat = categories.get(name)
        if not isinstance(cat, dict):
            gaps.append(f"required category '{name}' is missing from the profile")
            continue
        checks = cat.get("checks") or []
        evidence = cat.get("evidence") or []
        if not checks and not evidence:
            gaps.append(
                f"required category '{name}' has no checks or evidence requirements"
            )
    return gaps


def normalize_category(name: str, cat: dict[str, Any]) -> dict[str, Any]:
    checks = []
    for check in cat.get("checks") or []:
        if not isinstance(check, dict):
            continue
        checks.append(
            {
                "id": check.get("id", ""),
                "command": check.get("command", ""),
                "description": check.get("description", ""),
            }
        )
    evidence = [item for item in (cat.get("evidence") or []) if isinstance(item, str)]
    return {"name": name, "required": name in REQUIRED_CATEGORIES, "checks": checks, "evidence": evidence}


def build_plan(profile: dict[str, Any], profile_path: Path) -> dict[str, Any]:
    categories_doc = profile.get("categories", {})
    ordered = list(REQUIRED_CATEGORIES) + sorted(
        name for name in categories_doc if name not in REQUIRED_CATEGORIES
    )
    categories = []
    for name in ordered:
        cat = categories_doc.get(name)
        if isinstance(cat, dict):
            categories.append(normalize_category(name, cat))
    gaps = profile_gaps(profile)
    return {
        "schema_version": SCHEMA_VERSION,
        "profile": str(profile_path),
        "name": profile.get("name"),
        "required_categories": list(REQUIRED_CATEGORIES),
        "categories": categories,
        "gaps": gaps,
        "executes_commands": False,
        "approval_required_before": ["tag", "push", "publish", "deploy"],
        "approval_reminder": APPROVAL_REMINDER,
        "next": NEXT_STEP,
    }


def render_plan_markdown(plan: dict[str, Any]) -> str:
    lines: list[str] = []
    title = "Release plan"
    if plan.get("name"):
        title += f" — {plan['name']}"
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"Profile: `{plan['profile']}`")
    lines.append(
        "This planner selects and describes checks only; it never executes "
        "profile commands."
    )
    lines.append("")
    if plan["gaps"]:
        lines.append("## Gaps blocking a ready verdict")
        lines.append("")
        for gap in plan["gaps"]:
            lines.append(f"- {gap}")
    else:
        lines.append("## Gaps")
        lines.append("")
        lines.append("- none: every required category has checks or evidence requirements")
    lines.append("")
    lines.append("## Categories")
    for cat in plan["categories"]:
        req = "required" if cat["required"] else "optional"
        lines.append("")
        lines.append(f"### {cat['name']} ({req})")
        if cat["checks"]:
            for check in cat["checks"]:
                desc = f" — {check['description']}" if check["description"] else ""
                lines.append(
                    f"- [ ] `{check['id']}`: `{check['command']}`{desc}"
                )
        if cat["evidence"]:
            lines.append("Evidence requirements:")
            for item in cat["evidence"]:
                lines.append(f"- [ ] {item}")
        if not cat["checks"] and not cat["evidence"]:
            lines.append("- (no checks or evidence requirements configured)")
    lines.append("")
    lines.append("## After running the checks")
    lines.append("")
    lines.append(
        "Write `.release-check.json` with per-category status and evidence, then "
        "validate it with `tools/release_plan.py validate .release-check.json`."
    )
    lines.append("")
    lines.append(APPROVAL_REMINDER)
    return "\n".join(lines) + "\n"


def validate_record_shape(record: Any) -> list[str]:
    """Structural record errors (exit code 2)."""
    errors: list[str] = []
    if not isinstance(record, dict):
        return ["record must be a JSON object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append(
            f"record.schema_version must be {SCHEMA_VERSION} "
            f"(got {record.get('schema_version')!r})"
        )
    if not is_nonempty_str(record.get("version")):
        errors.append("record.version must be a non-empty string")
    verdict = record.get("verdict")
    if verdict not in ("ready", "not ready"):
        errors.append("record.verdict must be 'ready' or 'not ready'")
    if not isinstance(record.get("categories"), dict):
        errors.append("record.categories must be an object")
    return errors


def record_blockers(record: dict[str, Any], profile: dict[str, Any]) -> list[str]:
    """Return reasons the record cannot be `Release: ready`."""
    blockers: list[str] = []
    blockers.extend(f"profile gap: {gap}" for gap in profile_gaps(profile))
    profile_categories = profile.get("categories", {})
    record_categories = record.get("categories", {})
    required_names = list(REQUIRED_CATEGORIES) + sorted(
        name for name in profile_categories if name not in REQUIRED_CATEGORIES
    )
    for name in required_names:
        profile_cat = profile_categories.get(name)
        if not isinstance(profile_cat, dict):
            # For a missing required category, profile_gaps already added a blocker.
            if name not in profile_categories:
                continue
            continue
        if name not in record_categories:
            blockers.append(f"category '{name}': missing from record")
            continue
        rec_cat = record_categories[name]
        if not isinstance(rec_cat, dict):
            blockers.append(f"category '{name}': must be an object in record")
            continue
        status = rec_cat.get("status")
        if status not in RECORD_STATUSES:
            blockers.append(
                f"category '{name}': invalid status {status!r} "
                f"(expected one of {', '.join(RECORD_STATUSES)})"
            )
        elif status != "pass":
            blockers.append(f"category '{name}': status is '{status}' (must be pass)")
        if not nonempty_evidence(rec_cat.get("evidence")):
            blockers.append(f"category '{name}': missing evidence")

        rec_checks_raw = rec_cat.get("checks", [])
        if not isinstance(rec_checks_raw, list):
            blockers.append(f"category '{name}': checks must be a list")
            rec_checks_raw = []
        rec_checks: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(rec_checks_raw):
            if not isinstance(item, dict):
                blockers.append(
                    f"category '{name}': checks[{index}] must be an object"
                )
                continue
            check_id = item.get("id")
            if not is_nonempty_str(check_id):
                blockers.append(f"category '{name}': checks[{index}].id is missing")
                continue
            if check_id in rec_checks:
                blockers.append(
                    f"category '{name}': duplicate record check '{check_id}'"
                )
            rec_checks[check_id] = item

        planned_ids: set[str] = set()
        for check in profile_cat.get("checks") or []:
            if not isinstance(check, dict):
                continue
            check_id = check.get("id")
            if not is_nonempty_str(check_id):
                continue
            planned_ids.add(check_id)
            rec_check = rec_checks.get(check_id)
            if rec_check is None:
                blockers.append(
                    f"category '{name}': check '{check_id}' missing from record"
                )
                continue
            cstatus = rec_check.get("status")
            if cstatus not in RECORD_STATUSES:
                blockers.append(
                    f"category '{name}': check '{check_id}' has invalid status "
                    f"{cstatus!r}"
                )
            elif cstatus != "pass":
                blockers.append(
                    f"category '{name}': check '{check_id}' status is '{cstatus}' "
                    "(must be pass)"
                )
            if not nonempty_evidence(rec_check.get("evidence")):
                blockers.append(
                    f"category '{name}': check '{check_id}' missing evidence"
                )

        for check_id, rec_check in rec_checks.items():
            if check_id in planned_ids:
                continue
            cstatus = rec_check.get("status")
            if cstatus != "pass":
                blockers.append(
                    f"category '{name}': check '{check_id}' status is "
                    f"{cstatus!r} (must be pass)"
                )
            if not nonempty_evidence(rec_check.get("evidence")):
                blockers.append(
                    f"category '{name}': check '{check_id}' missing evidence"
                )

    if not is_nonempty_str(record.get("residual_risk")):
        blockers.append("record.residual_risk must be a non-empty string")
    if not is_nonempty_str(record.get("next_step")):
        blockers.append("record.next_step must be a non-empty string")
    return blockers


def resolve_profile(root: Path, profile_arg: str | None) -> Path:
    if profile_arg:
        return Path(profile_arg).expanduser().resolve()
    return (root / ".se-harness" / "release.json").resolve()


def load_profile_file(path: Path) -> dict[str, Any]:
    try:
        doc = load_json(path, "release profile")
    except (FileNotFoundError, ValueError) as exc:
        raise ProfileError(str(exc)) from exc
    errors = validate_profile(doc)
    if errors:
        raise ProfileError(
            f"invalid release profile {path}:\n" + "\n".join(f"  - {e}" for e in errors)
        )
    return doc


def cmd_plan(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    profile_path = resolve_profile(root, args.profile)
    try:
        profile = load_profile_file(profile_path)
    except ProfileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    plan = build_plan(profile, profile_path)
    if args.format == "json":
        print(json.dumps(plan, indent=2))
    else:
        sys.stdout.write(render_plan_markdown(plan))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    profile_path = resolve_profile(root, args.profile)
    try:
        profile = load_profile_file(profile_path)
    except ProfileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    record_path = (
        Path(args.record).expanduser().resolve()
        if args.record
        else (root / ".release-check.json").resolve()
    )
    try:
        record = load_json(record_path, "release record")
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    shape_errors = validate_record_shape(record)
    if shape_errors:
        print(
            f"error: malformed release record {record_path}:\n"
            + "\n".join(f"  - {e}" for e in shape_errors),
            file=sys.stderr,
        )
        return 2
    blockers = record_blockers(record, profile)
    if record.get("verdict") == "not ready":
        blockers.insert(0, "record declares verdict 'not ready'")
    if record.get("verdict") == "ready" and not blockers:
        print("Release: ready")
        print("")
        print(f"Version: {record.get('version')}")
        print(f"Record: {record_path}")
        print(f"Profile: {profile_path}")
        print(f"Residual risk: {evidence_text(record.get('residual_risk'))}")
        print(f"Next step: {evidence_text(record.get('next_step'))}")
        print("")
        print(APPROVAL_REMINDER)
        return 0
    print("Release: not ready")
    print("")
    print(f"Version: {record.get('version')}")
    print(f"Record: {record_path}")
    print("Blockers:")
    for blocker in blockers:
        print(f"- {blocker}")
    if is_nonempty_str(record.get("next_step")):
        print("")
        print(f"Next step: {evidence_text(record.get('next_step'))}")
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="release_plan.py",
        description=(
            "Select release checks from a profile and validate "
            ".release-check.json records without executing commands."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="print the release check plan")
    p_plan.add_argument("--root", default=".", help="repository root (default: .)")
    p_plan.add_argument(
        "--profile",
        default=None,
        help="release profile path (default: <root>/.se-harness/release.json)",
    )
    p_plan.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="output format (default: markdown)",
    )
    p_plan.set_defaults(func=cmd_plan)

    p_validate = sub.add_parser(
        "validate", help="validate a release record and print the verdict"
    )
    p_validate.add_argument(
        "record",
        nargs="?",
        default=None,
        help="release record path (default: <root>/.release-check.json)",
    )
    p_validate.add_argument("--root", default=".", help="repository root (default: .)")
    p_validate.add_argument(
        "--profile",
        default=None,
        help="release profile path (default: <root>/.se-harness/release.json)",
    )
    p_validate.set_defaults(func=cmd_validate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
