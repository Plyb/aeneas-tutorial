# Phase 1 — Lean for a Rocq user

**Prereq:** `01-phase0-environment.md` §0a.

The scope here is deliberately tight: **one proof is the syllabus.** It's the disproof you'll
reconstruct yourself in Phase 3, against the `varinteger` overflow —

```lean
theorem sign_never_panics_neg :
      ¬ (∀ (value : Std.U64), sign_never_panics value) := by
  intro h
  have hmax := h core.num.U64.MAX
  unfold sign_never_panics at hmax
  rcases hmax with ⟨i, hi⟩
  have hsign : sign core.num.U64.MAX = fail integerOverflow := by rfl
  rw [hsign] at hi
  have : (fail integerOverflow : Result Std.I64) = ok i := hi
  injection this
```

Your objective: understand every line. That's a **seven-tactic vocabulary** —
`intro`, `have`, `unfold … at`, `rcases … with ⟨_,_⟩`, `rfl`, `rw … at`, `injection`.
Nothing more is required to finish this curriculum.

Read the proof as an argument: *assume* the property holds for all inputs; instantiate at
`U64.MAX`; that gives you an `i` with `sign U64.MAX = ok i`; but `sign U64.MAX` computes to
`fail integerOverflow`; so `fail … = ok i`; different constructors, contradiction.

## Transfer from Rocq — what actually differs

Most of your Rocq intuition ports directly. The friction points:

| Lean | Rocq analogue | Watch out for |
|---|---|---|
| `rcases h with ⟨i, hi⟩` | `destruct h as [i hi]` | `⟨…⟩` anonymous-constructor syntax appears everywhere, not just in `rcases` |
| `rfl` | `reflexivity` | Lean's does far more definitional unfolding — this is why `by rfl` alone closes `sign U64.MAX = fail integerOverflow` by pure computation |
| `simp` | `simpl` / `autorewrite` | Not really comparable. `simp` is a simp-set-driven normalizer and is *central* to Lean practice |
| `omega` | `lia` | Strong; your linear-arithmetic workhorse |
| `injection this` | `injection` | Same idea: constructors are injective and disjoint |
| `unfold f at h` | `unfold f in h` | Note `at`, not `in` |
| `sorry` | `admit` | |
| no `Qed` | `Qed.` | Proofs are terms; `by` opens tactic mode |
| `example` / `theorem` | `Lemma` / `Theorem` | |

Two things that will bite you and have no Rocq analogue worth speaking of:

- **Everything is real Unicode, typed via an input method, not ASCII keywords.** Rocq's
  `forall`, `exists`, `~`, `->` are all spelled with actual symbols in Lean: `∀`, `∃`, `¬`,
  `→`. There's no ASCII fallback. The Lean VS Code extension gives you a LaTeX-style
  abbreviation expander for this — type `\forall`, `\ex`, `\not`, `\to`, `\<` / `\>` (for
  `⟨⟩`) then space or Tab, and it expands. Hover any Unicode symbol in existing code to see
  its input shorthand if you're unsure. Without the extension active you're stuck
  copy-pasting characters.
- **Typeclass inference does a lot of invisible work.** Most baffling early error messages
  are instance-resolution failures in disguise. When an error makes no sense, ask what
  instance Lean was trying to synthesize.
- **Implicit arguments are pervasive.** `@f` shows you the explicit form; use it when
  confused about arity.

## Materials

- **Theorem Proving in Lean 4** (official) — reference lookup, not cover-to-cover.
- **The Hitchhiker's Guide to Logical Verification** — the best fit for you specifically.
  Written for readers who already have a proof assistant in hand, and explicitly draws
  comparisons rather than teaching dependent types from zero.
- **Skip Mathematics in Lean entirely.** It teaches formalizing mathematics. That is not
  your task and it is a large time sink.
- The Lean 4 tactic index, for looking up the seven tactics above one at a time.

## Understanding checks

**Check 1 — read without running.** Explain, in a sentence each: what `injection this`
accomplishes given a hypothesis of type `fail integerOverflow = ok i`, and why `by rfl`
suffices to prove `sign core.num.U64.MAX = fail integerOverflow` rather than needing
arithmetic reasoning. If the second one isn't obvious, read the `Result` monad section
of `03-phase2-aeneas-semantics.md` — the two phases meet here.

**Check 2 — write the analogue.** In Lean, define your own toy function and prove the
structurally identical theorem, using **only** the seven tactics:

```lean
inductive Res (α : Type) | ok : α → Res α | bad : Res α

def f (n : Nat) : Res Nat := if n = 0 then Res.bad else Res.ok n

def never_bad (n : Nat) : Prop := ∃ m, f n = Res.ok m

-- your task:
theorem never_bad_neg : ¬ (∀ n : Nat, never_bad n) := by
  sorry
```

When your proof mirrors the one at the top of this file line for line, you are done with
Phase 1. Resist learning more Lean until a later phase forces you to.

**Check 3 — the trap.** Why would `intro h` followed by immediately trying `omega` fail
here? (Because nothing in this goal is arithmetic — the contradiction is *constructor
disjointness*, not a numeric fact. Recognizing which kind of contradiction you're chasing
is the transferable skill.)
