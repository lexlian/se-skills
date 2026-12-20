#!/usr/bin/env python3
"""Self-test for verify_plan.py. Run after any change to the script or schema."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_plan as vp  # noqa: E402

CLI = str(HERE / "verify_plan.py")
passed = 0
failed: list[str] = []


def check(name: str, condition: bool) -> None:
    global passed
    if condition:
        passed += 1
        print(f"PASS {name}")
    else:
        failed.append(name)
        print(f"FAIL {name}")


def sample_profile() -> dict:
    return {
        "schema_version": 1,
        "project": "sample",
        "checks": [
            {"id": "unit", "command": "npm test", "kind": "test", "cost": "targeted",
             "proves": "changed behavior", "when": {"paths": ["src/**", "tests/**"]}},
            {"id": "typecheck", "command": "npm run typecheck", "kind": "typecheck", "cost": "targeted",
             "when": {"paths": ["src/**"]}},
            {"id": "docs", "command": "npm run verify:docs", "kind": "docs", "cost": "targeted",
             "when": {"paths": ["docs/**", "README.md"], "flags": ["docs"]}},
            {"id": "contract", "command": "npm run verify:contracts", "kind": "contract", "cost": "package",
             "when": {"paths": ["docs/contract.md", "src/core/**"], "flags": ["contract", "config"]}},
            {"id": "verify-all", "command": "npm run verify:all", "kind": "aggregate", "cost": "full",
             "when": {"paths": ["src/core/**"], "flags": ["shared-seam", "full"]}},
        ],
        "layers": [{"name": "L1", "when": "module behavior", "check": "unit"}],
    }


def valid_verified(**overrides: object) -> dict:
    rec = {
        "schema_version": 1,
        "change": "Add title truncation",
        "mode": "change",
        "status": "verified",
        "proof": {
            "kind": "failing-test",
            "command": "npm test -- tests/title.test.mjs",
            "before": "new test failed with title.length 50",
            "after": "new test passes",
            "evidence": "test added in tests/title.test.mjs; red before green after",
        },
        "checks": [
            {"id": "unit", "command": "npm test", "result": "pass", "evidence": "9 passed"},
            {"id": "typecheck", "command": "npm run typecheck", "result": "pass", "evidence": "exit 0"},
        ],
        "not_verified": [],
        "residual_risk": [],
    }
    rec.update(overrides)
    return rec


def valid_not_verified() -> dict:
    return {
        "schema_version": 1,
        "change": "Add archiveAfterDays config",
        "mode": "change",
        "status": "not verified",
        "proof": {
            "kind": "failing-test",
            "command": "npm test",
            "before": "new config test failed before the key existed",
            "after": "",
            "evidence": "local tests pass; integration needs a live service",
        },
        "checks": [
            {"id": "unit", "command": "npm test", "result": "pass", "evidence": "11 passed"},
            {"id": "integration", "command": "npm run test:integration", "result": "fail",
             "evidence": "ACME_API_TOKEN missing"},
        ],
        "not_verified": ["integration check could not run without ACME_API_TOKEN"],
        "residual_risk": ["end-to-end config loading is unproven"],
        "next_step": "Set ACME_API_TOKEN and run npm run test:integration",
    }


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "repo"
    repo.mkdir()

    # Glob matching semantics.
    check("glob src/** matches nested file", vp.path_matches("src/**", "src/a/b.ts"))
    check("glob src/** does not match prefix sibling", not vp.path_matches("src/**", "srcx/a.ts"))
    check("glob **/*.md matches root README", vp.path_matches("**/*.md", "README.md"))
    check("glob **/*.md matches nested doc", vp.path_matches("**/*.md", "docs/a/b.md"))
    check("glob *.md stays at root", vp.path_matches("*.md", "README.md") and not vp.path_matches("*.md", "docs/a.md"))
    check("glob ? matches one segment char", vp.path_matches("src/?.ts", "src/a.ts") and not vp.path_matches("src/?.ts", "src/ab.ts"))

    # Path normalization.
    check("relative path keeps dirs", vp.normalize_relpath("./src/a.ts", repo) == "src/a.ts")
    check("relative dotfile keeps leading dot", vp.normalize_relpath("./.github/workflows/ci.yml", repo) == ".github/workflows/ci.yml")
    check("root dotfile keeps leading dot", vp.normalize_relpath("./.env", repo) == ".env")
    check("absolute path inside repo becomes relative", vp.normalize_relpath(str(repo / "src" / "b.ts"), repo) == "src/b.ts")
    try:
        vp.normalize_relpath("../outside.ts", repo)
        check("escaping path rejected", False)
    except vp.UsageError:
        check("escaping path rejected", True)

    # Profile validation.
    profile = sample_profile()
    check("sample profile valid", vp.validate_profile(profile) == [])
    dup = sample_profile()
    dup["checks"].append({"id": "unit", "command": "echo x", "cost": "targeted"})
    check("duplicate check id rejected", any("duplicate" in e for e in vp.validate_profile(dup)))
    bad_cost = sample_profile()
    bad_cost["checks"][0]["cost"] = "instant"
    check("bad cost rejected", any("cost" in e for e in vp.validate_profile(bad_cost)))
    bad_when = sample_profile()
    bad_when["checks"][0]["when"] = {"globs": ["src/**"]}
    check("unknown when field rejected", any("unknown field" in e for e in vp.validate_profile(bad_when)))
    empty = sample_profile()
    empty["checks"] = []
    check("empty checks rejected", any("non-empty list" in e for e in vp.validate_profile(empty)))
    bad_command = sample_profile()
    bad_command["checks"][0]["command"] = "  "
    check("blank command rejected", any("command" in e for e in vp.validate_profile(bad_command)))

    # Plan selection.
    p = vp.build_plan(profile, ["src/a.ts", "tests/a.test.ts"], [], "change", repo / ".change-verification.json")
    check("simple code change selects unit+typecheck only",
          [c["id"] for c in p["selected"]] == ["unit", "typecheck"])
    check("simple change does not escalate", p["escalated"] is False)
    check("unselected full gate explained", any(c["id"] == "verify-all" for c in p["not_selected"]))
    check("selected items carry match reason", all("reason" in c for c in p["selected"]))
    check("change proof mentions failing proof", "fails on the current code" in p["proof"]["requirement"])

    p = vp.build_plan(profile, ["docs/guide.md"], [], "docs", repo / ".change-verification.json")
    check("docs change selects docs check", [c["id"] for c in p["selected"]] == ["docs"])
    check("docs mode proof avoids mandatory behavior test", "Add a behavior test only" in p["proof"]["requirement"])
    check("docs mode proof names claims and links checklist", "shipped state" in p["proof"]["requirement"] and "links" in p["proof"]["requirement"])

    p = vp.build_plan(profile, ["docs/contract.md"], [], "change", repo / ".change-verification.json")
    check("contract doc path selects contract+docs", [c["id"] for c in p["selected"]] == ["docs", "contract"])

    p = vp.build_plan(profile, ["src/core/config.ts"], [], "change", repo / ".change-verification.json")
    check("shared seam path escalates to full gate", "verify-all" in [c["id"] for c in p["selected"]] and p["escalated"])
    check("full gate sorted after targeted/package", [c["id"] for c in p["selected"]] == ["unit", "typecheck", "contract", "verify-all"])

    p = vp.build_plan(profile, ["README.md"], ["CONFIG"], "bugfix", repo / ".change-verification.json")
    check("risk flags case-insensitive and additive", [c["id"] for c in p["selected"]] == ["docs", "contract"])
    check("bugfix proof asks for reproduction + regression", "one-command reproduction" in p["proof"]["requirement"])

    p = vp.build_plan(profile, ["src/a.ts"], [], "refactor", repo / ".change-verification.json")
    check("refactor proof asks for unchanged behavior", "behavior is unchanged" in p["proof"]["requirement"])
    check("plan JSON serializable", isinstance(json.dumps(p), str))

    # CLI plan.
    (repo / vp.PROFILE_NAME).write_text(json.dumps(profile), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed", "src/a.ts", "--json"],
        capture_output=True, text=True, check=False,
    )
    data = json.loads(proc.stdout)
    check("CLI plan exits 0 and emits JSON", proc.returncode == 0 and data["selected"][0]["id"] == "unit")
    proc = subprocess.run([sys.executable, CLI, "plan", "--repo", str(repo)], capture_output=True, text=True)
    check("CLI plan requires changed paths", proc.returncode == 2 and "at least one --changed" in proc.stderr)
    other = root / "other"
    other.mkdir()
    proc = subprocess.run([sys.executable, CLI, "plan", "--repo", str(other), "--changed", "a.ts"], capture_output=True, text=True)
    check("CLI plan reports missing profile", proc.returncode == 2 and "profile not found" in proc.stderr)
    changed_file = root / "changed.txt"
    changed_file.write_text("# comment\nsrc/a.ts\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed-file", str(changed_file), "--mode", "bugfix"],
        capture_output=True, text=True,
    )
    check("CLI plan reads changed-file and text output", proc.returncode == 0 and "Verification plan: sample (bugfix mode)" in proc.stdout and "Proof:" in proc.stdout)

    # Record validation.
    check("valid verified record accepted", vp.validate_record(valid_verified()) == [])
    check("valid not-verified record accepted", vp.validate_record(valid_not_verified()) == [])
    check("verified with failed check rejected", any("pass or not-applicable" in e for e in vp.validate_record(valid_verified(checks=[
        {"id": "unit", "command": "npm test", "result": "fail", "evidence": "1 failure"},
    ]))))
    check("verified with not_verified item rejected", any("must not list not_verified" in e for e in vp.validate_record(valid_verified(not_verified=["oops"]))))
    check("verified without passing check rejected", any("at least one passing check" in e for e in vp.validate_record(valid_verified(checks=[]))))
    check("verified requires proof.command", any("proof.command" in e for e in vp.validate_record(valid_verified(proof={
        "kind": "failing-test", "before": "red", "after": "green", "evidence": "ok",
    }))))
    check("failing test proof requires before", any("proof.before" in e for e in vp.validate_record(valid_verified(proof={
        "kind": "failing-test", "command": "npm test", "after": "green", "evidence": "ok",
    }))))
    check("not verified requires not_verified reasons", any("must name at least one" in e for e in vp.validate_record(valid_not_verified() | {"not_verified": []})))
    check("not verified requires next_step", any("next_step" in e for e in vp.validate_record(valid_not_verified() | {"next_step": ""})))
    check("verified allows documented residual risk", vp.validate_record(valid_verified(residual_risk=["e2e not run: no browser"])) == [])
    check("missing residual_risk key rejected", any("residual_risk" in e for e in vp.validate_record(valid_verified() | {"residual_risk": None})))
    skipped = valid_verified(residual_risk=[])
    skipped["checks"] = [
        {"id": "unit", "command": "npm test", "result": "pass", "evidence": "ok"},
        {"id": "docs", "command": "npm run verify:docs", "result": "skipped"},
    ]
    check("skipped check needs reason", any("reason must explain" in e for e in vp.validate_record(skipped)))
    na = json.loads(json.dumps(valid_verified()))
    na["checks"].append({"id": "docs", "command": "npm run verify:docs", "result": "not-applicable", "reason": "docs unchanged"})
    check("not-applicable needs no evidence but needs reason", vp.validate_record(na) == [])

    bug = valid_verified(mode="bugfix", issue="BUG-9", proof={
        "kind": "repro+regression", "command": "node repro.mjs",
        "before": "repro exits 1 with wrong value", "after": "repro exits 0",
        "evidence": "test repro.test.mjs fails on original src and passes after fix",
    })
    check("valid bugfix record accepted", vp.validate_record(bug) == [])
    check("bugfix record requires issue", any("issue is required" in e for e in vp.validate_record(bug | {"issue": ""})))
    check("bugfix verified requires repro+regression proof", any("repro+regression" in e for e in vp.validate_record(bug | {"proof": {
        "kind": "failing-test", "command": "npm test", "before": "red", "after": "green", "evidence": "ok",
    }})))

    # CLI check.
    good = root / "good.json"
    good.write_text(json.dumps(valid_verified()), encoding="utf-8")
    proc = subprocess.run([sys.executable, CLI, "check", str(good), "--json"], capture_output=True, text=True)
    check("CLI check accepts valid record", proc.returncode == 0 and json.loads(proc.stdout)["valid"] is True)
    bad = root / "bad.json"
    bad.write_text(json.dumps(valid_verified(status="probably done")), encoding="utf-8")
    proc = subprocess.run([sys.executable, CLI, "check", str(bad), "--json"], capture_output=True, text=True)
    check("CLI check rejects bad status", proc.returncode == 1 and json.loads(proc.stdout)["valid"] is False)
    missing = root / "missing.json"
    proc = subprocess.run([sys.executable, CLI, "check", str(missing)], capture_output=True, text=True)
    check("CLI check reports missing file", proc.returncode == 2 and "cannot read record" in proc.stderr)

print(f"\n{passed} checks passed, {len(failed)} failed")
if failed:
    print("FAILED: " + ", ".join(failed))
    sys.exit(1)
