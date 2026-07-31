# Phase 0 — Environment

Two nodes. `0a` (Lean) and `0b` (Rust/Charon/Aeneas) are independent *except* that `0b`'s
final verification step needs `0a`'s Mathlib cache. Do `0a` first.

Everything here is CPU-only. No GPU, no model, no budget spent.

**Governing rule:** never hardcode a Lean version. Aeneas is the source of truth; you copy
its `lean-toolchain` everywhere. See `08-toolchain-version-matrix.md` for why.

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

In a scratch project, get all three working:

1. `#eval 2 + 2`
2. `example : ∀ n : Nat, n + 0 = n := by omega`
3. `import Mathlib` that elaborates in **seconds**, not hours

If (3) is slow, your cache didn't land. Fix it now — every later phase compounds this.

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
./bin/charon --version                # or ./charon/bin/charon
```

Then prove the whole chain works before you depend on it:

```bash
make test
```

Do not discover a broken Aeneas build in Phase 3. If `make test` complains about missing
`.llbc` files, run `make setup-charon` first, or `REGEN_LLBC=1 make test-...`.

Finally run `scripts/check-env.sh` from this repo.

---

## Setting up a Lean project that consumes Aeneas output

You'll do this in Phase 3, but it belongs here as reference. Three steps, from Aeneas'
README:

```bash
lake new myproofs
cd myproofs
cp /path/to/aeneas/backends/lean/lean-toolchain .     # step 2: match versions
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

Then:

```bash
lake update
lake exe cache get      # again: Mathlib arrives transitively via Aeneas
lake build
```

**Understanding check.** A file containing `import Aeneas` elaborates. If it doesn't, your
`lean-toolchain` doesn't match Aeneas' — check both files before debugging anything else.
