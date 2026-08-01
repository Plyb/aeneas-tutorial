# CLAUDE.md — project context

## Goal

Replicate the bug-hunting pipeline from §4.2 of the Leanstral technical report
(`mistralai/LeanstralSafeVerify/LeanstralReport.pdf`, arXiv submission stamp 2 July 2026):
translate Rust to Lean with Charon+Aeneas, have an agent autoformalize correctness
properties, attempt to prove each, and on failure attempt to prove its negation — a
successful negation proof flags a potential bug.

**Owner's background:** experienced with Rocq, new to Lean; can read Rust but has written
little; wants *shallow* Lean and a thin end-to-end pipeline as fast as possible. Wants
swappable prover agents eventually. Modest compute budget; no HPC access (university
cluster is out of scope under its ToS).

**Therefore:** prefer the shortest path to a working funnel. Do not expand Lean instruction
beyond what a task requires. Do not propose self-hosting a 119B model.

## Curriculum layout

`README.md` is the index and holds the DAG. Phase files are `01-` … `07-`, glossary is
`00-glossary.md`, and toolchain findings live in `08-toolchain-version-matrix.md`.
Read `README.md` first.

## Hard invariants — do not violate

1. **Never hardcode a Lean version.** Aeneas' `backends/lean/lean-toolchain` is the source
   of truth; copy it into any Lean project. Version drift is the #1 failure mode here.
2. **Never install Charon separately.** Run `make setup-charon` inside the Aeneas clone; it
   builds Charon at the commit pinned in `charon-pin`. Charon carries its own rustc nightly.
3. **Always `lake exe cache get` before `lake build`** in any project that transitively
   requires Mathlib (which includes anything depending on Aeneas). Otherwise Mathlib
   compiles from source — hours.
4. **Charon must be invoked with `--preset=aeneas`.** Aeneas' README is emphatic.
5. **Milestone A is a gate.** Do not build agent automation before the varinteger bug has
   been reproduced by hand. Ground truth first.
6. **Never flag a bug externally without Phase 5 gating.** A false negation proof becomes a
   false bug report filed against someone's repo.
7. **pass@4 / 30 turns is the paper's *final* configuration, not the dev configuration.**
   While iterating on prompts or orchestration, use pass@1, 10 turns, low reasoning effort,
   and `varinteger` only. Scale up only once the dev config reliably rediscovers the bug.
   These live in a config file so switching is one edit. The funnel is up to 8 agent sessions
   × 30 turns *per property* — running final settings while debugging is the main way to
   waste money on this project.
8. **Mechanical pre-filters before proof attempts, always.** Reject properties referencing
   identifiers absent from `Types.lean`/`Funs.lean`, and trivially true/false properties.
   Free to run, and each rejection prevents up to 8 sessions.

## Cost discipline

Owner has a modest budget and no HPC. Phases 0–3 must remain **zero-spend** — they are local
CPU only, and that's deliberate: Milestone A proves the hard half works before any money is
committed.

Keep **inference cost** (API tokens) and **build compute** (CPU/disk for Charon, Aeneas,
`lake build`) as separate lines everywhere. They scale differently. Phase 6 wants a cheap
many-core VM, *not* GPUs.

Do not propose self-hosting Leanstral 1.5 (119B total / 6B active, 256k context). It needs
multiple 80GB-class GPUs and only pencils out at sustained Phase 6 volume.

The cost-estimation procedure at the end of `05-phase4-agent-pipeline.md` is a **required
deliverable of Milestone B**, not optional analysis — Phase 6 is gated on it. Log
`attempt_index`, `cached_tokens_in`, and an `outcome` that distinguishes `malformed` from
`exhausted`; those three fields are easy to omit and expensive to reconstruct.

## Verified facts (checked against live sources, not recalled)

- `datrs/varinteger`: 131 lines, single `src/lib.rs`, **zero** dependencies, **zero**
  `unsafe`, MIT. `sign` is at line 125 and matches the report's listing exactly.
- **`sign` is private** (`fn`, not `pub fn`), reachable via `signed_decode_with_offset`
  (line 109). Charon extraction must `--start-from` the public function.
- Aeneas Lean pin history: `v4.31.0` from 2026-07-06; **`v4.30.0-rc2`** was in force on the
  report's date (2026-07-02); `v4.29.0` from 2026-05-06.
- Aeneas' `backends/lean/lakefile.lean` does `require mathlib` — has since at least May 2026.
- `LeanstralSafeVerify` pins Lean **v4.29.1**; its tags are `v1.0.7-lean-<VERSION>` spanning
  4.19→4.26; only two commits (2026-07-01, 2026-07-03). It is a paper artifact keyed to
  math-benchmark datasets.
- `lean4checker` main pins Lean **v4.29.0-rc8**; no Mathlib dependency.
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
  `make test` already built `Aeneas.olean` + Mathlib there (~7.6 GB), so this is free.
- **Aeneas' `progress` tactic is now `step`.** `progress` still works but warns. Nearly all
  existing Aeneas writing (report, tutorial, Protzenko) predates the rename.
- `step` rejects `∃ i, f x = ok i` with "Exists is not a supported spec statement". Our
  never-panics properties are discharged by computation (`⟨_, rfl⟩`), not by `step`.
- `U64.max` is a **`Nat`**, not a `U64` (`Aeneas/Std/Scalar/Core.lean:119`) — a type error
  where a `U64` is wanted; use the literal `18446744073709551615#u64`. Separately it is an
  `irreducible_def`, so in `Nat` bounds goals `rfl` cannot unfold it to a numeral:
  `x.val ≤ U64.max` yields to `scalar_tac`, and `simp [U64.max_eq]` (`Core.lean:259`) forces
  the numeral. Both verified; don't conflate the two failure modes.
- `aeneas/documentation/` is substantial first-party material (`getting-started.md`,
  `tactics-reference.md`, `tips-and-tricks.md`, `proof-strategies.md`, `glossary.md`, plus a
  `skills/` tree) and is more current than `tests/lean/Tutorial/`. Do not repeat the earlier
  claim that the tutorial is the only first-party teaching material.
- Verified working Phase 2 shape: `halve_never_panics ... := ⟨_, rfl⟩` succeeds; the same for
  symbolic `add_one` fails; `add_one 18446744073709551615#u64 = fail .integerOverflow` by
  `unfold add_one; rfl` succeeds.

## Corrections already made — don't regress these

- **SafeVerify is not part of §4.2.** An earlier draft treated it as a pipeline stage. §4.2
  never mentions it; it appears only in the report's description of training/eval
  environments. Phase 5 is framed as an improvement on the paper, not a replication step.
- **The Aeneas/Mathlib `BitVec.toNat_pow` collision is not a live concern.** It was a
  Lean 4.28.0-era issue (arXiv:2605.30106); Aeneas depends on Mathlib directly now.

## Open questions to resolve when convenient

- Has a `lean4checker` tag for Lean 4.31.x landed?
- Does Aeneas at current `main` still translate `varinteger` cleanly?
- Is Mistral's hosted Leanstral endpoint still live, and what is its retirement date?
- Exact `charon --start-from` pattern syntax (see `docs/usage.md` §Names).

## Conventions

- Curriculum prose is markdown, wrapped at ~90 chars, mermaid for diagrams.
- Every phase file ends with **understanding checks** that are concrete and
  self-verifiable — not "make sure you understand X."
- When a claim comes from a live source, verify it rather than recalling it. Several
  recalled "facts" about this toolchain turned out to be stale.
- Distinguish clearly between *what the report did* and *what we're adding*. The report is
  thin on §4.2 and it's easy to launder our own design choices as replication.

## Repo layout once work starts

```
curriculum/          these files
aeneas/              clone; source of truth for Lean version
varinteger/          Milestone A target
proofs/              Lake project consuming Aeneas output
pipeline/            orchestrator: propose / attempt_proof / attempt_disproof
  adapters/          one per prover agent — keep the interface narrow
fixtures/            poisoned proofs for Phase 5 regression tests
logs/                per-stage token spend and success rates
```
