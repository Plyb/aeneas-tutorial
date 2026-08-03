# Getting Set Up with Lean 4 and Aeneas

A curriculum for getting from "I know Rocq, can read Rust" to "I have Charon and Aeneas
working, I can translate a Rust crate to Lean, read the output, and prove something about
it — and the toolchain is available to my other projects."

Everything here is **local CPU only**. No model, no API key, no budget.

## Read these in order

| File | What it covers | Needs | Time |
|---|---|---|---|
| `00-glossary.md` | Every tool and term used here, defined | — | skim |
| `01-phase0-environment.md` | Install + pin everything, with commands | — | an afternoon |
| `02-phase1-lean-for-rocq-users.md` | Just enough Lean, scoped to one proof | 01 | an hour |
| `03-phase2-aeneas-semantics.md` | The `Result` monad; reading generated Lean | 01 | an hour |
| `04-phase3-varinteger-worked-example.md` | Whole chain end to end on a real crate | 02, 03 | an afternoon |
| `05-phase4-reusing-the-toolchain.md` | Make it available outside this directory | 04 | 30 min |
| `06-version-pinning-and-drift.md` | Why versions break, and the rule that survives | — | reference |

`check-env.sh` verifies Phase 0 landed correctly.

## The DAG

```mermaid
graph TD
    P0A["0a · Lean toolchain + Mathlib cache"]
    P0B["0b · Rust + Charon + Aeneas"]
    P1["1 · Lean for a Rocq user"]
    P2["2 · Aeneas output semantics"]
    P3["3 · Whole chain on a real crate"]
    P4["4 · Reuse the toolchain elsewhere"]

    P0A --> P1
    P0A --> P2
    P0B --> P2
    P1 --> P3
    P2 --> P3
    P3 --> P4
```

Phases 1 and 2 are genuinely parallel once `0a` is done. They reconverge at Phase 3, which
is the first point where you've run every tool in the chain against real code rather than a
snippet. Phase 4 then gets the toolchain out of this directory so your next project doesn't
have to reach into it.

## The chain you are building

```
Rust crate
   │  Charon  (a custom rustc driver)
   ▼
<crate>.llbc                     LLBC: structured, borrow-aware IR
   │  Aeneas  (OCaml)
   ▼
Types.lean / Funs.lean           pure functional Lean 4
   │  your Lake project
   ▼
Properties.lean                  what you state and prove
```

Three separate version pins have to agree for this to work: Charon's rustc nightly, Aeneas'
Lean version, and the Mathlib release built for that Lean version. Version drift is by far
the most common way this setup fails, which is why `06-version-pinning-and-drift.md` exists
and why one rule appears in every phase: **never hardcode a Lean version — copy Aeneas'
`backends/lean/lean-toolchain`.**

## About the running example

Phase 3 uses [`datrs/varinteger`](https://github.com/datrs/varinteger) and an integer
overflow in its private `sign` function. That example is borrowed from §4.2 of Mistral's
Leanstral technical report, which used an agent to hunt for bugs in Rust crates this way.

It's used here purely because it makes an unusually good teaching target: 131 lines, one
file, zero dependencies, zero `unsafe`, and a real overflow bug with published ground truth
to check yourself against. Proving that bug by hand is a good way to confirm your whole
toolchain works and to see why the `Result` monad matters. **None of the agent automation
from the report is in scope here** — this curriculum stops at the tooling and the
understanding.

If you want the full pipeline replication, it lives on the
`full-leanstral-replication` branch.

## Fast path

`01` → the seven tactics in `02` → the `Result` monad in `03` → `04` → `05`.

You can skip the Aeneas tutorial in Phase 2 and the triage exercise in Phase 3 on a first
pass. Don't skip `lake exe cache get` anywhere; that's the one shortcut that costs hours
instead of saving them.
