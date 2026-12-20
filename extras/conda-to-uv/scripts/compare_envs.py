#!/usr/bin/env python3
"""Compare a conda env's `pip freeze` against a uv venv's `uv pip list`.

Normalizes PEP 503 name differences (PyYAML == pyyaml, prompt_toolkit ==
prompt-toolkit), skips build tooling, and resolves the project's own entry no
matter which shape it takes (`-e git+...#egg=name` in a pip-installed conda env,
`name==0.1.0` in a uv venv).

Usage:
    uv pip list --format=freeze > /tmp/uv-freeze.txt
    conda run -n <env> pip freeze > /tmp/conda-freeze.txt
    python compare_envs.py /tmp/conda-freeze.txt /tmp/uv-freeze.txt

    # when the project name cannot be read from ./pyproject.toml
    python compare_envs.py old.txt new.txt --project my-package

Exit codes: 0 = equivalent (warnings allowed), 1 = a real difference.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Build tooling that legitimately differs between pip and uv installs and has
# no effect on runtime behaviour.
IGNORED = {"pip", "setuptools", "wheel", "distribute", "easy-install"}

NAME_RE = re.compile(r"[-_.]+")


def canon(name: str) -> str:
    """PEP 503 canonical form."""
    return NAME_RE.sub("-", name).lower()


def parse_freeze(path: Path) -> dict[str, tuple[str, str | None]]:
    """Return {canonical name: (display name, version or None for a VCS/direct ref)}."""
    out: dict[str, tuple[str, str | None]] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        # Editable / direct-reference installs: -e git+https://...#egg=name,
        # or name @ file:///path. The version is not comparable.
        if line.startswith("-e ") or line.startswith("--editable "):
            frag = line.split("#egg=", 1)[-1]
            if "#egg=" not in line:
                continue
            name = frag.split("&")[0]
            out[canon(name)] = (name, None)
            continue

        if " @ " in line or line.startswith("file:"):
            name = line.split(" @ ", 1)[0]
            out[canon(name)] = (name, None)
            continue

        # name[extra]==1.2.3
        spec = line.split(";", 1)[0].strip()
        if "==" not in spec:
            name = spec.split("[", 1)[0]
            out[canon(name)] = (name, None)
            continue

        name_part, version = spec.split("==", 1)
        name = name_part.split("[", 1)[0]
        out[canon(name)] = (name, version.strip())

    return out


def project_names(args: list[str]) -> set[str]:
    names = {canon(n) for n in args}
    pyproject = Path("pyproject.toml")
    if pyproject.exists():
        m = re.search(r'^\s*name\s*=\s*["\']([^"\']+)["\']', pyproject.read_text(), re.M)
        if m:
            names.add(canon(m.group(1)))
    return names


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old", type=Path, help="conda env `pip freeze` output")
    ap.add_argument("new", type=Path, help="`uv pip list --format=freeze` output")
    ap.add_argument("--project", action="append", default=[],
                    help="project distribution name(s) to ignore (repeatable)")
    ap.add_argument("--strict", action="store_true",
                    help="also fail on packages present only in the new env")
    args = ap.parse_args()

    old = parse_freeze(args.old)
    new = parse_freeze(args.new)
    skip = IGNORED | project_names(args.project)

    mismatched: list[tuple[str, str, str]] = []
    only_old: list[tuple[str, str | None]] = []
    only_new: list[tuple[str, str | None]] = []
    matched = 0

    for key, (display, ver) in sorted(old.items()):
        if key in skip:
            continue
        if key not in new:
            only_old.append((display, ver))
            continue
        new_display, new_ver = new[key]
        # None means "installed from a VCS/direct reference" — not comparable.
        if ver is None or new_ver is None:
            matched += 1
            continue
        if ver != new_ver:
            mismatched.append((display, ver, new_ver))
        else:
            matched += 1

    for key, (display, ver) in sorted(new.items()):
        if key in skip or key in old:
            continue
        only_new.append((display, ver))

    print(f"old: {args.old}  ({len(old)} entries)")
    print(f"new: {args.new}  ({len(new)} entries)")
    print(f"ignored (build tooling + project): {', '.join(sorted(skip))}\n")

    if matched or mismatched:
        print(f"MATCH      {matched} package(s) at the same version")
    for name, o, n in mismatched:
        print(f"MISMATCH   {name}: {o} -> {n}")
    for name, v in only_old:
        print(f"MISSING    {name}=={v}  (in conda env, absent from uv env)")
    for name, v in only_new:
        print(f"EXTRA      {name}=={v}  (in uv env only)")

    hard_fail = bool(mismatched or only_old)
    if args.strict and only_new:
        hard_fail = True

    print()
    if hard_fail:
        print("RESULT: NOT equivalent — fix before removing the conda env.")
        return 1
    if only_new:
        print("RESULT: equivalent for everything the old env provided; "
              "review the EXTRA lines.")
        return 0
    print("RESULT: equivalent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
