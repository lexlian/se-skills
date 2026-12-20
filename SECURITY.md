# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub's **Report a
vulnerability** advisory flow on this repository. Do not open a public issue
for a vulnerability, and never include live secrets, tokens or private data in
a report or fixture.

Include: affected file/tool and version, a minimal reproduction, impact, and
any suggested fix. You can expect an acknowledgement within a few days.

## Scope

- `tools/se_harness.py`, `tools/release_plan.py` and skill scripts are
  read/write local tooling. Review what they do before running them in a
  repository.
- `qa_harness.py` and the eval fixtures start local servers on ephemeral or
  documented ports for testing. Keep eval runs isolated from production data.
- The release planner selects and validates checks; it **never executes**
  commands from a profile or record. Commands in profiles are run by a human
  or CI job after review.
- Skills tell agents to stop for human approval before irreversible or
  externally visible actions (push, publish, deploy, tag, data deletion,
  credential changes). Report any skill wording that weakens that gate.

## Supported versions

Security fixes target the latest state of the `main` branch.
