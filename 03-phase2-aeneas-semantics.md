# Phase 2 — Aeneas output semantics

**Prereq:** `01-phase0-environment.md` (both nodes).

This is the conceptual core, and there is no substitute for reading generated code.

## The chain in two hops

```
Rust source
   │  rustc internals, via a custom driver
   ▼
Charon ──> <crate>.llbc        (LLBC: structured, borrow-aware IR from MIR)
   │
   ▼
Aeneas ──> <CrateName>.lean    (pure functional Lean 4)
```

Charon does the compiler-internals work: MIR → ULLBC (a CFG) → LLBC (structured AST).
Aeneas does the semantic work: symbolic execution and functional translation, turning
borrow-based imperative Rust into pure functions.

By default Aeneas emits that one self-contained file. Passing `-split-files` instead gives
the layout you'll use from Phase 3 on:

| File | Nature |
|---|---|
| `Types.lean`, `Funs.lean` | generated — type definitions and function bodies |
| `TypesExternal_Template.lean`, `FunsExternal_Template.lean` | generated, but **only if** the crate uses definitions Aeneas has no model for |
| `TypesExternal.lean`, `FunsExternal.lean` | **hand-written by you** — rename the templates and fill the holes; never overwritten |

The last two rows are why dependency-free crates make good first targets: anything Aeneas
can't model forces you to hand-write a Lean model of it before you can prove anything, and
that's a much bigger job than it sounds. Getting no template files at all is the good
outcome, not a sign the run failed.

The two layouts differ in one way that matters immediately. Default output imports nothing
but `Aeneas`, so it is self-contained. Split output isn't: `Funs.lean` imports its sibling
by module path (`import MyCrate.Types`), which resolves only inside a Lake library whose
source root makes that path work. So split output cannot be type-checked at all until you
have such a project — that's Phase 3 steps 3–5. Everything in this phase uses the default.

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

That single design decision is what makes any of this tractable. The property "this function
never panics" becomes an ordinary Lean proposition:

```lean
def f_never_panics (x : Std.U64) : Prop := ∃ i, f x = ok i
```

…and a *counterexample* becomes a provable theorem rather than a failed test.

## Discharging these properties

Two Aeneas tactics matter eventually:

- **`step`** — applies `@[step]`-tagged specification lemmas to walk through monadic
  `Result` code. Renamed from **`progress`**; the old name still works but warns. Most
  existing material predates the rename, so read `progress` as `step` throughout.
- **`scalar_tac`** — discharges machine-integer arithmetic side conditions.

Neither is the tool for never-panics properties. `step` refuses them outright —
`Exists is not a supported spec statement` — because it expects specs shaped like
`f x = ok y ∧ P y`. Reach for it and you'll waste an afternoon.

These properties are discharged by **computation** instead. `Result` arithmetic reduces
whenever it can't fail, so `rfl` closes the goal and there is no side condition left for
`scalar_tac`. That remains true for everything in this curriculum, so you can defer learning
either tactic properly until you want to state a richer property than "never panics."

## A warning about names

The report is internally inconsistent here: its prose says `Std.U64.MAX` while its proof
says `core.num.U64.MAX`. Generated identifiers also shift between Aeneas versions.
**Never copy identifiers out of the paper. Read your own generated output.**

## Materials

1. **The official Aeneas Lean tutorial**, in your clone at `tests/lean/Tutorial/`, with the
   original Rust at `tests/src/tutorial/src/lib.rs`. Work through it.
2. **`aeneas/documentation/` in your clone** — substantial first-party material, more
   current than the tutorial. Most useful here: `getting-started.md` (the canonical
   `-dest`/`-subdir`/`-namespace` invocation) and `tactics-reference.md`. Skim; don't study.
   Much of it targets large crypto verification campaigns, far past what we need.
3. **Protzenko's jxl-rs case study** — <https://jonathan.protzenko.fr/2026/05/05/jxl-rs.html>
   The most realistic worked example of Aeneas on real code, and it demonstrates the
   `--start-from` extraction pattern you need in Phase 3.
4. **The "Targeted Subset And Current Limitations" section of Aeneas' README.** Read it
   properly — it tells you which crates Aeneas can handle at all, which saves you from
   burning an afternoon on one it can't.

## Understanding checks

**Check 1 — predict before you generate.** Write a small crate with `cargo new --lib
my_crate` (a `--lib`, since `varinteger` is one and a binary crate drags `main` and its
`println!` machinery into the translation for nothing). Give it one function that can
overflow and one that can't:

```rust
pub fn add_one(x: u64) -> u64 { x + 1 }
pub fn halve(x: u64) -> u64 { x / 2 }
```

*Before* running anything, write down the Lean type you expect for each. Then translate:

```bash
cd my_crate
/path/to/aeneas/charon/bin/charon cargo --preset=aeneas
/path/to/aeneas/bin/aeneas -backend lean my_crate.llbc
```

Charon exists only at that path — `make setup-charon` builds it inside the Aeneas clone
(see `01-phase0-environment.md` §0b) and never puts it on `PATH`. You get `MyCrate.lean`.

Opening it, `import Aeneas` will show an error until Lean knows where Aeneas is. You don't
need a Lake project of your own for that: your clone contains a built one, and `lake env
lean` lends you its import path.

```bash
cd /path/to/aeneas/backends/lean
lake env lean /abs/path/to/my_crate/MyCrate.lean      # silence means it elaborated
```

That takes ~17s, nearly all of it loading Mathlib, and costs nothing extra — Phase 0's
`make test` already built everything it needs. Use it for every snippet in this phase.

**What you should find:** both functions are `Result`-returning. If you predicted that for
`halve` too, work out *why you were right* — the translation is uniform, so fallibility is
in the type whether or not the function can actually fail. Miss this and you'll misread
`Result` in a signature as evidence that a function *can* fail.

**Check 2 — find out what computes.** Copy the two `def`s into a scratch file (not the
generated one, which gets overwritten) and work through these four in order:

```lean
import Aeneas
open Aeneas Aeneas.Std Result ControlFlow Error

namespace my_crate
def add_one (x : Std.U64) : Result Std.U64 := do x + 1#u64
def halve  (x : Std.U64) : Result Std.U64 := do x / 2#u64

-- (a)
theorem halve_never_panics (x : Std.U64) : ∃ i, halve x = ok i := ⟨_, rfl⟩
-- (b)
example (x : Std.U64) : ∃ i, add_one x = ok i := ⟨_, rfl⟩
-- (c)
example : ∃ i, add_one 5#u64 = ok i := ⟨_, rfl⟩
-- (d)
theorem add_one_overflows :
    add_one 18446744073709551615#u64 = fail .integerOverflow := by
  unfold add_one; rfl
end my_crate
```

(a), (c) and (d) elaborate; **(b) fails** with an application type mismatch. Make sure you
can say why before reading on.

`rfl` closes (a) because `2#u64` is a nonzero literal, so the division reduces to `ok _`
definitionally even for symbolic `x`. It closes (c) and (d) because the argument is
concrete. It cannot close (b) because for symbolic `x` the addition genuinely does not
reduce — whether it overflows depends on `x`.

**Where the max literal comes from.** In (d), `U64.max` is the tempting spelling, and it
doesn't typecheck: it's a `Nat`, not a `U64` (`Aeneas/Std/Scalar/Core.lean:119`). Where a
`U64` is wanted, write the literal `18446744073709551615#u64`. The §"A warning about names"
lesson, arriving on schedule.

`U64.max` is the right thing to use in `Nat`-valued *bounds* goals — but note it's an
`irreducible_def`, so `rfl` can't unfold it to a numeral there. `scalar_tac` handles such
goals directly (`x.val ≤ U64.max`), and `simp [U64.max_eq]` forces the numeral if you need
it. Worth recognizing now even though nothing here requires it.

**Why this check is Phase 3 in miniature.** (b) is a property you cannot prove;
(d) is a proof of its negation, with a concrete witness. Chain them:

```lean
theorem add_one_not_total : ¬ (∀ x : Std.U64, ∃ i, add_one x = ok i) := by
  intro h
  obtain ⟨i, hi⟩ := h 18446744073709551615#u64
  rw [add_one_overflows] at hi
  simp at hi
```

That is the whole prove-or-disprove pattern, on a four-line crate. Phase 3 does the same
thing against real code you didn't write, where the identifiers aren't ones you chose and the
overflow isn't the point of the function.

**Check 3 — subset boundaries.** Without running Aeneas, predict which of these fail to
translate, and why: (a) a function with an `unsafe` block; (b) a loop with `break 'outer`;
(c) a function taking `&mut Vec<u64>`; (d) anything using `rayon`. Check your answers
against the README's limitations section.
