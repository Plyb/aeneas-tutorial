# Phase 4 — Agent in the loop

**Prereq:** Milestone A. You need ground truth before you automate.

**How to read this file.** Sections `4a`–`4d` are work. Each one opens with a numbered
**Do** list and closes with a **Deliverable** line naming the artifact it produces. Anything
headed **Background** asks nothing of you — it exists so the choices inside 4a–4d are
informed ones, and you can read it once and never return. If an instruction isn't in a
**Do** list, it isn't an instruction.

This is the first phase that spends money. Half of 4a exists to make sure it spends slowly.

## What Phase 4 asks you to build

- [ ] `pipeline/adapters/` — the three-function interface, and one adapter behind it (4a)
- [ ] `pipeline/config.*` — dev and final configurations, switchable in one edit (4a)
- [ ] Orchestrator guards: token ceilings, kill switch, abort-on-malformed, cache,
      checkpoints (4a)
- [ ] The stage-3 prompt, iterated until it reliably emits `sign_never_panics` (4b)
- [ ] The mechanical pre-filters, running before any proof attempt (4b)
- [ ] Generated Lean committed to the repo (4a)
- [ ] **Milestone B:** end-to-end rediscovery from a bare repo URL, dev pass then final
      pass (4c)
- [ ] `logs/` — one JSON line per model call, with the three easily-omitted fields (4d)
- [ ] The cost table (4d) — this is what gates Phase 6

---

## Background — read once, then build

### Hosting: don't self-host, and don't rent GPUs

**Do not self-host Leanstral 1.5.** 119B total parameters (6B active, MoE) with a 256k
context; even quantized that's multiple 80GB-class GPUs, and renting them to run tutorials
is a poor trade.

**Phases 0–3 needed no GPU at all.** Charon, Aeneas, and Lean are local CPU work; the
heaviest cost was Mathlib compilation, which the cache eliminated. Your budget is untouched
through Milestone A.

From here on, use a **hosted API** rather than renting hardware. Two paths, made
interchangeable by 4a — this is the choice you make in 4a step 2:

- **Substitute a general code agent.** Most straightforward start, no new infrastructure, and
  it directly instruments the baseline question the report left open (see Phase 6).
- **Mistral's hosted Leanstral endpoint**, for fidelity to the original. It sits on Mistral's
  Labs tier, which carries a retirement policy, so check it's still live.

If you later want the real weights, serverless inference providers are much cheaper than raw
GPU rental for bursty workloads. Defer until you know your token volumes — and measure,
because the report burned **2.7M tokens on a single AVL proof** in §4.1.

### Why the adapter boundary sits where it does

Your swappability requirement is served by exploiting something the report emphasizes:
Leanstral is deliberately **not** a bespoke prover scaffold. It runs in an ordinary code-agent
harness — editing files, running shell commands, inspecting compiler feedback, using
language-server tools, compacting context. So the abstraction is:

> **`agent(repo, lean_project, task_prompt)` → file edits + shell invocations, looped against
> `lake build` output**

Any code agent satisfying that interface drops in. **Standardize the tool surface, not the
model.** The report names Lean LSP MCP as part of its environment, and MCP is spoken by
multiple harnesses — making that your agent-facing interface is what buys real swappability
instead of a pile of per-vendor adapters.

### Why there are two configurations

**pass@4 and 30 turns are the paper's *final* configuration, not its development
configuration.** Running them while you're still debugging prompts is the main way to waste
money in this project, because the funnel multiplies: 4 prove attempts + 4 disprove attempts
× 30 turns is **up to 8 agent sessions of 30 turns per property**, times several properties
per repo.

Worse, the spend concentrates on your *least* productive properties. One proved on attempt 1
costs a single session. One that's too strong or malformed burns all 8 and yields either
nothing or a false positive you then pay to triage. In the paper's own funnel — 47 flags, 11
genuine, 5 bugs — most of the proving budget went to properties that never became bugs.

That asymmetry is why the guards in 4a step 4 are worth building before the first paid run
rather than after the first surprising invoice.

---

## 4a — Build the adapter boundary and the orchestrator

**Do:**

1. **Define exactly these three functions, and nothing more.**

   ```
   propose_properties(lean_files)        -> [Property]
   attempt_proof(property, project)      -> Proof | Failure
   attempt_disproof(property, project)   -> Proof | Failure
   ```

   Keep orchestration — retry counts, turn limits, logging — *outside* the agent, so swapping
   models cannot change your funnel semantics. Attempt counts and turn limits come from the
   config in step 3, not from these signatures.

2. **Pick one backend and write one adapter behind that interface.** Start with a stubbed implementation,
   then work up to a general code agent; see the hosting background above. If you pick the Leanstral
   endpoint, record its retirement date in `08-toolchain-version-matrix.md` while you're
   there.

3. **Write the config file** with both configurations in it, so switching is one edit rather
   than a hunt through the code:

   | Setting | Dev (while iterating) | Final (Milestone B onward) |
   |---|---|---|
   | prove attempts | pass@1 | pass@4 |
   | disprove attempts | pass@1 | pass@4 |
   | turns per attempt | 10 | 30 |
   | reasoning effort | low / `none` | high |
   | model for stage 3 | small/cheap | as needed |
   | target | `varinteger` only | candidate set |

   Stage 3 is one short call that determines everything downstream, which is why it gets its
   own model setting — save high effort for proving. Leanstral exposes `none`/`high`
   explicitly for this.

4. **Implement these guards in the orchestrator**, not in prompts:

   - **abort-on-malformed** — if attempt 1 failed to *elaborate* rather than failed to
     *prove*, skip attempts 2–4. This needs your `Failure` type to distinguish the two;
     if it doesn't, fix that first.
   - **per-property token ceiling** — abort the property, log `exhausted`, move on.
   - **per-repo token ceiling** — don't let one pathological crate eat the run.
   - **global budget kill switch** — hard stop, with resumable state.
   - **content-hash cache** — key attempts on (property text, project revision) so re-runs
     during development don't re-pay.
   - **checkpoint after every repo** — so a kill-switch trip costs nothing already paid for.

5. **Commit the generated Lean.** Aeneas output is deterministic. Re-running Charon costs
   CPU; re-proving because you discarded the artifacts costs tokens.

**Deliverable:** `pipeline/adapters/` with one working adapter, `pipeline/config.*` holding
both configurations, and the six guards implemented. Nothing here requires a paid call to
test — exercise the guards with a stub adapter first.

---

## 4b — Reconstruct stage 3 (property generation)

The unpublished part of the report. Your advantage: you already know one correct output.

**Do:**

1. **Write the prompt.** It reads the Aeneas-generated `varinteger` Lean and emits candidate
   properties.
2. **Seed it with the panic-freedom template**, `∃ i, f x = ok i`. It is your highest-yield
   shape, because it's exactly what the `Result` monad makes expressible and exactly what
   caught the flagship bug. Don't let it be the only shape you accept.
3. **Ask for each property together with its negation.** Stage 5 needs both, and generating
   them together keeps them syntactically consistent.
4. **Implement the pre-filters**, and run them before any proof attempt:
   - reject properties referencing identifiers absent from `Types.lean` / `Funs.lean` —
     hallucinated names were one of the report's "malformed" failure classes;
   - reject trivially-true and trivially-false properties — both waste attempts and neither
     indicates a bug.

   These are free to run and each rejection prevents up to 8 sessions. Log them as
   `prefiltered` so 4d can price what they saved you.
5. **Iterate the prompt until `sign_never_panics` (or an equivalent) appears *reliably*** —
   not once. Run it several times before you believe it. Dev configuration throughout.

**Deliverable:** a prompt that produces a usable candidate set on `varinteger` across
repeated runs, plus the pre-filters running ahead of stage 4.

---

## 4c — Milestone B

**Do:** implement stages 4–6 — prove; on total failure, disprove; on disproof success, flag —
and run the whole thing on `varinteger` from a bare repo URL, no hand-holding. In two passes:

1. **Dev configuration** (pass@1, 10 turns, low effort). Get the plumbing right: properties
   generated, attempts dispatched, failures classified, flags emitted, artifacts logged. Most
   of your bugs are here, and they're orchestration bugs, not proving bugs.
2. **The paper's configuration** (pass@4, 30 turns, high effort). This is the run you
   instrument and cost out in 4d.

**Gate:** Milestone B is met when pass 2 succeeds *and* you have the logs 4d needs. If pass 2
works and pass 1 never did, be suspicious — you may be relying on retries to paper over a
property generator that mostly emits garbage.

**Deliverable:** an end-to-end run from a repo URL that flags the overflow, plus its logs.

---

## 4d — Cost estimation

Required, not optional analysis: this is the gate on Phase 6. Capture it during the
Milestone B run — the data is nearly free then and expensive to reconstruct afterward. You
cannot size a 20-repo run from a 1-repo intuition, and the figure you most want — cost per
distinct bug — is one the report never publishes.

**Do:**

1. **Emit one JSON line per model call**, minimum fields:

   ```json
   {
     "repo": "datrs/varinteger",
     "stage": "propose | prove | disprove",
     "property_id": "sign_never_panics",
     "attempt_index": 1,
     "turns_used": 7,
     "tokens_in": 41220,
     "tokens_out": 1830,
     "cached_tokens_in": 38000,
     "model": "...",
     "outcome": "proved | disproved | exhausted | malformed | prefiltered",
     "wall_clock_s": 94
   }
   ```

   Three of these do disproportionate work and are the ones you'll be tempted to skip:

   - **`attempt_index`** — which of the 4 attempts succeeded. Lets you retroactively price
     pass@1, pass@2, and pass@4 from a single pass@4 run, with no re-running. If every
     success came on attempt 1, you're paying 4× for nothing.
   - **`cached_tokens_in`** — long Lean contexts are highly repetitive across attempts.
     Without this you'll misattribute spend and over-forecast Phase 6.
   - **`outcome`** distinguishing `malformed` from `exhausted` — the difference between
     "stage 3 is bad" and "proving is hard." Opposite fixes.

2. **Produce this table** from those logs:

   | Figure | How |
   |---|---|
   | cost per repo | sum of all call costs for the repo |
   | cost per property | repo cost ÷ properties that reached a proof attempt |
   | cost per flag | repo cost ÷ flags emitted |
   | **cost per genuine bug** | repo cost ÷ hand-labelled genuine bugs |
   | waste ratio | spend on properties that produced no flag ÷ total spend |
   | prefilter savings | properties rejected pre-proof × mean cost of a full 8-session property |
   | pass@k curve | flags recovered at k=1, 2, 4, from `attempt_index` |
   | build compute | wall-clock CPU-hours for Charon + Aeneas + `lake build` |

   Keep inference cost and build cost in **separate columns**. They scale differently and buy
   differently — one is API spend, the other is a cheap many-core VM.

**Deliverable:** `logs/` with per-call JSON lines, and the table above filled in from them.

### Background — how the table feeds Phase 6

The naive projection over-forecasts, because cost is **not linear in candidate repos** — it's
linear in *successfully translated* repos. Rejected candidates cost only build CPU:

```
projected_inference = cost_per_translated_repo × (candidates × translation_success_rate)
projected_build     = cost_per_candidate_build × candidates
```

You don't know `translation_success_rate` yet, and the paper implies it's well under 1, since
57 repos were "successfully translated" out of an unstated larger set. Measuring it is a
zero-token Charon+Aeneas sweep over the candidate set — **that's Phase 6's first step, not
work for now.** See `07-phase6-scale-and-triage.md`.

---

## Understanding checks

**Primary.** The agent rediscovers the overflow end to end, from a repo URL.

**Variance.** Run it a second and third time. If it only works once, you have a variance
problem, not a pipeline — and pass@4 exists precisely because single runs are unreliable.
Record the per-stage success rate.

**Negative control — do this one.** Point the pipeline at a function you *know* is correct
(`halve` from your Phase 2 crate). It must produce **no flag**. A pipeline that flags
everything is worthless, and this is the cheapest way to catch a broken disproof stage — e.g.
one that "succeeds" by proving something vacuous.

**Cost — answer from your own logs, not from estimates.**

1. What fraction of your spend went to properties that produced no flag?
2. Would pass@2 have found the varinteger bug? Would pass@1?
3. What is your cost per distinct bug, and how many repos can you afford at that rate?
4. Which is larger for you — inference or build compute?

If (2) is "yes" for pass@1, run Phase 6 at pass@2 and spend the savings on more repos.
Breadth beats depth when your translation success rate is the binding constraint.
