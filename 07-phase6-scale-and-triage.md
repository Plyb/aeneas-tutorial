# Phase 6 — Scale-out and triage

**Prereq:** Phase 5 (don't scale a funnel that can emit false claims).

## Candidate selection — where the real losses happen

The funnel's attrition is at **stage 2, not at proving**. The report says 57 repositories
were "successfully translated," which implies a substantially larger rejected set. Aeneas
decides your throughput before any model runs.

Filter aggressively up front, on Aeneas' documented subset:

| Reject | Why |
|---|---|
| any `unsafe` | outside the functionalized subset |
| concurrency | outside the subset (separation-logic support is in progress) |
| `return` inside *nested* loops; `break`/`continue` to *outer* loops | explicit README limitation |
| external dependencies | require hand-written `FunsExternal.lean` models → violates "no humans in the loop" |
| I/O-heavy crates | little to say functionally |

`varinteger`'s profile is your template: small, dependency-free, pure computation, single
file. Encode the filter as a script that runs before Charon — cheap rejection beats a failed
translation.

## Triage taxonomy

Straight from the report's own accounting of **47 flags → 11 genuine → 5 bugs**:

- **Property too strong** — fails on a state unreachable from the public interface. This is
  the class your Phase 3 exercise trained you on. Automate the reachability question as far
  as you can; it will be your largest false-positive bucket.
- **Property malformed** — ill-typed, vacuous, or referencing hallucinated identifiers. Much
  of this should be caught pre-proof in stage 3 (see `05-phase4-agent-pipeline.md` §4b).
- **Duplicate root cause** — 47 flags collapsed to 5 bugs largely because several shared a
  cause. **Deduplicate by root cause, not by property.** Cluster on the offending function
  and the operation within it.

Report all three numbers, the way the paper does. A single "N bugs found" headline hides the
precision story that makes the result interpretable.

## Understanding checks

**Reproduce a funnel shape.** On a candidate set of ~20 crates, report the full chain:
attempted → translated → properties generated → flags → genuine → distinct bugs. You are not
trying to match 57/47/11/5; you're checking that your instrumentation can *express* that
shape.

**Triage precision.** Hand-label your flags. If your false-positive rate is far below the
report's, suspect that your property generator is too conservative (producing only trivially
true properties) rather than concluding you did better.

**Cost model.** Do not re-derive this here — run the procedure at the end of
`05-phase4-agent-pipeline.md` and bring its table with you. Two rules follow from it:

- **Measure the translation success rate before buying any inference.** Run Charon+Aeneas
  over the whole candidate set with proving disabled. Pure build compute, zero tokens, and it
  resolves the dominant unknown in your forecast.
- **Scale breadth before depth.** If your pass@k curve shows pass@2 recovers most flags, run
  the candidate set at pass@2 and spend the difference on more repos. Attrition at stage 2
  means repo count, not attempt count, is usually your binding constraint.

Re-run the cost table at the end of Phase 6 with real denominators. Cost per *distinct bug*
is the figure the report never publishes, and it's the one that decides whether any of this
is practical.

## The interesting extension

The report explicitly defers comparison against fuzzing, testing, and plain-LLM bug-finding
to future work — and its footnote concedes Claude found the flagship bug when simply asked
to look for bugs in `datrs/varinteger`.

If you built the adapter boundary in 4a, you are already positioned to run that comparison.
On the same candidate set:

1. **`cargo fuzz`** — with a fixed time budget per crate.
2. **Plain LLM** — "find bugs in this repo," no Lean, no Aeneas.
3. **Property-based testing** — e.g. `proptest`, since it's the closest non-formal analogue.
4. **Your pipeline.**

Compare on: distinct genuine bugs, false-positive rate, wall-clock, and dollars. Note the
asymmetry in the results — fuzzing finds the reachable panic fast; the formal route proves an
entire input class safe *permanently*, which is a different product even when the bug counts
match.

That's a genuine contribution rather than a replication, and it's the strongest reason to
have built this.

## Responsible disclosure

If you flag something real: confirm reachability from the public API, write a minimal Rust
reproducer (not a Lean proof) for the maintainer, check existing issues first, and be
explicit about what the formal claim does and does not cover — Aeneas models a *subset* of
the semantics, and a model-level panic is not automatically a real-world exploit.
