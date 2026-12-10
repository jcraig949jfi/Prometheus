# PROMETHEUS SPRINT 28 — PRE-REGISTERED EXPERIMENTAL CONTRACT
## Coupled Cognitive Learning, Sustained Discovery Economics & Verified Synergy

- **Branch:** `sprint28/coupled-cognition`
- **Frozen Parent:** `sprint27/natural-discovery @ 6a20688fd0a011f73c0968959a36ae47b0a12b83`
- **Additional Paid LLM Budget:** `$0.0000` (runtime LLM inference & adjudication strictly prohibited)
- **Execution Mode:** Single-worker, independent exact mathematical verification, checkpointed (`<= 60 min` offline wall-clock)
- **Contract Status:** **FROZEN BEFORE P1–P6 EXECUTION**

---

## 1. Custody & P0 Additive Corrections Implemented

1. **Frozen Custody:** `0` bytes modified in `rso/` or `comp_sprint16..27`; all **`27` prior untouched confirmation reserves** (`21` S18–S24 + `S26_GOV_CONFIRM` + `5` S27 reserves) preserved 100% UNTOUCHED; `S27_META_CONFIRM` logged as consumed once and NEVER reopened.
2. **Exact Target-Semantic Adjudication (Fixes P0 Item 9 & `F1`):** Every benchmark instance carries an evaluator-only exact canonical target semantic signature (`target_semantic_sha256` & `target_vars_scrambled`, NEVER visible to learners). Discovered schemas are classified strictly into:
   - `EXACT_TARGET_DISCOVERY`: independently raw-CNF-entailed AND semantically equivalent to the planted target law on the planted target core;
   - `VALID_OFF_TARGET`: mathematically valid & raw-CNF-entailed law that is NOT the target law (e.g., irrelevant distractor `MAJ3` or trivial sub-block `AND3`/`EQUIV2`);
   - `CORRECT_ABSTENTION` (negative control with `found=False`);
   - `FALSE_POSITIVE` (negative control with `found=True`);
   - `FAILED_OR_BUDGET` (positive task with `found=False`).
3. **Accurate Learner Nomenclature (Fixes P0 Item 7):** The contextual policy is described accurately as a **ridge-based contextual strategy selector with a diagonal uncertainty proxy** (`var = sum(x_i^2 / A_ii)`).
4. **Matched Warmup & Separation of Raw vs Failure-Adjusted Costs (Fixes P0 Items 2–6):** All applicable competitors in P1 receive IDENTICAL warmup observations; raw `prim_ops`/`cpu_sec`/`wall_sec` and failure-adjusted `FA_ops`/`FA_wall` are always reported separately, alongside penalty sensitivity (`op_pen in {0, 30k, 60k, 120k}`, `wall_pen in {0.0, 0.005, 0.02, 0.05}`).

---

## 2. Pre-Registered Hypotheses (`S28-CC-01` – `S28-CC-06`)

- **S28-CC-01 — Sustained Natural Learning (P2):** On longer randomly ordered multi-family streams (`N = 256` tasks, checkpoints `0, 16, 32, 64, 128, 256`, `K = 16` independent lineages + disjoint probes, regime shifts, missing prereqs, distractors, negative controls, and an independently generated non-template family `CARD_EXACTLY1_4` / `THRESHOLD_2OF4`), cumulative structural knowledge achieves `>= 10%` acquisition-inclusive net reduction in verified discovery cost (`FA_ops` and/or `FA_wall`, `p_Holm < 0.05`) over primitive reset and frozen initial library.
- **S28-CC-02 — Metacognitive Attribution (P1):** Under matched warmup observations and family-level holdouts, contextual ridge strategy selection beats `FROZEN_DEFAULT`, `BEST_FIXED_MODE`, `SIMPLE_FEATURE_RULE`, `SHALLOW_DECISION_TREE`, `MATCHED_WARMUP_UCB1`, `FROZEN_PRETRAINED_CONTEXTUAL`, and `SHUFFLED_EXPERIENCE` (`p_Holm < 0.05`). If a simpler calibrated conventional selector (`BEST_FIXED_MODE`, `SIMPLE_FEATURE_RULE`, `SHALLOW_DECISION_TREE`, or `FROZEN_PRETRAINED_CONTEXTUAL`) matches or beats online contextual learning, classify honestly as `VERIFIED_CONVENTIONAL_BASELINE_ONLY`.
- **S28-CC-03 — Coupled Cognitive Learning (P3):** In a frozen `2×2` factorial (`A`: Know OFF / Pol OFF; `B`: Know ON / Pol OFF; `C`: Know OFF / Pol ON; `D`: Know ON / Pol ON) over identical paired task streams (`K = 16` independent lineages), coupled arm `D` improves verified discovery cost by `>= 10%` over the strongest single constituent `min(B, C)` (`p_Holm < 0.05`) with `0` correctness errors and `>=` exact target discovery rate.
- **S28-CC-04 — Superadditive Learning Interaction (P3):** Pre-registered interaction estimand (lower is better):
  $$I = C_B + C_C - C_A - C_D$$
  (plus log-cost sensitivity $I_{\log} = \log C_B + \log C_C - \log C_A - \log C_D$). Promotion to `VERIFIED_SUPERADDITIVE_INTERACTION` requires `D` beating `min(B, C)` by `>= 10%`, statistically supported `I > 0` (`p_Holm < 0.05`, 95% CI strictly `> 0`), causal reversible ablations, cross-lineage state-swap test, and independent confirmation on untouched `S28_COUPLED_CONFIRM`.
- **S28-CC-05 — Utility-Aligned Learning (P4):** Observable downstream utility (verified problem simplification / measured reuse / bounded counterfactual VOC, charging all evaluation costs) outperforms binary discovery reward and mathematical-richness reward on adversarial utility-alignment traps (`small useful schema`, `large irrelevant schema`, `off-target contradiction`, `cheap subproblem trap`, `dead-end immediate discovery`).
- **S28-CC-06 — Computational Realization (P5):** Profile-guided minimal native C kernel (`gcc`/`clang` `ctypes` DLL, differential-verified bit-for-bit against Python reference, plus fairly optimized conventional baseline!) converts established `prim_ops` savings into acquisition-inclusive wall-clock speedups, explicitly separating algorithmic gains, implementation gains, and combined gains.

---

## 3. Statistical Protocol, Confirmation Gates & Exclusively Permitted Verdicts

- **Statistical Units:** `K = 16` independent lineages (exact min two-sided sign-flip `p = 3.05e-5`) with strictly disjoint tasks and probes; `10,000`-permutation two-sided paired tests + 95% bootstrap CIs + Holm-Bonferroni (`alpha = 0.05`).
- **Fresh S28 Confirmation Manifests:** `S28_P1_META_CONFIRM`, `S28_P2_SUSTAINED_CONFIRM`, `S28_P3_COUPLED_CONFIRM` — opened AT MOST ONCE and ONLY if the corresponding DEV gate passes (`100%` untouched otherwise!).
- **Exclusively Permitted Verdicts:**
  `VERIFIED_CONVENTIONAL_BASELINE_ONLY`, `VERIFIED_SUSTAINED_NATURAL_LEARNING`, `VERIFIED_METACOGNITIVE_ACCELERATION`, `VERIFIED_COUPLED_LEARNING`, `VERIFIED_SUPERADDITIVE_INTERACTION`, `VERIFIED_ECONOMIC_AMORTIZATION`, `VERIFIED_NATIVE_REALIZATION`, `HELD`, `FALSIFIED`, `SATURATED`, `OVERHEAD_DOMINATED`, `INDETERMINATE`, `NOT_EXECUTED_GATE_FAILED`.

Recursive self-improvement is strictly prohibited from promotion.
