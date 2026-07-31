# Phase 4 — Agent in the loop

**Prereq:** Milestone A. You need ground truth before you automate.

## 4a — Design the adapter boundary first

Your swappability requirement is served by exploiting something the report emphasizes:
Leanstral is deliberately **not** a bespoke prover scaffold. It runs in an ordinary
code-agent harness — editing files, running shell commands, inspecting compiler feedback,
using language-server tools, compacting context. So your abstraction is:

> **`agent(repo, lean_project, task_prompt)` → file edits + shell invocations, looped
> against `lake build` output**

Any code agent satisfying that interface drops in. **Standardize the tool surface, not the
model.** The report names Lean LSP MCP as part of its environment, and MCP is spoken by
multiple harnesses — making that your agent-facing interface is what buys real
swappability instead of a pile of per-vendor adapters.

Concretely, define these and nothing more:

```
propose_properties(lean_files)        -> [Property]
attempt_proof(property, project)      -> Proof | Failure     # pass@4, 30 turns
attempt_disproof(property, project)   -> Proof | Failure     # pass@4, 30 turns
```

Keep orchestration (retry counts, turn limits, logging) *outside* the agent. Then swapping
models can't change your funnel semantics.

## On compute — your situation specifically

**Do not self-host Leanstral 1.5 while learning.** 119B total parameters (6B active, MoE)
with a 256k context; even quantized that's multiple 80GB-class GPUs, and renting them to
run tutorials is a poor trade.

**Phases 0–3 need no GPU at all.** Charon, Aeneas, and Lean are local CPU work; the heaviest
cost is Mathlib compilation, which the cache eliminates. Your budget is untouched through
Milestone A.

From Phase 4 on, use a **hosted API** rather than renting hardware. Two paths, made
interchangeable by 4a:

- **Substitute a general code agent.** Most straightforward start, no new infrastructure,
  and it directly instruments the baseline question the report left open (see Phase 6).
- **Mistral's hosted Leanstral endpoint**, for fidelity to the original. Verify it's still
  live and note its retirement date — it sits on Mistral's Labs tier, which carries a
  retirement policy.

If you later want the real weights, serverless inference providers are much cheaper than
raw GPU rental for bursty workloads. Defer until you know your token volumes — and measure,
because the report burned **2.7M tokens on a single AVL proof** in §4.1.

## Iterate cheap, then scale up

**pass@4 and 30 turns are the paper's *final* configuration, not its development
configuration.** Running them while you're still debugging prompts is the main way to waste
money in this project, because the funnel multiplies: 4 prove attempts + 4 disprove attempts
× 30 turns is **up to 8 agent sessions of 30 turns per property**, times several properties
per repo.

Worse, the spend concentrates on your *least* productive properties. One proved on attempt 1
costs a single session. One that's too strong or malformed burns all 8 and yields either
nothing or a false positive you then pay to triage. In the paper's own funnel — 47 flags, 11
genuine, 5 bugs — most of the proving budget went to properties that never became bugs.

So run two configurations, and don't confuse them:

| Setting | Dev (while iterating) | Final (Milestone B onward) |
|---|---|---|
| prove attempts | pass@1 | pass@4 |
| disprove attempts | pass@1 | pass@4 |
| turns per attempt | 10 | 30 |
| reasoning effort | low / `none` | high |
| model for stage 3 | small/cheap | as needed |
| target | `varinteger` only | candidate set |

Put these in a config file, not scattered through the code, so switching is one edit.

Levers in rough order of value:

1. **Mechanical pre-filters are free.** Reject properties referencing identifiers absent
   from `Types.lean`/`Funs.lean`, and properties that are trivially true or trivially false.
   Each rejection prevents up to 8 sessions. Do this *before* any proof attempt.
2. **Iterate stage 3 on the cheap.** Property generation is one short call that determines
   everything downstream. Use a small model or low reasoning effort here and save high
   effort for proving — Leanstral exposes `none`/`high` explicitly for this.
3. **Abort early on malformed.** If attempt 1 fails because the property is ill-typed rather
   than hard, don't spend attempts 2–4. Distinguish "failed to elaborate" from "failed to
   prove" in your failure type.
4. **Commit the translated Lean.** Aeneas output is deterministic. Re-running Charon costs
   CPU; re-proving because you discarded the artifacts costs tokens.
5. **Cache by content hash.** Key proof attempts on (property text, project revision) so
   re-runs during development don't re-pay.

Scale to the final configuration only once the dev configuration reliably rediscovers the
varinteger bug. At that point you're measuring solve rates rather than debugging plumbing,
and pass@4 is what you're measuring.

## 4b — Reconstruct stage 3 (property generation)

The unpublished part. Your advantage: you already know one correct output.

Prompt the agent to read the Aeneas-generated `varinteger` Lean and emit candidate
properties. Check whether `sign_never_panics` (or an equivalent) appears. Iterate the prompt
until it does *reliably*, not once.

Design constraints worth building in from the start:

- **Ask for each property together with its negation.** Stage 5 needs both, and generating
  them together keeps them syntactically consistent.
- **Reject properties referencing identifiers not present in `Types.lean` / `Funs.lean`.**
  Hallucinated names were one of the report's "malformed" failure classes. This is a cheap
  mechanical filter — do it before spending proof attempts.
- **Panic-freedom (`∃ i, f x = ok i`) is your highest-yield template**, because it's exactly
  what the `Result` monad makes expressible and exactly what caught the flagship bug. Seed
  the prompt with it, but don't let it be the only shape.
- **Reject trivially-true and trivially-false properties** before proving. Both waste
  attempts and neither indicates a bug.

## 4c — Milestone B

Implement stages 4–6: prove; on total failure, disprove; on disproof success, flag. Run the
whole thing on `varinteger` from a bare repo URL, no hand-holding.

Do it in two passes:

1. **Dev configuration first** (pass@1, 10 turns, low effort). Get the plumbing right —
   properties generated, attempts dispatched, failures classified, flags emitted, artifacts
   logged. Most of your bugs are here, and they're orchestration bugs, not proving bugs.
2. **Then the paper's configuration** (pass@4, 30 turns, high effort) for the actual
   milestone run. This is the run you instrument and cost out.

Milestone B is met when pass 2 succeeds. But if pass 2 works and pass 1 never did, be
suspicious: you may be relying on retries to paper over a property generator that mostly
emits garbage.

## Understanding checks

**Primary.** The agent rediscovers the overflow end to end, from a repo URL.

**Variance.** Run it a second and third time. If it only works once, you have a variance
problem, not a pipeline — and pass@4 exists precisely because single runs are unreliable.
Record the per-stage success rate.

**Instrumentation.** Per-stage token spend is logged and you can produce the cost table
below. Don't defer this — the data is nearly free to capture during the milestone run and
expensive to reconstruct afterward.

**Negative control — do this one.** Point the pipeline at a function you *know* is correct
(`halve` from your Phase 2 crate). It must produce **no flag**. A pipeline that flags
everything is worthless, and this is the cheapest way to catch a broken disproof stage —
e.g. one that "succeeds" by proving something vacuous.

---

# Cost estimation — do this immediately after Milestone B

This is the gate on Phase 6. You cannot size a 20-repo run from a 1-repo intuition, and the
figure you most want — cost per distinct bug — is one the report never publishes.

## What to log, per call

Emit one JSON line per model call. Minimum fields:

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

Three fields do disproportionate work and are easy to omit:

- **`attempt_index`** — which of the 4 attempts succeeded. This lets you retroactively price
  pass@1, pass@2, and pass@4 from a single pass@4 run, with no re-running. If every success
  came on attempt 1, you're paying 4× for nothing.
- **`cached_tokens_in`** — long Lean contexts are highly repetitive across attempts. Without
  this you'll misattribute your spend and over-forecast Phase 6.
- **`outcome`** distinguishing `malformed` from `exhausted` — this is the difference between
  "stage 3 is bad" and "proving is hard," and they have opposite fixes.

## The table to produce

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

## Extrapolating to Phase 6

The naive estimate over-forecasts, because cost is **not linear in candidate repos** — it's
linear in *successfully translated* repos. Rejected candidates cost only build CPU:

```
projected_inference = cost_per_translated_repo × (candidates × translation_success_rate)
projected_build     = cost_per_candidate_build × candidates
```

You don't know `translation_success_rate` yet — the paper implies it's well under 1, since 57
repos were "successfully translated" out of an unstated larger set. So measure it first:
**run Charon+Aeneas over your whole candidate set with no proving at all.** That's pure build
compute, costs no tokens, and turns the dominant unknown in your forecast into a measured
number. Do this before spending anything on Phase 6 inference.

## Budget guards to implement now

Put these in the orchestrator, not in prompts:

- **per-property token ceiling** — abort the property, log `exhausted`, move on
- **per-repo token ceiling** — abort the repo, don't let one pathological crate eat the run
- **global budget kill switch** — hard stop with resumable state
- **abort-on-malformed** — skip remaining attempts when attempt 1 failed to elaborate
- **checkpoint after every repo** — so a kill switch trip costs nothing already paid for

## Understanding check

Answer these from your own logs, not from estimates:

1. What fraction of your spend went to properties that produced no flag?
2. Would pass@2 have found the varinteger bug? Would pass@1?
3. What is your cost per distinct bug, and how many repos can you afford at that rate?
4. Which is larger for you — inference or build compute?

If (2) is "yes" for pass@1, run Phase 6 at pass@2 and spend the savings on more repos.
Breadth beats depth when your translation success rate is the binding constraint.
