# Provenance

## What this repository is

`se-skills` is a **cleaned snapshot** of a personal software-engineering skill
library and its harness rules, prepared for public use under the MIT License.
It is not a live mirror of any local installation.

- **Snapshot only.** Changes in a local skill directory or local agent
  configuration do not flow into this repository automatically. Changes must
  be made here (ideally following [docs/authoring.md](authoring.md)) and
  released.
- **Local installations stay untouched.** Installing or using this snapshot
  must not modify the author's local skill directories or agent configs;
  `se_harness.py init` only writes into the target directory you pass.
- **Skill origins.** The eight core skills and `extras/conda-to-uv` were
  adapted from the author's own local skill library. Their workflows,
  references, scripts and selftests are original work by the repository
  author, cleaned of project-specific content for publication.
- **`AGENTS.md` inputs.** The portable rule set combines the harness's own
  phase routing and coding loop with general engineering rules from a personal
  `dev-tools/AGENTS.md`: search for prior art before inventing, confirm
  requirements rather than over-designing, use git for local development, and
  resolve the runtime/dependency environment (especially Python
  dependencies) before running checks. Machine-specific notes from that input
  are not included in the published snapshot.
- **Anonymized basis.** Lifecycle coverage was informed by an internal audit
  of coding-agent session history and skill usage. Only generalizable findings
  are included; no session transcripts, private project names, paths or ticket
  identifiers are published.

## Clean-up applied for publication

- Removed private project names, paths, component labels, ticket IDs and
  project-specific worked examples from skill text and references.
- Replaced universal tracker assumptions with tracker-neutral wording; beads
  and `bd`, GitHub Issues/`gh` and JSON exports appear only as adapter
  examples.
- Removed hard-coded personal home paths from skill instructions and
  selftests; scripts now resolve paths from arguments, script location or
  synthetic fixture data.
- Removed eval assets that pointed at missing home-directory workspaces.
  Every published eval now resolves to checked-in fixture files with a SHA-256
  baseline.
- Rebuilt all eval fixtures fresh for this repository. No third-party or
  separately licensed fixture files were copied in; fixtures are authored for
  this project and covered by the repository MIT License.
- Normalized skill frontmatter (`license: MIT`, SemVer `metadata.version`,
  name matching directory).

## Licence of included material

Unless a file states otherwise, all content in this repository is licensed
under the MIT License in [LICENSE](../LICENSE). The author of this snapshot is
the author of the adapted skill material, including the newly written eval
fixtures. Third-party concepts mentioned descriptively (for example standards,
libraries or tracker products) remain the property of their respective owners;
no third-party code is vendored.

## Reporting provenance issues

If you believe a file was included without proper attribution or licence
permission, please open an issue or contact the maintainer so it can be
corrected or removed.
