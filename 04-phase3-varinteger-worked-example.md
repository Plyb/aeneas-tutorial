# Phase 3 — the whole chain, on a real crate

**Prereqs:** Phase 1 (the seven tactics) and Phase 2 (the `Result` monad).

Phase 2 ran Charon and Aeneas on a crate you wrote, with one function, and elaborated the
output by borrowing Aeneas' own Lean project. This phase does the real thing: someone else's
crate, `-split-files` output, and a Lake project of your own that the generated code lands
directly inside. That project is the artifact you keep — Phase 4 turns it into a reusable
template.

The target is a crate with a known bug, so you can check yourself against ground truth
instead of wondering whether a failed proof means the code is fine or you're bad at Lean.

## Why this target

`datrs/varinteger` is close to ideal for a first run:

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

## The wrinkle that makes this a real exercise

**`sign` is private** — `fn sign`, not `pub fn`. It is reachable only through
`signed_decode_with_offset` → `sign` (line 109). This matters twice: it changes your Charon
invocation, and it's what makes the final understanding check worth doing.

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

Or pin to GitHub instead of a local clone, which records an exact commit and doesn't depend
on where your clone sits:

```toml
[[require]]
name = "aeneas"
git = "https://github.com/AeneasVerif/aeneas"
subDir = "backends/lean"
rev = "COMMIT_HASH_HERE"
```

The local `path` form is fine for this phase, since the clone is right there. Phase 4 explains
why you want the pinned form for anything you keep, and where to get the hash.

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

`-split-files` matters because Aeneas' **default is one monolithic `Varinteger.lean`**, which
would collide with the root module you write in step 5 and gives you no clean seam between
generated and hand-written code. Run `./bin/aeneas --help` for the rest.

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
identifiers you actually see**, not the ones written down anywhere else — including in this
file. They shift between Aeneas versions.

### 7. Write the property yourself

In `Varinteger/Properties.lean`, one level up from the generated code:

```lean
def sign_never_panics (value : Std.U64) : Prop := ∃ i, sign value = ok i
```

### 8. Try to prove it — and fail honestly

Spend real effort. Don't peek at the proof in `02-phase1-lean-for-rocq-users.md`. The
experience of *not* being able to prove something, and not knowing whether that's the code's
fault or yours, is the thing worth having once — it's why the next step matters.

### 9. Prove the negation

Using only your Phase 1 vocabulary. Your proof needn't match Phase 1's line for line, but it
should have the same shape: instantiate at the max value, derive `fail … = ok i`, kill it
with `injection`.

## Understanding checks

**Computational.** Confirm by evaluation that `sign` at max really does produce
`fail integerOverflow` in the extracted model. Then work out on paper what the *correct*
answer should be: zigzag-decoding `u64::MAX` should yield `i64::MIN`. Rust debug mode panics;
release mode wraps to `0` instead — a crash and a silent corruption from the same line. Note
which of those two the Lean model captures, and which it doesn't. This is the sharpest lesson
in the phase: `fail integerOverflow` models *debug* semantics, so the extracted Lean is
silent about the release-mode behaviour that's arguably worse.

**Reachability.** `sign` is private, so ask the question a maintainer would: is `u64::MAX`
actually *reachable* from the public API? Trace `signed_decode_with_offset` →
`decode_with_offset` and decide whether attacker-controlled bytes can produce that value.

Worth doing because it's the difference between "Lean proved this function can panic" and
"this crate has a bug." A proof about `sign` in isolation says nothing about whether any
caller can get there, and that gap is where most of the work lives when you point this
toolchain at code you care about.

**Structural.** Could you have proven the negation without `unfold`? What does that tell you
about how much of the work `rfl` is doing?

**Done when:** Charon+Aeneas runs reproducibly from a clean checkout, `lake build` is clean
apart from Aeneas' own upstream `sorry` warnings, your negation proof compiles, and you can
state in one sentence why the negation proof is evidence of a bug while the failed positive
proof was not.
