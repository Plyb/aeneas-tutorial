# Phase 5 — Proof-integrity gating

**Prereq:** Milestone B.

## Correction: this goes beyond the paper

An earlier draft of this curriculum presented SafeVerify as a §4.2 pipeline stage. That was
my inference and it was wrong. The evidence — laid out in `08-toolchain-version-matrix.md` —
says SafeVerify is Mistral's *math-benchmark* proof checker, versioned per dataset, and that
§4.2's trust story is simply "Lean compiled the proof inside the Aeneas project's toolchain."

So treat this phase as a **deliberate improvement on the paper**, not a replication step.
It's optional for a thin replication, and mandatory before you file an issue against
someone's repository.

## Why it matters more here than in ordinary proving

In a bug-hunting pipeline the danger is inverted. Normally a bogus proof gives you false
confidence in your own code. Here, a bogus proof of a **negation** gives you a **false bug
report**, which you then send to a maintainer with a formal-methods claim attached. That is
a reputational failure mode, not just a technical one.

Three ways an agent produces a convincing-looking negation proof that establishes nothing:

1. `sorry` somewhere in the term or a helper lemma
2. an added `axiom`, or a lemma that quietly assumes the conclusion
3. `native_decide`, which trusts compiled code rather than the kernel

## Start here: source-level gates plus `#print axioms`

Version-free, runs in your own toolchain, no port required. Reject any candidate proof whose
source contains:

```
sorry   native_decide   axiom   implemented_by   extern   unsafe   partial
```

Then, on the theorem itself:

```lean
#print axioms sign_never_panics_neg
```

Require the result to name **only** the three standard axioms: `propext`, `Quot.sound`,
`Classical.choice`. Anything else is a rejection. This is the same criterion SafeVerify
applies, minus the kernel replay, and it catches the failure modes that actually occur.

Note the `partial`/`unsafe` ban matters for a specific reason SafeVerify's own README gives:
a `partial` definition can satisfy a type while looping forever, so it can "inhabit" a
property vacuously.

## If you want kernel-level replay

The full version also replays declarations through the kernel, catching environment
tampering via metaprogramming. That's what SafeVerify and `lean4checker` add. Options, in
order of cost, are enumerated in `08-toolchain-version-matrix.md`. Short version: no
SafeVerify tag targets Lean 4.31.x, `lean4checker` also lags, and the honest cheapest route
to real replay checking is to port one of them yourself — they're small and Mathlib-free,
and `lean4checker`'s own version-bump commits show you exactly what to change.

Do this only once your funnel produces flags worth defending.

## Understanding checks

**Poisoned proofs.** Hand your gate three deliberately broken negation proofs — one using
`sorry`, one adding an `axiom`, one using `native_decide` — and confirm all three are
rejected. Write these as fixtures and keep them; they're your regression suite.

**Indirection.** Now hide the `sorry` in a *helper lemma* two levels down rather than in the
theorem body, and confirm your gate still catches it. If a naive source grep passes it,
that's exactly why `#print axioms` on the final theorem is the load-bearing check rather
than the text scan.

**Reasoning.** Explain why a `sorry` in a *positive* proof attempt is comparatively harmless
in this pipeline, while a `sorry` in a negation proof is not. (Failed positive proofs only
send you to stage 5; false negation proofs exit the funnel as claims.)
