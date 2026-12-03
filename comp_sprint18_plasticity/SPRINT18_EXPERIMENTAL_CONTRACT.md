# Prometheus Sprint 18 — Pre-Registered Experimental Contract ("Adaptive Knowledge Plasticity & Cross-Domain Executable Transfer")

**Status:** PRE-REGISTERED PRIOR TO STAGE 0 EXECUTION (`$0.00` PAID LLM SPEND)  
**Branch:** `sprint18/adaptive-knowledge-plasticity` (branched off `sprint17/executable-knowledge-composition @ afa2005f2`)  
**Date:** 2026-12-02  
**External Review Logged:** `comp_sprint17_composition/receipts/SPRINT17_FINAL_EXTERNAL_REVIEW_RETURN.md`  
**Frozen `rso/` & Prior Sprint Receipts (S1–S17):** Strictly untouched (`0` bytes modified).

---

## 1. Primary Research Question & North Pole

> **Can Prometheus continually adapt what it knows as an improving architecture transforms its own failure landscape — preserving factually valid dormant knowledge, refreshing observations adaptively under matched compute budgets, transferring its executable composition infrastructure to a non-SAT scheduling domain, and improving subsequent discovery productivity against strong matched controls?**

Sprint 17 solved destructive knowledge composition (4/4 modular EKG compositions beat frozen `SCORE_AND_AGE_AB` and `PROBSAT_CB23` on untouched confirmation with bit-for-bit removal recovery and zero `exec()`). Sprint 18 targets **cognitive plasticity**, **cross-domain transfer**, and **cognitive resource allocation**.

---

## 2. Pre-Registered Fresh Suites & Strict Lock Policy

All Sprint 16 and Sprint 17 suites remain read-only historical suites. Sprint 18 introduces eight fresh, disjoint, content-hashed suites across **two distinct optimization domains** (`0` clause-set overlap between `S18_SAT` and S16/S17):

### 2.1 Domain 1 — Fresh Barthel Zero-Bias 3-SAT (`m/n = 4.26`, 3 Balanced Families)
| Split | Tasks (`N`) | Dimensions (`n_vars`) | Full-Content SHA-256 Manifest | Stage 0 Access |
|---|---:|---|---|---|
| `S18_SAT_DEV` | `24` | `100, 115, 130` | `5505dc42e37eee4b53c077a2e8274fc2b29202bf530baaaa88aeb87341c04875` | Discovery & P1–P3 training |
| `S18_SAT_VAL` | `30` | `100, 115, 130` | `58bd28f539c7873a83ff35b9d1b17782f670fda769fdf26dab50121f4507f182` | Calibration & ablation |
| `S18_SAT_CONFIRM_ID` | `36` | `105, 120, 135` | `1ec6b52f0155581a853abfb4304b3f9f0b98a9f2b977270f3690417f2372cfa8` | **LOCKED (UNTOUCHED)** |
| `S18_SAT_CONFIRM_OOD` | `30` | `145, 160, 180` | `7d792a1768d0c036e3918d93c99268bc0eedb0df979116cc0e880a9cfb1fb848` | **LOCKED (UNTOUCHED)** |

### 2.2 Domain 2 — Non-SAT Resource-Constrained Project Scheduling (`RCPSP`, 4 Renewable Resources, 3 Structural Families)
| Split | Tasks (`N`) | Real Jobs (`n_real`) | Full-Content SHA-256 Manifest | Stage 0 Access |
|---|---:|---|---|---|
| `S18_RCPSP_DEV` | `24` | `36, 42, 48` | `6abaa12bbfa8dbe4c3684525e57cee607af5fc69ac245b4b86c41255db0816ff` | P4 adapter & discovery training |
| `S18_RCPSP_VAL` | `30` | `36, 42, 48` | `b9c637192c2ecdf1ffcbc641856a22984cecfd9ef6088c459d5a19ceae04b20c` | P4 baseline & ablation |
| `S18_RCPSP_CONFIRM_ID` | `36` | `40, 46, 52` | `c2088a2ea39d4cec826daa007bf3c046aa5b6dd4ef283e8d88ff1304ebae2a24` | **LOCKED (UNTOUCHED)** |
| `S18_RCPSP_CONFIRM_OOD` | `30` | `56, 64, 72` | `8dfa6bb00d46ab87035bba5ac8ef9042a16cfb4bc5745b9b6f1585bf5921fa33` | **LOCKED (UNTOUCHED)** |

---

## 3. Pre-Registered Statistical Estimands, Effect Sizes & Promotion Gates

To avoid Sprint 17's heavy-tailed OOD rank-vs-mean ambiguity **without** retroactively altering Sprint 17's preserved failed OOD Wilcoxon gate:
1. **Primary Statistical Estimand (SAT):** Mean paired relative PAR-2 reduction (`(PAR2_base - PAR2_cand) / PAR2_base`), evaluated with:
   - Task-clustered paired bootstrap 95% CI (`B = 2,000`), AND
   - **Exact paired sign-flip permutation test on the mean paired PAR-2 delta** (`P = 5,000` resamples, sensitive to heavy-tailed timeout rescues unlike rank-only Wilcoxon), with Holm–Bonferroni correction across primary contrasts!
   - Rank-only Wilcoxon `p_two` is reported alongside as a secondary diagnostic (transparency without silent switching).
2. **Primary Statistical Estimand (RCPSP):** Mean paired makespan reduction (`(Cmax_base - Cmax_cand) / Cmax_base`, AND reduction in gap above CPM lower bound `(Cmax - CPM_LB)`), evaluated with task-clustered bootstrap 95% CI + exact paired mean-delta permutation test + Holm–Bonferroni correction + `100%` independent exact feasibility verification (`0` precedence or capacity violations).
3. **Lineage-Level Independence Rule (P3 Cumulative Factorial):** All arm comparisons MUST treat each **independent lineage** as the unit of statistical replication (`N` independent lineages/arm — NEVER pooling dependent cycles $S_1, S_2, S_3$ within a lineage as independent observations!).
4. **Pre-Registered Confirmation Thresholds (Untouched `CONFIRM_ID` & `CONFIRM_OOD`):**
   - **SAT:** `>= 5.0%` mean paired PAR-2 improvement over strongest frozen matched baseline (`SCORE_AND_AGE_AB` / `PROBSAT_CB23`), 95% CI strictly excluding zero, `p_perm_Holm < 0.05`, non-inferior solve rate (`solve_rate_delta >= -0.01`) on BOTH ID and OOD.
   - **RCPSP:** `>= 1.5%` mean paired makespan reduction (or `>= 8.0%` reduction in excess makespan above CPM lower bound) over strongest established RCPSP baseline (`ILS_LFT_FBI`), 95% CI strictly excluding zero, `p_perm_Holm < 0.05`, `100.0%` exact verifier feasibility on BOTH ID and OOD.

---

## 4. Stage 0 Offline Work Packages (`$0.00` Paid Spend)

- **P0 — Scientific Closure (`$0`):** Audit S17 certificates/manifests/EKG dependencies/resource accounting/receipts; preserve failed S17 OOD Wilcoxon gate intact; reanalyze S17 P5A strictly at independent lineage level (`N = 3`/arm); measure modular execution & observation-generation overhead.
- **P1 — Adaptive Transition Observatory (`$0`):** Policy-versioned counterfactual observatory tracking `policy_digest`, failure-landscape shift metrics (stagnation shift, regime-failure shift, hook-activation shift), validity scope, and exact CPU cost; compares `FROZEN_OBS`, `FULL_REFRESH`, `PARTIAL_REFRESH`, and `ADAPTIVE_REFRESH` under **matched total CPU budgets**.
- **P2 — Knowledge Plasticity (`$0`):** Extends EKG with orthogonal `epistemic_status` (`FACTUALLY_VALID`, `CONTEXTUALLY_VALID`, `UNVERIFIED`, `FALSIFIED_REVOKED`) vs. `operational_state` (`ACTIVE`, `DORMANT`, `DECAYED`, `SUPERSEDED`, `QUARANTINED`), context-sensitive activation, relevance decay, compression/supersession, verifier-owned revocation, and an explicit **Dormant Revival Audit** proving that dormant factually-valid artifacts can reactivate and deliver verified gain in newly evolved architectures.
- **P3 — Offline Deterministic Cumulative Plasticity Factorial (`$0` Stage 0; `$5` Conditional Stage 1 LLM Cap):** Compares 4 arms + **Reset-Lineage Control** (`K = 6` independent lineages × `3` cycles under matched total CPU budgets including observation costs):
  - `A`: Memoryless + Fresh Observations
  - `B`: Accumulated Knowledge + Frozen Observations
  - `C`: Accumulated Knowledge + Fresh Observations
  - `D`: Adaptive Knowledge Plasticity + Fresh Observations
  - `R` (`RESET_EXPLANATORY_CTRL`): Retains explanatory memory / dormant catalog but resets executable capability to $S_0$ each cycle (isolating explanatory memory retention from executable capability retention!).
- **P4 — Non-SAT Cross-Domain Transfer: RCPSP (`$0` Stage 0; `$5` Conditional Stage 1 LLM Cap):** Domain adapter reusing the exact shared `s17_expression_dsl`, `s17_ekg` / `s18_knowledge_plasticity`, `s18_adaptive_observatory`, and deterministic 3-tier discovery hierarchy over 4 verifier-owned RCPSP residual hooks (`priority_tie_break`, `perturbation_rate`, `restart_policy`, `local_swap_score`) layered onto immutable strong `ILS_LFT_FBI` (Serial SGS + LFT + Forward-Backward Improvement + Iterated Local Search). Benchmarks against `SSGS_EST`, `SSGS_MTS`, `SSGS_GRPW`, `SSGS_LFT`, `SSGS_LFT_FBI`, and `ILS_LFT_FBI`, explicitly separating **infrastructure transfer** from **algorithmic knowledge transfer**.
- **P5 — Cognitive Resource Allocation (`$0`):** Lightweight deterministic cost-normalized UCB substrate allocator routing across `EXACT_TIER1`, `SYMBOLIC_TIER2`, `EVOLUTIONARY_TIER3` (and historical S17 `LLM_BLINDED` cost-efficiency priors) benchmarked against fixed-substrate, cheapest-first, and random routing across BOTH SAT and RCPSP under matched CPU budgets.

---

## 5. Stage 1 Conditional Paid Cap (`$20.00` Proposed — Requires Explicit Operator Approval)

- `$0.00` spent in Stage 0; Stage 1 (`$5` P3 LLM marginal-value test + `$5` P4 RCPSP LLM marginal-value test + `$10` Independent Confirmation reserve on untouched `S18_SAT_CONFIRM_*` & `S18_RCPSP_CONFIRM_*`) will NOT be launched without explicit operator authorization after Stage 0 screening.
