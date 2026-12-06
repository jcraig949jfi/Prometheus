# Project Prometheus — Sprint 23 AI-Assisted Research Process & Provenance Ledger

> **Scope Note (Descriptive Only):** This ledger records descriptive process telemetry for Sprint 23: provenance of experimental hypotheses, errors/bugs caught during execution, mechanisms rejected or falsified, and explicit separation of marginal paid LLM API expenditure (`$0.0000`) from subscription-equivalent assistant usage and local deterministic CPU expenditure. It is **not** evidence of autonomous scientific capability.

---

## 1. Substantive Hypotheses & Experimental Controls Provenance

| Item | Proposed By | Role in Sprint 23 | Outcome |
|---|---|---|---|
| **S23-CKH-01 .. S23-CKH-05 hypotheses & P0–P6 experimental framework** | External Review / Human Directive (Sprint 23 prompt) | Pre-registered Sprint 23 contract | Executed end-to-end across P0–P6 + gated S23 shift confirmation. |
| **Denominator & speedup-factor audit of S22 SAT ridge (`-30.97%` vs `23.64%` / `1.31x`)** | External Review Directive (P0 #6–7) + Agent forensic audit | P0 statistical reconciliation | Resolved S22 denominator ambiguity and proved exact reproduction of `I_RIDGE` vs `MEMORYLESS` (`+27.78%` CPU, `1.3849x` speedup, `p=0.000167`). |
| **Pre-action relabeling-invariant incidence-graph SAT features (6 invariants) & Kahn-topological RCPSP features (6 invariants)** | AI Agent | P1, P2, P6 (`F2`, `F9`) | Verified `0.0` ID/family/witness leakage (`F2`) and `< 1e-12` exact invariance under variable/polarity/clause and interior-job isomorphisms (`F9`). |
| **Counterfactual cloned-state evaluation from identical verified RCPSP states** | External Review Directive (P2) | Isolating selector-dependent utility from state-visitation confounds | Proved `selector × transform` interaction exists on identical states but explains only `0.403%` of single-step move variance (`0.859%` additive). |
| **Context-local Page-Hinkley selective unlearning (`ContextLocalRevocableAgent`)** | AI Agent (operationalizing P3 directive) | Central `S5_SUBSPACE_LOCAL_SHIFT` & `S1_ABCA_RECURRENCE` crucible | Separated selective unlearning (`4.89` regret, `100%` unaffected retention) from indiscriminate forgetting (`PH_RESET` `48.96`, `33.3%` retention) and stationary contextual UCB (`28.07`). |
| **Exact Sherman-Morrison sufficient statistics (`RecursiveBayesRidge`) vs Low-Rank Bilinear (`FactoredBilinearModel`)** | Literature (Sherman-Morrison 1950; ALS bilinear) implemented by AI Agent | P4 compression Pareto analysis | `INCREMENTAL_RIDGE_SUFF_STATS` achieved `26.4×` compression at `0.000%` loss; `LOW_RANK_BILINEAR` achieved `1554.3×` compression dominating the Pareto frontier. |

---

## 2. Bugs, Confounds & Discrepancies Caught During Sprint 23

| Issue / Confound Caught | Detected By | How It Was Resolved |
|---|---|---|
| **S22 SAT denominator discrepancy (`+30.97%` vs `23.64%` reduction)** | P0 forensic code audit (`s22_p3_cde03_rcpsp_and_sat.py`) | Documented explicitly in `S23_P0_AUDIT_RECEIPT.json`: S22 divided by `I_RIDGE` (`0.3485s`), yielding `1.3097x` speedup (`23.64%` CPU reduction relative to `D_COMBINED`). |
| **S22 SAT `I_RIDGE` had 0 instance context features & retrospective `14%->6%` threshold** | P0 audit | Explicitly flagged as hypothesis-generating; Sprint 23 locked thresholds strictly on `S23_SAT_DEV` (`10.0%`) and separated context-free `S22_RIDGE_13` from 55-dim contextual learners. |
| **Tie-handling bug in `_spearman_corr` (`np.argsort(np.argsort())` gave `EXACT_MEMOIZATION` `+0.388` at `0%` hit rate)** | AI Agent (inspecting P1 Phase A output) | Replaced with exact tie-aware average ranks (`_avg_ranks`), returning `0.000` for zero-variance constant predictions. |
| **Under-scaled LinUCB exploration bonus (`alpha=0.55, sigma_prior=0.35 -> 0.176 < 0.266`) freezing on Arm 0 in P3 synthetic diagnostic** | AI Agent (inspecting identical `71.10` regret and `0.0%` retention in initial P3 run) | Corrected prior scale to match unit-interval reward scale (`lam=1.0, sigma_prior=1.0, alpha=1.45`) before re-running P3 DEV and gated P5. |
| **S18 `get_rcpsp_static_features` cached by `task_id` and assumed topological job numbering** | AI Agent (caught immediately by `F2` & `F9` adversarial attacks!) | Implemented self-contained Kahn-topological critical-path computation inside `extract_rcpsp_preaction_features` without modifying frozen S18 code. |
| **P3 DEV vs Untouched Confirm divergence (`-52.6%` regret on DEV vs `+6.5%` / `HELD` on CONFIRM)** | Gated untouched `S23_SHIFT_CONFIRM_{A,B,C}` evaluation | Preserved honest `HELD` verdict without retuning; documented why `FROZEN_GRAPH`'s FP dropped from `100%` (DEV) to `25%` (CONFIRM). |

---

## 3. Proposed Mechanisms Falsified, Rejected, or Outperformed by Conventional Baselines

1. **55-Dim Contextual Utility Modeling (`GREEDY`, `LinUCB`, `Linear TS`) beating context-free `AOS_UCB` / `S22_RIDGE_13` on SAT (`P1`, `S23-CKH-01`):** **`VERIFIED_BASELINE_ONLY`** — context-free `AOS_UCB` (`+22.61%` gain, `0.01755s` CPU) and 13-param `S22_RIDGE_13` (`+18.24%` gain, `0.01725s` CPU, `54.6%` reach) matched or beat all three 55-dim contextual learners (`0.01842s–0.01878s` CPU).
2. **Interaction-Aware & Low-Rank Bilinear RCPSP Move Utility (`P2`):** **`FALSIFIED`** — single-step counterfactual `selector × transform` interaction explained only `0.403%` of variance; ordinary `STD_ADDITIVE_RIDGE` beat `INTERACTION_RIDGE` and `LOW_RANK_BILINEAR` on AUC across regimes, and `MEMORYLESS`/`AOS_UCB`/`ALNS` beat or matched 87-dim contextual LinUCB (`11–14%` mgmt overhead) in closed-loop RCPSP.
3. **Natural RCPSP Shift Regret Superiority of Context-Local Revocable Graphs (`P3` Confirm):** **`HELD`** — despite strong DEV (`-52.6%` vs `FROZEN`, `0.0%` FP) and decisive synthetic selective unlearning (`-90.0%` vs `PH_RESET`, `100%` unaffected retention), natural `S23_SHIFT_CONFIRM` did not replicate regret superiority over `FROZEN`/`PH_RESET` (`p_Holm=1.0`), though `CONTEXT_LOCAL_REVOCABLE` maintained `0.0%` FP vs `25.0%` (`FROZEN`, `PH_RESET`) and `31.2%` (`SW_UCB`).
4. **Local 1-Step RCPSP Reward Proxy (`P6 F10`) & High-Dim Model Overhead (`P6 F6`):** Explicitly exposed as operational failure boundaries.

---

## 4. Resource, Model & Computational Expenditure Accounting (Separated Ledgers)

- **Marginal Paid LLM API Spend:** **`$0.0000`** (`0` paid API calls; `0` runtime LLM adjudications).
- **Subscription-Equivalent Orchestration Usage:** Interactive Antigravity coding/research assistant session used for engineering, literature verification, audit analysis, and reporting (zero runtime calls inside Prometheus solvers or verifiers).
- **Local Deterministic Compute Expenditure (Measured Wall-Clock Seconds across Windows 11, 16 CPUs):**
  - P0 Custody, S22 SAT Reproduction (`K=24`) & S23 Disjoint Verification + DEV Pilot: `82.3 s`
  - P1 `S23-CDE-04` SAT Study (initial + tie-aware Spearman rerun): `30.2 s + 29.1 s = 59.3 s`
  - P2 RCPSP Counterfactual + 5 Regimes + Closed-Loop `VAL_ID/OOD`: `15.3 s`
  - P3 Selective Unlearning DEV (initial + post-bugfix rerun): `186.2 s + 191.6 s = 377.8 s`
  - P3 Gated Untouched Confirmation (`S23_SHIFT_CONFIRM_{A,B,C}`): `268.1 s`
  - P4 Compression Pareto Analysis: `4.5 s`
  - P5 Gated `2×2×2` Composition Factorial: `1.4 s`
  - P6 `F1–F10` Adversarial Falsification Suite: `0.6 s`
  - Final Adjudication, Custody & EKG Generation: `8.4 s`
  - **Total Measured S23 Compute Wall-Clock:** **`~13.6 minutes`** (`~817 s` wall; all RCPSP evaluations strictly work-equalized via `max_prim_work` separate from wall-clock/CPU timers).
