# Toolchain version matrix, and the SafeVerify puzzle

## The question

You correctly found that no SafeVerify tag targets Lean 4.31.x. So how did Leanstral
run a pipeline whose own checker is on a Lean version incompatible with Aeneas?

## The answer: §4.2 almost certainly did not use SafeVerify

I over-inserted it. My earlier Phase 5 presented SafeVerify as a pipeline stage to
replicate; that was my inference, not a claim in the report. Four pieces of evidence:

**1. §4.2 never mentions SafeVerify.** It appears in the report only in contribution #2,
describing the *training and evaluation environments*: Lean compiler feedback, Lean LSP
MCP, context compaction, and "SafeVerify-style verification for theorem and
repository-level tasks." That is the math/RL stack, not the bug-catching funnel.

**2. SafeVerify's versioning is dataset-keyed, not tool-keyed.** Its tags follow
`v1.0.7-lean-<VERSION>`, and its README documents backport branches pinned to specific
*model solution sets*: DeepSeek-Prover-V2 at 4.9.0, Kimina at 4.15.0, Seed-Prover at
4.14.0, Trinity/ABC at 4.20.0. `mistralai/FLTEval`'s README confirms the pattern
explicitly — you pick a SafeVerify version "from a dataset that covers the Lean versions
you need." SafeVerify exists to re-check *submitted proofs to math benchmarks* in
whatever Lean those proofs were produced in. Aeneas is irrelevant to that job.

**3. The repo is a paper artifact.** Initial commit 2026-07-01, "Add tech report"
2026-07-03 — two commits. It was published alongside the paper, pinned to their eval
stack, not to their Aeneas experiment.

**4. The mismatch already existed at report time**, so matching was never the plan.
Aeneas' Lean pin history:

```
bd30f607  2026-07-06  Update Lean to v4.31.0        <- four days AFTER the report
a14083a6  2026-05-07  Update to Lean v4.30.0-rc2    <- in force on 2026-07-02
f142ece2  2026-05-06  update lean
f71903c1  2026-05-06  Update to Lean 4.29.0
857dfbe7  2026-01-30  Bump Lean to v4.28.0-rc1
```

On the report's date (2 July 2026) Aeneas pinned **v4.30.0-rc2**, with Mathlib at
`v4.30.0-rc2`. SafeVerify pins **v4.29.1**. Those didn't match either. The 4.31.0
mismatch you found is partly an artifact of comparing today's `main` against today's
`main`.

**Conclusion:** §4.2's trust story is just "Lean compiled the proof, inside the Aeneas
project's own toolchain." Treat proof-integrity gating as a deliberate improvement on
the paper, not a replication step — which is how `06-phase5-proof-integrity.md` now
frames it.

## Was the Mathlib collision a problem for them?

No. The `BitVec.toNat_pow` clash documented in [arXiv:2605.30106](https://arxiv.org/html/2605.30106)
was at Lean 4.28.0-era tooling. By May 2026 Aeneas' own `lakefile.lean` already did
`require mathlib`, so Aeneas and Mathlib coexisting in one project was normal by the time
of the experiment. Don't budget time for this. Do read the paper for the *other* friction
it catalogs — it's the closest thing to a field report on this exact pipeline.

## Current versions (verify before relying on these)

| Component | Pinned version | Where to check |
|---|---|---|
| Aeneas Lean backend | Lean v4.31.0 | `backends/lean/lean-toolchain` |
| Aeneas → Mathlib | v4.31.0 | `backends/lean/lakefile.lean` |
| Charon → rustc | `nightly-2026-06-01` | `rust-toolchain` |
| LeanstralSafeVerify | Lean v4.29.1 | `lean-toolchain` |
| lean4checker | Lean v4.29.0-rc8 | `lean-toolchain` |

**Rule that survives drift:** never hardcode a Lean version. Copy Aeneas'
`backends/lean/lean-toolchain` into your project. Never install Charon separately —
`make setup-charon` builds it at the commit in Aeneas' `charon-pin`.

## If you *do* want kernel-level replay checking

Ordered cheapest-first. Details and tradeoffs in `06-phase5-proof-integrity.md`.

1. **Source-level gates + `#print axioms`.** Version-free, runs in your own toolchain,
   catches the failure modes that actually matter for bug hunting. Start here.
2. **Bump SafeVerify yourself.** It has *no* Mathlib dependency and is a modest amount of
   Lean adapted from `lean4checker`. The APIs it leans on (`Environment.replay`,
   `CollectAxioms.collect`) are Lean core and do drift, so use the corresponding
   `lean4checker` version-bump commits as your porting guide.
3. **Wait for / bump `lean4checker`.** Upstream-maintained by leanprover and tracks
   releases closely, but as of now it also lags (4.29.0-rc8). It's small and
   Mathlib-free, so it's the easier of the two to port — and porting it teaches you
   exactly what to change in SafeVerify.
4. **Pin Aeneas *down* instead of SafeVerify up.** Aeneas commit `f71903c1` (2026-05-06)
   pinned Lean 4.29.0, one patch release from SafeVerify's 4.29.1. Oleans are keyed to
   the exact compiler version so this still isn't a free match, but 4.29.0 → 4.29.1 is
   the smallest port available in either direction. Cost: you give up ~2 months of
   Aeneas improvements.
5. **Two-project decoupling.** Do all Aeneas work at Aeneas' version; then re-express
   only the *flagged* property and proof in a minimal project at SafeVerify's version,
   with hand-written Lean models of the handful of Aeneas definitions involved. Viable
   only because flagged proofs are tiny — the varinteger disproof is eight lines. But it
   reintroduces a hand-written trusted model, which partly defeats the point. Last resort.

## Open items I could not verify

- Whether a `lean4checker` 4.31.x tag has landed since this was written.
- Whether Aeneas still translates `varinteger` cleanly at current `main`. The paper's run
  was ~July 2026 and both tools move.
- Whether Mistral's hosted Leanstral endpoint is still live. It sits on the Labs tier,
  which carries a retirement policy.
- Exact `charon --start-from` pattern syntax — see `docs/usage.md` §Names and
  `charon cargo --help`.
