# Scoring, tiering and deferral

## The rubric

Score each candidate on three independent axes, then rank by `F × E × S`:

- **F — frequency:** how many closed bugs/findings would this rule have caught? Count real instances, not imagined ones. Use the grouped categories from the extraction phase.
- **E — ease of static detection:** 5 = trivial literal/regex or single-file AST check; 4 = simple import/declaration scan; 3 = needs a manifest or light scope analysis; 2 = needs cross-function dataflow; 1 = needs whole-program reasoning or runtime state.
- **S — severity:** 5 = auth bypass, data loss, silent policy failure; 4 = wrong client-facing behaviour, resource leak; 3 = incorrect metrics/docs; 2 = CI flakiness; 1 = polish.

Pull genuine quick wins to the front even if a deeper rule scores higher. A rule that lands green today and is easy to tune is worth more than a perfect rule that never ships.

Illustrative scores (not a corpus — substitute your own counts):

| Rule | F | E | S | Score |
|---|---:|---:|---:|---:|
| Single-source / canonical-value gate | 9 | 3 | 4 | 108 |
| Enumeration / list-sync gate | 7 | 5 | 3 | 105 |
| Structured-error gate | 5 | 5 | 4 | 100 |
| Wire-form / protocol-options gate | 3 | 5 | 5 | 75 |
| Required-claim gate | 3 | 5 | 5 | 75 |
| Register/release pairing | 6 | 3 | 4 | 72 |
| Sentinel / boundary AST rules | 5 | 3 | 4 | 60 |

`scripts/score_candidates.py` turns a TSV of `id<TAB>frequency<TAB>ease<TAB>severity<TAB>name` into a ranked Markdown table and tier labels.

## Tiers

- **Tier 1 — deterministic, near-zero false positives.** A canonical target already exists (a single exported helper, an enum, a config constant). Text/regex/simple AST. Ship first.
- **Tier 2 — needs a manifest or light dataflow.** One declaration + allowlisted adapters; register/release pairing; dead-cleanup detection via a call graph; bounded-growth checks.
- **Tier 3 — deeper dataflow.** Declared-but-unused fields, dual-parse on one request body, harness hygiene. Prefer a periodic non-blocking audit over a CI blocker.

## Promotion from "test only"

Some invariants deserve a **dedicated small gate** even though they are not ordinary lint rules: admission checks before request scope exists, refusing anonymous startup, requiring a security scanner when configured, streaming header/backpressure guarantees, data provenance, composition-root wiring. Implement them as a source scan plus a startup probe, and register them in the aggregate check. Distinguish these from behaviour that must remain a full integration test.

## Deferral is a decision, not an omission

For every candidate not shipped, write one line saying why:

- "needs cross-function dataflow; better as a periodic index audit";
- "sanctioned same-name declarations exist; a naive rule would be red on HEAD";
- "too many importers for a first manifest; revisit after the config extraction lands";
- "behavioural, not static — covered by handshake test X".

A deferred candidate with a reason is useful backlog. A silently dropped one is lost context.

## Choosing how many to ship

Two is a good first batch. Three to five is a good second batch if the first stayed green for a while. A gate that produces false positives gets disabled by contributors, so bias toward: narrow scope, canonical target, per-entry `enabled`/`strict` knobs, and a proof spec that shows the gate can fail.
