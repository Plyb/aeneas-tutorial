# Phase 4 — Make the toolchain available outside this directory

**Prereq:** Phase 3. You have a working chain; now stop reaching into the clone by absolute
path every time.

Up to here every command has been spelled `/path/to/aeneas/bin/aeneas …`. That's deliberate
— it keeps the phases honest about where things actually live. But it doesn't survive contact
with a second project. Three separate things need to become reusable, and they have nothing
to do with each other:

| What | Lives in the clone at | How it travels |
|---|---|---|
| The two executables | `bin/aeneas`, `charon/bin/charon` | symlinks on `PATH` |
| The Lean library | `backends/lean/` | a Lake `[[require]]` |
| The version pin | `backends/lean/lean-toolchain` | copied per project |

Do them in that order.

---

## 1. Put the binaries on `PATH`

`~/.local/bin` is already on `PATH` on most Linux setups (check with
`echo $PATH | tr ':' '\n' | grep local/bin`). Symlink, don't copy:

```bash
mkdir -p ~/.local/bin
ln -sf /path/to/aeneas/bin/aeneas          ~/.local/bin/aeneas
ln -sf /path/to/aeneas/charon/bin/charon   ~/.local/bin/charon
```

Now `charon cargo --preset=aeneas` and `aeneas -backend lean …` work from any crate
directory.

**Why symlinks and not copies.** `make` and `make setup-charon` rebuild these binaries in
place. A symlink picks up the new build automatically; a copy silently goes stale, and a
stale Aeneas against fresh Charon LLBC is a confusing failure. The binaries are also large
(~65 MB for `aeneas`, ~230 MB for `charon`) so you don't want two of each.

**Two things that are safe but look like they shouldn't be.** Both binaries resolve their
own siblings relative to their *real* path, not the symlink, so:

- `charon` finds `charon-driver` (a 480 MB file next to it) correctly through the symlink.
- Neither binary cares what your working directory is.

Verify:

```bash
cd /tmp && charon version && aeneas -version
```

You should get a Charon version number and an `aeneas <git-commit>` line. Note that Charon's
is a `version` *subcommand*, not a `--version` flag.

---

## 2. Name the clone once

Several things still need the clone itself: `check-env.sh`, the `lean-toolchain` copy, and
`lake env lean` for one-off elaboration. Put it in your shell profile
(`~/.bashrc`, `~/.zshrc`):

```bash
export AENEAS_DIR="$HOME/path/to/aeneas"
```

`check-env.sh` reads `AENEAS_DIR` already. It also buys you the Phase 2 one-off elaboration
trick from anywhere:

```bash
(cd "$AENEAS_DIR/backends/lean" && lake env lean /abs/path/to/Some.lean)
```

That works because the clone's own Lake project has Aeneas and Mathlib built. Keep the
subshell — `lake env` needs that directory as its cwd, and you don't want to end up there.

---

## 3. Know which Lean you get outside a project

This one bites quietly. Inside a Lake package, elan reads the package's `lean-toolchain` and
always wins. **Outside** one, it falls back to your elan default, which is `stable` unless
you changed it — and `stable` is usually *ahead* of Aeneas' pin:

```bash
elan show          # 'active toolchain' vs. what Aeneas pins
cat "$AENEAS_DIR/backends/lean/lean-toolchain"
```

At the time of writing those read `v4.32.2` (from default `stable`) and `v4.31.0`. So a bare
`lean somefile.lean` uses a different compiler than any of your projects, and its oleans are
incompatible with theirs.

Two ways to live with it, in order of preference:

1. **Always work inside a Lake package.** Then the pin is authoritative and this never comes
   up. This is why Phase 3 built the project *before* generating anything.
2. **Set the default to Aeneas' pin**, if you want ad-hoc `lean`/`lake` to match:
   ```bash
   elan default "$(cat "$AENEAS_DIR/backends/lean/lean-toolchain")"
   ```
   Harmless for Aeneas work; mildly annoying if you also do unrelated Lean work that wants
   current `stable`.

Don't hardcode the version in either command — read it out of the file, as above. That's the
same rule as everywhere else in this curriculum.

---

## 4. Depend on Aeneas by commit, not by path

Phase 3 let you write a local path require:

```toml
[[require]]
name = "aeneas"
path = "../aeneas/backends/lean"
```

That's fine for a scratch project inside this directory and wrong for anything you want to
keep. It breaks the moment the project moves, it can't be shared, and it silently tracks
whatever state your clone happens to be in. Pin the commit instead:

```toml
[[require]]
name = "aeneas"
git = "https://github.com/AeneasVerif/aeneas"
subDir = "backends/lean"
rev = "COMMIT_HASH_HERE"
```

Get the hash from your clone, so the project pins the Aeneas you actually tested against:

```bash
git -C "$AENEAS_DIR" rev-parse HEAD
```

**The pin has to be consistent with three other things**, and this is the part worth
internalizing:

```
Aeneas commit  ──pins──▶  Lean version (backends/lean/lean-toolchain)
                    └────▶  Mathlib rev (backends/lean/lakefile.lean, e.g. @ "v4.31.0")
Charon commit (aeneas/charon-pin)  ──pins──▶  rustc nightly
```

Change the Aeneas rev and both the Lean toolchain and the Mathlib release move with it. This
is why the rule is "copy Aeneas' `lean-toolchain`" rather than "pick a Lean version" —
Aeneas' commit is the single knob, and everything else is derived. See
`06-version-pinning-and-drift.md`.

### Scaffolding a new project

Putting it together — the whole recipe for a fresh Aeneas project anywhere on disk:

```bash
lake new myproject          # plain, NOT math-lax — see below
cd myproject
cp "$AENEAS_DIR/backends/lean/lean-toolchain" .       # overwrite the template's pin
git -C "$AENEAS_DIR" rev-parse HEAD                   # the rev for your [[require]]
# ...add the [[require]] block above to lakefile.toml...
lake update
lake exe cache get     # Mathlib arrives transitively via Aeneas — never skip this
lake build
```

Three things about that first line, all of which bite:

- **The copy in line 3 is not redundant.** `lake new` writes a `lean-toolchain` from your elan
  default, not from Aeneas. Fresh out of the template it said `v4.32.2` here while Aeneas
  pinned `v4.31.0`.
- **Use plain `lake new`, not `lake new … math-lax`.** The `math-lax` template adds its own
  direct Mathlib require at a `rev` it chose, and two Mathlib requires at different revs is
  precisely the conflict this phase exists to prevent. Aeneas is your Mathlib source now, so
  you want no direct Mathlib require at all. (Phase 0's scratch project used `math-lax`
  because it had no Aeneas dependency to inherit Mathlib from.)
- **Fix `defaultTargets`.** `lake new` points it at the generated *executable*
  (`root = "Main"`), so a bare `lake build` won't build the libraries you care about. Set it
  to your libs, as in Phase 3 step 5, and delete the `[[lean_exe]]` block if you aren't
  shipping a binary.

---

## 5. Budget disk, and prefer one project to many

Each Lake project that depends on Aeneas gets its **own** copy of Mathlib and friends. Real
numbers from the Phase 3 project:

```
7.3 GB   myproofs/
  6.9 GB   .lake/packages/mathlib
  167 MB   .lake/packages/batteries
  140 MB   .lake/packages/aesop
```

Plus ~7.6 GB already in `aeneas/backends/lean/.lake`. Lake has no shared package cache and
no environment variable to relocate one, so N projects cost roughly N × 7 GB. `lake exe cache
get` makes each copy fast to *obtain*, not cheap to *store*.

So the default advice is: **don't make a project per crate. Make one workbench project with
a library per crate.** Aeneas' `-subdir` / `-namespace` flags are built for exactly this —
each crate gets its own module tree and namespace inside one package:

```toml
name = "workbench"
defaultTargets = ["Varinteger", "OtherCrate"]

[[lean_lib]]
name = "Varinteger"

[[lean_lib]]
name = "OtherCrate"

[[require]]
name = "aeneas"
git = "https://github.com/AeneasVerif/aeneas"
subDir = "backends/lean"
rev = "..."
```

With one `lean_lib` per crate, translating a new crate into it is just:

```bash
cd /path/to/othercrate
charon cargo --preset=aeneas --start-from 'othercrate::some_entry_point'
aeneas -backend lean othercrate.llbc \
  -split-files -dest /path/to/workbench -subdir OtherCrate/Code -namespace OtherCrate
```

…plus a hand-written `OtherCrate.lean` root importing `OtherCrate.Code.Funs` and your
`OtherCrate.Properties`, exactly as in Phase 3 step 5.

Split out a separate project only when you need a *different* Aeneas rev — e.g. reproducing
something against an older pin. That's the one case where the disk cost buys you something.

---

## Understanding checks

**Check 1 — the stale-copy trap.** You copied `bin/aeneas` to `~/.local/bin` instead of
symlinking, then ran `git pull && make` in the clone. What's the first symptom, and why is it
confusing? (You're now running an old Aeneas against LLBC from a newer Charon — the failure
surfaces as a translation error about the input file, pointing at the crate rather than at
your `PATH`.)

**Check 2 — predict the failure.** You scaffold a project with `lake new proj math-lax`,
leave the template's Mathlib require in place, add the Aeneas require, and run `lake update`.
What goes wrong, and which of the two requires should you delete? Then reason about why
copying `lean-toolchain` alone wouldn't have saved you.

**Check 3 — do it for real.** Translate a *second* crate — your Phase 2 `my_crate` is fine —
into the Phase 3 project as a second `lean_lib`, without creating a new Lake project and
without any absolute paths to the Aeneas clone in any command. Then confirm `lake build`
builds both libraries.

**Check 4 — the pin chain.** Without looking, name the four files that determine which
compilers this toolchain uses, and which single change moves three of them at once.
(`aeneas/backends/lean/lean-toolchain`, `aeneas/backends/lean/lakefile.lean`,
`aeneas/charon-pin`, `aeneas/charon/rust-toolchain` — and bumping the Aeneas commit moves the
first three.)
