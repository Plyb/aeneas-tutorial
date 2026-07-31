# Phase 2 — Aeneas output semantics

**Prereq:** `01-phase0-environment.md` (both nodes).

This is the conceptual core, and there is no substitute for reading generated code.

## The pipeline in two hops

```
Rust source
   │  rustc internals, via a custom driver
   ▼
Charon ──> <crate>.llbc          (LLBC: structured, borrow-aware IR from MIR)
   │
   ▼
Aeneas ──> Types.lean, Funs.lean (pure functional Lean 4)
```

Charon does the compiler-internals work: MIR → ULLBC (a CFG) → LLBC (structured AST).
Aeneas does the semantic work: symbolic execution and functional translation, turning
borrow-based imperative Rust into pure functions.

Generated files you'll see:

| File | Nature |
|---|---|
| `Types.lean` | generated — type definitions |
| `Funs.lean` | generated — function definitions |
| `TypesExternal_Template.lean`, `FunsExternal_Template.lean` | generated templates |
| `TypesExternal.lean`, `FunsExternal.lean` | **hand-written by you** — models of external deps, never overwritten |

That last row is why dependency-free crates matter: external dependencies force you to
hand-write Lean models, which violates §4.2's "no humans in the loop" constraint.

## The one idea that makes this work

**Every translated Rust function returns `Result α`**, with three constructors:

| Constructor | Meaning |
|---|---|
| `ok x` | normal return |
| `fail e` | panic — e.g. `fail integerOverflow` |
| `div` | non-termination |

Aeneas takes Rust's borrow-checker guarantees as *semantic input*, so the extracted Lean
says nothing about memory — it's purely about functional behaviour. And arithmetic on
`Std.U64` / `Std.I64` is **total but fallible**: overflow does not wrap, it produces
`fail integerOverflow`.

That single design decision is what makes the whole bug-hunting pipeline possible. The
property "this function never panics" becomes expressible as an ordinary Lean proposition:

```lean
def f_never_panics (x : Std.U64) : Prop := ∃ i, f x = ok i
```

…and a *counterexample* becomes a provable theorem rather than a failed test.

## Aeneas' tactics

- **`progress`** — steps through monadic `Result` code, discharging the plumbing.
- **`scalar_tac`** — discharges machine-integer arithmetic side conditions.

You need only recognize these for now. Milestone A's disproof doesn't require them,
because `rfl` computes.

## A warning about names

The report is internally inconsistent here: its prose says `Std.U64.MAX` while its proof
says `core.num.U64.MAX`. Generated identifiers shift between Aeneas versions.
**Never copy identifiers out of the paper. Read your own generated `Types.lean`.**

## Materials

1. **The official Aeneas Lean tutorial**, in your clone at `tests/lean/Tutorial/`, with the
   original Rust at `tests/src/tutorial/src/lib.rs`. Work through it — it's the only
   first-party teaching material that exists.
2. **Protzenko's jxl-rs case study** — <https://jonathan.protzenko.fr/2026/05/05/jxl-rs.html>
   The most realistic worked example of Aeneas on real code, and it demonstrates the
   `--start-from` extraction pattern you need in Phase 3.
3. **The "Targeted Subset And Current Limitations" section of Aeneas' README.** Read it
   properly — it determines which repos can enter your funnel at all (Phase 6).

## Understanding checks

**Check 1 — predict before you generate.** Write a 15-line Rust crate yourself (this
doubles as your Rust-writing exercise, since you said you've read more than you've
written). Include one function that can overflow and one that provably cannot:

```rust
pub fn add_one(x: u64) -> u64 { x + 1 }
pub fn halve(x: u64) -> u64 { x / 2 }
```

*Before* running anything, write down the Lean type you expect for each. Then:

```bash
cd my_crate
/path/to/aeneas/charon/bin/charon cargo --preset=aeneas
/path/to/aeneas/bin/aeneas -backend lean my_crate.llbc
```

(Charon only exists at that path — `make setup-charon` builds it inside the Aeneas clone,
per `01-phase0-environment.md` §0b, and never puts it on `PATH`.)

Compare against `Funs.lean`.

**The point of the check:** if you predicted `Result` for `halve` too, work out *why you
were right*. Both are `Result`-returning, because the translation is uniform — fallibility
is in the type regardless of whether that function can actually fail. Getting this wrong
causes badly-formed properties in Phase 4, because you'll write properties that are
trivially true.

**Check 2.** For `halve`, is `∃ i, halve x = ok i` provable? Prove it. Which tactic did the
work, and why didn't you need `scalar_tac`?

**Check 3 — subset boundaries.** Without running Aeneas, predict which of these fail to
translate, and why: (a) a function with `unsafe` block; (b) a loop with `break 'outer`;
(c) a function taking `&mut Vec<u64>`; (d) anything using `rayon`. Check your answers
against the README's limitations section.
