#!/usr/bin/env python3
"""Self-test for design_plan.py. Run after any change to the script or schema."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import design_plan as dp  # noqa: E402

CLI = str(HERE / "design_plan.py")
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
        "project": "sample-portal",
        "gates": {
            "information_model": {
                "sources": [
                    "docs/architecture.md",
                    "docs/domain-model.json",
                    "docs/openapi.json",
                ],
                "notes": "Map screens to entities and API operations.",
            },
            "design_source": {
                "sources": [
                    "docs/mockups/portal.html",
                    "docs/information-architecture.md",
                    "src/ui/manifest.json",
                ]
            },
            "style_consistency": {
                "sources": ["docs/design-system.md", "src/styles/tokens.css"]
            },
        },
        "owners": [
            {
                "fact": "tokens",
                "source": "src/styles/tokens.css",
                "mirrors": ["docs/mockups/portal.html"],
                "sync": {
                    "direction": "app->mockup",
                    "command": "npm run sync:mockup",
                    "check": "npm run verify:mockup",
                },
            },
            {
                "fact": "screen manifest",
                "source": "src/ui/manifest.json",
                "mirrors": ["docs/information-architecture.md"],
                "sync": {
                    "direction": "app->mockup",
                    "command": "npm run sync:mockup",
                },
            },
        ],
        "checks": [
            {
                "id": "model",
                "command": "npm run verify:model",
                "kind": "model",
                "gate": "information_model",
                "cost": "targeted",
                "proves": "screen manifest and mock-up match architecture-owned entities/capabilities/API operations",
                "when": {
                    "paths": ["src/ui/**", "docs/mockups/**"],
                    "flags": ["model", "screen"],
                },
            },
            {
                "id": "unit",
                "command": "npm run test:unit",
                "kind": "test",
                "gate": "cross-cutting",
                "cost": "targeted",
                "proves": "rendered UI/data behavior for the touched screen",
                "when": {"paths": ["src/ui/**", "tests/**"]},
            },
            {
                "id": "style",
                "command": "npm run verify:style",
                "kind": "style",
                "gate": "style_consistency",
                "cost": "targeted",
                "proves": "tokens/primitives/theme parity have no local dialect",
                "when": {
                    "paths": ["src/ui/**", "src/styles/**", "docs/mockups/**"],
                    "flags": ["style", "tokens", "theme"],
                },
            },
            {
                "id": "mockup",
                "command": "npm run verify:mockup",
                "kind": "mockup",
                "gate": "design_source",
                "cost": "package",
                "proves": "managed mock-up contract matches the app",
                "when": {
                    "paths": ["docs/mockups/**", "src/ui/manifest.json"],
                    "flags": ["mockup", "design-source"],
                },
            },
            {
                "id": "a11y",
                "command": "npm run verify:a11y",
                "kind": "a11y",
                "gate": "style_consistency",
                "cost": "package",
                "proves": "static accessibility and semantic checks for changed UI",
                "when": {"paths": ["src/ui/**"], "flags": ["a11y"]},
            },
            {
                "id": "docs",
                "command": "npm run verify:docs",
                "kind": "docs",
                "gate": "design_source",
                "cost": "targeted",
                "proves": "doc links and design surfaces are current",
                "when": {"paths": ["docs/**", "README.md"]},
            },
            {
                "id": "verify-all",
                "command": "npm run verify:all",
                "kind": "aggregate",
                "gate": "cross-cutting",
                "cost": "full",
                "proves": "aggregate static, unit, contract, mock-up, style, a11y and docs chain",
                "when": {
                    "paths": ["src/ui/manifest.json", "src/styles/tokens.css"],
                    "flags": ["shared-seam", "full", "theme-contract"],
                },
            },
        ],
        "layers": [
            {"name": "Gate 1", "when": "screen/field/action", "check": "model"},
            {"name": "Gate 3", "when": "style/token/theme", "check": "style, a11y"},
        ],
    }


def gate_file_list(profile: dict) -> list[str]:
    paths = []
    for gate in profile["gates"].values():
        paths.extend(gate["sources"])
    for owner in profile.get("owners", []):
        paths.append(owner["source"])
        paths.extend(owner.get("mirrors", []))
    return sorted(set(paths))


def write_repo_files(repo: Path, paths: list[str]) -> None:
    for relative in paths:
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("fixture\n", encoding="utf-8")


def valid_verified(**overrides: object) -> dict:
    rec = {
        "schema_version": 1,
        "change": "Add Last active column to Users screen and mock-up",
        "mode": "design",
        "status": "verified",
        "issue": "UI-42",
        "gates": {
            "information_model": {
                "verdict": "compliant",
                "mapping": "Users -> User (user:read) via GET /api/users; lastActiveAt is nullable and owned by User.",
                "evidence": "npm run verify:model passed; manifest/mock-up map matches domain/API.",
            },
            "design_source": {
                "verdict": "updated",
                "evidence": "docs/mockups/portal.html Users table updated; verify:mockup passed.",
            },
            "style_consistency": {
                "verdict": "consistent",
                "evidence": "Reused Table/MissingValue primitives and tokens in light/dark; verify:style passed.",
            },
        },
        "checks": [
            {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "Users maps to User"},
            {"id": "style", "command": "npm run verify:style", "result": "pass", "evidence": "exit 0"},
        ],
        "not_verified": [],
        "residual_risk": [],
    }
    rec.update(overrides)
    return rec


def valid_not_verified() -> dict:
    return {
        "schema_version": 1,
        "change": "Add Team workspaces screen with archive action",
        "mode": "design",
        "status": "not verified",
        "gates": {
            "information_model": {
                "verdict": "blocked",
                "evidence": "docs/architecture.md and docs/openapi.json define no Workspace entity, capability or endpoint.",
            },
            "design_source": {
                "verdict": "not_assessed",
                "evidence": "Waiting on the architecture/API decision; no mock-up change made.",
            },
            "style_consistency": {
                "verdict": "not_assessed",
                "evidence": "No visual contract until the model is approved; no UI code changed.",
            },
        },
        "checks": [
            {
                "id": "model",
                "command": "npm run verify:model",
                "result": "fail",
                "evidence": "Workspace entity/endpoints are absent from the domain/API contract",
            }
        ],
        "not_verified": [
            "Workspace entity, ownership, capabilities and archive endpoint are absent from the architecture and API."
        ],
        "residual_risk": [],
        "next_step": "Add Workspace to the architecture/domain model and OpenAPI, approve it, then update the manifest, mock-up and UI.",
    }


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "repo"
    repo.mkdir()
    profile = sample_profile()
    write_repo_files(repo, gate_file_list(profile))

    # Glob and path semantics.
    check("glob src/** matches nested file", dp.path_matches("src/**", "src/a/b.ts"))
    check("glob src/** does not match prefix sibling", not dp.path_matches("src/**", "srcx/a.ts"))
    check("glob **/*.md matches root README", dp.path_matches("**/*.md", "README.md"))
    check("glob **/*.md matches nested doc", dp.path_matches("**/*.md", "docs/a/b.md"))
    check("glob *.md stays at root", dp.path_matches("*.md", "README.md") and not dp.path_matches("*.md", "docs/a.md"))
    check("glob ? matches one segment char", dp.path_matches("src/?.ts", "src/a.ts") and not dp.path_matches("src/?.ts", "src/ab.ts"))

    check("relative path keeps dirs", dp.normalize_relpath("./src/ui/a.ts", repo) == "src/ui/a.ts")
    check("relative dotfile keeps leading dot", dp.normalize_relpath("./.github/workflows/ci.yml", repo) == ".github/workflows/ci.yml")
    check("root dotfile keeps leading dot", dp.normalize_relpath("./.env", repo) == ".env")
    check("absolute path inside repo becomes relative", dp.normalize_relpath(str(repo / "src" / "b.ts"), repo) == "src/b.ts")
    try:
        dp.normalize_relpath("../outside.ts", repo)
        check("escaping path rejected", False)
    except dp.UsageError:
        check("escaping path rejected", True)

    # Profile validation.
    check("sample profile valid", dp.validate_profile(profile) == [])
    check("non-object profile rejected", dp.validate_profile([]) == ["profile must be a JSON object"])
    bad = sample_profile()
    bad["schema_version"] = 2
    check("bad schema version rejected", any("schema_version" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["project"] = 3
    check("non-string project rejected", any("project" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    del bad["gates"]["style_consistency"]
    check("missing gate rejected", any("style_consistency" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["gates"]["extra_gate"] = {"sources": ["x"]}
    check("unknown gate key rejected", any("unknown gate" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["gates"]["information_model"]["sources"] = []
    check("empty gate sources rejected", any("sources must be a non-empty list" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["gates"]["information_model"]["sources"] = ["/etc/passwd"]
    check("absolute gate source rejected", any("non repo-relative" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["gates"]["information_model"]["sources"] = ["../outside.md"]
    check("escaping gate source rejected", any("non repo-relative" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["gates"]["information_model"]["notes"] = 3
    check("non-string gate notes rejected", any("notes" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["owners"].append(dict(bad["owners"][0]))
    check("duplicate owner fact rejected", any("duplicate" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["owners"][0]["sync"]["direction"] = "sideways"
    check("bad sync direction rejected", any("sync.direction" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["owners"][0]["source"] = "/tmp/tokens.css"
    check("absolute owner source rejected", any("repo-relative" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["owners"][0]["mirrors"] = [" "]
    check("blank owner mirror rejected", any("mirrors[0]" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["owners"][0]["sync"]["check"] = ""
    check("blank sync check rejected", any("sync.check" in e for e in dp.validate_profile(bad)))
    ok = sample_profile()
    check("owner sync without check accepted", dp.validate_profile(ok) == [])
    bad = sample_profile()
    bad["checks"] = []
    check("empty checks rejected", any("non-empty list" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"].append({"id": "model", "command": "echo x", "gate": "style_consistency", "cost": "targeted"})
    check("duplicate check id rejected", any("duplicate" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["gate"] = "visual"
    check("bad check gate rejected", any("gate must be one of" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["cost"] = "instant"
    check("bad cost rejected", any("cost" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["command"] = "  "
    check("blank command rejected", any("command" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["when"] = {"globs": ["src/**"]}
    check("unknown when field rejected", any("unknown field" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["when"] = {"paths": ["../secret/**"]}
    check("escaping when pattern rejected", any("non repo-relative" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["checks"][0]["when"] = {"always": "yes"}
    check("non-boolean always rejected", any("always" in e for e in dp.validate_profile(bad)))
    bad = sample_profile()
    bad["layers"] = [{"name": "L1", "when": "x", "check": ""}]
    check("blank layer check rejected", any("layers[0].check" in e for e in dp.validate_profile(bad)))

    # Plan selection.
    p = dp.build_plan(profile, ["src/ui/screens.mjs", "tests/ui.test.mjs"], [], "design", repo / dp.PROFILE_NAME, repo)
    check("screen change selects model+unit+style+a11y",
          [c["id"] for c in p["selected"]] == ["model", "unit", "style", "a11y"])
    check("screen change does not escalate", p["escalated"] is False)
    check("unselected full gate explained", any(c["id"] == "verify-all" for c in p["not_selected"]))
    check("selected items carry gate and reason", all(c["gate"] and "reason" in c for c in p["selected"]))
    check("gates grouped with selected checks",
          [g["selected_checks"] for g in p["gates"]] == [["model"], [], ["style", "a11y"]])
    check("clean profile has no gaps", p["profile_gaps"] == [])
    check("owners carried into plan", [o["fact"] for o in p["owners"]] == ["tokens", "screen manifest"])
    check("design proof mentions architecture-owned", "architecture-owned" in p["proof"]["requirement"])

    p = dp.build_plan(profile, ["docs/mockups/portal.html"], [], "mockup", repo / dp.PROFILE_NAME, repo)
    check("mockup change selects model/style/docs/mockup",
          [c["id"] for c in p["selected"]] == ["model", "style", "docs", "mockup"])
    check("gate 2 gets mockup+docs", "design_source" == next(g["id"] for g in p["gates"] if "mockup" in g["selected_checks"]))
    check("mockup proof forbids claiming app UI changed",
          "without claiming shipped app UI changed" in p["proof"]["requirement"])

    p = dp.build_plan(profile, ["src/styles/tokens.css"], [], "token", repo / dp.PROFILE_NAME, repo)
    check("token path selects style and escalates to full",
          [c["id"] for c in p["selected"]] == ["style", "verify-all"] and p["escalated"])
    check("full gate sorted after targeted", p["selected"][0]["cost"] == "targeted" and p["selected"][-1]["cost"] == "full")
    check("token proof mentions every theme",
          "every affected theme block" in p["proof"]["requirement"])

    p = dp.build_plan(profile, ["src/ui/screens.mjs"], ["SHARED-SEAM", "Mockup"], "copy", repo / dp.PROFILE_NAME, repo)
    check("risk flags case-insensitive and additive",
          "verify-all" in [c["id"] for c in p["selected"]] and "mockup" in [c["id"] for c in p["selected"]])
    check("flags normalized lowercase", p["flags"] == ["mockup", "shared-seam"])
    check("shared seam escalates", p["escalated"] is True)
    check("copy proof mentions single copy owner", "single copy owner" in p["proof"]["requirement"])

    p = dp.build_plan(profile, ["src/ui/screens.mjs"], [], "a11y", repo / dp.PROFILE_NAME, repo)
    check("a11y proof mentions browser walk", "browser walk" in p["proof"]["requirement"])
    check("plan JSON serializable", isinstance(json.dumps(p), str))

    p = dp.build_plan(profile, ["README.bin"], [], "design", repo / dp.PROFILE_NAME, repo)
    check("no matching checks yields gap", any("no checks matched" in g for g in p["profile_gaps"]))

    missing = sample_profile()
    missing["gates"]["information_model"]["sources"].append("docs/missing.md")
    p = dp.build_plan(missing, ["src/ui/screens.mjs"], [], "design", repo / dp.PROFILE_NAME, repo)
    check("missing gate source reported",
          any("gate information_model: source not found: docs/missing.md" in g for g in p["profile_gaps"]))

    missing_owner = sample_profile()
    missing_owner["owners"][0]["mirrors"].append("docs/mockups/missing.html")
    p = dp.build_plan(missing_owner, ["src/ui/screens.mjs"], [], "design", repo / dp.PROFILE_NAME, repo)
    check("missing owner mirror reported",
          any("owner tokens: mirror not found: docs/mockups/missing.html" in g for g in p["profile_gaps"]))

    no_gate_checks = sample_profile()
    no_gate_checks["checks"] = [c for c in no_gate_checks["checks"] if c["gate"] != "design_source"]
    p = dp.build_plan(no_gate_checks, ["src/ui/screens.mjs"], [], "design", repo / dp.PROFILE_NAME, repo)
    check("gate with no checks defined reported",
          any("gate design_source: no checks defined in profile" in g for g in p["profile_gaps"]))

    source_glob = sample_profile()
    source_glob["gates"]["information_model"]["sources"].append("docs/*.md")
    check("source glob accepted when matching", dp.source_exists(repo, "docs/*.md"))
    check("source existence false for missing literal", not dp.source_exists(repo, "docs/nope.md"))

    # Record validation.
    check("valid verified record accepted", dp.validate_record(valid_verified()) == [])
    check("valid not-verified record accepted", dp.validate_record(valid_not_verified()) == [])
    for mode in dp.VALID_MODES:
        check(f"verified record accepts mode {mode}", dp.validate_record(valid_verified(mode=mode)) == [])

    check("verified with blocked info gate rejected", any("information_model.verdict 'compliant'" in e for e in dp.validate_record(valid_verified(status="verified", gates={
        "information_model": {"verdict": "blocked", "evidence": "missing entity"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("verified with not_assessed info gate rejected", any("information_model.verdict 'compliant'" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "not_assessed", "evidence": "not checked"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("compliant info gate requires mapping", any("mapping" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "evidence": "model verified"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("verified with blocked design_source rejected", any("design_source.verdict" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "blocked", "evidence": "mock-up cannot update"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("verified with not_assessed style rejected", any("style_consistency.verdict" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "not_assessed", "evidence": "style not checked"},
    }))))
    check("verified accepts not_applicable design source and style", dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "not_applicable", "evidence": "no design source exists for this internal state"},
        "style_consistency": {"verdict": "not_applicable", "evidence": "no visual change"},
    })) == [])
    check("verified accepts changed_with_contract style", dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "changed_with_contract", "evidence": "token added to all themes/mock-up/docs"},
    })) == [])
    check("missing gate rejected", any("style_consistency" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
    }))))
    check("unknown gate rejected", any("unknown gate" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
        "accessibility": {"verdict": "consistent", "evidence": "ok"},
    }))))
    check("missing gate evidence rejected", any("evidence" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "compliant", "mapping": "Users -> User", "evidence": "  "},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("bad gate verdict rejected", any("verdict must be one of" in e for e in dp.validate_record(valid_verified(gates={
        "information_model": {"verdict": "fine", "mapping": "Users -> User", "evidence": "model ok"},
        "design_source": {"verdict": "updated", "evidence": "mock-up updated"},
        "style_consistency": {"verdict": "consistent", "evidence": "style ok"},
    }))))
    check("verified with failed check rejected", any("pass or not-applicable" in e for e in dp.validate_record(valid_verified(checks=[
        {"id": "model", "command": "npm run verify:model", "result": "fail", "evidence": "1 mismatch"},
    ]))))
    check("verified with not-run check rejected", any("pass or not-applicable" in e for e in dp.validate_record(valid_verified(checks=[
        {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "ok"},
        {"id": "a11y", "command": "npm run verify:a11y", "result": "not-run", "evidence": "no browser"},
    ]))))
    check("verified without passing check rejected", any("at least one passing check" in e for e in dp.validate_record(valid_verified(checks=[]))))
    check("verified with only not-applicable check rejected", any("at least one passing check" in e for e in dp.validate_record(valid_verified(checks=[
        {"id": "docs", "command": "npm run verify:docs", "result": "not-applicable", "reason": "docs unchanged"},
    ]))))
    check("verified with not_verified item rejected", any("must not list not_verified" in e for e in dp.validate_record(valid_verified(not_verified=["oops"]))))
    check("verified allows documented residual risk", dp.validate_record(valid_verified(residual_risk=["live browser not available"])) == [])
    check("missing residual_risk key rejected", any("residual_risk" in e for e in dp.validate_record(valid_verified() | {"residual_risk": None})))
    check("missing not_verified key rejected", any("not_verified" in e for e in dp.validate_record(valid_verified() | {"not_verified": None})))
    skipped = valid_verified()
    skipped["checks"] = [
        {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "ok"},
        {"id": "mockup", "command": "npm run verify:mockup", "result": "skipped"},
    ]
    check("skipped check needs reason", any("reason must explain" in e for e in dp.validate_record(skipped)))
    na = valid_verified()
    na["checks"].append({"id": "mockup", "command": "npm run verify:mockup", "result": "not-applicable", "reason": "no mock-up exists"})
    check("not-applicable check needs only reason", dp.validate_record(na) == [])
    no_evidence = valid_verified(checks=[
        {"id": "model", "command": "npm run verify:model", "result": "pass"},
    ])
    check("pass check needs evidence", any("evidence must be a non-empty string" in e for e in dp.validate_record(no_evidence)))
    dup_check = valid_verified(checks=[
        {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "ok"},
        {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "again"},
    ])
    check("duplicate check id rejected", any("duplicate" in e for e in dp.validate_record(dup_check)))
    check("blank check command rejected", any("command" in e for e in dp.validate_record(valid_verified(checks=[
        {"id": "model", "command": " ", "result": "pass", "evidence": "ok"},
    ]))))
    check("bad mode rejected", any("mode must be one of" in e for e in dp.validate_record(valid_verified(mode="frontend"))))
    check("bad status rejected", any("status must be exactly" in e for e in dp.validate_record(valid_verified(status="probably done"))))
    check("blank issue rejected", any("issue" in e for e in dp.validate_record(valid_verified(issue=" "))))
    check("non-string next_step rejected", any("next_step" in e for e in dp.validate_record(valid_verified(next_step=5))))
    check("not verified requires not_verified reasons", any("must name at least one" in e for e in dp.validate_record(valid_not_verified() | {"not_verified": []})))
    check("not verified requires next_step", any("next_step" in e for e in dp.validate_record(valid_not_verified() | {"next_step": ""})))
    nv = valid_not_verified()
    nv.pop("next_step")
    check("not verified missing next_step rejected", any("next_step" in e for e in dp.validate_record(nv)))
    check("not verified allows compliant gates and passing checks", dp.validate_record(valid_verified(status="not verified", not_verified=["a11y browser check could not run"], next_step="Run npm run test:e2e")) == [])
    check("not verified with missing gate evidence rejected", any("evidence" in e for e in dp.validate_record(valid_not_verified() | {"gates": {
        "information_model": {"verdict": "blocked", "evidence": ""},
        "design_source": {"verdict": "not_assessed", "evidence": "waiting"},
        "style_consistency": {"verdict": "not_assessed", "evidence": "waiting"},
    }})))
    check("record JSON serializable", isinstance(json.dumps(valid_verified()), str))

    # CLI plan.
    (repo / dp.PROFILE_NAME).write_text(json.dumps(profile), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed", "src/ui/screens.mjs", "--json"],
        capture_output=True, text=True, check=False,
    )
    data = json.loads(proc.stdout)
    check("CLI plan exits 0 and emits JSON", proc.returncode == 0 and data["selected"][0]["id"] == "model")
    check("CLI JSON includes gates/owners/gaps",
          len(data["gates"]) == 3 and len(data["owners"]) == 2 and data["profile_gaps"] == [])
    proc = subprocess.run([sys.executable, CLI, "plan", "--repo", str(repo)], capture_output=True, text=True)
    check("CLI plan requires changed paths", proc.returncode == 2 and "at least one --changed" in proc.stderr)
    other = root / "other"
    other.mkdir()
    proc = subprocess.run([sys.executable, CLI, "plan", "--repo", str(other), "--changed", "a.ts"], capture_output=True, text=True)
    check("CLI plan reports missing profile", proc.returncode == 2 and "profile not found" in proc.stderr)
    bad_profile = root / "bad-profile.json"
    bad_profile.write_text("{not json", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--profile", str(bad_profile), "--changed", "a.ts"],
        capture_output=True, text=True,
    )
    check("CLI plan reports invalid JSON profile", proc.returncode == 2 and "invalid JSON in profile" in proc.stderr)
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed", "../outside.ts"],
        capture_output=True, text=True,
    )
    check("CLI plan rejects escaping changed path", proc.returncode == 2 and "escapes repository" in proc.stderr)
    changed_file = root / "changed.txt"
    changed_file.write_text("# comment\nsrc/ui/screens.mjs\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed-file", str(changed_file), "--mode", "token"],
        capture_output=True, text=True,
    )
    check("CLI plan reads changed-file and text output",
          proc.returncode == 0 and "UI design change plan: sample-portal (token mode)" in proc.stdout
          and "Design gates:" in proc.stdout and "Shared-fact owners:" in proc.stdout
          and "Profile gaps / warnings:" in proc.stdout and "Proof requirement:" in proc.stdout)
    proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed", "src/ui/screens.mjs", "--mode", "bogus"],
        capture_output=True, text=True,
    )
    check("CLI plan rejects bad mode", proc.returncode == 2)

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
    invalid = root / "invalid.json"
    invalid.write_text("{broken", encoding="utf-8")
    proc = subprocess.run([sys.executable, CLI, "check", str(invalid)], capture_output=True, text=True)
    check("CLI check reports invalid JSON", proc.returncode == 2 and "invalid JSON in record" in proc.stderr)

    # Profile doctor.
    manifest_scripts = {
        name: ("exit 1" if name == "sync:mockup" else "echo ok")
        for name in [
            "sync:mockup",
            "verify:mockup",
            "verify:model",
            "test:unit",
            "verify:style",
            "verify:a11y",
            "verify:docs",
            "verify:all",
        ]
    }
    (repo / "package.json").write_text(json.dumps({"scripts": manifest_scripts}), encoding="utf-8")
    report = dp.doctor_profile(repo, profile, repo / dp.PROFILE_NAME)
    check(
        "doctor accepts clean sample profile",
        report["valid"] and report["errors"] == [] and report["warnings"] == [],
    )
    check(
        "doctor checks owner sync/check and gate commands statically",
        len(report["command_checks"]) == 10
        and all(item["status"] == "ok" for item in report["command_checks"]),
    )
    missing_source = sample_profile()
    missing_source["gates"]["information_model"]["sources"].append("docs/missing.md")
    report = dp.doctor_profile(repo, missing_source, repo / dp.PROFILE_NAME)
    check(
        "doctor reports missing gate source",
        not report["valid"]
        and any("gate information_model: source not found: docs/missing.md" in e for e in report["errors"]),
    )
    missing_mirror = sample_profile()
    missing_mirror["owners"][0]["mirrors"].append("docs/mockups/missing.html")
    report = dp.doctor_profile(repo, missing_mirror, repo / dp.PROFILE_NAME)
    check(
        "doctor reports missing owner mirror",
        not report["valid"]
        and any(
            "owner tokens: mirror not found: docs/mockups/missing.html" in e
            for e in report["errors"]
        ),
    )
    missing_cmd = sample_profile()
    missing_cmd["checks"][0]["command"] = "npm run verify:nope"
    report = dp.doctor_profile(repo, missing_cmd, repo / dp.PROFILE_NAME)
    check(
        "doctor reports missing package script",
        not report["valid"]
        and any("check model" in e and "verify:nope" in e for e in report["errors"]),
    )
    check(
        "doctor records missing command status",
        any(
            item["status"] == "missing" and "verify:nope" in item["command"]
            for item in report["command_checks"]
        ),
    )
    missing_script = sample_profile()
    missing_script["checks"][0]["command"] = "node scripts/verify-missing.ts"
    report = dp.doctor_profile(repo, missing_script, repo / dp.PROFILE_NAME)
    check(
        "doctor reports missing local script path",
        not report["valid"] and any("does not exist" in e for e in report["errors"]),
    )
    unverified = dp.static_command_check(repo, "pnpm --filter web test")
    check("doctor treats unresolvable commands as unverified", unverified["status"] == "unverified")
    (repo / "Makefile").write_text("verify:\n\techo ok\n", encoding="utf-8")
    make_ok = dp.static_command_check(repo, "make verify")
    make_missing = dp.static_command_check(repo, "make nope")
    check(
        "doctor verifies Makefile targets",
        make_ok["status"] == "ok" and make_missing["status"] == "missing",
    )
    unreachable = sample_profile()
    unreachable["checks"][0]["when"] = {}
    report = dp.doctor_profile(repo, unreachable, repo / dp.PROFILE_NAME)
    check(
        "doctor reports unreachable check",
        not report["valid"]
        and any("check model can never match" in e for e in report["errors"]),
    )
    flag_only = sample_profile()
    flag_only["checks"][3]["when"] = {"flags": ["mockup"]}
    report = dp.doctor_profile(repo, flag_only, repo / dp.PROFILE_NAME)
    check(
        "doctor warns about flag-only check",
        report["valid"]
        and any(
            "reachable only through risk flags" in w and "mockup" in w
            for w in report["warnings"]
        ),
    )
    unknown_layer = sample_profile()
    unknown_layer["layers"].append({"name": "Extra", "when": "x", "check": "ghost"})
    report = dp.doctor_profile(repo, unknown_layer, repo / dp.PROFILE_NAME)
    check(
        "doctor reports unknown layer check",
        not report["valid"]
        and any("references unknown check `ghost`" in e for e in report["errors"]),
    )
    no_gate_checks = sample_profile()
    no_gate_checks["checks"] = [
        c for c in no_gate_checks["checks"] if c["gate"] != "information_model"
    ]
    report = dp.doctor_profile(repo, no_gate_checks, repo / dp.PROFILE_NAME)
    check(
        "doctor reports gate with no checks",
        not report["valid"]
        and any("gate information_model: no checks defined in profile" in e for e in report["errors"]),
    )
    dup_command = sample_profile()
    dup_command["checks"][1]["command"] = "npm run verify:model"
    report = dp.doctor_profile(repo, dup_command, repo / dp.PROFILE_NAME)
    check(
        "doctor warns about shared check command",
        any("share command" in w for w in report["warnings"]),
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "--repo", str(repo), "--json"],
        capture_output=True, text=True,
    )
    doctor_json = json.loads(proc.stdout)
    check(
        "CLI profile doctor emits valid JSON report",
        proc.returncode == 0 and doctor_json["valid"] is True and len(doctor_json["gates"]) == 3,
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "--repo", str(repo)],
        capture_output=True, text=True,
    )
    check(
        "CLI profile doctor text output",
        proc.returncode == 0
        and "Design-change profile doctor" in proc.stdout
        and "Status: ok" in proc.stdout
        and "Commands:" in proc.stdout,
    )
    broken_prof = root / "doctor-broken.json"
    broken_payload = sample_profile()
    broken_payload["gates"]["design_source"]["sources"].append("docs/nope.md")
    broken_prof.write_text(json.dumps(broken_payload), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "--repo", str(repo), "--profile", str(broken_prof), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI profile doctor exits 1 with findings",
        proc.returncode == 1 and json.loads(proc.stdout)["valid"] is False,
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "--repo", str(other)],
        capture_output=True, text=True,
    )
    check(
        "CLI profile doctor reports missing profile",
        proc.returncode == 2 and "profile not found" in proc.stderr,
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "--repo", str(repo), "--profile", str(bad_profile)],
        capture_output=True, text=True,
    )
    check(
        "CLI profile doctor reports invalid JSON",
        proc.returncode == 2 and "invalid JSON in profile" in proc.stderr,
    )

    # Profile init.
    init_repo = root / "init-repo"
    init_repo.mkdir()
    init_sources = [
        "docs/architecture.md",
        "docs/openapi.json",
        "docs/design-system.md",
        "docs/mockups/portal.html",
        "docs/information-architecture.md",
        "src/styles/tokens.css",
        "src/ui/manifest.json",
        "tests/unit.test.mjs",
    ]
    write_repo_files(init_repo, init_sources)
    (init_repo / "node_modules" / "pkg").mkdir(parents=True)
    (init_repo / "node_modules" / "pkg" / "manifest.json").write_text("{}\n", encoding="utf-8")
    init_scripts = {
        name: "echo ok"
        for name in [
            "test",
            "test:unit",
            "verify:model",
            "verify:style",
            "verify:mockup",
            "verify:docs",
            "verify:a11y",
            "sync:mockup",
            "verify:all",
            "serve",
        ]
    }
    (init_repo / "package.json").write_text(json.dumps({"scripts": init_scripts}), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "init", "--repo", str(init_repo), "--json"],
        capture_output=True, text=True,
    )
    init_data = json.loads(proc.stdout)
    check(
        "CLI profile init creates starter profile",
        proc.returncode == 0
        and (init_repo / dp.PROFILE_NAME).is_file()
        and init_data["created"].endswith(dp.PROFILE_NAME),
    )
    check(
        "profile init discovers package scripts",
        "npm run verify:model" in init_data["checks"]
        and "npm run verify:mockup" in init_data["checks"]
        and "npm run verify:style" in init_data["checks"]
        and "npm run serve" not in init_data["checks"],
    )
    check(
        "profile init skips ignored directories",
        all("node_modules" not in source for sources in init_data["sources"].values() for source in sources),
    )
    init_profile = json.loads((init_repo / dp.PROFILE_NAME).read_text(encoding="utf-8"))
    init_report = dp.doctor_profile(init_repo, init_profile, init_repo / dp.PROFILE_NAME)
    check(
        "profile init output passes doctor",
        init_report["valid"] and init_report["errors"] == [],
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "init", "--repo", str(init_repo)],
        capture_output=True, text=True,
    )
    check(
        "profile init refuses to overwrite existing profile",
        proc.returncode == 2 and "already exists" in proc.stderr,
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "init", "--repo", str(init_repo), "--force", "--json"],
        capture_output=True, text=True,
    )
    check(
        "profile init --force overwrites",
        proc.returncode == 0 and json.loads(proc.stdout)["created"].endswith(dp.PROFILE_NAME),
    )
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "init", "--repo", str(init_repo), "--profile", "config/design.json", "--json"],
        capture_output=True, text=True,
    )
    check(
        "profile init honors custom profile path",
        proc.returncode == 0 and (init_repo / "config" / "design.json").is_file(),
    )
    empty_repo = root / "empty-repo"
    (empty_repo / "docs").mkdir(parents=True)
    (empty_repo / "docs" / "architecture.md").write_text("fixture\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "profile", "init", "--repo", str(empty_repo), "--json"],
        capture_output=True, text=True,
    )
    empty_data = json.loads(proc.stdout)
    check(
        "profile init warns when no commands discovered",
        proc.returncode == 0
        and empty_data["checks"] == []
        and any("no repo check commands" in w for w in empty_data["warnings"]),
    )

    # Markdown record parsing and validation.
    verified_md = """Verification: verified
Change: Add Last active column to Users screen and mock-up
Issue: UI-42
Information model: Users -> User (user:read) via GET /api/users; compliant.
Mock-up: docs/mockups/portal.html updated; verify:mockup passed.
Style: reused Table and MissingValue primitives and existing tokens; verify:style passed.
Checks:
- [model] `npm run verify:model` -> pass: Users maps to User
- [unit] `npm run test:unit` -> pass (5 tests): all passed
Residual risk: none
"""
    parsed, parse_errors = dp.parse_markdown_record(verified_md)
    md_errors = list(dict.fromkeys(parse_errors + dp.validate_record(parsed)))
    check(
        "Markdown verified record parses and validates",
        md_errors == []
        and parsed["status"] == "verified"
        and parsed["checks"][0]["command"] == "npm run verify:model",
    )
    check(
        "Markdown parenthetical evidence preserved",
        parsed["checks"][1]["evidence"] == "5 tests: all passed",
    )
    check("Markdown optional Mode defaults to design", parsed["mode"] == "design")
    check(
        "Markdown residual risk none becomes empty list",
        parsed["residual_risk"] == [] and parsed["not_verified"] == [],
    )
    nv_md = """Verification: not verified
Change: Add Team workspaces screen with archive action
Information model: blocked — no Workspace entity or archive endpoint.
Design source: not updated; waits on the architecture/API contract.
Style: not assessed; no visual contract yet.
Checks:
- [model] `npm run verify:model` -> fail: Workspace is absent from the contract
Not verified:
- Workspace entity, ownership and archive endpoint are missing.
Residual risk: none beyond the missing model.
Next step: add Workspace to the architecture and OpenAPI, then update the UI.
"""
    parsed_nv, errs_nv = dp.parse_markdown_record(nv_md)
    check(
        "Markdown not-verified record validates with design-source alias",
        list(dict.fromkeys(errs_nv + dp.validate_record(parsed_nv))) == []
        and parsed_nv["gates"]["design_source"]["verdict"] == "not_assessed"
        and parsed_nv["status"] == "not verified",
    )
    none_md = """Verification: not verified
Change: Add Team workspaces screen
Information model: blocked — no Workspace entity.
Mock-up: not updated; waits on the architecture/API contract.
Style: not assessed.
Checks: none
Not verified:
- Workspace entity is missing from the architecture.
Residual risk: none
Next step: add the Workspace entity to the architecture first.
"""
    parsed_none, errs_none = dp.parse_markdown_record(none_md)
    check(
        "Markdown Checks: none accepted for not verified",
        list(dict.fromkeys(errs_none + dp.validate_record(parsed_none))) == []
        and parsed_none["checks"] == [],
    )
    soft_md = verified_md.replace("Verification: verified", "Verdict: verified")
    parsed_soft, errs_soft = dp.parse_markdown_record(soft_md)
    check(
        "Markdown soft Verdict line rejected",
        parsed_soft["status"] == ""
        and any("unsupported `Verdict:`" in e for e in errs_soft)
        and any("missing exact standalone" in e for e in errs_soft),
    )
    _, errs_soft2 = dp.parse_markdown_record(
        verified_md.replace("Verification: verified", "Verification: mostly verified")
    )
    check(
        "Markdown soft status value rejected",
        any("must be exactly" in e for e in errs_soft2),
    )
    _, errs_missing = dp.parse_markdown_record(
        verified_md.replace("Mock-up: docs/mockups/portal.html updated; verify:mockup passed.\n", "")
    )
    check(
        "Markdown missing required label rejected",
        any("missing required `Mock-up:` field" in e for e in errs_missing),
    )
    missing_checks_md = verified_md.split("Checks:")[0] + "Residual risk: none\n"
    _, errs_missing_checks = dp.parse_markdown_record(missing_checks_md)
    check(
        "Markdown missing Checks field rejected",
        any("missing required `Checks:` field" in e for e in errs_missing_checks),
    )
    _, errs_malformed = dp.parse_markdown_record(
        verified_md.replace(
            "- [unit] `npm run test:unit` -> pass (5 tests): all passed",
            "- unit passed",
        )
    )
    check(
        "Markdown malformed check line rejected",
        any("Checks line must be" in e for e in errs_malformed),
    )
    parsed_fail, _ = dp.parse_markdown_record(
        verified_md.replace("-> pass: Users maps to User", "-> fail: Users does not map")
    )
    check(
        "Markdown verified with fail check rejected",
        any("pass or not-applicable" in e for e in dp.validate_record(parsed_fail)),
    )
    parsed_nv_gap, _ = dp.parse_markdown_record(
        nv_md.split("Not verified:")[0] + "Residual risk: none\nNext step: add it.\n"
    )
    check(
        "Markdown not verified without Not verified section rejected",
        any("must name at least one" in e for e in dp.validate_record(parsed_nv_gap)),
    )
    parsed_nv_step, _ = dp.parse_markdown_record(nv_md.split("Next step:")[0])
    check(
        "Markdown not verified without Next step rejected",
        any("next_step" in e for e in dp.validate_record(parsed_nv_step)),
    )
    parsed_gap, _ = dp.parse_markdown_record(
        verified_md.replace(
            "Residual risk: none",
            "Not verified:\n- something failed\nResidual risk: none",
        )
    )
    check(
        "Markdown verified with Not verified bullet rejected",
        any("must not list not_verified" in e for e in dp.validate_record(parsed_gap)),
    )
    parsed_nonegap, errs_nonegap = dp.parse_markdown_record(
        verified_md.replace("Residual risk: none", "Not verified: none\nResidual risk: none")
    )
    check(
        "Markdown verified allows Not verified: none",
        list(dict.fromkeys(errs_nonegap + dp.validate_record(parsed_nonegap))) == []
        and parsed_nonegap["not_verified"] == [],
    )
    rec_auto, errs_auto, fmt_auto = dp.parse_record_text(verified_md, "auto")
    check(
        "record parser auto-detects Markdown",
        fmt_auto == "md"
        and errs_auto == []
        and rec_auto["change"].startswith("Add Last active"),
    )
    rec_json, errs_json, fmt_json = dp.parse_record_text(json.dumps(valid_verified()), "auto")
    check(
        "record parser auto-detects JSON",
        fmt_json == "json" and errs_json == [] and rec_json["status"] == "verified",
    )
    _, errs_bad_json, fmt_bad = dp.parse_record_text("{broken", "auto")
    check(
        "record parser reports invalid JSON",
        fmt_bad == "json" and any("invalid JSON" in e for e in errs_bad_json),
    )
    good_md = root / "design-change.md"
    good_md.write_text(verified_md, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(good_md), "--json"],
        capture_output=True, text=True,
    )
    data_md = json.loads(proc.stdout)
    check(
        "CLI check accepts valid Markdown by suffix",
        proc.returncode == 0 and data_md["valid"] is True and data_md["format"] == "md",
    )
    soft_file = root / "soft.md"
    soft_file.write_text(soft_md, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(soft_file), "--json"],
        capture_output=True, text=True,
    )
    soft_result = json.loads(proc.stdout)
    check(
        "CLI check rejects soft Markdown verdict",
        proc.returncode == 1
        and soft_result["valid"] is False
        and any("Verdict" in e for e in soft_result["errors"]),
    )
    md_as_txt = root / "record.txt"
    md_as_txt.write_text(verified_md, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(md_as_txt), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check auto-detects Markdown content",
        proc.returncode == 0 and json.loads(proc.stdout)["format"] == "md",
    )
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(md_as_txt), "--format", "md", "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check honors --format md",
        proc.returncode == 0 and json.loads(proc.stdout)["format"] == "md",
    )
    json_as_txt = root / "record-json.txt"
    json_as_txt.write_text(json.dumps(valid_verified()), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(json_as_txt), "--format", "json", "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check honors --format json",
        proc.returncode == 0 and json.loads(proc.stdout)["format"] == "json",
    )
    md_in_json = root / "markdown-as.json"
    md_in_json.write_text(verified_md, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(md_in_json)],
        capture_output=True, text=True,
    )
    check(
        "CLI check treats .json suffix strictly",
        proc.returncode == 2 and "invalid JSON in record" in proc.stderr,
    )

    # Plan cross-check.
    plan_proc = subprocess.run(
        [sys.executable, CLI, "plan", "--repo", str(repo), "--changed", "src/ui/screens.mjs", "--json"],
        capture_output=True, text=True,
    )
    plan_file = root / "plan.json"
    plan_file.write_text(plan_proc.stdout, encoding="utf-8")
    plan_obj = json.loads(plan_proc.stdout)
    check(
        "plan fixture selects model/unit/style/a11y",
        plan_proc.returncode == 0
        and [item["id"] for item in plan_obj["selected"]] == ["model", "unit", "style", "a11y"],
    )
    full_checks = [
        {"id": "model", "command": "npm run verify:model", "result": "pass", "evidence": "Users maps to User"},
        {"id": "unit", "command": "npm run test:unit", "result": "pass", "evidence": "5 tests passed"},
        {"id": "style", "command": "npm run verify:style", "result": "pass", "evidence": "exit 0"},
        {"id": "a11y", "command": "npm run verify:a11y", "result": "pass", "evidence": "ok"},
    ]
    plan_good = root / "plan-good.json"
    plan_good.write_text(json.dumps(valid_verified(checks=full_checks)), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(plan_good), "--plan", str(plan_file), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check --plan accepts matching record",
        proc.returncode == 0 and json.loads(proc.stdout)["valid"] is True,
    )
    missing_selected = root / "plan-missing.json"
    missing_selected.write_text(json.dumps(valid_verified(checks=full_checks[:2])), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(missing_selected), "--plan", str(plan_file), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check --plan reports missing selected check",
        proc.returncode == 1
        and any(
            "plan-selected check `style`" in e
            for e in json.loads(proc.stdout)["errors"]
        ),
    )
    wrong_cmd = [dict(full_checks[0], command="npm run verify:model --fast")] + full_checks[1:]
    wrong_cmd_file = root / "plan-cmd.json"
    wrong_cmd_file.write_text(json.dumps(valid_verified(checks=wrong_cmd)), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(wrong_cmd_file), "--plan", str(plan_file), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check --plan reports command mismatch",
        proc.returncode == 1
        and any(
            "does not match plan command" in e
            for e in json.loads(proc.stdout)["errors"]
        ),
    )
    rejected_claim = full_checks + [
        {"id": "verify-all", "command": "npm run verify:all", "result": "pass", "evidence": "exit 0"}
    ]
    rejected_file = root / "plan-rejected.json"
    rejected_file.write_text(json.dumps(valid_verified(checks=rejected_claim)), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(rejected_file), "--plan", str(plan_file), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check --plan rejects claimed not-selected pass",
        proc.returncode == 1
        and any(
            "was explicitly not selected" in e
            for e in json.loads(proc.stdout)["errors"]
        ),
    )
    nv_allowed = valid_verified(
        checks=full_checks + [
            {
                "id": "verify-all",
                "command": "npm run verify:all",
                "result": "not-applicable",
                "reason": "no shared contract moved",
            }
        ]
    )
    check(
        "plan cross-check allows not-selected check marked not-applicable",
        dp.validate_record_against_plan(nv_allowed, plan_obj) == [],
    )
    extra_ok = valid_verified(
        checks=full_checks + [
            {"id": "ad-hoc", "command": "npm run custom", "result": "pass", "evidence": "extra"}
        ]
    )
    check(
        "plan cross-check allows extra ad-hoc checks",
        dp.validate_record_against_plan(extra_ok, plan_obj) == [],
    )
    check(
        "plan cross-check rejects non-plan JSON",
        any(
            "plan file must be" in e
            for e in dp.validate_record_against_plan(valid_verified(), {"nope": 1})
        ),
    )
    md_plan_text = """Verification: verified
Change: Add Last active column and shared style update
Information model: Users -> User (user:read) via GET /api/users; compliant.
Mock-up: docs/mockups/portal.html updated; verify:mockup passed.
Style: reused primitives and tokens; verify:style passed.
Checks:
- [model] `npm run verify:model` -> pass: mapping ok
- [unit] `npm run test:unit` -> pass: 5 tests
- [style] `npm run verify:style` -> pass: exit 0
- [a11y] `npm run verify:a11y` -> pass: ok
Residual risk: none
"""
    md_plan = root / "plan-record.md"
    md_plan.write_text(md_plan_text, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, CLI, "check", str(md_plan), "--plan", str(plan_file), "--json"],
        capture_output=True, text=True,
    )
    check(
        "CLI check cross-checks Markdown record against plan",
        proc.returncode == 0 and json.loads(proc.stdout)["valid"] is True,
    )

print(f"\n{passed} checks passed, {len(failed)} failed")
if failed:
    print("FAILED: " + ", ".join(failed))
    sys.exit(1)
