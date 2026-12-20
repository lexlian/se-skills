# Harness edit playbook

The retrospective is only useful if it changes the harness. A finding without
a target surface, proof metric and verification loop is just a chart.

## From evidence to edit

For each candidate from `session_retro.py`:

1. **Confirm the signal** in the snapshot/report (or rerun with a focused
   window). Check whether the stage or root is comparable; do not generalise
   from one giant session.
2. **Search for the existing home** before writing anything:
   - `AGENTS.md` / instruction files: is the rule already stated?
   - skills and references: does a stage skill own this step?
   - `scripts/` and package scripts: is there already a helper or gate?
   - harness config (permissions, hooks, model/agent settings, skill
     advertisement): can the harness enforce this without prose?
3. **Prefer the cheapest durable mechanism:**

   | Mechanism | Use when | Proof it works |
   |---|---|---|
   | Deterministic script/test/gate | Check is repeatable, rule-based, or should fail the build | Script self-test/spec; gate red on injected failure; run in verify chain if it is a real gate |
   | Helper/tool script + one-line rule | A repeated probe can be done in one call, but judgement remains | Helper test + usage in next matching sessions; tools/step or repeated-shell delta |
   | Skill/reference update | The knowledge is a multi-step process or command map | Trigger/smoke check; explicit use and outcome tracked in future sessions |
   | AGENTS.md rule | A durable behavioural constraint that cannot be automated yet | Future snapshot delta + audit sample; keep it one short line with the reason/baseline |
   | Harness config | Advertisement, permissions, hooks, model/tool settings | Config diff + smoke invocation; track explicit skill calls or tool errors |

4. **Rank 3–5 candidates** if the request asks for a plan; if the user asked to
   implement efficiency improvements, pick the accepted highest-value 1–3 that
   fit the repo and actually implement them instead of stopping at a list.
   If priority/ownership is genuinely ambiguous, ask once with a recommended
   default rather than serial questions.
5. **Record the proof** in the report and/or project tracker: baseline value,
   target, validation command, and window needed to judge it. If the project
   uses a tracker (for example beads, GitHub Issues or Jira), put the
   finding/action there rather than an orphan paragraph.

## Editing AGENTS.md without adding drift

- Keep the instruction file a **rule source**, not a duplicate of skill
  procedures or docs. One home per fact.
- Add a compact rule with the measured baseline and target so a future agent
  knows why it exists, for example:

  ```markdown
  * Batch independent probes into one call; a single-tool loop is the default
    cost. Baseline 1.3 tools/step; target ≥ 1.6 and < 50% single-tool steps.
    Use [`scripts/repo_probe.ts`](scripts/repo_probe.ts) for the standard
    status/diff/test-surface probe.
  ```

- Do not repeat a rule already present. If the rule exists but adherence is
  low, make it actionable (helper, example, command map, gate), or sharpen its
  proof. Measure before blaming the reader.
- Avoid broad generic advice ("write good tests", "be efficient") with no
  target surface or metric. Prefer one narrow rule tied to the evidence.
- Respect repository conventions and dirty state: edit only owned files, keep
  unrelated work untouched, and follow the repo's auto-commit policy.

## Adding a tool or script

A helper should remove a repeated call or a repeated mistake, not create a new
surface to maintain:

1. Put it where the repo keeps similar tools (`scripts/`, package scripts, or
   a skill's `scripts/` if it is generic). Make it deterministic, dependency-
   free or using existing dependencies, with clear `--help`/usage.
2. Add a self-test or spec that exercises the failure mode the retro found:
   repeated probe, bad tool name, missing argument, stale mapping, or gate
   false-negative.
3. Wire it into the existing aggregate/gate chain only if it is a real check;
   for a helper, add a one-line pointer in AGENTS.md or the owning skill.
4. Run the cheapest gate that proves it. Escalate to the full aggregate chain
   when the change crosses a shared seam, config, CLI surface or doc invariant.
5. Re-run the analyzer after the edit (and again after a comparable future
   window). If the expected metric does not move, inspect transcripts/rules
   rather than declaring success.

## What not to do

- **Do not turn the analyzer into live telemetry.** It is a periodic,
  read-only retrospective over existing stores.
- **Do not hide state-changing or judgement-heavy commands inside a helper**
  just to raise tools/step. Batch only independent calls whose arguments are
  already known; keep dependent calls sequential.
- **Do not add a second skill for a workflow already owned** by an existing
  project skill. Extend the owner or fix its discoverability.
- **Do not quote a single-session improvement as proof** if the stage/task mix
  changed; show the window and caveat.
- **Do not use session span/idle/busy or summed duplicate tool stores** as
  metrics. If a number does not reproduce from the snapshot, fix the adapter
  and add a fixture before drawing conclusions.

## Closing the loop

At the end of an accepted edit, the deliverable is:

- the snapshot baseline and the diff/report path (or tracker link);
- the edit itself on its proper surface (AGENTS.md, script/test, skill,
  harness config);
- validation output: fixture test, targeted gate, and any aggregate gate run;
- the proof metric and the next review point (for example "after the next 10
  matching roots" or "next monthly retro").

If the change is immediate and measurement needs future sessions, say that
plainly and preserve the baseline snapshot so the next retro can compare.
