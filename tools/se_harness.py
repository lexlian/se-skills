#!/usr/bin/env python3
"""Portable se-skills harness CLI.

Commands:
  list      list core skills and extras with version and description
  validate  static contract checks: docs, skill frontmatter, links, portability,
            eval schema, fixture baselines, profiles and syntax
  check     validate + deterministic selftests + script syntax + unit tests
  init      install/merge the harness into a target repository (safe, idempotent)
  doctor    verify an installed target repository against its .se-harness.json

Run `python3 tools/se_harness.py <command> --help` for options.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))
import release_plan  # noqa: E402

SCHEMA_VERSION = 1
REQUIRED_ROOT_FILES = (
    "AGENTS.md",
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CHANGELOG.md",
    "docs/lifecycle.md",
    "docs/adoption.md",
    "docs/authoring.md",
    "docs/provenance.md",
    "docs/translations.md",
    "docs/playbooks/release.md",
    "tools/se_harness.py",
    "tools/release_plan.py",
    ".se-harness/release.json",
)
PROFILE_TEMPLATES = {
    ".change-verification.json": "change-verification.json",
    ".ui-design-change.json": "ui-design-change.json",
    ".se-harness/release.json": "release.json",
}
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
PROJECT_START = "<!-- se-harness:project:start -->"
PROJECT_END = "<!-- se-harness:project:end -->"
LOCAL_START = "<!-- se-harness:local:start -->"
LOCAL_END = "<!-- se-harness:local:end -->"
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_OPEN_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")

TRANSLATION_PAIRS: tuple[tuple[str, str], ...] = (
    ("README.md", "README.zh-CN.md"),
    ("AGENTS.md", "AGENTS.zh-CN.md"),
    ("docs/lifecycle.md", "docs/lifecycle.zh-CN.md"),
    ("docs/adoption.md", "docs/adoption.zh-CN.md"),
    ("docs/playbooks/release.md", "docs/playbooks/release.zh-CN.md"),
    (
        "skills/design-code-reconcile/SKILL.md",
        "skills/design-code-reconcile/SKILL.zh-CN.md",
    ),
    (
        "skills/ui-design-change/SKILL.md",
        "skills/ui-design-change/SKILL.zh-CN.md",
    ),
    (
        "skills/change-verification/SKILL.md",
        "skills/change-verification/SKILL.zh-CN.md",
    ),
    (
        "skills/refactor-programme/SKILL.md",
        "skills/refactor-programme/SKILL.zh-CN.md",
    ),
    (
        "skills/blackbox-qa/SKILL.md",
        "skills/blackbox-qa/SKILL.zh-CN.md",
    ),
    (
        "skills/coverage-programme/SKILL.md",
        "skills/coverage-programme/SKILL.zh-CN.md",
    ),
    (
        "skills/enhance-code-gates/SKILL.md",
        "skills/enhance-code-gates/SKILL.zh-CN.md",
    ),
    (
        "skills/session-efficiency-retro/SKILL.md",
        "skills/session-efficiency-retro/SKILL.zh-CN.md",
    ),
    (
        "extras/conda-to-uv/SKILL.md",
        "extras/conda-to-uv/SKILL.zh-CN.md",
    ),
)

FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("personal host path", re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")),
    ("Windows host path", re.compile(r"[A-Za-z]:\\\\Users\\\\")),
    ("personal identifier", re.compile(r"lexlian", re.I)),
    ("home agent path", re.compile(r"~/\.agents/")),
)

TEXT_SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz"}
RUNTIME_SKIP_PARTS = {"evals", "__pycache__", ".DS_Store", ".git", "node_modules"}
RUNTIME_SKIP_SUFFIXES = {".pyc", ".pyo"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None, ["missing YAML frontmatter delimited by ---"]
    raw = match.group(1).splitlines()
    data: dict[str, Any] = {}
    index = 0
    while index < len(raw):
        line = raw[index]
        if not line.strip() or line.lstrip().startswith("#"):
            index += 1
            continue
        if line.startswith((" ", "\t")):
            index += 1
            continue
        key_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not key_match:
            index += 1
            continue
        key, value = key_match.group(1), key_match.group(2).strip()
        if value in (">", "|", ">-", "|-"):
            index += 1
            parts: list[str] = []
            while index < len(raw) and (
                raw[index].startswith((" ", "\t")) or not raw[index].strip()
            ):
                if raw[index].strip():
                    parts.append(raw[index].strip())
                index += 1
            data[key] = " ".join(parts) if value.startswith(">") else "\n".join(parts)
            continue
        if key == "metadata" and value == "":
            index += 1
            meta: dict[str, str] = {}
            while index < len(raw) and (
                raw[index].startswith((" ", "\t")) or not raw[index].strip()
            ):
                item = re.match(r"^\s+([A-Za-z0-9_-]+):\s*(.*)$", raw[index])
                if item:
                    meta[item.group(1)] = item.group(2).strip().strip("\"'")
                index += 1
            data["metadata"] = meta
            continue
        data[key] = value.strip().strip("\"'")
        index += 1
    return data, []


def skill_dirs(root: Path) -> list[tuple[str, str, Path]]:
    found: list[tuple[str, str, Path]] = []
    for container, kind in (("skills", "skills"), ("extras", "extras")):
        base = root / container
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                found.append((kind, child.name, child))
    return found


def iter_files(base: Path) -> list[Path]:
    if not base.is_dir():
        return []
    return sorted(
        path
        for path in base.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and ".git" not in path.parts
        and path.name != ".DS_Store"
    )


def scan_text(base: Path) -> list[tuple[Path, int, str]]:
    hits: list[tuple[Path, int, str]] = []
    for path in iter_files(base):
        if path.suffix.lower() in TEXT_SKIP_SUFFIXES:
            continue
        try:
            if path.stat().st_size > 2_000_000:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in FORBIDDEN_PATTERNS:
                if pattern.search(line):
                    hits.append((path, line_no, f"{label}: {line.strip()[:120]}"))
                    break
    return hits


def strip_code_for_links(text: str) -> str:
    """Remove fenced code blocks and inline code spans before link scanning."""
    kept: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines():
        if fence_char is not None:
            close_re = re.compile(
                r"^\s*" + re.escape(fence_char) + "{" + str(fence_len) + r",}\s*$"
            )
            if close_re.match(line):
                fence_char = None
            continue
        match = FENCE_OPEN_RE.match(line)
        if match:
            fence = match.group(2)
            fence_char, fence_len = fence[0], len(fence)
            continue
        kept.append(line)
    without_fences = "\n".join(kept)
    return re.sub(r"`[^`\n]*`", "", without_fences)


def local_link_targets(path: Path) -> list[str]:
    text = strip_code_for_links(read_text(path))
    targets: list[str] = []
    for match in LINK_RE.finditer(text):
        target = match.group(1).strip()
        if not target or target.startswith(("#", "http://", "https://", "mailto:", "/")):
            continue
        target = target.split("#", 1)[0].split("?", 1)[0]
        if not target or any(ch in target for ch in ("<", ">", "{", "}", "*")):
            continue
        targets.append(target)
    return targets


def validate_file_links(root: Path, path: Path) -> list[str]:
    problems: list[str] = []
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        rel = path.as_posix()
    for target in local_link_targets(path):
        if not (path.parent / target).resolve().exists():
            problems.append(f"{rel}: broken link target '{target}'")
    return problems


def validate_markdown_links(skill_dir: Path) -> list[str]:
    problems: list[str] = []
    candidates = [skill_dir / "SKILL.md", skill_dir / "SKILL.zh-CN.md"]
    if (skill_dir / "references").is_dir():
        candidates.extend(sorted((skill_dir / "references").glob("*.md")))
    for path in candidates:
        if path.is_file():
            problems.extend(validate_file_links(skill_dir.parent.parent, path))
    return problems


def extract_fenced_blocks(text: str) -> tuple[list[tuple[str, str]], str | None]:
    """Return ordered (info string, body) fenced code blocks, or an error."""
    blocks: list[tuple[str, str]] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        match = FENCE_OPEN_RE.match(lines[index])
        if not match:
            index += 1
            continue
        start_line = index + 1
        fence = match.group(2)
        info = match.group(3).strip()
        close_re = re.compile(
            r"^\s*" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$"
        )
        body: list[str] = []
        index += 1
        closed = False
        while index < len(lines):
            if close_re.match(lines[index]):
                closed = True
                index += 1
                break
            body.append(lines[index])
            index += 1
        if not closed:
            return blocks, f"unclosed fenced code block starting at line {start_line}"
        blocks.append((info, "\n".join(body)))
    return blocks, None


def validate_translations(root: Path) -> list[str]:
    problems: list[str] = []
    for source_rel, zh_rel in TRANSLATION_PAIRS:
        source = root / source_rel
        zh = root / zh_rel
        if not source.is_file():
            problems.append(f"{source_rel}: required source missing")
            continue
        if not zh.is_file():
            problems.append(f"{zh_rel}: translation missing")
            continue
        text = read_text(zh)
        if zh_rel.endswith("/SKILL.zh-CN.md") and text.lstrip().startswith("---"):
            problems.append(
                f"{zh_rel}: translated skill must not duplicate YAML frontmatter"
            )
        source_links = {
            (source.parent / target).resolve() for target in local_link_targets(source)
        }
        zh_links = {
            (zh.parent / target).resolve() for target in local_link_targets(zh)
        }
        if zh.resolve() not in source_links:
            problems.append(f"{source_rel}: missing language link to '{zh_rel}'")
        if source.resolve() not in zh_links:
            problems.append(f"{zh_rel}: missing language link to '{source_rel}'")
        source_blocks, source_err = extract_fenced_blocks(read_text(source))
        zh_blocks, zh_err = extract_fenced_blocks(read_text(zh))
        for rel, error in ((source_rel, source_err), (zh_rel, zh_err)):
            if error:
                problems.append(f"{rel}: {error}")
        if (
            source_err is None
            and zh_err is None
            and source_blocks != zh_blocks
        ):
            problems.append(
                f"{zh_rel}: fenced code blocks differ from '{source_rel}' "
                f"({len(zh_blocks)} vs {len(source_blocks)})"
            )
        # Skill Markdown links are checked by validate_markdown_links.
        if not source_rel.startswith(("skills/", "extras/")):
            problems.extend(validate_file_links(root, source))
            problems.extend(validate_file_links(root, zh))
    for extra_rel in ("docs/translations.md", "CONTRIBUTING.md"):
        path = root / extra_rel
        if path.is_file():
            problems.extend(validate_file_links(root, path))
    return problems


def validate_evals(root: Path, kind: str, name: str, skill_dir: Path) -> list[str]:
    problems: list[str] = []
    evals_dir = skill_dir / "evals"
    label = f"{kind}/{name}/evals"
    if not evals_dir.is_dir():
        return [f"{label}: missing evals/ directory"]

    rubric_path = evals_dir / "rubric.md"
    if not rubric_path.is_file():
        problems.append(f"{label}/rubric.md: missing")
    elif len(read_text(rubric_path).strip()) < 200:
        problems.append(f"{label}/rubric.md: must be at least 200 characters")

    fixtures_dir = evals_dir / "fixtures"
    fixture_files = (
        [p for p in iter_files(fixtures_dir)] if fixtures_dir.is_dir() else []
    )
    if not fixtures_dir.is_dir() or not fixture_files:
        problems.append(f"{label}/fixtures: must exist with at least one file")
        fixture_files = []

    baseline_path = evals_dir / "fixture-baseline.sha256"
    listed: dict[str, str] = {}
    if not baseline_path.is_file():
        problems.append(f"{label}/fixture-baseline.sha256: missing")
    else:
        for line_no, line in enumerate(read_text(baseline_path).splitlines(), start=1):
            if not line.strip():
                continue
            match = re.match(r"^([0-9a-f]{64})\s+\*?(.+?)\s*$", line)
            if not match:
                problems.append(
                    f"{label}/fixture-baseline.sha256:{line_no}: malformed line"
                )
                continue
            digest, rel = match.group(1), match.group(2)
            rel_path = Path(rel)
            if rel_path.is_absolute() or ".." in rel_path.parts or not rel.startswith("fixtures/"):
                problems.append(
                    f"{label}/fixture-baseline.sha256:{line_no}: entry must be under fixtures/: {rel}"
                )
                continue
            target = evals_dir / rel_path
            if not target.is_file():
                problems.append(
                    f"{label}/fixture-baseline.sha256: listed file missing: {rel}"
                )
                continue
            if rel in listed:
                problems.append(
                    f"{label}/fixture-baseline.sha256: duplicate entry: {rel}"
                )
            listed[rel] = digest
            actual = sha256_file(target)
            if actual != digest:
                problems.append(
                    f"{label}/fixture-baseline.sha256: fixture drift: {rel} "
                    f"sha256 {actual} != baseline {digest}"
                )
    if fixture_files:
        actual_rel = {
            path.relative_to(evals_dir).as_posix() for path in fixture_files
        }
        for rel in sorted(actual_rel - set(listed)):
            problems.append(f"{label}: fixture file not in baseline: {rel}")
        for rel in sorted(set(listed) - actual_rel):
            if (evals_dir / rel).is_file():
                continue
            problems.append(f"{label}: baseline lists missing fixture file: {rel}")

    evals_json = evals_dir / "evals.json"
    if not evals_json.is_file():
        problems.append(f"{label}/evals.json: missing")
        return problems
    try:
        doc = json.loads(read_text(evals_json))
    except json.JSONDecodeError as exc:
        problems.append(f"{label}/evals.json: invalid JSON: {exc}")
        return problems
    if not isinstance(doc, dict):
        problems.append(f"{label}/evals.json: must be a JSON object")
        return problems
    if doc.get("skill_name") != name:
        problems.append(
            f"{label}/evals.json: skill_name must be '{name}' "
            f"(got {doc.get('skill_name')!r})"
        )
    entries = doc.get("evals")
    if not isinstance(entries, list) or not entries:
        problems.append(f"{label}/evals.json: evals must be a non-empty list")
        return problems
    seen_ids: set[int] = set()
    seen_names: set[str] = set()
    fixture_prefix = f"{kind}/{name}/evals/fixtures/"
    for index, entry in enumerate(entries):
        where = f"{label}/evals.json evals[{index}]"
        if not isinstance(entry, dict):
            problems.append(f"{where}: must be an object")
            continue
        entry_id = entry.get("id")
        if not isinstance(entry_id, int) or isinstance(entry_id, bool):
            problems.append(f"{where}: id must be an integer")
        elif entry_id in seen_ids:
            problems.append(f"{where}: duplicate id {entry_id}")
        else:
            seen_ids.add(entry_id)
        eval_name = entry.get("name")
        if not isinstance(eval_name, str) or not SLUG_RE.match(eval_name):
            problems.append(f"{where}: name must be a lowercase slug")
        elif eval_name in seen_names:
            problems.append(f"{where}: duplicate name '{eval_name}'")
        else:
            seen_names.add(eval_name)
        for field in ("prompt", "expected_output"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"{where}: {field} must be a non-empty string")
        expectations = entry.get("expectations")
        if not isinstance(expectations, list) or not expectations or not all(
            isinstance(item, str) and item.strip() for item in expectations
        ):
            problems.append(
                f"{where}: expectations must be a non-empty list of non-empty strings"
            )
            expectations = []
        files = entry.get("files")
        if not isinstance(files, list) or not files or not all(
            isinstance(item, str) and item.strip() for item in files
        ):
            problems.append(
                f"{where}: files must be a non-empty list of repo-relative paths"
            )
            files = []
        fixture_names: set[str] = set()
        for rel in files:
            if isinstance(rel, str) and rel.strip():
                rel_clean = rel.strip()
                path_parts = Path(rel_clean).parts
                if Path(rel_clean).is_absolute() or ".." in path_parts:
                    problems.append(
                        f"{where}: files entry must be repo-relative without '..': {rel_clean}"
                    )
                    continue
                if not rel_clean.startswith(fixture_prefix):
                    problems.append(
                        f"{where}: files entry must be under {fixture_prefix}: {rel_clean}"
                    )
                else:
                    fixture_part = rel_clean[len(fixture_prefix):].split("/", 1)[0]
                    fixture_names.add(fixture_prefix + fixture_part)
                if not (root / rel_clean).is_file():
                    problems.append(f"{where}: listed fixture file does not exist: {rel_clean}")
        prompt = entry.get("prompt") if isinstance(entry.get("prompt"), str) else ""
        if fixture_names and not any(prefix in prompt for prefix in fixture_names):
            problems.append(
                f"{where}: prompt must reference its fixture path "
                f"(one of: {', '.join(sorted(fixture_names))})"
            )
        text_blobs = [prompt, entry.get("expected_output") if isinstance(entry.get("expected_output"), str) else "", *[item for item in expectations if isinstance(item, str)]]
        for blob in text_blobs:
            for label_name, pattern in FORBIDDEN_PATTERNS:
                if pattern.search(blob):
                    problems.append(f"{where}: contains forbidden content ({label_name})")
                    break
    return problems


def validate_skill(root: Path, kind: str, name: str, skill_dir: Path) -> list[str]:
    problems: list[str] = []
    label = f"{kind}/{name}"
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{label}: SKILL.md missing"]
    text = read_text(skill_md)
    meta, parse_problems = parse_frontmatter(text)
    if meta is None:
        problems.append(f"{label}/SKILL.md: {parse_problems[0]}")
    else:
        if meta.get("name") != name:
            problems.append(
                f"{label}/SKILL.md: frontmatter name must be '{name}' "
                f"(got {meta.get('name')!r})"
            )
        description = meta.get("description")
        if not isinstance(description, str) or len(description.strip()) < 20:
            problems.append(f"{label}/SKILL.md: description must be a non-empty string")
        if meta.get("license") != "MIT":
            problems.append(f"{label}/SKILL.md: frontmatter license must be MIT")
        metadata = meta.get("metadata")
        version = metadata.get("version") if isinstance(metadata, dict) else None
        if not isinstance(version, str) or not SEMVER_RE.match(version):
            problems.append(
                f"{label}/SKILL.md: metadata.version must be SemVer "
                f"(got {version!r})"
            )
    problems.extend(validate_markdown_links(skill_dir))
    problems.extend(validate_evals(root, kind, name, skill_dir))
    for path, line_no, detail in scan_text(skill_dir):
        rel = path.relative_to(root).as_posix()
        problems.append(f"{rel}:{line_no}: forbidden content ({detail})")
    return problems


def check_python_syntax(root: Path) -> list[str]:
    problems: list[str] = []
    for container in ("tools", "tests", "skills", "extras"):
        base = root / container
        for path in iter_files(base):
            if path.suffix != ".py":
                continue
            try:
                compile(read_text(path), str(path), "exec")
            except SyntaxError as exc:
                rel = path.relative_to(root).as_posix()
                problems.append(f"{rel}: Python syntax error: {exc}")
    return problems


def validate_repo(root: Path) -> list[str]:
    problems: list[str] = []
    for rel in REQUIRED_ROOT_FILES:
        if not (root / rel).is_file():
            problems.append(f"{rel}: required file missing")
    agents_path = root / "AGENTS.md"
    agents_text = read_text(agents_path) if agents_path.is_file() else ""
    if agents_text:
        if agents_text.count(PROJECT_START) != 1 or agents_text.count(PROJECT_END) != 1:
            problems.append("AGENTS.md: managed project block markers are malformed")
        for label, start, end in (
            ("project", PROJECT_START, PROJECT_END),
            ("local", LOCAL_START, LOCAL_END),
        ):
            scount, ecount = agents_text.count(start), agents_text.count(end)
            if (scount == 0) != (ecount == 0):
                problems.append(f"AGENTS.md: partial {label} block markers")
            elif scount == 1 and agents_text.find(start) > agents_text.find(end):
                problems.append(f"AGENTS.md: {label} block markers are out of order")
            elif scount > 1 or ecount > 1:
                problems.append(f"AGENTS.md: duplicate {label} block markers")
    skills = skill_dirs(root)
    core_names = [name for kind, name, _ in skills if kind == "skills"]
    if not core_names:
        problems.append("skills/: no core skills found")
    for name in core_names:
        if agents_text and name not in agents_text:
            problems.append(f"AGENTS.md: does not route core skill '{name}'")
    for kind, name, skill_dir in skills:
        problems.extend(validate_skill(root, kind, name, skill_dir))

    # Profiles and release planner contract.
    profiles_dir = root / "tools" / "profiles"
    for template_name in PROFILE_TEMPLATES.values():
        path = profiles_dir / template_name
        if not path.is_file():
            problems.append(f"tools/profiles/{template_name}: missing")
            continue
        try:
            doc = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            problems.append(f"tools/profiles/{template_name}: invalid JSON: {exc}")
            continue
        if not isinstance(doc, dict) or doc.get("schema_version") != 1:
            problems.append(
                f"tools/profiles/{template_name}: schema_version must be 1"
            )
    release_profile = root / ".se-harness" / "release.json"
    if release_profile.is_file():
        try:
            doc = json.loads(read_text(release_profile))
        except json.JSONDecodeError as exc:
            problems.append(f".se-harness/release.json: invalid JSON: {exc}")
        else:
            for error in release_plan.validate_profile(doc):
                problems.append(f".se-harness/release.json: {error}")
            if isinstance(doc, dict):
                for gap in release_plan.profile_gaps(doc):
                    problems.append(f".se-harness/release.json: {gap}")

    problems.extend(validate_translations(root))
    problems.extend(check_python_syntax(root))
    return problems


# ---------------------------------------------------------------------------
# init / doctor
# ---------------------------------------------------------------------------


def runtime_files(skill_src: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for path in sorted(skill_src.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(skill_src).as_posix()
        parts = rel.split("/")
        if parts[0] in RUNTIME_SKIP_PARTS:
            continue
        if any(part in RUNTIME_SKIP_PARTS or part.startswith(".") for part in parts):
            continue
        if path.suffix in RUNTIME_SKIP_SUFFIXES:
            continue
        files[rel] = path
    return files


def skill_version(skill_dir: Path) -> str:
    meta, problems = parse_frontmatter(read_text(skill_dir / "SKILL.md"))
    if meta is None or problems:
        raise ValueError(f"{skill_dir}: missing frontmatter")
    metadata = meta.get("metadata")
    version = metadata.get("version") if isinstance(metadata, dict) else None
    if not isinstance(version, str) or not version:
        raise ValueError(f"{skill_dir}: missing metadata.version")
    return version


def source_agents_core(source: Path, skills_rel: str) -> str:
    path = source / "AGENTS.md"
    if not path.is_file():
        raise ValueError(f"source AGENTS.md missing: {path}")
    text = read_text(path)
    # Strip the documentation language switcher from installed consumer copies.
    text = re.sub(
        r"^(# AGENTS\.md[ \t]*\r?\n\r?\n)"
        r"English \| \[简体中文\]\(AGENTS\.zh-CN\.md\)[ \t]*\r?\n\r?\n",
        r"\1",
        text,
        count=1,
    )
    # Strip the optional local block, including its heading when present.
    text = re.sub(
        r"\n## Local environment notes[ \t]*\r?\n+"
        + re.escape(LOCAL_START)
        + r".*?"
        + re.escape(LOCAL_END)
        + r"[ \t]*\r?\n?",
        "\n",
        text,
        flags=re.S,
    )
    text = re.sub(
        re.escape(LOCAL_START) + r".*?" + re.escape(LOCAL_END) + r"[ \t]*\r?\n?",
        "",
        text,
        flags=re.S,
    )
    project_block = (
        f"{PROJECT_START}\n"
        f"- This repository uses the se-skills harness. Skills are installed under "
        f"`{skills_rel}/`; read the routed skill before acting.\n"
        "- Harness config: `.se-harness.json`. Edit `.change-verification.json`, "
        "`.ui-design-change.json` and `.se-harness/release.json` to match this "
        "repository's real commands.\n"
        "- Run the harness checkout's `tools/se_harness.py doctor <repo>` to check "
        "this installation.\n"
        f"{PROJECT_END}"
    )
    block_re = re.compile(re.escape(PROJECT_START) + r".*?" + re.escape(PROJECT_END), re.S)
    if block_re.search(text):
        text = block_re.sub(lambda _: project_block, text, count=1)
    else:
        text = text.rstrip("\n") + "\n\n## Project profile\n\n" + project_block + "\n"
    return text.rstrip("\n") + "\n"


def plan_agents_merge(target: Path, core_text: str) -> tuple[str, str]:
    """Return (mode, new_text) for target AGENTS.md; raise ValueError on bad markers."""
    path = target / "AGENTS.md"
    if not path.exists():
        return "created", core_text
    current = read_text(path)
    project_block_match = re.search(
        re.escape(PROJECT_START) + r".*?" + re.escape(PROJECT_END), core_text, re.S
    )
    assert project_block_match is not None
    project_block = project_block_match.group(0)
    starts, ends = current.count(PROJECT_START), current.count(PROJECT_END)
    if starts == 0 and ends == 0:
        merged = (
            current.rstrip("\n") + "\n\n## Project profile\n\n" + project_block + "\n"
        )
        return "appended project block", merged
    if starts != 1 or ends != 1 or current.find(PROJECT_START) > current.find(PROJECT_END):
        raise ValueError(
            "AGENTS.md has malformed or duplicate se-harness:project markers; "
            "refusing to edit it"
        )
    span = re.search(
        re.escape(PROJECT_START) + r".*?" + re.escape(PROJECT_END), current, re.S
    )
    assert span is not None
    merged = current[: span.start()] + project_block + current[span.end():]
    if merged == current:
        return "unchanged", current
    return "updated project block", merged


def load_manifest(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        doc = json.loads(read_text(path))
    except json.JSONDecodeError as exc:
        raise ValueError(f".se-harness.json is invalid JSON: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(".se-harness.json has unsupported schema_version")
    if not isinstance(doc.get("skills"), dict):
        raise ValueError(".se-harness.json skills must be an object")
    if not isinstance(doc.get("skills_dir"), str):
        raise ValueError(".se-harness.json skills_dir must be a string")
    return doc


def install_skills(
    source: Path,
    target: Path,
    skills_rel: str,
    include_extras: bool,
    manifest_skills: dict[str, Any],
) -> tuple[list[str], list[str]]:
    lines: list[str] = []
    problems: list[str] = []
    selections = [("skills", name) for kind, name, _ in skill_dirs(source) if kind == "skills"]
    if include_extras:
        selections += [("extras", name) for kind, name, _ in skill_dirs(source) if kind == "extras"]
    for kind, name in selections:
        src_dir = source / kind / name
        dest_dir = target / skills_rel / name
        source_files = runtime_files(src_dir)
        if not source_files:
            problems.append(f"{kind}/{name}: no runtime files to install")
            continue
        old_entry = manifest_skills.get(name)
        if dest_dir.exists() and old_entry is None and any(dest_dir.iterdir()):
            lines.append(
                f"skill {name}: SKIPPED (unmanaged existing directory left untouched)"
            )
            continue
        old_files: dict[str, str] = {}
        if isinstance(old_entry, dict) and isinstance(old_entry.get("files"), dict):
            old_files = {
                str(key): str(value)
                for key, value in old_entry["files"].items()
                if isinstance(key, str) and isinstance(value, str)
            }
        new_files: dict[str, str] = {}
        counts = {"added": 0, "updated": 0, "unchanged": 0, "removed": 0, "skipped": 0}
        for rel, src_path in source_files.items():
            src_hash = sha256_file(src_path)
            dest_path = dest_dir / rel
            if not dest_path.exists():
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src_path, dest_path)
                shutil.copymode(src_path, dest_path)
                new_files[rel] = src_hash
                counts["added"] += 1
                continue
            cur_hash = sha256_file(dest_path)
            if cur_hash == src_hash:
                new_files[rel] = src_hash
                counts["unchanged"] += 1
            elif old_entry is not None and old_files.get(rel) == cur_hash:
                shutil.copyfile(src_path, dest_path)
                shutil.copymode(src_path, dest_path)
                new_files[rel] = src_hash
                counts["updated"] += 1
            else:
                counts["skipped"] += 1
                if rel in old_files:
                    new_files[rel] = old_files[rel]
                reason = (
                    "locally modified"
                    if rel in old_files
                    else "unmanaged existing file"
                )
                lines.append(f"  {name}: skipped {rel} ({reason}; left untouched)")
        # Remove stale runtime files that the harness installed and that are unmodified.
        for rel, old_hash in sorted(old_files.items()):
            if rel in source_files:
                continue
            dest_path = dest_dir / rel
            if dest_path.exists():
                cur_hash = sha256_file(dest_path)
                if cur_hash == old_hash:
                    dest_path.unlink()
                    counts["removed"] += 1
                    parent = dest_path.parent
                    while parent != dest_dir and parent.is_dir():
                        try:
                            parent.rmdir()
                        except OSError:
                            break
                        parent = parent.parent
                else:
                    new_files[rel] = old_hash
                    counts["skipped"] += 1
                    lines.append(
                        f"  {name}: kept stale modified file {rel}; left untouched"
                    )
            # if the file is already gone, simply drop it from the manifest
        try:
            version = skill_version(src_dir)
        except ValueError as exc:
            problems.append(str(exc))
            continue
        manifest_skills[name] = {"version": version, "files": new_files}
        lines.insert(
            0,
            f"skill {name}: added={counts['added']} updated={counts['updated']} "
            f"unchanged={counts['unchanged']} removed={counts['removed']} "
            f"skipped={counts['skipped']} (v{version})",
        )
    return lines, problems


def cmd_init(args: argparse.Namespace) -> int:
    source = Path(args.source).expanduser().resolve()
    target = Path(args.target).expanduser().resolve()
    if not target.is_dir():
        print(f"error: target directory does not exist: {target}", file=sys.stderr)
        return 2
    for required in ("AGENTS.md", "skills", "tools/profiles"):
        if not (source / required).exists():
            print(
                f"error: source harness is incomplete ({required} missing): {source}",
                file=sys.stderr,
            )
            return 2
    manifest_path = target / ".se-harness.json"
    try:
        manifest = load_manifest(manifest_path)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    existing_skills_dir = manifest.get("skills_dir") if manifest else None
    if args.skills_dir:
        skills_rel = args.skills_dir.strip("/")
        if existing_skills_dir and manifest and manifest.get("skills"):
            if existing_skills_dir != skills_rel and any(
                (target / existing_skills_dir / name).exists()
                for name in manifest.get("skills", {})
            ):
                print(
                    "error: existing install uses skills_dir "
                    f"'{existing_skills_dir}', not '{skills_rel}'; keep the same "
                    "location or remove the old install first",
                    file=sys.stderr,
                )
                return 1
    else:
        skills_rel = existing_skills_dir or ".agents/skills"
    if Path(skills_rel).is_absolute() or ".." in Path(skills_rel).parts:
        print("error: --skills-dir must be a relative path inside the target", file=sys.stderr)
        return 2
    try:
        core_text = source_agents_core(source, skills_rel)
        agents_mode, agents_text = plan_agents_merge(target, core_text)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    # Check profile templates before writing anything.
    for template_name in PROFILE_TEMPLATES.values():
        if not (source / "tools" / "profiles" / template_name).is_file():
            print(
                f"error: missing profile template tools/profiles/{template_name}",
                file=sys.stderr,
            )
            return 2

    manifest_skills: dict[str, Any] = dict(
        manifest.get("skills", {}) if manifest else {}
    )
    skill_lines, problems = install_skills(
        source, target, skills_rel, args.with_extras, manifest_skills
    )
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    agents_path = target / "AGENTS.md"
    if not agents_path.exists() or read_text(agents_path) != agents_text:
        agents_path.write_text(agents_text, encoding="utf-8")

    profile_lines: list[str] = []
    for dest_rel, template_name in PROFILE_TEMPLATES.items():
        dest_path = target / dest_rel
        if dest_path.exists():
            profile_lines.append(f"profile {dest_rel}: kept (already exists)")
            continue
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "tools" / "profiles" / template_name, dest_path)
        profile_lines.append(f"profile {dest_rel}: created from template")

    new_manifest = {
        "schema_version": SCHEMA_VERSION,
        "harness": "se-skills",
        "skills_dir": skills_rel,
        "skills": {
            name: manifest_skills[name] for name in sorted(manifest_skills)
        },
    }
    manifest_text = json.dumps(new_manifest, indent=2, sort_keys=False) + "\n"
    if not manifest_path.exists() or read_text(manifest_path) != manifest_text:
        manifest_path.write_text(manifest_text, encoding="utf-8")

    print(f"AGENTS.md: {agents_mode}")
    for line in skill_lines:
        print(line)
    for line in profile_lines:
        print(line)
    print(f".se-harness.json: {skills_rel} ({len(new_manifest['skills'])} skills tracked)")
    print("Run doctor to verify the installation.")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    root = Path(args.target).expanduser().resolve()
    errors: list[str] = []
    warnings: list[str] = []
    manifest_path = root / ".se-harness.json"
    if not manifest_path.is_file():
        print(f"ERROR: .se-harness.json not found in {root} (run init first)")
        print("Status: issues found (1 errors, 0 warnings)")
        return 1
    try:
        manifest = load_manifest(manifest_path)
    except ValueError as exc:
        print(f"ERROR: {exc}")
        print("Status: issues found (1 errors, 0 warnings)")
        return 1
    assert manifest is not None
    skills_rel = manifest["skills_dir"]
    if Path(skills_rel).is_absolute() or ".." in Path(skills_rel).parts:
        errors.append(f".se-harness.json: skills_dir must be relative: {skills_rel}")
    skills = manifest.get("skills", {})
    if not isinstance(skills, dict) or not skills:
        errors.append(".se-harness.json: no skills recorded")
        skills = {}
    for name, entry in sorted(skills.items()):
        if not isinstance(entry, dict) or not isinstance(entry.get("files"), dict):
            errors.append(f"skill {name}: manifest entry is malformed")
            continue
        skill_dir = root / skills_rel / name
        files = entry["files"]
        if not skill_dir.is_dir():
            errors.append(f"skill {name}: installed directory missing: {skills_rel}/{name}")
            continue
        for rel, expected_hash in files.items():
            if not isinstance(rel, str) or ".." in Path(rel).parts or Path(rel).is_absolute():
                errors.append(f"skill {name}: invalid manifest path {rel!r}")
                continue
            path = skill_dir / rel
            if not path.is_file():
                errors.append(f"skill {name}: installed file missing: {rel}")
                continue
            actual = sha256_file(path)
            if actual != expected_hash:
                errors.append(f"skill {name}: modified installed file: {rel}")
        installed_files = {
            path.relative_to(skill_dir).as_posix() for path in iter_files(skill_dir)
        }
        for rel in sorted(installed_files - set(files)):
            warnings.append(f"skill {name}: unexpected extra file: {rel}")
        skill_md = skill_dir / "SKILL.md"
        if "SKILL.md" not in files:
            errors.append(f"skill {name}: manifest does not track SKILL.md")
        elif skill_md.is_file():
            meta, parse_problems = parse_frontmatter(read_text(skill_md))
            if meta is None:
                errors.append(f"skill {name}: SKILL.md {parse_problems[0]}")
            else:
                if meta.get("name") != name:
                    errors.append(
                        f"skill {name}: SKILL.md name is {meta.get('name')!r}"
                    )
                metadata = meta.get("metadata")
                version = metadata.get("version") if isinstance(metadata, dict) else None
                if version != entry.get("version"):
                    errors.append(
                        f"skill {name}: SKILL.md version {version!r} does not match "
                        f"manifest {entry.get('version')!r}"
                    )
    agents_path = root / "AGENTS.md"
    if not agents_path.is_file():
        errors.append("AGENTS.md: missing")
    else:
        text = read_text(agents_path)
        scount, ecount = text.count(PROJECT_START), text.count(PROJECT_END)
        if scount != 1 or ecount != 1 or text.find(PROJECT_START) > text.find(PROJECT_END):
            errors.append(
                "AGENTS.md: managed se-harness:project block is missing or malformed"
            )
    for profile_rel in PROFILE_TEMPLATES:
        path = root / profile_rel
        if not path.is_file():
            errors.append(f"{profile_rel}: profile missing")
            continue
        try:
            doc = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            errors.append(f"{profile_rel}: invalid JSON: {exc}")
            continue
        if not isinstance(doc, dict) or doc.get("schema_version") != 1:
            errors.append(f"{profile_rel}: schema_version must be 1")
            continue
        if profile_rel == ".se-harness/release.json":
            for error in release_plan.validate_profile(doc):
                errors.append(f"{profile_rel}: {error}")
    for line in errors:
        print(f"ERROR: {line}")
    for line in warnings:
        print(f"WARN: {line}")
    if errors:
        print(f"Status: issues found ({len(errors)} errors, {len(warnings)} warnings)")
        return 1
    print(
        f"Status: ok ({len(skills)} skills installed in {skills_rel}, "
        f"{len(warnings)} warnings)"
    )
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    skills = skill_dirs(root)
    if not skills:
        print("no skills found", file=sys.stderr)
        return 1
    print(f"{'NAME':<28} {'KIND':<7} {'VERSION':<9} DESCRIPTION")
    for kind, name, skill_dir in skills:
        meta, _ = parse_frontmatter(read_text(skill_dir / "SKILL.md"))
        version = "?"
        description = ""
        if meta:
            metadata = meta.get("metadata")
            version = (
                str(metadata.get("version"))
                if isinstance(metadata, dict) and metadata.get("version")
                else "?"
            )
            description = " ".join(str(meta.get("description", "")).split())
        desc = description[:90] + ("..." if len(description) > 90 else "")
        print(f"{name:<28} {kind:<7} {version:<9} {desc}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    problems = validate_repo(root)
    if problems:
        print(f"Validation failed with {len(problems)} problem(s):", file=sys.stderr)
        for problem in problems:
            print(f"- {problem}", file=sys.stderr)
        return 1
    skills = skill_dirs(root)
    print(
        f"Validation passed: {len(skills)} skills/extras, evals and fixtures valid, "
        "no portability violations."
    )
    return 0


def run_command(command: list[str], cwd: Path, env: dict[str, str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            command,
            cwd=str(cwd),
            env=env,
            text=True,
            capture_output=True,
            timeout=300,
        )
    except FileNotFoundError:
        return False, f"command not found: {command[0]}"
    except subprocess.TimeoutExpired:
        return False, f"timed out after 300s: {' '.join(command)}"
    output = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode == 0, output.strip()


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    failures: list[str] = []
    ran = 0

    print("== validate ==")
    problems = validate_repo(root)
    if problems:
        for problem in problems:
            print(f"FAIL: {problem}")
        print(f"\nvalidate failed with {len(problems)} problem(s)")
        return 1
    print("PASS: static validation")

    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    node = shutil.which("node")
    bash = shutil.which("bash")

    print("\n== syntax ==")
    for container in ("skills", "extras"):
        for path in iter_files(root / container):
            if path.suffix == ".py":
                try:
                    compile(read_text(path), str(path), "exec")
                except SyntaxError as exc:
                    failures.append(f"python syntax {path.relative_to(root)}: {exc}")
    print("PASS: python syntax")
    if node:
        js_files = [
            path
            for container in ("skills", "extras")
            for path in iter_files(root / container)
            if path.suffix in (".js", ".mjs")
        ]
        js_failed = False
        for path in js_files:
            ok, output = run_command([node, "--check", str(path)], root, env)
            ran += 1
            if not ok:
                js_failed = True
                failures.append(f"node --check {path.relative_to(root)}: {output}")
        print(
            f"{'FAIL' if js_failed else 'PASS'}: node --check ({len(js_files)} files)"
        )
    else:
        failures.append("node not found; Node 20+ is required for full check")
        print("FAIL: node not found")
    if bash:
        shell_files = [
            path
            for container in ("skills", "extras")
            for path in iter_files(root / container)
            if path.suffix == ".sh"
        ]
        sh_failed = False
        for path in shell_files:
            ok, output = run_command([bash, "-n", str(path)], root, env)
            ran += 1
            if not ok:
                sh_failed = True
                failures.append(f"bash -n {path.relative_to(root)}: {output}")
        print(f"{'FAIL' if sh_failed else 'PASS'}: bash -n ({len(shell_files)} files)")
    else:
        failures.append("bash not found; required for shell syntax checks")
        print("FAIL: bash not found")

    print("\n== selftests ==")
    selftests: list[Path] = []
    for container in ("skills", "extras"):
        for skill in sorted((root / container).glob("*")) if (root / container).is_dir() else []:
            for name in ("selftest.py", "selftest.mjs"):
                candidate = skill / "scripts" / name
                if candidate.is_file():
                    selftests.append(candidate)
    for test in selftests:
        cmd = [sys.executable, "-B", str(test)] if test.suffix == ".py" else [node or "node", str(test)]
        ok, output = run_command(cmd, root, env)
        ran += 1
        rel = test.relative_to(root).as_posix()
        if ok:
            print(f"PASS: {rel}")
        else:
            print(f"FAIL: {rel}")
            if output:
                print("\n".join(f"    {line}" for line in output.splitlines()[-25:]))
            failures.append(f"selftest {rel}")

    print("\n== unit tests ==")
    tests_dir = root / "tests"
    if tests_dir.is_dir():
        ok, output = run_command(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-v"],
            root,
            env,
        )
        ran += 1
        if not ok:
            failures.append("unit tests failed")
            if output:
                print("\n".join(output.splitlines()[-60:]))
        else:
            print("PASS: unit tests")
    else:
        failures.append("tests/ directory missing")

    print("")
    if failures:
        print(f"check failed ({len(failures)} failure(s)):")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"check passed: validation, {ran} checks/selftests/tests")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="se_harness.py",
        description="Portable software-engineering skill harness CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list core skills and extras")
    p_list.add_argument("--root", default=str(REPO_ROOT))
    p_list.set_defaults(func=cmd_list)

    p_validate = sub.add_parser("validate", help="static repository validation")
    p_validate.add_argument("--root", default=str(REPO_ROOT))
    p_validate.set_defaults(func=cmd_validate)

    p_check = sub.add_parser("check", help="validate plus deterministic tests")
    p_check.add_argument("--root", default=str(REPO_ROOT))
    p_check.set_defaults(func=cmd_check)

    p_init = sub.add_parser("init", help="install the harness into a repository")
    p_init.add_argument("target", nargs="?", default=".", help="target repository")
    p_init.add_argument(
        "--source",
        default=str(REPO_ROOT),
        help="harness source checkout (default: this checkout)",
    )
    p_init.add_argument(
        "--skills-dir",
        default=None,
        help="relative skills directory (default: .agents/skills)",
    )
    p_init.add_argument(
        "--with-extras",
        action="store_true",
        help="also install optional extras",
    )
    p_init.set_defaults(func=cmd_init)

    p_doctor = sub.add_parser("doctor", help="verify an installed repository")
    p_doctor.add_argument("target", nargs="?", default=".", help="target repository")
    p_doctor.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
