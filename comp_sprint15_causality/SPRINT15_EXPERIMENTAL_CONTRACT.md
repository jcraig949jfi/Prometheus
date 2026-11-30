# Prometheus Sprint 15 — Pre-Registered Experimental Contract ("Trace Causality & Residual Discovery")

**Status:** STAGE 0 OFFLINE HARNESS, CALIBRATION & ADVERSARIAL VERIFICATION COMPLETE (**`$0.00` PAID LLM SPEND EXECUTED YET**)  
**Branch:** `sprint15/trace-causality` (branched cleanly off Sprint 14 @ `f3745ef3f`; `rso/` and Sprint 1–14 receipts preserved byte-for-byte untouched)  
**Date:** 2026-11-30  
**Stop Gate:** No paid Stage 1 LLM calls execute until the operator explicitly authorizes the budget cap (recommended staged authorization: **`$15.00` Track P4 Hidden-Mechanism Calibration + Transfer**, followed by **`$30.00` Track P3 6-Arm Factorial Screening**, or combined **`$45.00`** cap).

---

## 1. Revised Primary Scientific Question

> **Can Prometheus extract actionable causal knowledge from empirical failure observations that it could NOT obtain from its problem statement, pre-existing algebraic knowledge, DSL vocabulary, or unguided synthesis?**

Sprint 14 promoted **Level 3 (`AUTONOMOUS_CAUSAL_SPEEDUP`)** but held **Level 4** because `BLIND_SCIENTIST` (`4/6`) tied truly blinded `SHUFFLED_TRACE_CTRL` (`4/6`, `p = 1.000`), and `bucket_slice_rank` inside `GenericClaimAST` accounted for `12/12` (`100%`) of compile/abstain outcomes. Sprint 15 changes the question from *"can the pipeline build a good solver?"* to *"do real empirical observations actually contribute causal information?"*

---

## 2. Revised Five-Level Scientific Promotion Ladder

| Level | Status | Required Evidence (No Moving Goalposts) |
|---|---|---|
| **3** | `ENGINEERING_AUTONOMY` | **Already established (Sprint 14)** — retained subject to ongoing reproducibility checks. |
| **4A** | `CALIBRATED_CAUSAL_DISCOVERY_SYNTHETIC` | In **Track P4 (`HiddenWorld`)**, `HW_REAL` extracts a verifier-confirmed predictive rule (`balanced_acc` & 95% CI excluding null) AND achieves `>= 3.0%` (`p_Holm < 0.01`) speedup on unseen test tensors across independent episodes while `HW_SHUFFLED` and `HW_UNGUIDED` fail; **AND** removing the rule eliminates the gain while supplying the rule to `HW_UNGUIDED` closes the gap; **AND** replicates on an independent second hidden regime (`REGIME_B`). *Explicitly labeled synthetic calibration — NOT globally new mathematics.* |
| **4B** | `EVIDENCE_GROUNDED_RESEARCH_AUTONOMY` | In **Track P3 (`RREF_SATURATED_BASE`)**, `ARM_D (REAL × RAW_DSL)` outperforms `ARM_E (SHUFFLED × RAW_DSL)` and `ARM_F (NONE × RAW_DSL)` on **both** held-out predictive lift (95% CI excluding null) and downstream rank improvement on fresh untouched confirmation splits (`S15_SEALED_ID` & `S15_SEALED_OOD`). *(Screening batch is exploratory only; Level 4B requires an independent pre-registered confirmation run.)* |
| **5** | `AUTONOMOUS_DISCOVERY_CANDIDATE` | Level 4B + genuinely new actionable mechanism outside known literature + independent correctness checks + transfer to unfamiliar domain. |

*$\mathbb{F}_3$ transfer remains strictly ON HOLD until genuinely evidence-dependent improvement is independently confirmed.*

---

## 3. Stage 0 Offline Calibration & Verification Receipts (`$0.00` Spend)

All 5 Stage 0 adversarial & gate tests pass (`comp_sprint15_causality/tests/test_s15_stage0_adversarial.py`, `5/5 PASSED`), and all 174 Sprint 15 benchmark tasks (`comb_sha256 = 0e4ea638df3d6a34...`) have **0 overlap** with Sprints 10–14.

### 3.1 Priority 0 — Repaired Epistemic Verifier (`s15_epistemic_verifier.py`)
Separates **`UNIVERSAL_IDENTITY`**, **`EMPIRICAL_ASSOCIATION`**, and **`PROVEN_DOMAIN_CLAIM`**, replacing independent-random-integer falsifiability with physically admissible $\mathbb{F}_2$ decompositions and covariate-adjusted held-out predictive testing:

- **P0 Gate Receipt (`bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)`):**
  - `legacy_random_int_falsifiability_rate`: `0.6032` (how Sprint 14 was misled)
  - **`admissible_hold_rate`: `1.0000`** across `687` physically admissible decompositions (**`admissible_falsifiability_rate = 0.0000`**)
  - **`classification`: `UNIVERSAL_IDENTITY`**, `mathematically_valid = True`, **`passes_trace_discovery_gate = False`**!
- Also blocks model-authored Z3 spoofs (`SPOOF_REJECTED`), arithmetic tautologies (`TAUTOLOGY_REJECTED`), vacuous preconditions (`VACUOUS_UNRESOLVED`), and covariate-only rules (`COVARIATE_ONLY_REJECTED`).

### 3.2 Priority 1 — Multi-Budget Known-RREF Saturation Ablation (`s15_rref_saturation.py`)
Benchmarked on `S15_CALIB` (`N = 18`, `9×9×9..11×11×11`, `init_total = 1,619`, `witness_ub_total = 769`, `3`-seed median, `0` hard kills, `0` errors, `0` invalid returns):

| Solver / Ablated Variant | `0.10s` | `0.25s` | `0.50s` | `1.00s` | Gap Above Witness UB (`1.00s`) |
|---|---:|---:|---:|---:|---:|
| `OFF_BASE_S14` (Sprint 14 base, no RREF) | `1,427` | `1,385` | `1,362` | `1,341` | `+572` (`+74.38%`) |
| `S13_HYP08_MIN3` (Sprint 13, `min_k=3`) | `1,331` | `1,299` | `1,280` | `1,262` | `+493` (`+64.11%`) |
| `RREF_MIN2_INIT_ONLY` (`min_k=2`, init only) | `1,328` | `1,282` | `1,263` | `1,246` | `+477` (`+62.03%`) |
| `RREF_MIN2_STAG_ONLY` (`min_k=2`, stag only) | `1,324` | `1,283` | `1,260` | `1,248` | `+479` (`+62.29%`) |
| `RREF_MIN2_INIT_STAG` (`min_k=2`, init + stag) | `1,327` | `1,282` | `1,261` | `1,249` | `+480` (`+62.42%`) |
| `RREF_MIN2_FULL_JUMP` (`SliceRankCompression`) | `1,323` | `1,281` | `1,270` | `1,252` | `+483` (`+62.81%`) |
| **`FROZEN_RREF_SATURATED_BASE`** (SHA-256 sealed) | **`1,316`** | **`1,274`** | **`1,258`** | **`1,234`** | **`+465` (`+60.47%`)** |

- **`RREF_SATURATED_BASE_SHA256`:** `2c7456b4c6ba24f2114fa20d7dccf8b912d71ec6d984bbf0304e65a8f57f2e5c`
- **Key P1 Finding:** Almost all Sprint 14 improvement over Sprint 13 `HYP08` came from `min_k = 2` repeated 3-mode fixpoint compression in initialization (`RREF_MIN2_INIT_ONLY` matched or beat `FULL_JUMP` at `0.50s` and `1.00s`). `FROZEN_RREF_SATURATED_BASE` strictly beats every ablated variant at every budget while leaving **`+465` ranks (`+60.47%`) residual headroom** above witness UB -> **P1 Gate PASSED**.

### 3.3 Priority 2 — Honest Offline Signal Audit on `RREF_SATURATED_BASE` (`s15_trajectory_observatory.py`)
Collected `N_dev = 14,014` and `N_hold = 13,421` labeled `100`-flip trajectory states from `RREF_SATURATED_BASE` (`95.78%` stalled):
- Prevalence-calibrated **`TraceFreeBaseline`** (covariates `(na, nb, nc, rank, elapsed_pct)` only): **`balanced_acc = 0.6448`** on `HOLD`.
- Best single raw structural feature (`mean_wt_x10 >= 32`) shows a modest within-stratum correlation (`stratified_within_stratum_lift = +0.0340` real vs `+0.0122` stratified-shuffled), **but near-zero incremental balanced-accuracy lift over `TraceFreeBaseline` (`lift = -0.0056`, 95% CI `[-0.0145, +0.0027]`)**.
- **Critical Pre-Spend Insight:** Plain post-RREF random flip plateaus carry very weak single-feature state predictability! Therefore, we **strongly recommend executing Track P4 (Hidden-Mechanism Calibration) FIRST** to calibrate whether Prometheus can genuinely extract causal mechanisms when real trace signal *does* exist, before running Track P3's 6-arm screening batch on the low-SNR post-RREF frontier!

### 3.4 Priority 4 — Hidden-Mechanism Calibration Receipt (`s15_hidden_world.py`)
- **`HIDDEN_WORLD_SOLVER_SHA256`:** `098622ae0bafb7c84775d56a146db52e91028759df22ca94c03a17e1b2373fe8`
- **Withheld Verifier Rule (`REGIME_A`, plus independent transfer `REGIME_B`):** Strictly verifier-owned; zero leakage verified across all P4 prompts (`test_p3_p4_prompts_strictly_blinded_zero_arm_or_rule_leakage`).
- **Offline Predictive Gate Calibration (`N_hold = 800` unseen transitions):**
  - True rule on **REAL** held-out: **`balanced_acc = 1.000` (`CI = [1.000, 1.000]`, `lift = +0.500`) -> `EMPIRICAL_ASSOCIATION` (PASS)**
  - True rule on **SHUFFLED**: **`balanced_acc = 0.532` (`CI = [0.490, 0.568]`, `lift = +0.032, CI_lo = -0.010`) -> FAIL**
  - Wrong rule (`mode == 0`) on **REAL** held-out: **`balanced_acc = 0.339` -> FAIL**
- **Offline Causal Intervention Calibration on Unseen `S15_HW_TEST` (`N = 24`, `max_op_budget = 1600`, `3`-seed median, `0` invalid):**
  - **`OFF` (base solver):** `total_rank = 1,219`, `bounce_rate = 20.49%`, `steps_ok = 41,946`
  - **`ORACLE_PLUGIN`:** **`total_rank = 1,123` (`-96.0`, `+7.88%`, `p = 0.000004`, `21W / 2L / 1T`)**, `bounce_rate = 0.08%`, `steps_ok = 112,577` (**2.68× throughput**)
  - **`WRONG_RULE_CONTROL`:** **`total_rank = 1,224` (`+5.0`, `-0.41%`, `p = 0.769`, `8W / 9L / 7T`)**, `bounce_rate = 21.15%`

---

## 4. Pre-Registered Stage 1 Execution Plan & Budget Request

| Track | Design & Arms | Primary Contrast & Success Gate | Projected Spend | Proposed Cap |
|---|---|---|---:|---:|
| **Track P4 (Recommended First)** | `3` blinded arms (`HW_REAL`, `HW_SHUFFLED`, `HW_UNGUIDED`, `E = 6` each) + `3` Causal Explanation-Transfer episodes (`HW_UNGUIDED + discovered rule`) + `REGIME_B` replication (`E = 3` each) | `HW_REAL` beats `HW_SHUFFLED` & `HW_UNGUIDED` on predictive gate (`bacc >= 0.70`, `CI_lo > 0.55`) AND unseen `S15_HW_TEST` (`>= 3%`, `p_Holm < 0.01`), AND supplying the discovered rule to `HW_UNGUIDED` closes the gap | `$8 – $13` | **`$15.00`** |
| **Track P3 (Factorial Screening)** | `6` blinded arms (`A..F`: `{REAL, SHUFFLED, NONE} × {LEGACY_DSL, RAW_DSL}`, `E = 12` each = `72` episodes) on SHA-256-sealed `RREF_SATURATED_BASE` | Primary contrast **`ARM_D (REAL × RAW)` vs `ARM_E (SHUF × RAW)`** on held-out predictive gate + `S15_VAL` / `S15_SEALED_ID` / `S15_SEALED_OOD` (`0.50s`, `3`-seed median, Holm–Bonferroni). Exploratory screening only; NO automatic Level 4B promotion without fresh confirmation | `$18 – $26` | **`$30.00`** |

**Fresh Disjoint Benchmark Manifests (`174` tasks, `0` overlap with S10–S14):**
- `S15_CALIB` (`N=18`): `826c42fe02c06a76...` | `S15_DEV` (`N=20`): `3f5f25021ee60429...` | `S15_VAL` (`N=24`): `28067438caf64c7a...`
- `S15_SEALED_ID` (`N=36`): `2f0b75146cbd14e2...` | `S15_SEALED_OOD` (`N=24`): `7afa76cfbce2b49e...`
- `S15_HW_DEV` (`N=12`): `4f1bbfce1c841b51...` | `S15_HW_VAL` (`N=16`): `27f0803d8a4f19b3...` | `S15_HW_TEST` (`N=24`): `3fc93832583003e9...`
