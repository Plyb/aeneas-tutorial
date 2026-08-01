# Glossary

Skim once, refer back. Nothing here assumes you've installed anything yet.

## The Lean side

**Lean 4** — a dependently typed proof assistant and programming language. Same family as
Rocq. Practical differences from Rocq for you: proofs are terms with no `Qed`; `by` opens
tactic mode; `simp` is far more central; typeclass inference carries much more weight;
`sorry` is Rocq's `admit`.

**Rocq** — the proof assistant formerly named Coq. Aeneas has a Rocq backend too, but its
Lean backend is the recommended and most mature one, and it's what §4.2 used.

**Mathlib** (`mathlib4`) — the community mathematics library. Enormous. Relevant to you
only because Aeneas depends on it, which makes it a build-time cost you must cache rather
than compile.

**Lake** — Lean's build tool and package manager. Analogous to `cargo`. Reads
`lakefile.lean` (or `lakefile.toml`) for dependencies and `lean-toolchain` for the
compiler version. Commands you'll use: `lake new`, `lake update`, `lake build`,
`lake exe`, `lake env`.

**elan** — the Lean toolchain *installer* and version multiplexer. Analogous to `rustup`.
It reads a project's `lean-toolchain` file and transparently uses that compiler version.
This is how you avoid fighting version pins by hand.

**`lean-toolchain`** — a one-line file at a project root naming the exact compiler, e.g.
`leanprover/lean4:v4.31.0`. elan obeys it. **Version pinning in this project is entirely
about getting these files to agree.**

**Elaborate / elaboration** — Lean's process of turning surface syntax (implicit
arguments, notation, tactic blocks, unification) into a fully explicit, type-checked core
term. "A file elaborates" is shorthand for "it processes with no error" — the closest
analogue to "compiles," since Lean has no separate compile-to-executable step for proofs.
A tactic proof succeeding *is* elaboration succeeding.

**olean** — Lean's compiled module format (`.olean`), the output of elaborating a `.lean`
file. Contains the elaborated environment. **Oleans are keyed to the exact compiler
version** — this single fact is the source of the SafeVerify conflict discussed in
`08-toolchain-version-matrix.md`.

**`lake exe cache get`** — downloads prebuilt Mathlib oleans from Mathlib's CI instead of
compiling Mathlib locally. Turns an hours-long build into minutes. Skipping this is the
most common way to make Phase 0 miserable.

**Lean LSP / Lean LSP MCP** — the language server exposing goal state, hovers, and
diagnostics. Wrapped as an MCP server, it becomes the *tool surface* an agent uses to
inspect proof state. Standardizing on it is what makes prover agents swappable.

**`sorry`** — Lean's admit-this-goal placeholder. A proof containing `sorry` compiles but
proves nothing. In a bug-hunting pipeline, a `sorry` in a *negation* proof produces a
false bug report, so gating on it matters.

## The Rust side

**MIR** — Mid-level IR inside the Rust compiler, after borrow checking and monomorphization
decisions. Lower-level than source, higher than machine code.

**Charon** — a custom `rustc` driver (pronounced "Ka-ron") that extracts a whole crate
from the compiler and serializes it. Run it from inside a crate the way you'd run
`cargo build`; it emits `<crate_name>.llbc`. Because it hooks compiler internals it pins
its *own* rustc nightly, independent of your project's.

**ULLBC / LLBC** — Unstructured / Low-Level Borrow Calculus. Charon's IRs, derived from
MIR. ULLBC is a control-flow graph; Charon then reconstructs structured control flow to
get LLBC, a structured AST. LLBC is what Aeneas consumes.

**Aeneas** — the verification toolchain (OCaml) that takes LLBC and emits *pure functional*
Lean 4. Backends exist for F\*, Rocq, HOL4, and Lean. Crucially, Aeneas takes Rust's
borrow-checker guarantees as semantic input, so the Lean you get is about functional
behaviour, not memory. Handles a subset of **safe, sequential** Rust.

**`Result α` monad** — the heart of it. Every translated Rust function returns
`Result α` with three constructors: `ok` (normal return), `fail` (panic — including
`integerOverflow`), `div` (non-termination). Arithmetic on `Std.U64` / `Std.I64` is
total-but-fallible: overflow does not wrap, it yields `fail integerOverflow`. **This is
why the pipeline can find overflow bugs at all.**

**`step` / `scalar_tac`** — Aeneas-provided Lean tactics. `step` steps through monadic
`Result` code by applying `@[step]`-tagged spec theorems; `scalar_tac` discharges
machine-integer arithmetic side conditions. `step*` iterates; `step*?` prints the script
it found. **`step` was called `progress`** and the old name still works but warns — the
report, the Aeneas tutorial, and most blog posts predate the rename.
See `aeneas/documentation/tactics-reference.md`.

**`--start-from`** — Charon flag taking name patterns, extracting only the named items and
their transitive dependencies. Essential for large crates, and for reaching *private*
functions via a public entry point.

## The pipeline side

**Autoformalization** — here, having the agent read code and *invent* the formal property
it thinks the programmer intended. Stage 3. The unpublished part.

**pass@4** — four independent attempts; success if any succeeds. §4.2 uses pass@4 for the
proof attempt and again for the negation attempt, at 30 turns per attempt.

**Prove-or-disprove** — the core trick. Failing to prove `P` means nothing (maybe the
prover is weak). *Proving* `¬P` is positive evidence of a bug. Only stage 5 succeeding
justifies a flag.

**Mistral Vibe** — Mistral's agent CLI, the harness Leanstral runs inside. Notably an
*ordinary* code-agent loop — edit files, run shell commands, read compiler output — not a
bespoke prover scaffold. That ordinariness is what makes agent substitution feasible.

**MCP** (Model Context Protocol) — the tool-calling protocol multiple harnesses speak.
Your swappability boundary.

**SafeVerify** — Mistral's fork of a proof checker that re-checks submitted oleans against
a target signature, replays declarations through the kernel, and rejects proofs relying on
non-standard axioms. **Not part of §4.2** — see `08-toolchain-version-matrix.md`.

**lean4checker** — the upstream leanprover tool SafeVerify is adapted from. Replays a
compiled environment through the kernel to catch metaprogramming-based environment
tampering.
