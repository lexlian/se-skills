"""Deterministic tests for the se-skills harness and release planner."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))
sys.dont_write_bytecode = True

import release_plan  # noqa: E402
import se_harness  # noqa: E402


def run_tool(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-B", str(TOOLS / script), *args],
        cwd=str(REPO),
        text=True,
        capture_output=True,
        env=env,
    )


def copy_repo(destination: Path) -> Path:
    shutil.copytree(
        REPO,
        destination,
        ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store", "node_modules"),
    )
    return destination


def write_json(path: Path, doc: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")


def complete_profile() -> dict:
    categories = {}
    for name in release_plan.REQUIRED_CATEGORIES:
        categories[name] = {
            "checks": [
                {
                    "id": f"{name}-check",
                    "command": f"touch {name}-marker",
                    "description": f"{name} check",
                }
            ],
            "evidence": [f"{name} evidence requirement"],
        }
    return {"schema_version": 1, "name": "demo", "categories": categories}


def ready_record(profile: dict, **overrides: object) -> dict:
    categories = {}
    for name, cat in profile["categories"].items():
        categories[name] = {
            "status": "pass",
            "evidence": f"{name} verified",
            "checks": [
                {"id": check["id"], "status": "pass", "evidence": "exit 0"}
                for check in cat.get("checks", [])
            ],
        }
    record = {
        "schema_version": 1,
        "version": "1.0.0",
        "verdict": "ready",
        "categories": categories,
        "residual_risk": "none known",
        "next_step": "obtain human approval, then tag and push",
    }
    record.update(overrides)
    return record


class RepoValidationTests(unittest.TestCase):
    def test_repo_validates_cleanly(self) -> None:
        self.assertEqual(se_harness.validate_repo(REPO), [])

    def test_cli_validate_and_list(self) -> None:
        validate = run_tool("se_harness.py", "validate")
        self.assertEqual(validate.returncode, 0, validate.stderr)
        self.assertIn("Validation passed", validate.stdout)
        listing = run_tool("se_harness.py", "list")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        for name in (
            "design-code-reconcile",
            "ui-design-change",
            "change-verification",
            "refactor-programme",
            "blackbox-qa",
            "coverage-programme",
            "enhance-code-gates",
            "session-efficiency-retro",
            "conda-to-uv",
        ):
            self.assertIn(name, listing.stdout)

    def test_validate_catches_host_path_and_fixture_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            skill_md = root / "skills" / "change-verification" / "SKILL.md"
            skill_md.write_text(
                skill_md.read_text(encoding="utf-8")
                + "\nExample path: /Users/alice/private/workspace\n",
                encoding="utf-8",
            )
            fixtures = root / "skills" / "change-verification" / "evals" / "fixtures"
            some_fixture = next(path for path in fixtures.rglob("*") if path.is_file())
            some_fixture.write_text(
                some_fixture.read_text(encoding="utf-8") + "\ndrift\n", encoding="utf-8"
            )
            result = run_tool("se_harness.py", "validate", "--root", str(root))
            self.assertEqual(result.returncode, 1)
            self.assertIn("forbidden content", result.stderr)
            self.assertIn("fixture drift", result.stderr)

    def test_validate_catches_dead_eval_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            evals_path = root / "skills" / "change-verification" / "evals" / "evals.json"
            doc = json.loads(evals_path.read_text(encoding="utf-8"))
            doc["evals"][0]["files"] = []
            write_json(evals_path, doc)
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any("files must be a non-empty list" in p for p in problems),
                problems,
            )

    def test_validate_catches_missing_fixture_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            evals_path = root / "skills" / "change-verification" / "evals" / "evals.json"
            doc = json.loads(evals_path.read_text(encoding="utf-8"))
            doc["evals"][0]["files"].append(
                "skills/change-verification/evals/fixtures/does-not-exist.txt"
            )
            write_json(evals_path, doc)
            problems = se_harness.validate_repo(root)
            self.assertTrue(any("does not exist" in p for p in problems), problems)

    def test_validate_requires_translation_pairs(self) -> None:
        for source_rel, zh_rel in se_harness.TRANSLATION_PAIRS:
            self.assertTrue((REPO / source_rel).is_file(), source_rel)
            self.assertTrue((REPO / zh_rel).is_file(), zh_rel)

    def test_validate_catches_missing_translation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            (root / "README.zh-CN.md").unlink()
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any("README.zh-CN.md: translation missing" in p for p in problems),
                problems,
            )

    def test_validate_catches_missing_language_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            english = root / "docs" / "lifecycle.md"
            original = english.read_text(encoding="utf-8")
            changed = "\n".join(
                line for line in original.splitlines() if "lifecycle.zh-CN.md" not in line
            )
            self.assertNotEqual(original, changed)
            english.write_text(changed.rstrip("\n") + "\n", encoding="utf-8")
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any(
                    "docs/lifecycle.md: missing language link to "
                    "'docs/lifecycle.zh-CN.md'" in p
                    for p in problems
                ),
                problems,
            )

    def test_validate_catches_broken_link_in_translation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            zh = root / "docs" / "lifecycle.zh-CN.md"
            zh.write_text(
                zh.read_text(encoding="utf-8") + "\n[broken](missing.zh-CN.md)\n",
                encoding="utf-8",
            )
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any(
                    "docs/lifecycle.zh-CN.md: broken link target 'missing.zh-CN.md'"
                    in p
                    for p in problems
                ),
                problems,
            )

    def test_validate_catches_fenced_block_mismatch_and_unclosed_fence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            zh = root / "docs" / "adoption.zh-CN.md"
            original = zh.read_text(encoding="utf-8")
            zh.write_text(
                original + "\n```text\nextra block\n```\n", encoding="utf-8"
            )
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any("fenced code blocks differ from 'docs/adoption.md'" in p for p in problems),
                problems,
            )
            zh.write_text(original + "\n```text\nunclosed\n", encoding="utf-8")
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any("unclosed fenced code block" in p for p in problems),
                problems,
            )

    def test_validate_catches_skill_sidecar_contract_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(Path(tmp) / "repo")
            zh = root / "skills" / "change-verification" / "SKILL.zh-CN.md"
            original = zh.read_text(encoding="utf-8")
            zh.write_text(
                "---\nname: change-verification\n---\n\n" + original,
                encoding="utf-8",
            )
            zh.write_text(
                zh.read_text(encoding="utf-8")
                + "\n[broken](references/missing.md)\n",
                encoding="utf-8",
            )
            problems = se_harness.validate_repo(root)
            self.assertTrue(
                any("must not duplicate YAML frontmatter" in p for p in problems),
                problems,
            )
            self.assertTrue(
                any(
                    "broken link target 'references/missing.md'" in p
                    for p in problems
                ),
                problems,
            )


class InitDoctorTests(unittest.TestCase):
    def test_init_empty_project_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            first = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(first.returncode, 0, first.stderr)
            agents = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn(se_harness.PROJECT_START, agents)
            self.assertIn(se_harness.PROJECT_END, agents)
            self.assertNotIn(se_harness.LOCAL_START, agents)
            self.assertIn(".agents/skills/", agents)
            manifest = json.loads((target / ".se-harness.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema_version"], 1)
            self.assertEqual(manifest["skills_dir"], ".agents/skills")
            core = {
                "blackbox-qa",
                "change-verification",
                "coverage-programme",
                "design-code-reconcile",
                "enhance-code-gates",
                "refactor-programme",
                "session-efficiency-retro",
                "ui-design-change",
            }
            self.assertEqual(set(manifest["skills"]), core)
            self.assertFalse((target / ".agents" / "skills" / "blackbox-qa" / "evals").exists())
            installed_skill = target / ".agents" / "skills" / "change-verification" / "SKILL.md"
            self.assertTrue(installed_skill.is_file())
            installed_zh = (
                target / ".agents" / "skills" / "change-verification" / "SKILL.zh-CN.md"
            )
            self.assertTrue(installed_zh.is_file())
            self.assertFalse(installed_zh.read_text(encoding="utf-8").startswith("---"))
            self.assertIn("SKILL.zh-CN.md", manifest["skills"]["change-verification"]["files"])
            self.assertNotIn("AGENTS.zh-CN.md", agents)
            self.assertNotIn("English | [简体中文]", agents)
            for profile in (
                ".change-verification.json",
                ".ui-design-change.json",
                ".se-harness/release.json",
            ):
                self.assertTrue((target / profile).is_file(), profile)
                self.assertIn("created from template", first.stdout)
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 0, doctor.stdout + doctor.stderr)
            self.assertIn("Status: ok", doctor.stdout)

            manifest_before = (target / ".se-harness.json").read_text(encoding="utf-8")
            second = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("AGENTS.md: unchanged", second.stdout)
            self.assertIn("kept (already exists)", second.stdout)
            self.assertEqual(
                (target / ".agents" / "skills" / "change-verification" / "SKILL.md").read_bytes(),
                installed_skill.read_bytes(),
            )
            self.assertEqual(manifest_before, (target / ".se-harness.json").read_text(encoding="utf-8"))

    def test_init_with_extras(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            result = run_tool("se_harness.py", "init", str(target), "--with-extras")
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((target / ".se-harness.json").read_text(encoding="utf-8"))
            self.assertIn("conda-to-uv", manifest["skills"])
            self.assertTrue(
                (target / ".agents" / "skills" / "conda-to-uv" / "SKILL.md").is_file()
            )
            self.assertTrue(
                (target / ".agents" / "skills" / "conda-to-uv" / "SKILL.zh-CN.md").is_file()
            )
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 0, doctor.stdout)

    def test_init_custom_skills_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            result = run_tool(
                "se_harness.py", "init", str(target), "--skills-dir",
                ".claude/skills",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((target / ".se-harness.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["skills_dir"], ".claude/skills")
            self.assertTrue(
                (target / ".claude" / "skills" / "change-verification" / "SKILL.md").is_file()
            )
            self.assertIn(
                ".claude/skills/", (target / "AGENTS.md").read_text(encoding="utf-8")
            )
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 0, doctor.stdout)

    def test_init_merges_existing_agents_without_clobbering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            original = "# My project\n\nKeep these rules.\n\n- Use make test.\n"
            (target / "AGENTS.md").write_text(original, encoding="utf-8")
            result = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith(original.rstrip("\n")))
            self.assertEqual(text.count(se_harness.PROJECT_START), 1)
            self.assertEqual(text.count(se_harness.PROJECT_END), 1)
            self.assertNotIn(se_harness.LOCAL_START, text)
            again = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(again.returncode, 0, again.stderr)
            text_again = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertEqual(text_again.count(se_harness.PROJECT_START), 1)
            self.assertEqual(text, text_again)

    def test_init_replaces_only_managed_project_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            original = (
                "# Project\n\nBefore block.\n\n"
                f"{se_harness.PROJECT_START}\n- old managed content\n{se_harness.PROJECT_END}\n\n"
                "After block stays.\n"
            )
            (target / "AGENTS.md").write_text(original, encoding="utf-8")
            result = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("Before block.", text)
            self.assertIn("After block stays.", text)
            self.assertNotIn("old managed content", text)
            self.assertIn(".se-harness.json", text)

    def test_init_refuses_broken_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            original = f"# Project\n\n{se_harness.PROJECT_START}\nno end marker\n"
            (target / "AGENTS.md").write_text(original, encoding="utf-8")
            result = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(result.returncode, 1)
            self.assertIn("malformed", result.stderr)
            self.assertEqual((target / "AGENTS.md").read_text(encoding="utf-8"), original)
            self.assertFalse((target / ".se-harness.json").exists())
            self.assertFalse((target / ".agents").exists())

    def test_init_updates_unmodified_and_preserves_modified_installs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = copy_repo(Path(tmp) / "source")
            target = Path(tmp) / "target"
            target.mkdir()
            init1 = run_tool("se_harness.py", "init", str(target), "--source", str(source))
            self.assertEqual(init1.returncode, 0, init1.stderr)
            installed_skill = target / ".agents" / "skills" / "change-verification" / "SKILL.md"
            source_skill = source / "skills" / "change-verification" / "SKILL.md"

            # Upstream change: an unmodified installed file is updated.
            source_skill.write_text(
                source_skill.read_text(encoding="utf-8") + "\nUpstream line one.\n",
                encoding="utf-8",
            )
            init2 = run_tool("se_harness.py", "init", str(target), "--source", str(source))
            self.assertEqual(init2.returncode, 0, init2.stderr)
            self.assertIn("Upstream line one.", installed_skill.read_text(encoding="utf-8"))
            self.assertIn("updated=1", init2.stdout)

            # Local modification is preserved and reported when upstream changes again.
            installed_skill.write_text(
                installed_skill.read_text(encoding="utf-8") + "\nLocal note.\n",
                encoding="utf-8",
            )
            source_skill.write_text(
                source_skill.read_text(encoding="utf-8") + "\nUpstream line two.\n",
                encoding="utf-8",
            )
            init3 = run_tool("se_harness.py", "init", str(target), "--source", str(source))
            self.assertEqual(init3.returncode, 0, init3.stderr)
            installed_text = installed_skill.read_text(encoding="utf-8")
            self.assertIn("Local note.", installed_text)
            self.assertNotIn("Upstream line two.", installed_text)
            self.assertIn("skipped", init3.stdout)
            self.assertIn("locally modified", init3.stdout)
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 1)
            self.assertIn("modified installed file: SKILL.md", doctor.stdout)

    def test_doctor_reports_missing_manifest_and_modified_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            missing = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(missing.returncode, 1)
            self.assertIn("not found", missing.stdout)
            init = run_tool("se_harness.py", "init", str(target))
            self.assertEqual(init.returncode, 0, init.stderr)
            installed = target / ".agents" / "skills" / "blackbox-qa" / "scripts" / "qa_harness.py"
            installed.write_text(installed.read_text(encoding="utf-8") + "\n# local\n", encoding="utf-8")
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 1)
            self.assertIn("modified installed file", doctor.stdout)

    def test_doctor_reports_broken_agents_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.assertEqual(
                run_tool("se_harness.py", "init", str(target)).returncode, 0
            )
            agents = target / "AGENTS.md"
            agents.write_text(
                agents.read_text(encoding="utf-8").replace(se_harness.PROJECT_END, ""),
                encoding="utf-8",
            )
            doctor = run_tool("se_harness.py", "doctor", str(target))
            self.assertEqual(doctor.returncode, 1)
            self.assertIn("managed se-harness:project block", doctor.stdout)


class ReleasePlannerTests(unittest.TestCase):
    def make_root(self, tmp: str, profile: dict | None) -> Path:
        root = Path(tmp)
        if profile is not None:
            write_json(root / ".se-harness" / "release.json", profile)
        return root

    def test_repo_release_profile_has_no_gaps(self) -> None:
        result = run_tool(
            "release_plan.py", "plan", "--root", str(REPO), "--format", "json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["gaps"], [])
        self.assertEqual(
            [cat["name"] for cat in plan["categories"]],
            list(release_plan.REQUIRED_CATEGORIES),
        )
        self.assertFalse(plan["executes_commands"])

    def test_plan_prints_checks_and_never_executes_commands(self) -> None:
        profile = complete_profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            result = run_tool("release_plan.py", "plan", "--root", str(root), "--format", "json")
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["gaps"], [])
            self.assertEqual(len(plan["categories"]), 8)
            self.assertIn("version-check", [c["id"] for c in plan["categories"][0]["checks"]])
            markdown = run_tool("release_plan.py", "plan", "--root", str(root))
            self.assertEqual(markdown.returncode, 0, markdown.stderr)
            self.assertIn("# Release plan", markdown.stdout)
            self.assertIn("version-check", markdown.stdout)
            self.assertIn("never executes", markdown.stdout)
            for name in release_plan.REQUIRED_CATEGORIES:
                self.assertFalse((root / f"{name}-marker").exists())

    def test_plan_reports_missing_and_empty_categories(self) -> None:
        profile = complete_profile()
        del profile["categories"]["smoke"]
        profile["categories"]["security"] = {"checks": [], "evidence": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            result = run_tool("release_plan.py", "plan", "--root", str(root), "--format", "json")
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            gaps = "\n".join(plan["gaps"])
            self.assertIn("smoke", gaps)
            self.assertIn("security", gaps)
            markdown = run_tool("release_plan.py", "plan", "--root", str(root))
            self.assertIn("Gaps blocking", markdown.stdout)

    def test_plan_missing_profile_is_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_tool("release_plan.py", "plan", "--root", tmp)
            self.assertEqual(result.returncode, 2)
            self.assertIn("not found", result.stderr)

    def test_validate_ready_record(self) -> None:
        profile = complete_profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            record_path = root / ".release-check.json"
            write_json(record_path, ready_record(profile))
            result = run_tool("release_plan.py", "validate", str(record_path), "--root", str(root))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Release: ready", result.stdout)
            self.assertIn("Human approval is required", result.stdout)
            for name in release_plan.REQUIRED_CATEGORIES:
                self.assertFalse((root / f"{name}-marker").exists())

    def test_validate_blocks_failed_skipped_missing_and_skipped_checks(self) -> None:
        profile = complete_profile()
        cases = []
        failed = ready_record(profile)
        failed["categories"]["verify"]["checks"][0]["status"] = "fail"
        cases.append(("fail", failed, "must be pass"))
        skipped = ready_record(profile)
        skipped["categories"]["docs"]["checks"][0]["status"] = "skip"
        cases.append(("skip", skipped, "status is 'skip'"))
        missing_check = ready_record(profile)
        missing_check["categories"]["build"]["checks"] = []
        cases.append(("missing check", missing_check, "missing from record"))
        missing_category = ready_record(profile)
        del missing_category["categories"]["rollback"]
        cases.append(("missing category", missing_category, "missing from record"))
        missing_evidence = ready_record(profile)
        missing_evidence["categories"]["scope"]["evidence"] = ""
        cases.append(("missing evidence", missing_evidence, "missing evidence"))
        category_fail = ready_record(profile)
        category_fail["categories"]["security"]["status"] = "not_run"
        cases.append(("category not_run", category_fail, "status is 'not_run'"))
        no_risk = ready_record(profile)
        del no_risk["residual_risk"]
        cases.append(("no residual risk", no_risk, "residual_risk"))
        for label, record, needle in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = self.make_root(tmp, profile)
                record_path = root / ".release-check.json"
                write_json(record_path, record)
                result = run_tool(
                    "release_plan.py", "validate", str(record_path), "--root", str(root)
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("Release: not ready", result.stdout)
                self.assertIn(needle, result.stdout)

    def test_validate_profile_gap_blocks_ready_record(self) -> None:
        profile = complete_profile()
        del profile["categories"]["smoke"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            record_path = root / ".release-check.json"
            record = ready_record(profile)
            write_json(record_path, record)
            result = run_tool("release_plan.py", "validate", str(record_path), "--root", str(root))
            self.assertEqual(result.returncode, 1)
            self.assertIn("Release: not ready", result.stdout)
            self.assertIn("profile gap", result.stdout)
            self.assertIn("smoke", result.stdout)

    def test_validate_not_ready_record(self) -> None:
        profile = complete_profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            record_path = root / ".release-check.json"
            record = ready_record(profile, verdict="not ready", next_step="fix smoke and rerun")
            record["categories"]["smoke"]["status"] = "fail"
            write_json(record_path, record)
            result = run_tool("release_plan.py", "validate", "--root", str(root))
            self.assertEqual(result.returncode, 1)
            self.assertIn("Release: not ready", result.stdout)
            self.assertIn("declares verdict 'not ready'", result.stdout)
            self.assertIn("fix smoke and rerun", result.stdout)

    def test_validate_accepts_evidence_only_category(self) -> None:
        profile = complete_profile()
        profile["categories"]["rollback"] = {"evidence": ["documented rollback"]}
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            record_path = root / ".release-check.json"
            record = ready_record(profile)
            self.assertEqual(record["categories"]["rollback"]["checks"], [])
            write_json(record_path, record)
            result = run_tool("release_plan.py", "validate", str(record_path), "--root", str(root))
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_validate_malformed_records_exit_2(self) -> None:
        profile = complete_profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            missing = run_tool("release_plan.py", "validate", "--root", str(root))
            self.assertEqual(missing.returncode, 2)
            bad_json = root / ".release-check.json"
            bad_json.write_text("{not json\n", encoding="utf-8")
            malformed = run_tool("release_plan.py", "validate", str(bad_json), "--root", str(root))
            self.assertEqual(malformed.returncode, 2)
            self.assertIn("not valid JSON", malformed.stderr)
            wrong_schema = ready_record(profile, schema_version=2)
            write_json(bad_json, wrong_schema)
            schema = run_tool("release_plan.py", "validate", str(bad_json), "--root", str(root))
            self.assertEqual(schema.returncode, 2)
            self.assertIn("malformed release record", schema.stderr)
            invalid_profile = root / "profiles" / "broken.json"
            write_json(invalid_profile, {"schema_version": 2})
            bad_plan = run_tool(
                "release_plan.py", "plan", "--root", str(root), "--profile", str(invalid_profile)
            )
            self.assertEqual(bad_plan.returncode, 2)
            self.assertIn("invalid release profile", bad_plan.stderr)

    def test_release_planner_never_mutates_disk(self) -> None:
        profile = complete_profile()
        with tempfile.TemporaryDirectory() as tmp:
            root = self.make_root(tmp, profile)
            record_path = root / ".release-check.json"
            write_json(record_path, ready_record(profile))
            snapshot = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
            run_tool("release_plan.py", "plan", "--root", str(root))
            run_tool("release_plan.py", "validate", str(record_path), "--root", str(root))
            after = sorted(str(path.relative_to(root)) for path in root.rglob("*"))
            self.assertEqual(snapshot, after)


if __name__ == "__main__":
    unittest.main()
