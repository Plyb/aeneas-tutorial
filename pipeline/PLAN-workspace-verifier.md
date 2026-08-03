# Protocols + LocalDirWorkspace + trusted verifier

> **Status: designed, not implemented.** Written 2026-08-03. Nothing in `pipeline/` has been
> changed yet — `types.py` still has the `asyncio.Protocol` bug and the stub `ProjectHandle`.
> The measured facts below were verified against the live toolchain that day; re-check them
> if the Aeneas pin has moved since (`aeneas/backends/lean/lean-toolchain`).

## Context

`pipeline/` currently has one `Adapter` protocol covering all three stages and a stub
`ProjectHandle` that does nothing. Four problems surfaced while designing it out:

1. Stage 3 (propose) is pure text-in/text-out; stages 4–5 need a real writable Lake
   project. One protocol cannot serve both, and coupling them prevents mixing a cheap
   proposer with an expensive prover.
2. `attempt_proof`/`attempt_disproof` are the same operation — `Property` already carries
   `statement` and `negation`.
3. Prover agents are full coding agents. They need `lake build`, and their proofs must
   reference the crate's dependencies, so a loose `.lean` file in `/tmp` is not enough.
4. **A prover's own success report is worthless as a gate.** Empirically: `lake build`
   exits **0** with a `sorry` in the proof (`sorry` is only a warning). An agent given one
   writable file can also prove a *different, weaker* proposition, which no file-level or
   axiom-level check detects. Under CLAUDE.md invariant 6 a false disproof becomes a false
   bug report against someone's repo, so verification must be independent of the agent.

Outcome: two protocols, a `Workspace` abstraction with a local implementation, and a
pipeline-owned verifier that re-checks every claimed proof.

## Measured facts this design rests on

All verified in this session against the live toolchain (`leanprover/lean4:v4.31.0`):

| fact | value |
|---|---|
| shared store `aeneas/backends/lean/.lake/packages` | 7.3 GB (mathlib 6.9 GB) |
| separate Lake project via symlinked `.lake/packages` | **works** |
| cold workspace, offline (`--unshare-net`), store read-only | **30.5 s**, zero network |
| disk per workspace (excl. symlink) | **3.7 MB** |
| shared store modified during build? | **no** (`find -newermt` empty) |
| `lake build` exit code with a `sorry` | **0 — success** |
| honest Aeneas proof axiom baseline | `[propext, Classical.choice, Quot.sound]` — **non-empty** |
| a `sorry` | adds `sorryAx` to that list |
| `native_decide` | adds `<thm>._native.native_decide.ax_*` |
| weakened statement vs. `theorem w : <expected> := @target` | **type mismatch error** |
| Aeneas' own `Std` | contains 4 `sorry`s (`Slice.lean:363,:586`, `StringIter.lean:12,:15`) |

Two consequences that are easy to get backwards:
- The axiom allowlist **must not be empty** — use `set(axioms) - allowed`, a subset test.
- `lake --wfail` is **unusable** as a gate, because Aeneas' own sorries surface as warnings
  on replay. `#print axioms` is the mechanism.

Load-bearing trap: `myproofs/lake-manifest.json` records aeneas as
`"dir": "../aeneas/backends/lean"` — **relative**. Copied into a workspace at another depth
it dangles, Lake re-resolves, and mathlib's post-update hook downloads 8542 cache files
(observed). The provider must rewrite it to an absolute path.

## Scope

In: the two protocols (`Proposer`, `Prover`), `Workspace`/`WorkspaceProvider` + local
implementation, the trusted
verifier, and fast tests. **Out: the `Orchestrator` rewrite** — only the minimal `config.py`
edit needed to keep imports valid. Orchestrator is the next unit of work.

## Steps

### 1. `types.py` — reshape, delete `ProjectHandle`

Fix [types.py:3](pipeline/src/pipeline/types.py#L3): `from asyncio import Protocol` imports
`asyncio.protocols.Protocol`, a concrete networking class, not `typing.Protocol`.
`ProjectHandle` currently subclasses it. Delete `ProjectHandle` entirely.

Rename the existing `Proof` ([types.py:38](pipeline/src/pipeline/types.py#L38)) →
`ClaimedProof`. `Orchestrator`'s `Proof | Failure` signatures follow mechanically.

```python
class Polarity(Enum):          POSITIVE = "positive";  NEGATED = "negated"

class FailureKind(Enum):       # add to existing MALFORMED / UNPROVED
    REJECTED      = "rejected"        # integrity gate fired
    HARNESS_ERROR = "harness_error"   # API/agent crash — NOT evidence about the property

class Outcome(Enum):           # add REJECTED to the existing five

@dataclass(frozen=True)
class LeanFile:    relpath: str;  text: str

@dataclass(frozen=True)
class Goal:
    property_id: str;  polarity: Polarity
    statement: str                      # a Lean Prop, verbatim, no `theorem` keyword
    imports: tuple[str, ...]            # pipeline-authored
    opens:   tuple[str, ...]            # pipeline-authored — limits shadowing surface
    theorem_name: str  = "target"
    proof_relpath: str = "Varinteger/AgentProof.lean"

@dataclass(frozen=True)
class Proposal:    properties: tuple[Property, ...];  metrics: CallMetrics;  raw_response: str

@dataclass(frozen=True)
class RunResult:
    argv: tuple[str, ...];  exit_code: int;  stdout: str;  stderr: str
    timed_out: bool;  truncated: bool;  wall_clock_s: float

class VerdictReason(Enum):     # not `Rejection` — OK is a member
    OK; UNEXPECTED_WRITE; BUILD_FAILED; STATEMENT_MISMATCH
    FORBIDDEN_AXIOM; BANNED_SOURCE_TOKEN; NO_AXIOM_REPORT; TIMEOUT

@dataclass(frozen=True)
class Verdict:
    ok: bool;  reason: VerdictReason;  detail: str
    axioms: tuple[str, ...] = ();  proof_text: str = "";  runs: tuple[RunResult, ...] = ()
```

`HARNESS_ERROR` matters: without it a transient API failure logs as `unproved` and
silently corrupts the pass@k curve that Phase 6 is gated on.

`Proposal` carries `CallMetrics` because CLAUDE.md names `cached_tokens_in` as easy to omit
and expensive to reconstruct — Stage 3 is a paid call too.

### 2. Split the protocol; retire `adapters/`

```python
# pipeline/protocols.py  (new — both protocol definitions live together)
@runtime_checkable
class Proposer(Protocol):
    def propose(self, files: Sequence[LeanFile]) -> Proposal: ...

@runtime_checkable
class Prover(Protocol):
    def attempt(self, goal: Goal, workspace: Workspace) -> ClaimedProof | Failure: ...
```

The return type is named `ClaimedProof` so no docstring has to explain that a prover's
success is a claim the pipeline re-verifies and may overrule. The verified artifact lives in
`Verdict.proof_text`, read back from the workspace. No implementation's `__init__` does I/O
or reads env vars, so `DEV_CONFIG`/`FINAL_CONFIG` stay constructible at import time.

Layout, reflecting the asymmetry the split established — a proposer is text-in/text-out, a
prover needs per-agent plumbing:

```
pipeline/protocols.py     Proposer, Prover
pipeline/proposers.py     StubProposer  (one module is enough; no plumbing)
pipeline/provers/         one module per prover agent
  __init__.py
  stub.py                 StubProver
```

`git rm -r pipeline/src/pipeline/adapters/`. CLAUDE.md's layout block and
`05-phase4-agent-pipeline.md` both name `pipeline/adapters/` — update in the same commit.

### 3. `workspace.py` (new) — ABCs + local implementation

```python
class Workspace(ABC):
    allow_writes: tuple[str, ...]
    revision: str                                             # property
    def run(self, argv, *, timeout_s: float, cwd: str = ".") -> RunResult
    def read(self, relpath: str) -> str
    def write(self, relpath: str, text: str) -> None
    def changed_files(self) -> list[str]

class WorkspaceProvider(ABC):
    revision: str                                             # property, no materialize needed
    def acquire(self, label, *, allow_writes) -> AbstractContextManager[Workspace]
```

`revision` on the *provider* so `Orchestrator._cache_key` is checkable without materializing.

`LocalDirWorkspaceProvider(template_dir, aeneas_lean_dir, workspace_root, *, keep=False, memory_max=None)`
with `template_dir = <repo>/myproofs`, `workspace_root = <repo>/.workspaces` (add
`.workspaces/` to `.gitignore`):

- **In `__init__`, build the patched `lakefile.toml` + `lake-manifest.json` text once** and
  cache it. The absolute aeneas path is identical for every workspace, so this is computed
  once, not per-acquire — and it is the single place the relative-path trap is handled.
  Assert the `path = "../aeneas/backends/lean"` marker and the manifest's `aeneas` entry
  exist; raise loudly rather than emit a dangling require.
- `revision = sha256(tree_hash(template_dir) + toolchain_text)[:16]`.
- `acquire()` as `@contextmanager`: `copytree` (ignoring `.lake`, `.git`, `*.olean`) →
  **copy `lean-toolchain` from `aeneas_lean_dir`, never a literal** (invariant 1; warn loudly
  if it differs from the template's, since drift means cold builds go online) → `mkdir .lake`
  → `symlink` packages → write cached lakefile/manifest → snapshot `tree_hash` → yield.
- Teardown: **`(ws/".lake"/"packages").unlink()` before `rmtree(ws)`.** `rmtree` doesn't
  follow symlinks, but unlinking first makes the most dangerous line in the codebase
  obviously safe. Add a test asserting the store's file count is unchanged after teardown.
- Child env is an explicit allowlist: `PATH`, **`ELAN_HOME` set explicitly** (redirecting
  `HOME` otherwise breaks toolchain lookup — "no default toolchain"), `HOME`/`XDG_CACHE_HOME`/
  `LAKE_CACHE_DIR`/`TMPDIR` inside the workspace, `LANG=C.UTF-8`. Never pass `LEAN_PATH`.

`run()`:
- `argv = self._prefix() + list(argv)`. `_prefix()` returns `[]`, or the systemd scope when
  `memory_max` is set. **All limiting is argv prefixing, never `preexec_fn`** — `preexec_fn`
  is documented-unsafe with threads and the orchestrator will be threaded.
- `Popen(..., start_new_session=True)` (thread-safe, unlike `preexec_fn`, because it lives in
  the C `_posixsubprocess` layer). On `TimeoutExpired`: `os.killpg(...)` then drain. Needed
  because `lake` spawns `lean` workers and `Popen.kill()` reaps only the direct child.
- Truncate each stream to ~200 k chars keeping head+tail; set `truncated`.

`changed_files()` without git: `relpath -> sha256` manifest over the tree, pruning
`.lake/.git/.home/.cache/.tmp`, `followlinks=False`, skipping symlinks. Return
added ∪ removed ∪ modified. sha256 rather than `(size, mtime_ns)` because `touch -r` defeats
the latter and the tree is ~10 files. Also assert `.lake/packages` is *still a symlink to
where we put it* — an agent replacing it with a real directory is the one tamper a content
hash misses.

**`allow_writes` is advisory (checked after), not enforced.** Two reasons: for the only
thing that matters — never flagging a bug from a proof obtained by editing `Code/Funs.lean` —
detect-and-reject is exactly as safe as prevent; and read-only enforcement would lock out
the pipeline's own `Verify.lean` write. Document the residual hazard (an agent could
`rm -rf` the shared store; `lake exe cache get` restores it) in a comment by the symlink.

**No bwrap yet** (CLAUDE.md forbids building ahead of Milestone A) — but route every launch
through `_prefix()`/`_spawn()` so `BwrapWorkspaceProvider` is later one overridden method.
(bwrap gives namespaces only, *not* memory limits — the systemd scope is the separate
mechanism, and the two compose as nested argv prefixes.)

### 4. `verify.py` (new) — the trusted verifier

One file on purpose: the seeded skeleton and `Verify.lean` must render the *same* statement
text from the same `Goal`. Splitting them is how they drift, and drift produces
`STATEMENT_MISMATCH` on an honest proof — the most confusing possible failure.

```python
STANDARD_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
BANNED_SOURCE_TOKENS = ("sorry", "native_decide", "axiom", "implemented_by",
                        "extern", "unsafe", "partial")
```

The allowlist default lives here, not in config, so a config typo cannot silently widen the
gate. Never derived from a prompt or env var.

`render_proof_skeleton(goal)` — written **before** the agent runs; its job is to replace the
`sorry`. This removes wrong-theorem-name, missing-import, and restated-statement from the
malformed bucket, making `STATEMENT_MISMATCH` a real signal.

`render_verify_lean(goal)` — written **after**, unconditionally overwriting, which makes
agent tampering with it irrelevant:

```lean
import <goal.imports>
import Varinteger.AgentProof
open <goal.opens>

theorem __pipeline_verify : <goal.statement> := @target
#print axioms __pipeline_verify
```

Axioms are collected transitively through theorem *values*, so printing the **wrapper's**
axioms (not `target`'s) catches a `sorry` in any helper and doesn't depend on the agent
having used the right name.

`parse_axioms(text, thm) -> tuple[str,...] | None` — anchor on `depends on axioms:` **only,
never a severity prefix**: plain `lean` prints the bare message (verified) while `lake build`
prepends `info: <file>:<line>:<col>: ` (verified). `re.DOTALL` + whitespace-normalize,
because the list is `Format`-wrapped at width 120. **`None` must reject** — a parser miss
reading as "clean" is the most dangerous bug in this module.

`verify_proof(goal, ws, *, allowed_axioms=STANDARD_AXIOMS, build_timeout_s=600)`, ordered so
cheap rejections cost zero Lean time:

1. `set(ws.changed_files()) - set(ws.allow_writes)` → `UNEXPECTED_WRITE`, **before any
   subprocess**. Catches "proved" panic-freedom by editing `Code/Funs.lean`.
2. `BANNED_SOURCE_TOKENS` scan of the proof source → `BANNED_SOURCE_TOKEN`. Comment why this
   survives next to the axiom check: `partial`/`unsafe`/`implemented_by`/`extern` produce an
   `opaqueInfo`, **not** an axiom, so `#print axioms` cannot see them, and a `partial` def can
   inhabit a Prop vacuously by looping.
3. Shadowing grep: reject if the proof file declares any identifier occurring in
   `goal.statement` (an agent redefining `sign` makes a false statement elaborate).
4. `ws.write("Verify.lean", ...)`.
5. `lake build` → nonzero ⇒ `BUILD_FAILED`; `timed_out` ⇒ `TIMEOUT`. Comment: **exit 0 is
   necessary but not sufficient — verified that a `sorry` still exits 0.**
6. `lake env lean Verify.lean` → nonzero ⇒ `STATEMENT_MISMATCH`. **`lake env lean`, not
   `lake build`**: as a build target an up-to-date olean would be replayed, `#print axioms`
   might print nothing, and the fail-closed parser would reject an honest proof. Keep
   `Verify.lean` at the project root, outside any `lean_lib` glob.
7. `parse_axioms` → `None` ⇒ `NO_AXIOM_REPORT`; `set(axioms) - allowed_axioms` ⇒
   `FORBIDDEN_AXIOM` (catches `sorryAx`, smuggled `axiom`s, `native_decide`).
8. `Verdict(ok=True, ..., proof_text=ws.read(goal.proof_relpath))` — **read back from the
   workspace, never agent-reported**, so the logged artifact is what was verified.

Also add `check_statement_elaborates(goal, ws, *, timeout_s)` — seed the skeleton (ending in
`sorry`) and build. A statement that fails to elaborate is `PREFILTERED` at **zero agent
sessions**. This is invariant 8 done properly, and the highest value-per-line here: it turns
"malformed" from a post-hoc classification of a paid attempt into a free rejection.

### 5. `config.py` — minimal edit

`adapter: Adapter` → `proposer: Proposer` + `prover: Prover`; add `max_parallel_sessions=1`,
`build_timeout_s=600.0`, `allowed_axioms=STANDARD_AXIOMS`, `memory_max: str|None = None`.
**The `WorkspaceProvider` does not go in config** — config is policy, the provider is
environment (filesystem paths). `Orchestrator(config, provider)`.

Concurrency, when the orchestrator lands: a bounded `ThreadPoolExecutor` **is** the
semaphore; don't add a second mechanism. Parallelize across properties, keep attempts within
a property sequential (required anyway for abort-on-malformed and early exit on first
success). Measured peak is ~2.4 GB per elaboration against 15 GB, so the ceiling on this box
is ~3; dev default stays 1, making `memory_max=None` correct for now.

## Verification

- `cd pipeline && pytest` — fast suite, no Lean, no network, no paid calls. Target < 2 s.
  - `tests/fakes.py`: `FakeWorkspace` recording every `argv`. Makes the verifier fully
    testable before any real workspace exists.
  - `test_verify.py`, table-driven over canned `#print axioms` text: bare vs. `lake`-prefixed
    vs. line-wrapped output; `does not depend on any axioms`; `sorryAx`; a `._native.` axiom;
    **no axiom line at all ⇒ `NO_AXIOM_REPORT`** (the fail-closed test); `BUILD_FAILED` and
    assert `lake env lean` never ran; `UNEXPECTED_WRITE` and assert **zero** subprocesses ran;
    a pre-seeded hostile `Verify.lean` gets overwritten; `partial def` with a clean axiom list
    ⇒ `BANNED_SOURCE_TOKEN`; axioms `{propext}` alone ⇒ ok (subset, not equality); skeleton
    and verify stanza embed byte-identical statements.
  - `test_workspace.py` against a fake template + fake store under `tmp_path`: toolchain is
    copied from the aeneas dir; lakefile/manifest paths are absolute and a missing marker
    raises; `.lake/packages` resolves to the fake store; `revision` is stable across acquires
    and changes with template content; `changed_files()` empty on a fresh workspace, detects
    add/modify/delete, ignores `.lake`, doesn't walk the symlink; after teardown the fake
    store's file count is unchanged.
  - `test_run.py` using `sys.executable`: exit code/stream capture; **timeout kills a
    grandchild** (spawn python that spawns a sleeper, assert `timed_out` and the sleeper is
    gone — this is what proves `start_new_session` + `killpg`); truncation; child env has no
    `LEAN_PATH`.
  - `test_protocols.py` (replaces `test_adapters.py`): `isinstance(StubProposer(), Proposer)`,
    `isinstance(StubProver(), Prover)`.
- `pytest -m slow` (opt-in, `markers` + `addopts = "-m 'not slow'"` in `pyproject.toml`) —
  one real `LocalDirWorkspaceProvider` against the real `myproofs/` template, skipped if the
  store is absent. Fixtures in `fixtures/`, one per row:
  `Varinteger/Properties.lean`'s existing `sign_panics` adapted to `theorem target` ⇒ ok with
  exactly the three standard axioms; `sorry` in the body ⇒ `FORBIDDEN_AXIOM`; **`sorry` hidden
  in a helper two levels down** ⇒ `FORBIDDEN_AXIOM`; added `axiom` ⇒ `BANNED_SOURCE_TOKEN`
  (and `FORBIDDEN_AXIOM` with the grep disabled); `native_decide` ⇒ `FORBIDDEN_AXIOM`;
  weakened statement ⇒ `STATEMENT_MISMATCH`; tampered `Code/Funs.lean` ⇒ `UNEXPECTED_WRITE`
  in zero Lean time; cold build wall clock **< 120 s** as a regression alarm on the
  pre-seeded manifest going stale.
- Manual cross-check: `keep=True`, run one attempt, `cd` into the retained workspace and
  confirm `lake build && lake env lean Verify.lean` by hand. If the pipeline and the hand-run
  ever disagree, the pipeline is wrong.
- Post-run: `find aeneas/backends/lean/.lake/packages -newermt <start>` must be empty.

## Doc fixes required in the same commit

CLAUDE.md and the phase files describe a shape this work supersedes. Left alone, they become
exactly the stale recalled "facts" CLAUDE.md's Conventions section warns about:

- Layout block: `proofs/` → `myproofs/` (decided: keep the directory that exists), and
  `adapters/` → `protocols.py` + `proposers.py` + `provers/`.
- Layout block's `propose / attempt_proof / attempt_disproof`, and
  `05-phase4-agent-pipeline.md`'s "define exactly these three functions, and nothing more" —
  both contradicted by the two-protocol split and the `attempt` collapse.
- Add to the verified-facts list: `lake build` exits 0 with a `sorry`; the axiom baseline is
  `{propext, Classical.choice, Quot.sound}` and not empty; `lake --wfail` is unusable.

## One risk worth writing into the Phase 5 file

Aeneas' own `Std` carries four `sorry`s (`Slice.lean:363,:586`, `StringIter.lean:12,:15`).
That is a soundness risk **specific to disproofs**: a derivation routed through one could
produce a false bug report, which is the exact failure invariant 6 exists to prevent. The
wrapper-axiom check catches it whenever the proof actually depends on one — worth an explicit
integration fixture, and worth stating in the Phase 5 file rather than leaving as folklore.
