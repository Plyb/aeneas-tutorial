# Replicating the Leanstral §4.2 Bug-Hunting Pipeline

A curriculum for getting from "I know Rocq, can read Rust" to "I have a working
automated Rust→Lean bug-hunting funnel with swappable prover agents."

## Read these in order

| File | What it covers | Needs | Spend |
|---|---|---|---|
| `00-glossary.md` | Every tool and term used here, defined | — | none |
| `01-phase0-environment.md` | Install + pin everything, with commands | — | none |
| `02-phase1-lean-for-rocq-users.md` | Just enough Lean, scoped to one proof | 01 | none |
| `03-phase2-aeneas-semantics.md` | The `Result` monad; reading generated Lean | 01 | none |
| `04-phase3-milestone-a-varinteger.md` | **Milestone A** — reproduce the bug by hand | 02, 03 | none |
| `05-phase4-agent-pipeline.md` | **Milestone B** — agent does it end to end; cost estimation | 04 | **first spend** |
| `06-phase5-proof-integrity.md` | Gating false bug reports (beyond the paper) | 05 | negligible |
| `07-phase6-scale-and-triage.md` | Candidate selection, triage, baselines | 06 | tokens × repos |
| `08-toolchain-version-matrix.md` | Version findings + evidence + open items | — | none |

Phases 0–3 are local CPU only. You reach Milestone A — Charon and Aeneas working, a real bug
reproduced by hand — having spent nothing. That's why it's the gate.

From Phase 4 on, run the **dev configuration** (pass@1, 10 turns, low effort) while iterating
and switch to the paper's pass@4/30-turn settings only once the plumbing works. Details in
`05`, which also contains the cost-estimation procedure that gates Phase 6.

`scripts/check-env.sh` verifies Phase 0 landed correctly.

## What you are replicating

§4.2 is a six-stage funnel, fully automated — humans write no specs and no proofs:

| # | Stage | Tool |
|---|-------|------|
| 1 | Select Rust repo | GitHub |
| 2 | Rust → Lean 4 | Charon → Aeneas |
| 3 | Infer intent, autoformalize properties | prover agent |
| 4 | Attempt proof — pass@4, 30 turns each | prover agent |
| 5 | On failure, attempt proof of **negation** — pass@4 | prover agent |
| 6 | Negation proved → flag as potential bug | orchestrator |

Their funnel: 57 repos translated → 47 properties provably violated → 11 genuine
→ **5 distinct previously-unreported bugs**.

## The DAG

```mermaid
graph TD
    P0A["0a · Lean toolchain + Mathlib cache"]
    P0B["0b · Rust + Charon + Aeneas"]
    P1["1 · Lean for a Rocq user"]
    P2["2 · Aeneas output semantics"]
    P3["3 · MILESTONE A<br/>varinteger bug, by hand"]
    P4A["4a · Harness adapter boundary"]
    P4B["4b · Stage 3: property generation"]
    P4C["4c · MILESTONE B<br/>agent rediscovers the bug"]
    P4D["4d · Cost estimation<br/>gates Phase 6"]
    P5["5 · Proof-integrity gate"]
    P6["6 · Scale-out + triage"]

    P0A --> P1
    P0A --> P2
    P0B --> P2
    P1 --> P3
    P2 --> P3
    P3 --> P4B
    P0A --> P4A
    P4A --> P4C
    P4B --> P4C
    P4C --> P4D
    P4C --> P5
    P4D --> P6
    P5 --> P6
```

Phases 1 and 2 are genuinely parallel once `0a` is done. Everything reconverges at
Milestone A, the point where you have **ground truth** — a known bug with a published
proof — to check yourself against. Don't proceed past it on faith.

## What the report does not give you

1. **The prompts.** Stage 3 is one paragraph. You are reconstructing it. Largest
   source of variance in your replication.
2. **The repo list.** Only `datrs/varinteger` is named.
3. **A baseline.** The report defers comparison against testing, fuzzing, and
   "just asking an LLM," and its own footnote concedes Claude found the flagship
   bug when simply asked to look for bugs. If you want to add something, it's here.

## Fast path

`01` → the seven tactics in `02` → the `Result` monad in `03` → **Milestone A** →
substitute a general code agent in `05` → **Milestone B**.

That skips proof-integrity gating, scale-out, and all Lean depth. Defensible as a thin
replication. Add `06` before you flag a bug against anyone's repo, and `07` before you
claim a number.
