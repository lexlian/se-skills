#!/usr/bin/env bash
# Inventory a conda env before migrating it to uv.
#
#   scripts/conda_inventory.sh <env-name> [search-root ...]
#
# Prints everything you need for Phase 0 of SKILL.md: interpreter, package
# sets, on-disk size, editable installs, and any *other* place on the machine
# that references the env by name (the reason `conda env remove` is not just a
# cleanup step).
#
# With no search roots, the parent directory of the current working tree is
# scanned so sibling repositories are covered.

set -uo pipefail

ENV="${1:-}"
if [[ -z "$ENV" ]]; then
  echo "usage: $0 <env-name> [search-root ...]" >&2
  conda env list >&2
  exit 2
fi
shift || true
ROOTS=("$@")
[[ ${#ROOTS[@]} -eq 0 ]] && ROOTS=("$(cd .. && pwd)")

ok()   { printf '  %s\n' "$*"; }
head_() { printf '\n== %s ==\n' "$*"; }

head_ "env"
ENV_PATH="$(conda env list | awk -v e="$ENV" '$1==e {print $NF}')"
if [[ -z "$ENV_PATH" ]]; then
  echo "  env '$ENV' not found" >&2
  exit 1
fi
ok "path:       $ENV_PATH"
ok "python:     $(conda run -n "$ENV" python -V 2>&1)"
ok "size:       $(du -sh "$ENV_PATH" 2>/dev/null | cut -f1)"
ok "freeze:     $(conda run -n "$ENV" pip freeze 2>/dev/null | wc -l | tr -d ' ') pip packages"
ok "conda pkgs: $(conda list -n "$ENV" 2>/dev/null | grep -c '^[a-z]') total"

head_ "editable / direct-reference installs (these pin a code location)"
conda run -n "$ENV" pip list --editable 2>/dev/null || echo "  (pip list --editable unavailable)"
conda run -n "$ENV" pip freeze 2>/dev/null | grep -E '^(-e |.* @ )' || echo "  (none)"

head_ "references to '$ENV' outside the project"
# Match env *activation*, not the bare word: a repo called "douyin" is not a
# reference to a conda env called "douyin".
PAT="conda activate[[:space:]]+${ENV}\b|conda run -n[[:space:]]+${ENV}\b|/envs/${ENV}/|CONDA_ENV[=:][[:space:]]*[\"']?${ENV}\b|conda-env:[[:space:]]*[\"']?${ENV}\b"
FOUND=0
for f in "$HOME/.zshrc" "$HOME/.zprofile" "$HOME/.bashrc" "$HOME/.bash_profile" \
         "$HOME/.profile" "$HOME/.condarc" "$HOME/.config/fish/config.fish"; do
  if [[ -f "$f" ]] && grep -Eq -- "$PAT" "$f" 2>/dev/null; then
    ok "shell config: $f"; FOUND=1
  fi
done
if [[ -d "$HOME/Library/LaunchAgents" ]] && grep -rElq -- "$PAT" "$HOME/Library/LaunchAgents" 2>/dev/null; then
  ok "launchd: $HOME/Library/LaunchAgents"; FOUND=1
fi
if [[ -d "$HOME/.config/systemd/user" ]] && grep -rElq -- "$PAT" "$HOME/.config/systemd/user" 2>/dev/null; then
  ok "systemd: $HOME/.config/systemd/user"; FOUND=1
fi
for root in "${ROOTS[@]}"; do
  [[ -d "$root" ]] || continue
  while IFS= read -r hit; do
    ok "reference: $hit"; FOUND=1
  done < <(grep -rIlE --exclude-dir=.git --exclude-dir=.venv --exclude-dir=node_modules \
             --exclude-dir=__pycache__ --exclude-dir=.pytest_cache --exclude-dir=.mypy_cache \
             -- "$PAT" "$root" 2>/dev/null \
             | grep -Ev '\.(pyc|lock)$' | head -20)
done
[[ "$FOUND" -eq 0 ]] && ok "(none found — safe to remove once verification passes)"

head_ "next"
ok "capture the baseline NOW, while this env still works:"
ok "  conda run -n $ENV python -m pytest -q > /tmp/baseline-pytest.txt 2>&1"
ok "  conda run -n $ENV pip freeze > /tmp/conda-freeze.txt"
