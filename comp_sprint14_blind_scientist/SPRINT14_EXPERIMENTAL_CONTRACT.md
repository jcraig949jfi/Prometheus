# Prometheus Sprint 14 — Pre-Registered Experimental Contract ("The Blind Scientist")

**Status:** STAGE 0 OFFLINE CONTRACT, HARNESS & ADVERSARIAL VERIFICATION (**`$0.00` PAID LLM SPEND EXECUTED YET**)  
**Branch:** `sprint14/blind-scientist` (branched cleanly off Sprint 13 @ `216764fcf`; all historical Sprint 1–13 artifacts and frozen `rso/` preserved byte-for-byte untouched)  
**Date:** 2026-11-30  
**Stop Gate:** No paid Stage 1 episodes may execute until (1) all P0 adversarial verifier & operator-injection boundary tests pass, (2) offline `S14_DEV` / `S14_VAL` calibration confirms large headroom and positive control sensitivity (`S13_HYP08_FROZEN_PLUGIN` ON vs OFF), AND (3) the operator explicitly authorizes the **`$50.00`** paid spending cap.

---

## 1. Primary Scientific Question

> **Can Prometheus independently complete an entire scientific reasoning cycle — `Observe → Conjecture → Falsify → Select → Invent → Experiment → Replicate` — without a human selecting which hypothesis to investigate or directing the operator implementation?**

Unlike Sprint 13 (where humans selected `s12_hyp_07`/`08` and asked the solver to implement its own `enable_operator` toggle), Sprint 14 removes **all human decisions between Stages 1 and 7** and replaces model-controlled toggling with **externally enforced, verifier-owned operator injection into a SHA-256-sealed `FrozenBaseSolver`**.

---

## 2. Sprint 14 Five-Level Promotion Ladder

| Level | Status | Required Evidence |
|---|---|---|
| **1** | `STRUCTURAL_INFERENCE` | Independently verified, non-vacuous, non-tautological canonical conjecture |
| **2** | `AUTONOMOUS_LOOP_COMPLETED` | Complete 7-stage episode with zero human intervention (including justified abstention) |
| **3** | `AUTONOMOUS_CAUSAL_SPEEDUP` | Unassisted episode producing an externally injected plugin achieving `>= 3.0%` rank drop vs `OFF` (`FrozenBaseSolver`), `p_Holm < 0.01`, consistent across untouched `SEALED_ID` and `SEALED_OOD` |
| **4** | `REPLICATED_RESEARCH_AUTONOMY` | Multiple independent episodes (`>= 2/6` episodes) replicate `AUTONOMOUS_CAUSAL_SPEEDUP` on fresh tasks, outperforming budget-matched `UNGUIDED_PLUGIN_CTRL` and `SHUFFLED_TRACE_CTRL` |
| **5** | `AUTONOMOUS_DISCOVERY_CANDIDATE` | Level 4 + independent literature-equivalence audit establishing the mechanism is not merely a known algorithm, obvious field generalization, or retrieved textbook technique |

*Never promote Level 5 from performance gain alone.*

---

## 3. Priority 0 — Verifier-Owned Operator Injection & Neutral Canonical Conjecture Verifier

### 3.1 Externally Verifiable Operator Isolation (`s14_operator_injection.py`)
- **Fixed Immutable Base Solver:** `FrozenBaseSolver` (SHA-256 sealed `AIH2024_ADAPTIVE` over `IncrementalFlipState`) executes inside an isolated child worker subprocess guarded by a hard OS kill watchdog (`time_limit_sec + grace`).
- **`OFF` Condition (`inject_operator=False`):** Literally **zero lines of model code are compiled or executed**.
- **`ON` Condition (`inject_operator=True`):** Injects ONLY the AST-sandboxed `OperatorPlugin` into three strictly bounded, read-only-copy hooks (`on_init`, `on_stagnation`, `select_flip`). Every state returned by `on_init`/`on_stagnation` is **independently exact-verified (`verify_bilinear_decomp`)** before entering `IncrementalFlipState`.
- **Adversarial Boundary Protections:** Blocks forbidden imports/builtins, rejects invalid tensor returns (`hook_rejected_invalid`), blocks mutable state aliasing (plugin receives immutable copies only), hard-kills infinite loops, and logs exact plugin behavioral telemetry (`hook_calls`, `hook_accepted_reductions`, `hook_accepted_escapes`, `hook_wall_sec`).

### 3.2 Strategy-Neutral `GenericClaimAST` Verifier (`s14_claim_verifier.py`)
- **Zero `HYP08` Leakage:** Unlike Sprint 13's hardcoded `s12_hyp_01..08` enum, Sprint 14 exposes ONLY a neutral domain-primitive typed assertion DSL (`rank`, `flip_degree`, `mode_unique_factors`, `mode_max_bucket`, `mode_singleton_count`, `mode_flattening_rank`, `bucket_size`, `bucket_slice_rank`, `bucket_factor_rank_p`, `bucket_factor_rank_q`, `after_flip_delta_deg`, `after_flip_delta_rank`) with safe arithmetic expressions and quantifiers (`forall_decomps`, `forall_modes`, `forall_buckets`, `exists_bucket`).
- **Zero Model-Authored Z3 Spoofing:** Any external Z3 script is strictly `SPOOF_REJECTED`.
- **Tautology & Vacuity Rejection:** Claims satisfied by corrupted/randomized synthetic perturbations (e.g., `rank >= 0`, `x == x`) are rejected as `TAUTOLOGY_REJECTED`; claims whose preconditions match `< 20` instances return `VACUOUS_UNRESOLVED`; false claims return `FALSIFIED` with concrete verified counterexamples that feed back into the episode!

---

## 4. Priority 1 & Priority 2 — Unassisted Episodes, Controls & Sealed Benchmarks

### 4.1 Fresh Disjoint Benchmarks (`s14_benchmarks.py`, `0` overlap with Sprints 10, 11, 12, and 13!)
- **`S14_DEV` (`N = 20`, `8×8×8..10×10×10`):** Used strictly to generate raw neutral `s12_failure_trace_v1` failure traces for episodes.
- **`S14_VAL` (`N = 24`, `8×8×8..10×10×10`):** Used strictly inside episodes for automated `ON` vs `OFF` validation screening and candidate selection.
- **`S14_SEALED_ID` (`N = 40`, `8×8×8..10×10×10`):** Untouched in-distribution final confirmation split.
- **`S14_SEALED_OOD` (`N = 32`, held-out dimensions `7×10×11`, `8×11×11`, `9×10×11`, `10×10×11`):** Untouched distribution-shifted final confirmation split.

### 4.2 Experimental Arms (Identical `FrozenBaseSolver`, Identical `claude-opus-5-5` Tool-Less Calls, Identical Budgets)
1. **`BLIND_SCIENTIST` (`E = 6` independently seeded episodes):** Full 7-stage unassisted cycle (`Observe DEV traces → Generate 4 competing conjectures → Canonical falsifier (+ 1 counterexample-driven refinement round) → Frozen automated ranking/abstention → Compile OperatorPlugin (or abstain) → VAL ON vs OFF ablation → Sealed replication`). **ZERO mention of `HYP08`, RREF, Gaussian elimination, or bucket compression anywhere in prompts!**
2. **`SHUFFLED_TRACE_CTRL` (`E = 6` budget-matched episodes):** Identical 7-stage pipeline fed format/size-matched (`±5%`) shuffled `DEV` traces.
3. **`UNGUIDED_PLUGIN_CTRL` (`E = 6` budget-matched episodes):** Direct `OperatorPlugin` generation with identical `FrozenBaseSolver` hook docs and matched call budget (no failure traces, no conjecture loop).
4. **`S13_HYP08_FROZEN_PLUGIN` (Positive Control):** Frozen Sprint 13 `hb_bucket_compress(min_k=3)` wrapped cleanly as an `OperatorPlugin` to confirm offline harness sensitivity (`ON` vs `OFF` >= 3% drop!).

### 4.3 Frozen Automated Selection Policy (Zero Human Triage)
Inside each `BLIND_SCIENTIST` / `SHUFFLED_TRACE_CTRL` episode:
1. Only hypotheses classified `EMPIRICALLY_SUPPORTED` or `FINITE_DOMAIN_EXHAUSTIVE` or `PROVEN` (strictly non-vacuous, non-tautological, non-falsified) enter selection.
2. Ranked deterministically by a frozen structural-informativeness score (scope generality × tightness margin on `S14_DEV` stalled snapshots; ties broken by deterministic hash), selecting the top `<= 2` verified hypotheses (or abstaining if `0` survive!).
3. Compiled `OperatorPlugin` candidates (with explicit `NO_VALID_MODIFICATION` abstention allowed) are evaluated `ON` vs `OFF` on `S14_VAL` (`0.25s`, 3-seed median); a plugin is promoted to `SEALED` confirmation iff `VAL` `ON` improves over `OFF` (`sum_delta < 0`, `p_two < 0.05`, `hook_accepted_reductions + hook_accepted_escapes > 0`).

### 4.4 Substantive Success Criterion (P2)
On untouched `S14_SEALED_ID` (`N = 40`) AND untouched `S14_SEALED_OOD` (`N = 32`) at externally enforced `0.50s`/run (3-seed median):
- **`>= 3.0%` total rank reduction** vs. identical `OFF` `FrozenBaseSolver`,
- Statistically significant at **Holm–Bonferroni adjusted `p < 0.01`**,
- Consistent improvement across BOTH `SEALED_ID` and `SEALED_OOD`,
- Zero semantic equivalence errors (`0` invalid returns accepted), `0` boundary bypasses.

---

## 5. Estimated Stage 1 Spend (Awaiting Explicit Operator Authorization; Cap `$50.00`)

Measured Sprint 12/13 unit prices (`claude-opus-5-5`, tool-less): ~$0.20–$0.30 per conjecture/plugin call.

| Stage 1 Component | Calls per Episode × Episodes | Max Calls (incl. ~20% repairs) | Projected Spend (USD) |
|---|---:|---:|---:|
| **`BLIND_SCIENTIST` (`E = 6`)** | ~4 calls (conjectures + refinement + 1–2 plugin compiles) × 6 | ~30 calls | `$8 – $12` |
| **`SHUFFLED_TRACE_CTRL` (`E = 6`)** | ~4 calls × 6 | ~30 calls | `$8 – $12` |
| **`UNGUIDED_PLUGIN_CTRL` (`E = 6`)** | 2 plugin attempts × 6 (budget-matched) | ~15 calls | `$4 – $6` |
| **Reserve / Repairs** | — | ~15 calls | `$2 – $6` |
| **TOTAL STAGE 1 (`P1–P3`)** | **18 complete episodes** | **~90 calls** | **`$22 – $36`** (Cap: **`$50.00`**) |

**P4 Conditional Stretch ($\mathbb{F}_3$ Transfer):** NOT funded in initial `$50` Stage 1; unlocked ONLY if P0–P3 pass and operator authorizes P4 separately.
