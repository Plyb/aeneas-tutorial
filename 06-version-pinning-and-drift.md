# Version pinning and drift

Reference, not a phase. Read it when something breaks with a message about oleans, a Mathlib
declaration that doesn't exist, or a Lean version mismatch.

## The one rule

**Never hardcode a Lean version. Copy `aeneas/backends/lean/lean-toolchain` into your
project.** Never install Charon separately — `make setup-charon` builds it at the commit in
Aeneas' `charon-pin`.

Everything below is the reasoning behind that sentence.

## Why drift is the dominant failure mode here

Four version pins have to agree, and you only control one of them directly:

```
Aeneas commit  ──pins──▶  Lean version   (backends/lean/lean-toolchain)
               └──pins──▶  Mathlib rev    (backends/lean/lakefile.lean)
Charon commit  ──pins──▶  rustc nightly  (charon/rust-toolchain)
   ▲
   └── pinned by Aeneas' charon-pin
```

So the Aeneas commit is effectively the only knob, and everything else is derived from it.
Two consequences worth holding onto:

1. **Oleans are keyed to the exact compiler version.** Not the minor version — the exact one.
   4.29.0 and 4.29.1 are as incompatible as 4.29 and 4.31. This is why mismatches fail loudly
   rather than degrading, and why there is no "close enough."
2. **Mathlib releases are tagged by the Lean version they target.** Aeneas requires Mathlib at
   a tag like `v4.31.0`, matching its own `lean-toolchain`. If you pick a Lean version
   yourself, you also have to pick a Mathlib rev — and the prebuilt cache exists only for
   revisions Mathlib's CI built. That's how people end up compiling Mathlib from source for
   hours.

The practical upshot for a new project is the recipe in
`05-phase4-reusing-the-toolchain.md` §4: copy the toolchain file, pin Aeneas by commit, and
let Mathlib arrive transitively. Don't add your own Mathlib require.

## Aeneas' Lean pin moves, and not slowly

```
bd30f607  2026-07-06  Update Lean to v4.31.0
a14083a6  2026-05-07  Update to Lean v4.30.0-rc2
f142ece2  2026-05-06  update lean
f71903c1  2026-05-06  Update to Lean 4.29.0
857dfbe7  2026-01-30  Bump Lean to v4.28.0-rc1
```

Roughly every two months, sometimes twice in two days. Any Lean version written down in a
document — including in this one — is stale by the time you read it. That isn't a flaw in the
docs; it's the reason the rule is phrased as "copy the file" rather than "use v4.31.0."

## Current versions (verify before relying on these)

| Component | Pinned version | Where to check |
|---|---|---|
| Aeneas Lean backend | Lean v4.31.0 | `backends/lean/lean-toolchain` |
| Aeneas → Mathlib | v4.31.0 | `backends/lean/lakefile.lean` |
| Charon → rustc | `nightly-2026-06-01` | `charon/rust-toolchain` |
| elan default (yours) | whatever `stable` resolves to | `elan show` |

That last row is the one people forget. Your elan default is *not* Aeneas' pin, and it governs
any `lean` or `lake` invocation outside a Lake package. See
`05-phase4-reusing-the-toolchain.md` §3.

## Two failure modes that look alike but aren't

Both involve `U64.max`, and the fix differs:

- **Type error.** `U64.max` is a `Nat`, not a `U64` (`Aeneas/Std/Scalar/Core.lean:119`). Where
  a `U64` is wanted, use the literal `18446744073709551615#u64`.
- **Won't reduce.** `U64.max` is an `irreducible_def`, so in a `Nat` bounds goal `rfl` cannot
  unfold it to a numeral. `scalar_tac` discharges `x.val ≤ U64.max` directly, and
  `simp [U64.max_eq]` (`Core.lean:259`) forces the numeral if you need it.

More generally: **generated identifiers shift between Aeneas versions.** Read your own
generated `Types.lean` / `Funs.lean` rather than copying names out of any document.

## Things you might read elsewhere that don't apply

**The Aeneas/Mathlib `BitVec.toNat_pow` collision.** Documented in
[arXiv:2605.30106](https://arxiv.org/html/2605.30106), but that was Lean 4.28.0-era tooling.
Aeneas' `lakefile.lean` has done `require mathlib` since at least May 2026, so Aeneas and
Mathlib coexisting in one project is now the normal case. Don't budget time for it. The paper
is still worth reading for the *other* friction it catalogs — it's the closest thing to a
field report on this toolchain.

**`progress` vs `step`.** Aeneas' stepping tactic was renamed from `progress` to `step`. The
old name still works but warns. Essentially all existing Aeneas writing — the tutorial, blog
posts, the Leanstral report — predates the rename, so read `progress` as `step` throughout.
`aeneas/documentation/tactics-reference.md` is current.

**`SafeVerify` and `lean4checker`.** You'll meet these if you read around Leanstral. They are
kernel-level proof re-checkers for validating *submitted* proofs, pinned to Lean versions
chosen to match math-benchmark datasets (SafeVerify pins v4.29.1, lean4checker v4.29.0-rc8),
and neither lines up with Aeneas' pin. Nothing here needs them — your trust story is just
"Lean elaborated it, inside the project's own toolchain." Mentioned only so you don't assume
that version mismatch is a problem you're supposed to solve.

## Open items not verified here

- Whether Aeneas still translates `varinteger` cleanly at current `main`. Both tools move.
- Exact `charon --start-from` pattern syntax — see `charon/docs/usage.md` §Names and
  `charon cargo --help`.
