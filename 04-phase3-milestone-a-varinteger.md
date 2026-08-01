# Phase 3 — Milestone A: reproduce the varinteger bug by hand

**Prereqs:** Phase 1 (the seven tactics) and Phase 2 (the `Result` monad).

No agent yet. You are establishing that the *deterministic* half of the pipeline works,
against a target with published ground truth.

## Why this target

I checked the crate. It is close to ideal, which is presumably why the paper chose it:

- 131 lines, single file `src/lib.rs`
- **zero** dependencies — no `[dependencies]` section at all
- **zero** occurrences of `unsafe`
- MIT licensed
- pure computation, no I/O (the crate's own description: "doesn't do any IO")

The bug, at `src/lib.rs:125`:

```rust
fn sign(value: u64) -> i64 {
  if value & 1 != 0 {
    -(((value + 1) / 2) as i64)
  } else {
    (value / 2) as i64
  }
}
```

`u64::MAX` is odd, so the first branch runs and `value + 1` overflows.

## One thing the report omits

**`sign` is private** — `fn sign`, not `pub fn`. It is reachable only through
`signed_decode_with_offset` → `sign` (line 109). This matters twice: it changes your Charon
invocation, and it is your first triage exercise.

## Steps

### 1. Get the crate

```bash
git clone https://github.com/datrs/varinteger.git
cd varinteger
```

### 2. Extract with Charon, starting from the public entry point

```bash
/path/to/aeneas/charon/bin/charon cargo --preset=aeneas \
  --start-from 'varinteger::signed_decode_with_offset'
```

`--preset=aeneas` is mandatory (Aeneas' README is emphatic). `--start-from` takes name
patterns and pulls the named items plus their transitive dependencies — which reaches
`sign` even though it's private. Check the exact pattern syntax with `charon cargo --help`
and `docs/usage.md` §Names; if a pattern doesn't match you'll get an error, or use
`--start-from-if-exists` to tolerate misses.

You should get `varinteger.llbc`. If Charon fails here, suspect the nightly (see
`01-phase0-environment.md` §0b) before suspecting the crate.

### 3. Build the Lake project *first*

The project comes before the translation, and there is never a copy step. `-subdir` does
double duty in Aeneas: it is both the output directory under `-dest` *and* the import
prefix, with slashes becoming dots (`src/Config.ml` §subdir, `src/Translate.ml` ~L1824).
`-subdir Varinteger/Code` makes the generated `Funs.lean` say
`import Varinteger.Code.Types`, and that resolves only if the files sit at
`<lake-package-root>/Varinteger/Code/`. So the destination is *determined* by the Lake
layout. Generating somewhere else and copying just gives the two a chance to disagree.

```bash
lake new myproofs
cd myproofs
cp /path/to/aeneas/backends/lean/lean-toolchain .     # match versions
```

Then add Aeneas as a dependency. In `lakefile.toml`:

```toml
[[require]]
name = "aeneas"
path = "/path/to/aeneas/backends/lean"
```

Or pin to GitHub instead of a local clone — recommended for reproducibility, since it
records an exact commit:

```toml
[[require]]
name = "aeneas"
git = { url = "https://github.com/AeneasVerif/aeneas", subDir = "backends/lean" }
rev = "COMMIT_HASH_HERE"
```

Then fetch dependencies. Do this *before* generating anything — it is the slow step, and
it is independent of the translation:

```bash
lake update
lake exe cache get      # again: Mathlib arrives transitively via Aeneas
lake build
```

**Check.** A file containing `import Aeneas` *elaborates* (Lean's term for successfully
type-checking — see `00-glossary.md`; "a file elaborates" just means it processes with no
error, the closest analogue to "compiles" here). If it doesn't, your `lean-toolchain`
doesn't match Aeneas' — check both files before debugging anything else.

### 4. Translate straight into the project

From the `varinteger` checkout, pointing `-dest` at the Lake package root:

```bash
/path/to/aeneas/bin/aeneas -backend lean varinteger.llbc \
  -split-files -dest /path/to/myproofs -subdir Varinteger/Code -namespace Varinteger
```

Aeneas creates missing directories itself (it logs `Creating missing directory:`), so
nothing needs to exist beforehand. Takes under a second.

`-split-files` is not optional for us: Aeneas' **default is one monolithic
`Varinteger.lean`**, and the Phase 4 pre-filter greps `Types.lean`/`Funs.lean` by name.
Run `./bin/aeneas --help` for the rest.

The `Code/` level of the path is doing real work. Everything under it is Aeneas output and
gets clobbered on every regeneration; your hand-written proofs live one level up, at
`Varinteger/Properties.lean`. Aeneas' own test suite is laid out this way — see
`aeneas/tests/lean/Hashmap/`.

### 5. Teach Lake about the new library

Generated files are inert until a `lean_lib` claims them. In `lakefile.toml`:

```toml
defaultTargets = ["Varinteger"]

[[lean_lib]]
name = "Varinteger"
```

A `lean_lib` named `Varinteger` needs a root module `Varinteger.lean` beside the
`Varinteger/` directory. Write it by hand — it is the one file that names both halves:

```lean
import Varinteger.Code.Funs      -- generated
import Varinteger.Properties     -- yours
```

Now `lake build` should report `Built Varinteger.Code.Types`, `Built Varinteger.Code.Funs`,
and `Built Varinteger`. Expect `declaration uses 'sorry'` warnings from inside Aeneas' own
`Aeneas.Std.Slice` and `Aeneas.Std.StringIter` — those are upstream, not yours.

**If your editor red-squiggles `import Aeneas` but `lake build` passes, believe the build.**
Check it from the shell with `lake env lean Varinteger/Code/Funs.lean` — silence and exit 0
means the project is fine and the language server is holding a stale view from before the
build. Restart it (`Lean 4: Restart Server` in the command palette). The usual cause is
having opened an editor workspace rooted *above* the Lake package, where there is no
`lakefile.toml` and no `lean-toolchain`; open the package directory itself, or add it as a
workspace folder.

### 6. Read the generated `sign`

Before proving anything, find `sign` in the generated Lean and confirm it returns
`Result Std.I64`, and that the `value + 1` step is where fallibility enters. **Use the
identifiers you actually see**, not the paper's.

### 7. Write the property yourself

```lean
def sign_never_panics (value : Std.U64) : Prop := ∃ i, sign value = ok i
```

### 8. Try to prove it — and fail honestly

Spend real effort. Don't peek at the answer. The experience of *not* being able to prove it
is the thing you're calibrating: in the real pipeline, stage 4's failure is only a signal
because it's a genuine attempt.

### 9. Prove the negation

Using only your Phase 1 vocabulary. Your proof needn't be identical to the report's, but it
should have the same shape: instantiate at the max value, derive `fail … = ok i`, kill it
with `injection`.

## Understanding checks

**Computational.** Confirm by evaluation that `sign` at max really does produce
`fail integerOverflow` in the extracted model. Then work out on paper what the *correct*
answer should be: zigzag-decoding `u64::MAX` should yield `i64::MIN`. Rust release mode
wraps to `0` instead. The report describes exactly this — crash in debug, silent corruption
in release. Note which of those two the Lean model captures, and which it doesn't.

**Triage — the important one.** `sign` is private, so ask the question a maintainer would:
is `u64::MAX` actually *reachable* from the public API? Trace `signed_decode_with_offset`
→ `decode_with_offset` and decide whether attacker-controlled bytes can produce that value.

This is not busywork. The report says several of its 47 flags were false positives
*precisely because* the offending state was unreachable from the public interface. Making
this call by hand now is what lets you automate triage in Phase 6. Write your reasoning
down; you'll turn it into a checklist later.

**Structural.** Could you have proven the negation without `unfold`? What does that tell you
about how much of the work `rfl` is doing?

**Gate.** Do not proceed to Phase 4 until: Charon+Aeneas runs reproducibly from a clean
checkout, your negation proof compiles, and you can state in one sentence why the negation
proof is evidence of a bug while the failed positive proof was not.
