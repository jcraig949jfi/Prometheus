# Prometheus Sprint 17 — Pre-Registered Experimental Contract ("Executable Knowledge Composition")

**Status:** PRE-REGISTERED PRIOR TO STAGE 0 EXECUTION (`$0.00` PAID LLM SPEND)  
**Branch:** `sprint17/executable-knowledge-composition` (branched off `sprint16/transition-causality @ aa34f69b9`)  
**Date:** 2026-12-02  
**External Review Logged:** `comp_sprint16_transitions/receipts/SPRINT16_FINAL_EXTERNAL_REVIEW_RETURN.md`  
**Frozen `rso/` & Prior Sprint Receipts (S1–S16):** Strictly untouched (`0` bytes modified).

---

## 1. Primary Research Question & Architectural Thesis

> **Can Prometheus acquire new verified knowledge and incorporate it into an existing cognitive architecture without destroying capabilities that have already been established?**

Sprint 16 demonstrated that Prometheus can extract genuine domain-blinded empirical signal (`REAL` `4/4` vs. `SHUFFLED` `0/4`, `NONE` `0/4`), yet failed to accumulate capability because composition was **reconstructive** (rewriting `select_var` from text descriptions introduced implementation regressions such as applying exploration noise before the zero-break freebie check).

Sprint 17 replaces reconstructive composition with **Executable Modular Composition**:
1. Previously verified baselines (`SCORE_AND_AGE_AB`) are frozen as immutable, content-addressed executable artifacts in an **Executable Knowledge Graph (EKG)**.
2. Residual discoveries (`C`) are expressed in a **restricted, statically typed verifier-owned expression DSL** (zero arbitrary `exec()` / `eval()`), compiled by the verifier, and attached strictly to authorized **residual intervention hooks** with protected baseline invariants.
3. Artifact promotion requires an **independently HMAC-authenticated receipt** issued by the verifier harness (`VerificationAuthority`); revoking any dependency (`A`) automatically **quarantines** all transitive dependent compositions (`A+B`, `A+B+C`).
4. Deterministic CPU discovery (**exact/exhaustive → symbolic/statistical → bounded evolutionary**) is the default first-line substrate before any paid LLM inference is authorized.

---

## 2. Pre-Registered Benchmark Suites & Zero-Leakage Protocol

Sprint 16 suites (`SAT_DEV`, `SAT_VAL`, `SAT_SEALED_ID`, `SAT_SEALED_OOD`) are frozen as historical regression suites only. Sprint 17 uses four fresh, disjoint, full-content-hashed Barthel zero-bias 3-SAT suites (`m/n = 4.26`, three balanced families: `barthel_uniform`, `barthel_community`, `barthel_hard_backbone`, strict binary witness verification, `0` clause-set overlap with Sprint 16):

| Split | Tasks (`N`) | Dimensions (`n_vars`) | Full-Content SHA-256 Manifest | Stage 0 Access Policy |
|---|---:|---|---|---|
| `S17_DEV` | `24` | `100, 115, 130` | `c0a8fe9593774332b20246c35717063eef5b4dddf41e7ee6cd733aa57dac79e7` | P2 counterfactual tracing & P3 training |
| `S17_VAL` | `30` | `100, 115, 130` | `2cb3af30f659ffdb69fdc65c97abcac14a8df4fd4c33e92ddb6eeb9ab4b26724` | P0/P1/P2/P3 calibration, ablation & selection |
| `S17_CONFIRM_ID` | `36` | `105, 120, 135` | `bed01f07d30528e65ea51f0e6f01a46469ebd855172dcc019febe93b515197f4` | **LOCKED (UNTOUCHED IN STAGE 0)** |
| `S17_CONFIRM_OOD` | `30` | `145, 160, 180` | `e0588c1a51f6b7bef7d38c6bbf3cff1328942a32e763394cac6e6abf636f1d4a` | **LOCKED (UNTOUCHED IN STAGE 0)** |

---

## 3. P0 — Integrity & Attribution Closure (`$0.00` Spend)

All nine external audit items are closed prior to any discovery run:
1. **Confound Separation (P5 Design):** Prior knowledge and residual observations are separated into a strict 2×2 factorial design (Arm A: neither; Arm B: prior knowledge only; Arm C: residual observations only; Arm D: both).
2. **Full Lineage Distribution Accounting:** Sprint 16 P4 results are re-tabulated as complete distributions (all 6 `CUMULATIVE` episodes including 4 abstentions + 1 buggy compile + 1 working compile vs. all 6 `MEMORYLESS` episodes + total cost/lineage), preserving `SPRINT16_RESULTS_AND_EXTERNAL_REVIEW_REPORT.md` untouched.
3. **Matched-Noise A/B Factorial Ablation:** `OFF_NAIVE`, `A (WALKSAT_SKC)`, `B (AGE_ONLY)`, and `A + B (SCORE_AND_AGE_AB)` are evaluated with **identical matched code and identical exploration noise** (`p in {0.25, 0.30, 0.35}`) on both `S16_VAL` (historical) and `S17_VAL` under paired seeds, isolating `B`'s exact causal contribution.
4. **Unified Transition Machinery:** A single `_UnifiedSATState` and `step_baseline_ab(...)` engine powers both deployed solver execution and P2 counterfactual rollouts (identical clause-weight schedule, stagnation counters, feature extractor, and RNG consumption).
5. **No Confounded Pooling:** Sprint 16 Gate 1 (`S16_P3A_BLINDED_SAT`, signedness clue) is quarantined from confirmatory statistics; only Gate 1B (`4/4` vs. `0/4`, Fisher exact `p = 0.02857`) is cited as primary P3A evidence.
6. **Predictive Gate Separation:** Any future `NONE` direct-synthesis comparison is reported strictly separately from predictive-gate arms (`REAL` vs. `SHUFFLED`).
7. **Verifier-Owned Restricted Typed Expression DSL:** All P1–P3 residual hooks compile strictly from a statically typed, bounded-depth (`<= 8`), bounded-node (`<= 40`) expression AST (`s17_expression_dsl.py`) with zero `exec()`/`eval()`.
8. **Authenticated Verification Receipts:** `VerificationAuthority` signs evaluation receipts with a harness-internal HMAC-SHA256 secret over `(artifact_id, implementation_digest, harness_seal_sha256, manifest_sha256, metrics, passed_criteria)`. Caller-supplied or tampered receipts are rejected.
9. **Fresh Disjoint Suites:** Verified `0` overlap between Sprint 17 and Sprint 16 suites.

---

## 4. P1 — Executable Knowledge Graph & Verifier-Owned Residual Hooks (`$0.00` Spend)

### 4.1 Immutable Baseline & Protected Invariants
`SCORE_AND_AGE_AB` (at matched optimal `p = 0.30` verified in P0) is frozen as an immutable executable artifact in the EKG. Two invariants are **structurally protected by the verifier** and cannot be violated by any residual hook:
- **Invariant I1 (Zero-Break Freebie Protection):** Whenever `>= 1` candidate literal in the selected unsatisfied clause has `break_cnt == 0`, the solver MUST choose from the `break_cnt == 0` subset. Exploration noise and uphill escape hooks CANNOT override `I1`.
- **Invariant I2 (Bounded Authorized Scope):** Each residual hook receives only its declared typed inputs, returns a strictly type-checked and range-clamped output, and fails closed to the baseline default on any invalid output (`NaN`, `inf`, runtime error).

### 4.2 Five Verifier-Owned Residual Hooks
| Hook Name | Authorized Firing Scope | Typed Output & Clamp | Baseline Default |
|---|---|---|---|
| `tie_break` | Strictly when `>= 2` candidates tie on `break_cnt` (zero-break or min-break) | Scalar `float` per tied candidate (argmax among tied only) | `flip_age` |
| `exploration_schedule` | Strictly on non-zero-break steps (`min_break >= 1`) | Exploration prob `p in [0.05, 0.75]` | `0.30` |
| `clause_weight` | Strictly on non-zero-break steps when checking clause-weight bump | Trigger `> 0` bumps unsat clause weights (capped `[1, 64]`, cooldown `>= 10`) | `stag_steps >= 200` |
| `restart_policy` | Checked every `64` steps (rate-limited `steps_since_restart >= 250`) | Trigger `> 0` performs clean state restart | `0.0` (never) |
| `multi_step_escape` | Strictly on non-zero-break exploration/stagnation (`min_break >= 1`, `stag_steps >= 15`) | Scalar `float` score over the 3 clause literals (replaces blind random noise when stagnating) | Uniform random |

### 4.3 Mandatory P1 Adversarial Gates (All Must Pass 100%)
1. `C` disabled reproduces `FROZEN_AB` trajectories **bit-for-bit** (exact flips, final assignment, step count).
2. Invalid `C` outputs (`NaN`, `inf`, wrong type, out-of-range, exception) are safely rejected/clamped.
3. `C` cannot bypass protected invariants (`I1`, `I2`, cooldowns, DSL syntax/variable bounds).
4. Revoking `A` automatically transitions all transitive dependents (`A+B`, `A+B+C`) to `QUARANTINED` and blocks execution/composition.
5. Forged, unsigned, mismatched-artifact, or incomplete evaluation receipts cannot promote artifacts.
6. Single-byte artifact, dependency, or store-file tampering raises `ValueError` on `load()` / `verify_graph_integrity()`.
7. All computational costs (`wall_sec`, `cpu_sec`, `flips_used`, `candidate_inspections`, `hook_calls`, `restarts`, `weight_bumps`) are accounted for, and modular hook overhead (`AB_NOOP_HOOK` vs. `FROZEN_AB`) is measured explicitly.

---

## 5. P2 — Residual Intervention Observatory (`$0.00` Spend)

Using the exact unified `SCORE_AND_AGE_AB` transition machinery on `S17_DEV` (training) and `S17_VAL` (held-out audit):
- Clone the exact `_UnifiedSATState` at genuine firing points for each of the 5 hooks.
- Apply matched alternative interventions vs. baseline action, and continue both cloned branches with **identical `SCORE_AND_AGE_AB` follow-up policy, identical random seed, and matched flip horizon**.
- Target: **incremental improvement over `A + B`** (`delta_min_unsat > 0` or `delta_solved > 0` or faster unsat reduction), NOT merely absolute move quality.
- Audit held-out predictability on `S17_VAL` via task-clustered bootstrap 95% CIs (AUC & within-group pairwise accuracy) vs. within-group shuffled controls.
- **Economic Gate:** Hooks whose held-out task-clustered 95% CI includes `0.50` (or whose measured incremental value cannot amortize execution cost) are explicitly flagged `HOLD_NO_SIGNAL` or `REDESIGN`.

---

## 6. P3 — Deterministic Residual Discovery & Stage 0 Decision Criteria (`$0.00` Spend)

### 6.1 Discovery Hierarchy (Strictly Offline, Verifier-Compiled DSL Only)
1. **Tier 1 (Exact / Exhaustive):** Single-feature, signed-feature, difference/ratio pairs, and threshold scans over each hook's typed schema.
2. **Tier 2 (Symbolic / Statistical):** Sparse L2 linear models (discretized to clean DSL), depth-2 symbolic decision trees (`if_then_else`), and greedy forward-stepwise sparse symbolic regression.
3. **Tier 3 (Bounded Evolutionary):** Deterministic seeded evolutionary expression search over valid bounded DSL ASTs with parsimony penalty.

### 6.2 Calibration & Matched Comparisons (`S17_DEV` & `S17_VAL` ONLY)
Evaluate across multiple wall-clock budgets (`0.03s`, `0.06s`, `0.12s`) AND fixed flip budget (`20,000` flips), `5` seeds per task on `S17_VAL` (`30 × 5 = 150` runs/config):
- `FROZEN_AB` (`SCORE_AND_AGE_AB`, `p = 0.30`)
- `AB_NOOP_HOOK` (modular architecture overhead control)
- `AB_PLUS_C` (discovered residual hook(s) composed via EKG)
- `AB_PLUS_C_REMOVED` (`C` removed via EKG — deterministic recovery check)
- `AB_WRONG_C` / `AB_SHUFFLED_C` (negative causal controls)
- Strong matched-code known SAT baselines: `WALKSAT_SKC_030`, `PROBSAT_CB23`, `PAWS_WEIGHTED_AB`

### 6.3 Pre-Registered Promotion & Stage 1 Authorization Criteria
- **Stage 0 Minimum Meaningful Effect (VAL Gate for Promoting `A+B+C` in EKG & Recommending Stage 1):**
  - **Paired PAR-2 relative improvement `>= 5.0%`** over the strongest frozen matched baseline (`SCORE_AND_AGE_AB` and `PROBSAT_CB23`) on `S17_VAL` across wall-clock budgets, with task-clustered bootstrap 95% CI on paired PAR-2 delta strictly excluding zero, AND non-inferior solve rate (`solve_rate_delta >= 0.0`).
  - `AB_PLUS_C` must strictly beat `AB_NOOP_HOOK`, `AB_PLUS_C_REMOVED`, and `AB_WRONG_C`.
- **Stage 1 Conditional Paid Budget (`$25.00` Proposed Cap — NOT AUTHORIZED UNTIL OPERATOR APPROVES):**
  - **P4 Heterogeneous Discovery (`$10` cap):** Conditional on P0–P3 passing and demonstrating exploitable modular residual headroom. Compares deterministic-only, evolutionary-only, LLM-only, and heterogeneous pipelines under matched budgets.
  - **P5 Cumulative 2×2 Factorial & Fresh Confirmation (`$15` cap):** Separates prior knowledge × residual observations across successive cycles $S_0 \to S_1 \to S_2 \to S_3$, confirmed on untouched `S17_CONFIRM_ID` and `S17_CONFIRM_OOD` with Holm–Bonferroni multiplicity correction across primary contrasts (`>= 5.0%` paired PAR-2 drop, 95% CI excluding zero, no solve-rate regression).
- **Zero-Spin Stopping Rule:** If no deterministic candidate beats frozen matched `A+B` / `PROBSAT_CB23` on `S17_VAL`, diagnose the exact bottleneck (representation, expressiveness, intervention scope, or Python hook overhead) and recommend **HOLD** or **REDESIGN** rather than authorizing paid LLM calls prematurely.
