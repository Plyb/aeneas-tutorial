# Phase 0 — Environment

Two nodes. `0a` (Lean) and `0b` (Rust/Charon/Aeneas) are independent *except* that `0b`'s
final verification step needs `0a`'s Mathlib cache. Do `0a` first.

Everything here is CPU-only. Budget disk, not money: expect **~8 GB** for the Aeneas Lean
build alone, most of it Mathlib.

**Governing rule:** never hardcode a Lean version. Aeneas is the source of truth; you copy
its `lean-toolchain` everywhere. See `06-version-pinning-and-drift.md` for why.

---

## 0a — Lean toolchain and Mathlib cache

### Install elan

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
# then restart your shell, or:
source "$HOME/.elan/env"
elan --version
```

`elan` is to Lean what `rustup` is to Rust: it installs compilers and switches between
them automatically based on a project's `lean-toolchain` file.

### Install the Lean VS Code extension

Marketplace ID `leanprover.lean4`, published by `leanprover` ("Lean 4").
Once installed, opening any folder containing a `lean-toolchain` file is enough for the
extension to detect and use the right compiler via elan automatically.

### Get the version Aeneas wants

```bash
git clone https://github.com/AeneasVerif/aeneas.git
cd aeneas
cat backends/lean/lean-toolchain      # e.g. leanprover/lean4:v4.31.0
```

Install exactly that:

```bash
elan toolchain install "$(cat backends/lean/lean-toolchain)"
```

### Build the Aeneas Lean library, with the cache

This is the step that punishes you for skipping the cache. Aeneas' `lakefile.lean` does
`require mathlib`, so a naive `lake build` compiles Mathlib from source (hours).

```bash
cd backends/lean
lake exe cache get      # downloads prebuilt Mathlib oleans — do NOT skip
lake build
```

If `lake exe cache get` errors, check that Aeneas pins Mathlib to a *tagged release*
(`cat lakefile.lean | grep -A2 mathlib`). Cache exists only for revisions Mathlib's CI
built. If Aeneas has moved to an untagged Mathlib commit, pin Aeneas to its last
release-tagged commit rather than compiling Mathlib yourself.

### Understanding check — 0a

**Why this check exists.** It verifies the three things every later phase leans on: that
elan actually resolved and installed the Lean version Aeneas wants, that the toolchain
works at all, and that the Mathlib cache mechanism — the thing that turns "hours" into
"seconds" — really lands on your machine. Get this wrong now and every `lake build` from
Phase 3 onward (anything depending on Aeneas pulls in Mathlib transitively) silently eats
CPU-hours instead of seconds, and you won't notice until you're deep in a step that's
supposed to be fast.

Scaffold a scratch project **somewhere outside the Aeneas clone** — a sibling directory,
not `aeneas/backends/lean` itself. That directory is Aeneas' own Lean project (it already
has its own `lakefile.lean`, `lean-toolchain`, and built `.lake` output); it's your source
of truth for the toolchain version, not a place to nest your own experiments. Then re-pin
the scratch project to *Aeneas'* toolchain rather than whatever Mathlib's own template
defaults to:

```bash
cd /path/to/your/workspace       # root directory where your tutorial files are
lake new scratch math-lax        # "math-lax" = bare mathlib dependency, no lint/CI scaffolding
cd scratch
cp /path/to/aeneas/backends/lean/lean-toolchain .    # copy in from the clone; overwrites the template's own pin
```

**Don't skip the copy — it isn't redundant.** `lake new NAME math-lax` picks whatever Lean
version Mathlib currently recommends, which will not generally match Aeneas' pin: as of
this writing the template picked `v4.32.2` while Aeneas pins `v4.31.0`. And overwriting the
toolchain file alone isn't sufficient — Mathlib tags its releases by the Lean version they
target, so the `rev` your scratch `lakefile.toml` picked (`v4.32.2`) now points at a Mathlib
release built for the *wrong* toolchain. Re-pin it to match:

```bash
# in lakefile.toml, under [[require]] name = "mathlib": change rev to match your
# lean-toolchain, e.g.
sed -i 's/rev = ".*"/rev = "v4.31.0"/' lakefile.toml
```

Then:

```bash
lake update mathlib     # re-resolves the mathlib manifest for your (Aeneas) toolchain
lake exe cache get      # downloads prebuilt oleans for that exact revision
lake build
```

(Mathlib's own `lakefile` runs a post-update hook that fetches the cache automatically —
if you see `Using cache ... Completed successfully` scroll past during `lake update`
itself, that already happened, and the explicit `lake exe cache get` is just a fast,
idempotent confirmation.)

`lake new` generated two files: `Scratch.lean` (just `import Scratch.Basic`) and
`Scratch/Basic.lean` (the actual module). Put everything below in `Scratch/Basic.lean`,
replacing whatever placeholder `lake new` left there — get all three working:

```lean
import Mathlib

#eval 2 + 2

example : ∀ n : Nat, n + 0 = n := by omega
```

1. `#eval 2 + 2` — confirms `lean`/`lake` run at all and elan resolved the right compiler.
2. `example : ∀ n : Nat, n + 0 = n := by omega` — confirms the toolchain works with no
   Mathlib involved (`omega` ships with core Lean).
3. `import Mathlib` at the top — confirms the cache actually landed.

**Typing `∀`:** it's a real Unicode character, not an ASCII keyword — Lean 4 has no
`forall` spelling the way Rocq does. The Lean VS Code extension gives you a LaTeX-style
input method for this: type `\forall` then space/Tab and it expands automatically. You'll
need this constantly (`\ex` → `∃`, `\not` → `¬`, `\to` → `→`, `\<`/`\>` → `⟨⟩`); see
`02-phase1-lean-for-rocq-users.md` for the full set the seven-tactic proof uses.

**Checking it worked:** run `lake build` from `scratch/`. `#eval` results print as an
`info:` line in the build output (e.g. `info: Scratch/Basic.lean:3:0: 4`); the `example`
line prints nothing if the proof succeeds and an `error:` if it doesn't. If you have the
Lean VS Code extension open on the project, you get this live instead — the result of
`#eval` appears in the **Lean Infoview** panel with your cursor on that line, and a failed
tactic shows a red squiggle immediately.

This should all take **seconds**, not hours. If `import Mathlib` alone is slow, your cache
didn't land — most likely because `rev` isn't a tagged Mathlib release (cache exists only
for revisions Mathlib's CI built; see "Build the Aeneas Lean library" above). Fix it now:
every later phase compounds this.

---

## 0b — Rust, Charon, Aeneas

### Install rustup

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
```

Charon's README warns explicitly: **uninstall any Homebrew/system `rust` or `cargo`
first** — they conflict with rustup.

### Do NOT install Charon separately

Aeneas pins an exact Charon commit in its `charon-pin` file and provides a target that
builds it for you. Installing Charon by hand is how you get version-mismatch errors.

```bash
cd /path/to/aeneas
make setup-charon
```

This clones Charon into `./charon` at the pinned commit and builds it, using rustup or nix
depending on what you have. Charon carries its own `rust-toolchain` (currently
`nightly-2026-06-01`, with `rustc-dev`, `llvm-tools-preview`, `rust-src`, `miri`) — rustup
will fetch that nightly automatically. **This is why Charon may fail on a crate that
`cargo build` compiles fine: different compiler.**

### Install OCaml and build Aeneas

Aeneas itself is OCaml. Follow [ocaml.org/docs/install.html](https://ocaml.org/docs/install.html)
to get OPAM, then:

```bash
opam switch create 5.3.0
eval "$(opam env)"
opam install calendar core_unix domainslib easy_logging menhir \
  ocamlformat.0.27.0 ocamlgraph odoc ppx_deriving ppx_deriving_yojson \
  progress unionFind visitors yojson zarith
cd /path/to/aeneas
make
```

The binary lands at `./bin/aeneas`.

### The Nix shortcut

If you already use Nix, most of the above collapses:

```bash
nix develop                                   # all deps available
nix run github:AeneasVerif/charon             # Charon at the right version
```

Given how many moving parts this phase has, Nix is worth considering even if you don't
normally use it.

### Understanding check — 0b

```bash
./bin/aeneas --help | head -20        # runs, and lists -backend
./charon/bin/charon version           # a subcommand, not a --version flag — clap disables
                                       # the auto flag because a `version` subcommand exists
                                       # (setup-charon clones+builds Charon here, not on PATH)
```

Then prove the whole chain works before you depend on it:

```bash
make test
```

This also builds `Aeneas.olean` and Mathlib inside `backends/lean`, which Phase 2 borrows to
elaborate files without a Lake project of your own. Do not discover a broken Aeneas build in
Phase 3. If `make test` complains about missing
`.llbc` files, run `make setup-charon` first, or `REGEN_LLBC=1 make test-...`.

Finally run `./check-env.sh` from this repo's root (pass your Aeneas path as `$1`, or set
`AENEAS_DIR`, if the clone isn't at `./aeneas`).
