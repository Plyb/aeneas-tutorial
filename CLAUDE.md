# CLAUDE.md — project context

## Goal

A self-contained curriculum for setting up **Lean 4 + Charon + Aeneas** and gaining enough
understanding to translate a Rust crate to Lean, read the output, prove something about it,
and reuse the toolchain from other projects. Phases 0–4, all local CPU, no API keys.

This branch **stops at the tooling.** It is not a pipeline replication. The full
"replicate Leanstral §4.2 bug-hunting" curriculum — agent orchestration, property
autoformalization, proof-integrity gating, scale-out — lives on the
`full-leanstral-replication` branch. Do not reintroduce that material here.

**Owner's background:** experienced with Rocq, new to Lean; can read Rust but has written
little; wants *shallow* Lean and the shortest path to working tooling.

**Therefore:** do not expand Lean instruction beyond what a task requires. Seven tactics is
the budget (`02-phase1-lean-for-rocq-users.md`). If a phase can be shorter, make it shorter.

## Curriculum layout

`README.md` is the index and holds the DAG. Read it first.

```
00-glossary.md                          terms and tools
01-phase0-environment.md                install + pin everything
02-phase1-lean-for-rocq-users.md        seven tactics, one proof
03-phase2-aeneas-semantics.md           Result monad, reading generated Lean
04-phase3-varinteger-worked-example.md  whole chain on a real crate
05-phase4-reusing-the-toolchain.md      PATH, Lake requires, disk budget
06-version-pinning-and-drift.md         reference: why versions break
check-env.sh                            verifies Phase 0
```

## Hard invariants — do not violate

1. **Never hardcode a Lean version.** Aeneas' `backends/lean/lean-toolchain` is the source
   of truth; copy it into any Lean project. Version drift is the #1 failure mode here.
2. **Never install Charon separately.** Run `make setup-charon` inside the Aeneas clone; it
   builds Charon at the commit pinned in `charon-pin`. Charon carries its own rustc nightly.
3. **Always `lake exe cache get` before `lake build`** in any project that transitively
   requires Mathlib (which includes anything depending on Aeneas). Otherwise Mathlib
   compiles from source — hours.
4. **Charon must be invoked with `--preset=aeneas`.** Aeneas' README is emphatic.
5. **`varinteger` is an example, not a mission.** It's used because it's 131 lines with zero
   dependencies and a real overflow bug to check against. Frame it as a teaching target.
   Never frame any phase as working toward a bug report or an external disclosure.
6. **Don't add agent, API, or cost-of-inference material.** No prover adapters, no pass@k,
   no token budgets, no `pipeline/`. If a task seems to want that, it belongs on the other
   branch.

## Cost discipline

The only cost on this branch is **build compute** — CPU time and disk for Charon, Aeneas,
and `lake build`. Keep disk numbers concrete and current; they're the main thing that
surprises people:

- `aeneas/backends/lean/.lake` ≈ 7.6 GB after `make test`
- each additional Lake project depending on Aeneas ≈ 7.3 GB, of which ~6.9 GB is Mathlib
- Lake has **no** shared package cache and no env var to relocate one (verified) — hence
  Phase 4's "one workbench project, one `lean_lib` per crate" advice

## Verified facts (checked against live sources, not recalled)

- `datrs/varinteger`: 131 lines, single `src/lib.rs`, **zero** dependencies, **zero**
  `unsafe`, MIT. `sign` is at line 125.
- **`sign` is private** (`fn`, not `pub fn`), reachable via `signed_decode_with_offset`
  (line 109). Charon extraction must `--start-from` the public function.
- Aeneas Lean pin history: `v4.31.0` from 2026-07-06; `v4.30.0-rc2` from 2026-05-07;
  `v4.29.0` from 2026-05-06. It moves roughly every two months.
- Aeneas' `backends/lean/lakefile.lean` does `require mathlib` at a tag matching its own
  `lean-toolchain` — has since at least May 2026.
- Charon `rust-toolchain`: `nightly-2026-06-01` with `rustc-dev`, `llvm-tools-preview`,
  `rust-src`, `miri`. `--start-from` and `--start-from-if-exists` both exist
  (`charon/src/options.rs`).
- **Aeneas' default output is a single monolithic `<CrateName>.lean`.** `Types.lean` /
  `Funs.lean` require the `-split-files` flag. Verified by running it.
- `TypesExternal_Template.lean` / `FunsExternal_Template.lean` are emitted **only** when the
  crate has opaque types / opaque functions — gated on `has_opaque_types` /
  `has_opaque_funs` in `aeneas/src/Translate.ml` (~L1881, ~L2001). Their absence means
  Aeneas modeled everything; it is not a failed run.
- With `-split-files`, `Funs.lean` imports its sibling as `<Subdir.Path>.Types`, derived from
  `-subdir`. So split output only elaborates inside a Lake lib whose source root makes that
  module path resolve. Default (non-split) output imports only `Aeneas` and is
  self-contained.
- **To elaborate a self-contained file with no Lake project of your own:**
  `cd aeneas/backends/lean && lake env lean /abs/path/file.lean` (~17s). Phase 0's
  `make test` already built `Aeneas.olean` + Mathlib there, so this is free.
- **Aeneas' `progress` tactic is now `step`.** `progress` still works but warns. Nearly all
  existing Aeneas writing (report, tutorial, Protzenko) predates the rename.
- `step` rejects `∃ i, f x = ok i` with "Exists is not a supported spec statement". The
  never-panics properties here are discharged by computation (`⟨_, rfl⟩`), not by `step`.
- `U64.max` is a **`Nat`**, not a `U64` (`Aeneas/Std/Scalar/Core.lean:119`) — a type error
  where a `U64` is wanted; use the literal `18446744073709551615#u64`. Separately it is an
  `irreducible_def`, so in `Nat` bounds goals `rfl` cannot unfold it to a numeral:
  `x.val ≤ U64.max` yields to `scalar_tac`, and `simp [U64.max_eq]` (`Core.lean:259`) forces
  the numeral. Both verified; don't conflate the two failure modes.
- `aeneas/documentation/` is substantial first-party material (`getting-started.md`,
  `tactics-reference.md`, `tips-and-tricks.md`, `proof-strategies.md`, `glossary.md`, plus a
  `skills/` tree) and is more current than `tests/lean/Tutorial/`.
- Verified working Phase 2 shape: `halve_never_panics ... := ⟨_, rfl⟩` succeeds; the same for
  symbolic `add_one` fails; `add_one 18446744073709551615#u64 = fail .integerOverflow` by
  `unfold add_one; rfl` succeeds.
- **Both `aeneas` and `charon` work from any cwd and through symlinks** — `charon` resolves
  `charon-driver` by its real path. So `ln -sf` into `~/.local/bin` is safe. Verified.
- **Lake accepts both git-require spellings in `lakefile.toml`** — flat (`git = "URL"` plus
  a sibling `subDir = "..."`) and nested (`git = { url = ..., subDir = ... }`). Both honor
  `subDir`; both build. Verified against a local test repo. The curriculum uses the flat form.
- **elan's default toolchain is not Aeneas' pin.** The default resolves via `stable`
  (v4.32.2 at time of writing) vs. Aeneas' v4.31.0. In-project `lean-toolchain` always wins,
  so this only affects `lean`/`lake` invoked outside a package. Verified with `elan show`.

## Corrections already made — don't regress these

- **The Aeneas/Mathlib `BitVec.toNat_pow` collision is not a live concern.** It was a
  Lean 4.28.0-era issue (arXiv:2605.30106); Aeneas depends on Mathlib directly now.
- **`SafeVerify` is not needed and not in scope.** It's a math-benchmark proof re-checker;
  its Lean pin will never match Aeneas'. `06-version-pinning-and-drift.md` mentions it only
  to tell the reader to ignore the mismatch.
- **`check-env.sh` is at the repo root**, not in `scripts/`. An earlier draft said otherwise.

## Conventions

- Curriculum prose is markdown, wrapped at ~90 chars, mermaid for diagrams.
- Every phase file ends with **understanding checks** that are concrete and
  self-verifiable — not "make sure you understand X."
- When a claim comes from a live source, verify it rather than recalling it. Several
  recalled "facts" about this toolchain turned out to be stale.
- Prefer "read your own generated output" over quoting identifiers. Generated names shift
  between Aeneas versions, so any identifier in these docs is a hint, not a contract.

## Repo layout

```
*.md                 the curriculum
check-env.sh         Phase 0 verification
aeneas/              clone; source of truth for the Lean version (gitignored)
varinteger/          Phase 3 example crate (gitignored)
my_crate/            Phase 2 scratch crate (gitignored)
myproofs/            Phase 3 Lake project (gitignored)
scratch/             Phase 0 scratch Lake project (gitignored)
```
