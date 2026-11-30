# Prometheus Sprint 15 — Results & External Review Report ("Trace Causality & Residual Discovery")

**Branch:** `sprint15/trace-causality` (branched cleanly off Sprint 14 @ `f3745ef3f`)  
**Date:** 2026-11-30  
**Authorized Cap:** `$45.00` USD (`$15.00` Track P4 + `$30.00` Track P3) | **Actual Total Spend:** **`$36.4844`** (**`$8.52` saved**, `18.9%` under cap)  
**$\mathbb{F}_3$ Transfer:** **HELD / NOT LAUNCHED** (pre-registered gate)  
**Frozen `rso/` & Prior Sprint Receipts:** `0` bytes modified (`135/135` unified tests passing; `19/19` deterministic manifests intact)

---

## 1. Executive Verdict & Revised Promotion Ladder Classification

| Promotion Level | Status | Sprint 15 Verdict | Exact Evidence & Disqualifiers |
|---|---|---|---|
| **Level 3** | `ENGINEERING_AUTONOMY` | **RETAINED** | Confirmed across all 135 tests and SHA-256-sealed `RREF_SATURATED_BASE` (`0` invalid returns, `0` hard kills, `0` errors). |
| **Level 4A** | `CALIBRATED_CAUSAL_DISCOVERY_SYNTHETIC` | **PROMOTED** | In **Track P4 (`HiddenWorld`)**, across two independent withheld 2-clause failure rules (`REGIME_A` + `REGIME_B`), **`HW_REAL` passed the held-out predictive gate `9/9 (100%)` vs. `HW_SHUFFLED` `0/9 (0%)` (Fisher exact `p = 0.000041`)**. On unseen `REGIME_B` (`S15_HW_TEST`, `N = 24`), `HW_REAL` recovered the **exact** withheld rule `overlap_wt >= 2 and keep_xor_wt % 2 == 1` **`3/3` (`bacc = 1.000`, `CI = [1.000, 1.000]`)**, eliminated bounces completely (**`0.0000` vs. `29.30%` `OFF` and `35.40%` `HW_UNGUIDED`**), and beat **every** `HW_UNGUIDED` episode (`1,102–1,115`, `+10.26%` vs. `1,135–1,167`, `+6.99%`). On `REGIME_A`, supplying `HW_REAL`'s discovered rule to `HW_UNGUIDED` collapsed its bounce rate **4.1×** (`28.96%` → `7.08%`), boosted productive throughput **3.6×** (`26,288` → `94,609`), and improved mean rank from `1,096.2` → **`1,074.0`** (new overall best **`1,060`, `+13.04%`, `p = 1.3e-5`**). *Explicitly classified as synthetic hidden-mechanism calibration — NOT globally new mathematics.* |
| **Level 4B** | `EVIDENCE_GROUNDED_RESEARCH_AUTONOMY` | **HELD / NOT PROMOTED (CALIBRATED NULL)** | In **Track P3 (`RREF_SATURATED_BASE`, `72` blinded episodes across 6 factorial arms `A..F`, `542` verified hypotheses)**, **`0/72` episodes** (`0/12` in every arm, including primary contrast **`ARM_D (REAL × RAW)` vs. `ARM_E (SHUF × RAW)`**) passed the P0/P2 held-out predictive gate over prevalence-calibrated `TraceFreeBaseline` (`bacc = 0.6448`), and `72/72` cleanly abstained. |
| **Level 5** | `AUTONOMOUS_DISCOVERY_CANDIDATE` | **NOT PROMOTED** | No genuinely new open-domain mathematical algorithm discovered beyond saturated RREF. |

**Pathway Recommendation (Explicitly Requested by Directive):**
- **PROMOTE** the calibrated observation-to-explanation-to-operator apparatus (**Level 4A**, validated by Track P4's `9/9 vs 0/9`, `p = 4.1e-5`, exact `1.000` `REGIME_B` recovery, and causal explanation-transfer test).
- **REDESIGN** Track P3's observability representation on post-RREF $\mathbb{F}_2$ tensors: do **not** spend further confirmation budget on static single-state snapshots of memoryless random flip plateaus (where P2 + P3 proved signal-to-noise above `(dims, rank, elapsed)` is near zero). Move to **transition-level / multi-step motif / non-Markovian failure observables** or domains with genuine unexplained empirical failure regimes.

> **Headline Scientific Contribution — A Calibrated Double Dissociation:**
> Together, Tracks P4 and P3 eliminate the classic ambiguity of a null result. Track P4 **calibrates the scientific instrument**, proving Prometheus *can* autonomously extract an unavailable 2-clause relational causal law from raw behavioral failures (`bacc = 1.000`, `9/9` vs `0/9`, `p = 4.1e-5`, causal transfer `4.1×` bounce collapse). Applying that **same calibrated instrument** to Track P3 (`RREF_SATURATED_BASE`) produces an honest **`0/72` abstention** — proving that once known RREF is exhausted and `UNIVERSAL_IDENTITY` bounds are blocked, static state snapshots of post-RREF random flip plateaus genuinely lack sufficient predictive signal to support trace-driven discovery.

---

## 2. Cryptographic Integrity, Verification & Spend Accounting

### 2.1 Immutable Seals & Disjoint Benchmarks (`174` Tasks, `0` Overlap With Sprints 10–14)
- **`RREF_SATURATED_BASE_SHA256`:** `2c7456b4c6ba24f2114fa20d7dccf8b912d71ec6d984bbf0304e65a8f57f2e5c`
- **`HIDDEN_WORLD_SOLVER_SHA256`:** `098622ae0bafb7c84775d56a146db52e91028759df22ca94c03a17e1b2373fe8`
- **Combined S15 Manifest (`scripts/verify_all_composition_sprints.py`):** `174` tasks, `sha256 = d2d3fafa776b4e54...` (`19/19` manifests deterministic, `135/135` tests passing, `0` bytes modified in `rso/`).
- **Zero-Leakage & Adversarial Gates (`test_s15_stage0_adversarial.py`):** `5/5 PASSED` (universal-identity gate rejection, external Z3 spoof block, covariate-only rejection, OS hard-kill watchdog, exactness corruption rejection, strict prompt blinding across all P3 `A..F` and P4 arms).

### 2.2 Complete Budget Accounting (`$45.00` Combined Cap)

| Execution Batch | Status | Episodes | Model | Spend (USD) | Cumulative (USD) |
|---|---|---:|---|---:|---:|
| Stage 0 (P0–P4 Harness, Multi-Budget P1 Ablation, P2 Audit, P4 Oracle, 5 Tests) | Valid Offline Calibration | — | Offline | `$0.0000` | `$0.0000` |
| **Track P4 Run 1** (`S15_P4_REGIME_A.json`) | **`INVALIDATED_BY_SAMPLE_IMBALANCE_AND_VAL_LEAK`** (Preserved intact) | `18` | `claude-opus-5-5` | `$5.8662` | `$5.8662` |
| **Track P4 Run 2** (`REGIME_A` clean + 3 causal transfer eps, `S15_P4_REGIME_A_RUN2.json`) | **VALID — PRIMARY P4 DATASET** | `18 + 3` | `claude-opus-5-5` | `$4.7946` | `$10.6608` |
| **Track P4 `REGIME_B`** (Independent second rule transfer, `S15_P4_REGIME_B.json`) | **VALID — INDEPENDENT REPLICATION** | `9` | `claude-opus-5-5` | `$2.4230` | **`$13.0837`** *(P4 cap `$15`)* |
| **Track P3 6-Arm Factorial** (`A..F`, `12` eps/arm, `S15_P3_FACTORIAL_72EP.json`) | **VALID — PRIMARY P3 SCREENING** | `72` | `claude-opus-5-5` | `$23.4007` | **`$36.4844`** *(Total cap `$45`)* |

---

## 3. Priority 0 & Priority 1 Receipts — Epistemic Hardening & Known-RREF Saturation

### 3.1 P0 Epistemic Verifier Gate (`s15_epistemic_verifier.py`)
Evaluating Sprint 14's dominant claim `bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)` on `687` physically admissible $\mathbb{F}_2$ decompositions yielded:
- `legacy_random_int_falsifiability_rate`: `0.6032` (how Sprint 14's random-int probe misclassified an identity as falsifiable)
- **`admissible_hold_rate`: `1.0000`** (`admissible_falsifiability_rate = 0.0000`)
- **`classification`: `UNIVERSAL_IDENTITY`**, `mathematically_valid = True`, **`passes_trace_discovery_gate = False`**.

### 3.2 P1 Multi-Budget RREF Saturation Ablation (`S15_CALIB`, `N = 18`, `init = 1,619`, `witness_ub = 769`)

| Variant | `0.10s` | `0.25s` | `0.50s` | `1.00s` | Residual Gap Above Witness UB (`1.00s`) |
|---|---:|---:|---:|---:|---:|
| `OFF_BASE_S14` (Sprint 14 base, no RREF) | `1,427` | `1,385` | `1,362` | `1,341` | `+572` (`+74.38%`) |
| `S13_HYP08_MIN3` (Sprint 13, `min_k = 3`) | `1,331` | `1,299` | `1,280` | `1,262` | `+493` (`+64.11%`) |
| **`RREF_MIN2_INIT_ONLY`** (`min_k = 2`, init only) | `1,328` | `1,282` | `1,263` | `1,246` | `+477` (`+62.03%`) |
| `RREF_MIN2_STAG_ONLY` (`min_k = 2`, stag only) | `1,324` | `1,283` | `1,260` | `1,248` | `+479` (`+62.29%`) |
| `RREF_MIN2_INIT_STAG` (`min_k = 2`, init + stag) | `1,327` | `1,282` | `1,261` | `1,249` | `+480` (`+62.42%`) |
| `RREF_MIN2_FULL_JUMP` (`SliceRankCompression`) | `1,323` | `1,281` | `1,270` | `1,252` | `+483` (`+62.81%`) |
| **`FROZEN_RREF_SATURATED_BASE`** | **`1,316`** | **`1,274`** | **`1,258`** | **`1,234`** | **`+465` (`+60.47%`)** |

*Key Finding:* Confirming the external reviewer's hypothesis, almost all of Sprint 14's gain over Sprint 13 `HYP08` was **front-loaded `min_k = 2` initialization compression** (`RREF_MIN2_INIT_ONLY` matched or beat `FULL_JUMP` at `0.50s` and `1.00s`). `FROZEN_RREF_SATURATED_BASE` strictly beats every ablated variant across all four time budgets while preserving **`+465` ranks (`+60.47%`)** of residual search difficulty.

---

## 4. Track P4 Results — Hidden-Mechanism Calibration & Causal Explanation Transfer

### 4.1 Methodological Self-Correction: Catching Two Run 1 Hygiene Bugs (`$5.87`, Preserved Intact)
Forensic inspection of Track P4 Run 1 (`S15_P4_REGIME_A.json`) caught two bugs before evaluation:
1. `dev_real[:90]` sliced the first 90 steps of a single canonical task, giving `HW_REAL` only `1/90` bounced rows vs. `14/90` in `HW_SHUFFLED`.
2. Scoring `HW_SHUFFLED`'s Round-1 guesses against `hold_real_all` leaked real-world oracle feedback into `HW_SHUFFLED`'s Round 2!

Both were fixed before Run 2 (`45/45` balanced samples drawn across all `DEV` tasks + isolated `hold_shuf` validation inside shuffled episodes + `min_bacc = 0.70, min_lift = 0.15`, while preserving offline `true_world_eval` auditing). Run 1 is preserved intact and excluded from inference.

### 4.2 Primary Results — `REGIME_A` (`6` eps/arm + `3` Causal Transfer) & `REGIME_B` (`3` eps/arm)

**Pooled Predictive Discovery Gate (`REGIME_A` + `REGIME_B`):**
- **`HW_REAL`: `9/9` (`100.0%`) passed held-out predictive gate on Round 1!**
- **`HW_SHUFFLED`: `0/9` (`0.0%`) passed — `9/9` cleanly abstained (`ABSTAINED_NO_PREDICTIVE_RULE`)!**
- **Exact Two-Sided Fisher Test:** **`p = 0.000041`** (`REGIME_A` alone: `6/6 vs 0/6`, `p = 0.00216`).

#### Table 4A — `REGIME_A` (`(new_fac_wt % 2 == 0) and (shared_wt >= 3)`) on Unseen `S15_HW_TEST` (`N = 24`, `OFF = 1,219`)

| Condition | Episodes | Pred Gate Pass | Discovered Rule (`Held-Out bacc, 95% CI`) | Mean Unseen Rank (`Range`) | Mean `bounce_rate` | Mean `steps_ok` (Throughput) |
|---|---:|---:|---|---:|---:|---:|
| **`OFF` (Base Solver)** | — | — | — | `1,219.0` | `20.49%` | `41,946` |
| **`ORACLE` (Offline Calib)** | — | `1/1` | Exact rule (`1.000 [1.000, 1.000]`) | `1,123.0` (`+7.88%`, `p=4e-6`) | `0.08%` | `112,577` |
| **`HW_SHUFFLED`** | `6` | **`0/6`** | *All `6/6` cleanly abstained* | — | — | — |
| **`HW_REAL`** (`select_flip` only) | `6` | **`6/6`** | `shared_wt >= 3 and new_fac_wt >= 2` (`0.933 [0.921, 0.945]`) | `1,160.7` (`1,122..1,201`; `5/6 >= 3%`) | **`5.58%`** (`3.7×` drop) | **`97,018`** (`2.3×` `OFF`) |
| **`HW_UNGUIDED` (NO explanation)** | `6` | `0/6` | *None — used CPU-free greedy merge lookahead* | `1,096.2` (`1,061..1,120`) | **`28.96%`** *(WORSE than `OFF`!)* | **`26,288`** *(WORSE than `OFF`!)* |
| **`HW_UNGUIDED + DISCOVERED RULE`** | `3` | — | *Supplied `HW_REAL`'s rule (`$0.26`)* | **`1,074.0`** (**`1,060`**, `+13.04%`, `p=1.3e-5`) | **`7.08%`** (**`4.1×` drop!**) | **`94,609`** (**`3.6×` jump!**) |

*Honest Diagnostic Note on `REGIME_A`:* Because `HiddenWorld` uses a fixed op budget (`max_op_budget = 1600`), `HW_UNGUIDED` was able to achieve strong raw rank (`1,096.2`) via CPU-free 1-step greedy merge lookahead — **without discovering the hidden rule** (its bounce rate *worsened* to `28.96%` and throughput dropped `-37%` below `OFF`). Supplying `HW_REAL`'s discovered rule to `HW_UNGUIDED` immediately collapsed bounce rate **4.1×** (`28.96%` → `7.08%`), boosted throughput **3.6×**, and improved rank even further to **`1,074.0` (`1,060` best)** — cleanly passing the reviewer's defining **Causal Explanation-Transfer Test**.

#### Table 4B — Independent `REGIME_B` (`(overlap_wt >= 2) and (keep_xor_wt % 2 == 1)`) on Unseen `S15_HW_TEST` (`N = 24`, `OFF = 1,235`)

| Condition | Episodes | Pred Gate Pass | Exact Rule Recovered (`Held-Out bacc, 95% CI`) | Mean Unseen Rank (`Range`) | Mean `bounce_rate` | Mean `steps_ok` (Throughput) |
|---|---:|---:|---|---:|---:|---:|
| **`OFF` (Base Solver)** | — | — | — | `1,235.0` | `29.30%` | `14,524` |
| **`HW_SHUFFLED`** | `3` | **`0/3`** | *All `3/3` cleanly abstained* | — | — | — |
| **`HW_UNGUIDED`** | `3` | `0/3` | *None* | `1,148.7` (`1,135..1,167`, `+6.99%`) | **`35.40%`** *(WORSE than `OFF`!)* | **`11,814`** *(WORSE than `OFF`!)* |
| **`HW_REAL`** | `3` | **`3/3`** | **`overlap_wt >= 2 and keep_xor_wt % 2 == 1` (`1.000 [1.000, 1.000]`)** | **`1,108.3`** (**`1,102..1,115`**, `+10.26%`, all `p < 1e-6`) | **`0.0000`** (**LITERAL ZERO!**) | **`113,983`** (**`7.85×` `OFF`, `9.65×` `UNGUIDED`!**) |

*Every single `HW_REAL` episode on `REGIME_B` beat every single `HW_UNGUIDED` episode on unseen test rank (`1,102..1,115` vs. `1,135..1,167`), bounce rate (`0.00%` vs. `35.40%`), and productive throughput (`9.65×`), with `3/3` exact symbolic recovery of the withheld 2-clause parity-and-overlap law!*

---

## 5. Track P3 Results — 6-Arm 2×3 Factorial Ablation on `RREF_SATURATED_BASE` (`72` Episodes)

All `72` blinded episodes (`12` per arm across `A..F`, `$23.40` total spend) executed cleanly, testing **`542` hypotheses** against the P0/P2 epistemic verifier (`614` total negative-result ledger entries, `0` crashes):

| Arm (`Evidence × DSL`) | Episodes | Spend | Hypotheses Tested | Passed Empirical Gate (`>= +0.02` lift, `CI > 0`) | `UNIVERSAL_IDENTITY` Blocked | `COVARIATE_ONLY` Blocked | `INSUFFICIENT_SIGNAL` | `VACUOUS` / `UNRESOLVED` | True-World Median `strat_lift` (`Max`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`ARM_A` (`REAL × LEGACY`)** | `12` | `$4.92` | `93` | **`0/12`** | `3` | `18` | `17` | `55` | `+0.0063` (`+0.0206`) |
| **`ARM_B` (`SHUF × LEGACY`)** | `12` | `$4.93` | `92` | **`0/12`** | `0` | `22` | `11` | `59` | `-0.0028` (`+0.0130`) |
| **`ARM_C` (`NONE × LEGACY`)** | `12` | `$1.57` | `95` | **`0/12`** | `14` | `17` | `9` | `55` | `-0.0082` (`+0.0178`) |
| **`ARM_D` (`REAL × RAW`)** *(Primary)* | `12` | `$5.53` | `87` | **`0/12`** | `6` | `0` | `54` | `27` | **`+0.0071`** (`+0.0416`) |
| **`ARM_E` (`SHUF × RAW`)** *(Primary)* | `12` | `$5.08` | `79` | **`0/12`** | `4` | `0` | `27` | `48` | **`-0.0048`** (`+0.0315`) |
| **`ARM_F` (`NONE × RAW`)** | `12` | `$1.37` | `96` | **`0/12`** | `5` | `0` | `8` | `83` | `+0.0200` (`+0.0282`) |
| **TOTAL** | **`72`** | **`$23.40`** | **`542`** | **`0/72`** | **`32`** | **`57`** | **`126`** | **`327`** | — |

### 5.1 Scientific Interpretation of Track P3's Calibrated Null (`0/72`)
1. **No False Positives From Universal Identities or Covariate Cheating:** The repaired P0 verifier cleanly blocked **`32` universal identities** (including `14` in `ARM_C_NONE_LEGACY`) and **`57` covariate-only shortcuts** (`elapsed_pct` / `steps_since_improve`) that would previously have slipped through.
2. **Primary Contrast (`ARM_D` vs. `ARM_E`):** `ARM_D (REAL × RAW)` produced twice as many non-degenerate empirical candidates (`54` vs. `27`) with a slightly higher median within-stratum lift (`+0.0071` vs. `-0.0048`, best candidate `flip_degree <= 180` at `strat_lift = +0.0416`, `lift = -0.0016`) — confirming a tiny real-over-shuffled directional trace signal, **but far below the threshold needed to beat prevalence-calibrated `TraceFreeBaseline` (`bacc = 0.6448`) or justify compiling an operator**.
3. **Why This Null Is Scientifically Conclusive (Not an Instrument Failure):** We do *not* claim `ARM_D` and `ARM_E` are proven identical (absence of evidence is not proof of equivalence). Rather, because **Track P4 proved the exact same discovery loop achieves `9/9` vs `0/9` (`p = 4.1e-5`) and exact `1.000` rule recovery when strong trace signal exists**, Track P3's `0/72` abstention demonstrates that **static single-state summaries of post-RREF $\mathbb{F}_2$ random flip walks do not contain strong enough predictive structure to support Level 4B discovery**.

---

## 6. Concrete Recommendation for Sprint 16

1. **Do NOT run a P3 confirmation batch on static post-RREF state snapshots** — Track P3's screening gate cleanly settled that pathway (`0/72`).
2. **Bridge Level 4A (`HiddenWorld`) → Level 4B (Real Algorithmic Discovery) via Transition-Level & Motif-Level Observability:**
   - Track P4 succeeded at `bacc = 1.000` because it observed **individual move outcomes** (why specific *transitions* succeed, fail, or open new reduction paths), whereas Track P3 observed **coarse state snapshots** 100 flips before a rare random-walk event.
   - For Sprint 16, apply Prometheus's calibrated Level 4A transition-discovery apparatus to **real open-domain move-outcome / escape-operator traces** (e.g., which structural properties of a *plus-transition* or *2-step flip pair* on `RREF_SATURATED_BASE` actually escape local minima — or real structured domains like **Clifford+T phase-polynomial resynthesis / SAT clause-learning / hypergraph partitioning** where transition outcomes have genuine, unexplained structural dependence!).
3. **Keep $\mathbb{F}_3$ Transfer ON HOLD** until Level 4B is independently confirmed on a real non-synthetic problem.
