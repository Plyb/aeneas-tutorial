# Glossary

Skim once, refer back. Nothing here assumes you've installed anything yet.

## The Lean side

**Lean 4** — a dependently typed proof assistant and programming language. Same family as
Rocq. Practical differences from Rocq for you: proofs are terms with no `Qed`; `by` opens
tactic mode; `simp` is far more central; typeclass inference carries much more weight;
`sorry` is Rocq's `admit`.

**Rocq** — the proof assistant formerly named Coq. Aeneas has a Rocq backend too, but its
Lean backend is the recommended and most mature one, so that's the one this curriculum uses.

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
version** — which is why mismatched pins fail loudly rather than degrading gracefully. See
`06-version-pinning-and-drift.md`.

**`lake exe cache get`** — downloads prebuilt Mathlib oleans from Mathlib's CI instead of
compiling Mathlib locally. Turns an hours-long build into minutes. Skipping this is the
most common way to make Phase 0 miserable.

**Lean LSP** — the language server exposing goal state, hovers, and diagnostics. What the
VS Code extension talks to; the Infoview is its goal display.

**`sorry`** — Lean's admit-this-goal placeholder. A proof containing `sorry` compiles but
proves nothing, emitting a `declaration uses 'sorry'` warning. Aeneas' own standard library
emits a few of these; yours shouldn't.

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
why overflow bugs become ordinary Lean propositions.**

**`step` / `scalar_tac`** — Aeneas-provided Lean tactics. `step` steps through monadic
`Result` code by applying `@[step]`-tagged spec theorems; `scalar_tac` discharges
machine-integer arithmetic side conditions. `step*` iterates; `step*?` prints the script
it found. **`step` was called `progress`** and the old name still works but warns — the
Aeneas tutorial and essentially every blog post predate the rename.
See `aeneas/documentation/tactics-reference.md`.

**`--start-from`** — Charon flag taking name patterns, extracting only the named items and
their transitive dependencies. Essential for large crates, and for reaching *private*
functions via a public entry point.

## Terms used in the worked example

**Never-panics property** — the shape of property this curriculum proves and disproves:
`∃ i, f x = ok i`, i.e. "`f` returns normally on this input rather than panicking." Simple
enough to state mechanically, and directly meaningful for overflow.

**Prove-or-disprove** — the reasoning pattern behind Phase 3. Failing to prove `P` tells you
nothing on its own; maybe you just aren't good enough at Lean yet. *Proving* `¬P` is positive
evidence that `P` is genuinely false. In Phase 3 you do both in sequence, and the point of
the exercise is feeling the difference.

**Leanstral** — Mistral's Lean-focused model; §4.2 of its technical report is where the
`varinteger` example here comes from. Background only: no part of that pipeline is built in
this curriculum.
