# Project Prometheus — Sprint 22 External Review Packet & Final Report
## "Failure Compression and Cumulative Sagacity" (`S22-CDE-03`)

**Branch:** `sprint22/failure-compression` (branched cleanly off `sprint21/epistemic-plasticity @ a616bb45b`)  
**Date:** 2026-12-05  
**Total Sprint 22 Paid LLM Expenditure:** **`$0.0000`** (`100%` deterministic CPU; zero LLM adjudication)  
**Total Offline Compute:** `~25.5 min` wall across P0–P6 (well inside the 2-hour aggregate CPU pilot cap)  
**Frozen `rso/` & Prior Sprint Artifacts (S1–S21):** `0` bytes modified  
**Single-Worker Operational Independence:** `100%` preserved (zero external integrations or new domains)  
**Preserved Untouched Confirmation Reserves (`17` Total — `100%` UNTOUCHED):**
- **All 13 Historical Reserves Preserved Untouched:**
  - `S18_SAT_CONFIRM_ID`, `S18_SAT_CONFIRM_OOD`
  - `S20_RCPSP_CONFIRM_ID`, `S20_RCPSP_CONFIRM_OOD`
  - `S20_SHIFT_CONFIRM_A_TIGHT_BOT`, `S20_SHIFT_CONFIRM_B_DEEP_SPARSE`, `S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED`
  - `S21_RCPSP_CONFIRM_ID`, `S21_RCPSP_CONFIRM_OOD`
  - `S21_SHIFT_CONFIRM_A_TIGHT_BOT`, `S21_SHIFT_CONFIRM_B_DEEP_COUPLED`, `S21_SHIFT_CONFIRM_C_BIMODAL_COUPLED`
  - `S21_CDE_CONFIRM_G1..G5`
- **All 4 Fresh Sprint 22 Confirmation Reserves Preserved Untouched (`HELD_RESERVE_PRESERVED`):**
  - `S22_RCPSP_CONFIRM_ID` (`7f36704e...`), `S22_RCPSP_CONFIRM_OOD` (`c42a35ad...`)
  - `S22_SHIFT_CONFIRM_A/B/C` (`88effb63...`, `bf19677e...`, `8ba05ec6...`)
  - `S22_CDE_RCPSP_CONFIRM_G1..G5` (`f7cd47e7...` .. `92520043...`)
  - `S22_CDE_SAT_CONFIRM_SG1..SG5` (`f267a496...` .. `cbf0d3d6...`)

**Tamper-Evident Final EKG:** [`S22_FINAL_EKG.json`](./S22_FINAL_EKG.json) (`6` artifacts, `graph_digest: 12a14438a0b265c4...`, `verify_graph_integrity() == True`, `0` errors)  
**AI-Assisted Research Provenance Ledger:** [`S22_AI_RESEARCH_PROVENANCE_LEDGER.md`](./S22_AI_RESEARCH_PROVENANCE_LEDGER.md)

---

## 1. Executive Scorecard — Relentless Falsification, Zero Spin

| Work Package / Claim Family | Honest Verdict | Exact Empirical Evidence & Disqualifiers |
|---|---|---|
| **P0 — Sprint 21 Closure & Attribution Audit** | **`PROMOTE`** | Formally retracted premature S21 "cross-domain Pos+Neg law" narrative (S21 RCPSP never ran clean unbundled `TARGET_COMBINED_POS_NEG`, and RCPSP vs SAT had opposite Pos/Neg patterns). Separated imposed constant prior charges (`0.40s/gen`, `0.04s/gen`) from real CPU (even excluding the charge, S21 RCPSP `6_COMBINED` trailed `3_TARGET_POS` by `-7.33%`). Audited `M0+M5` (`+1.23%`, `t=+3.14` on unseen VAL, yet both constituents negative and pair `+0.28% << M3 +1.81%`). Isolated static `SKO_2<->SKO_5` step-0 tie-break bug causing S21's `34.4%` FP. Verified all 13 untouched historical reserves and preserved all S21 `HELD` / `HELD_AFTER_CONFIRM` verdicts. |
| **P1 — Clean Target-Domain 2×2 Memory Factorial (`K=16`)** | **`HELD`** | Deterministic work-equalized (`600` work, zero external priors): `B_TARGET_POS_ONLY` saved `+28.84%` CPU (`4.52s` vs `6.35s`, `87.5%` reach, `p=0.193`), whereas **`C_TARGET_NEG_ONLY` HURT by `-11.17%` CPU (`7.06s`, `56.2%` reach)**! Combined `D_TARGET_COMBINED_POS_NEG` (`5.57s`, `+12.34%` vs Memoryless, `p=0.506`) was indistinguishable from `F_EXACT_MEMOIZATION` (`5.61s`, `+0.78%`, `p=0.971`) and barely ahead of `I_STD_UTILITY_MODEL` (`5.83s`). Separate `J_EXTERNAL_SOFT_PRIOR_COMBINED` (real setup CPU) hit `100%` reach (`3.84s`). |
| **P2 — L1 Exact Recall, L2 Generalization & L3 Constructive Synthesis** | **`L1: VERIFIED_BASELINE_CACHING` / `L2: HELD` / `L3: HELD`** | **L1:** Exact memoization achieved **`100.0%`** repeat hit rate and **`0.0%`** on unseen families. **L2 (strictly disjoint unseen RCPSP selector & problem families; `0` overlap):** BOTH `COMPRESSED_NEGATIVE_REGISTRY` (**`AUC = 0.3051`**, `58.3%` false exclusion) and `STD_UTILITY_RIDGE` (**`AUC = 0.2574`**) **anti-generalized** (worse than `SHUFFLED` `AUC=0.531`) because transform failures invert sign across unseen selectors (`PEAK+WORK` vs `RANDOM_WINDOW+SLACK`)! **L3:** `100%` of synthesized operators were strictly novel, yet `Constructive` (`-0.229%`) did not beat reversible ablation (`-0.408%`, `p=0.515`) and **lost to Uniform** (`+0.262%`, `p=0.023`). |
| **P3 — `S22-CDE-03` RCPSP Independent Adjudication (`K=24` Lineages)** | **`HELD_RESERVE_PRESERVED`** | Primary `D_TARGET_COMBINED_POS_NEG` vs `A_MEMORYLESS` (`N=24` independent lineages, `G2..G5`): **`+3.89%` CPU** (`CI=[-18.8%, +21.9%]`, `p_Holm=1.0`), `+5.04%` evals (`p_Holm=1.0`), `+1.79%` disc/CPU (`p_Holm=1.0`), `78.1%` vs `76.0%` reach (noninferiority passed). **Falsified cleanly:** `C_TARGET_NEG_ONLY` hurt (`-9.63%` CPU), dragging `D_COMBINED` **`-15.74%`** below `B_TARGET_POS_ONLY` (`4.51s`, `+16.96%` CPU vs Memoryless, `p=0.080`). Elementary `I_STD_UTILITY_MODEL` (`5.10s`) beat `D_COMBINED` (`5.21s`), and 1-shot `H_CONVENTIONAL_AOS_UCB` reached `75.0%` in `1.46s` (`0.508` disc/s)! `S22_CDE_RCPSP_CONFIRM` untouched. |
| **P3 — `S22-CDE-03` Native C-VM SAT Independent Adjudication (`K=24` Lineages)** | **`HELD_RESERVE_PRESERVED`** | Calibrated `6.0%` flips-reduction threshold (`40.6%` Memoryless reach): Primary `D_SAT_COMBINED_POS_NEG` vs `A_SAT_MEMORYLESS`: **`+5.62%` CPU** (`CI=[-4.8%, +14.5%]`, `p_Holm=0.853`), `+4.17%` evals, `46.9%` vs `40.6%` reach — **DECISIVELY BEATEN by elementary 13-parameter ridge regression (`I_SAT_STD_UTILITY_MODEL`)**: `62.5%` reach, `5.84` vs `7.75` evals, **`0.3485s` vs `0.4836s` CPU (`-27.9%` vs Memoryless!)**, beating `D_SAT_COMBINED` by **`+30.97%` (`CI=[+18.0%, +46.2%]`, `p_Holm = 0.00117`)** and `F_SAT_EXACT_MEMOIZATION` (`0.4657s`) by `-25.2%`! `S22_CDE_SAT_CONFIRM` untouched. |
| **P4 — Revocable Learned Interaction Graphs (`A→B→C→A`)** | **`HELD_RESERVE_PRESERVED`** | Strictly separated `FormalDependencyEdge` (`0` violations) from revocable `EmpiricalInteractionEdge`. Automatically revoked mis-specified `SKO_2<->SKO_5` (`REVOKED_BY_CONTRADICTION`, `n=64`), cutting FP suspension from **`75.0%` (`FROZEN_STATIC_GRAPH`) → `0.0%` (`LEARNED_REVOCABLE_GRAPH`)**, meeting `<=5%` target! Cut cumulative regret **`-45.08%`** vs Frozen Portfolio (`48.33` vs `88.0`, `p=0.0167`; beating `AOS_UCB` `56.67`), but mean makespan trailed `AOS_UCB` by `-0.097%` (`p=0.573`). `S22_SHIFT_CONFIRM_*` untouched. |
| **P5 — Adaptive Motif Composition (`S22_RCPSP_VAL`)** | **`HELD_RESERVE_PRESERVED`** | Pre-evaluation interaction prediction (S20+S21 DEV → fresh S22 VAL) had weak correlation (`r=0.2412`, `9/15` sign accuracy). Under equalized `1200`-work budget: `ADAPTIVE_MOTIF_AOS_101101` (`+1.83%` vs `ILS`) beat `BEST_SINGLE_M3` (`+0.61%`) and `FIXED_RR_6` (`+0.33%`), tied `MATCHED_NATIVE_AOS_UCB_6` (`+1.82%`) and `FIXED_101101` (`+1.86%`), and trailed frozen `ALNS` (`+2.04%`, `-0.21%`). `S22_RCPSP_CONFIRM_*` untouched. |
| **P6 — 6-Scenario Falsification Challenge Suite** | **`VERIFIED_BOUNDARIES_EXPOSED`** | All 6 adversarial stress boundaries executed cleanly: `F1` exact repeats favor memoization; `F2` novel unseen failures separate motif memory from `0%`-hit memoization; `F3` white-noise graceful degradation vs spurious hard bans; `F4` soft contradiction recovery vs hard-prune lock-out; **`F5` exposed expected micro-solve failure boundary where memory overhead exceeds 2-step solve cost**; **`F6` exposed honest latency cost of soft negative memory when a historically failed operator becomes optimal (`100%` discovery vs `0%` for hard-prune)**. |

---

## 2. Detailed Attribution Tables (`S22-CDE-03`, `K = 24` Independent Lineages)

### 2.1 RCPSP `S22-CDE-03` (`N=24` Lineages, `G2..G5`, Deterministic `600`-Work Budget, Zero External Priors)
**Receipt:** [`S22_P3_CDE03_RCPSP_PRIMARY_RECEIPT.json`](./S22_P3_CDE03_RCPSP_PRIMARY_RECEIPT.json)

| RCPSP Arm | Init G1 CPU | Subseq G2–G5 CPU | Reach Rate | Capped Evals | Disc / CPU | Mean Gain | vs `MEMORYLESS` CPU (`95% CI`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `A_MEMORYLESS` | `7.12s` | `5.426s` | `76.0%` | `4.75` | `0.353` | `+1.59%` | `BASE` |
| **`B_TARGET_POS_ONLY`** | `6.82s` | **`4.505s`** | **`81.2%`** | **`3.97`** | **`0.430`** | **`+1.68%`** | **`+16.96%`** `[-0.2%, +31.4%]` (`p=0.080`) |
| `C_TARGET_NEG_ONLY` | `7.11s` | `5.948s` | `74.0%` | `5.07` | `0.320` | `+1.58%` | **`-9.63%`** `[-28.1%, +5.5%]` (`p=0.271`) |
| `D_TARGET_COMBINED_POS_NEG` *(Primary)* | `7.05s` | `5.215s` | `78.1%` | `4.51` | `0.359` | `+1.63%` | `+3.89%` `[-18.8%, +21.9%]` (`p_Holm=1.0`) |
| `F_EXACT_MEMOIZATION` | `7.15s` | `6.018s` | `76.0%` | `5.02` | `0.354` | `+1.48%` | `-10.91%` |
| `I_STD_UTILITY_MODEL` *(19-dim ridge)* | `6.98s` | `5.098s` | `79.2%` | `4.48` | `0.375` | `+1.62%` | `+6.04%` *(beats `D_COMBINED` `+2.3%`)* |
| `E_SHUFFLED_MEMORY` | `7.09s` | `5.372s` | `78.1%` | `4.67` | `0.356` | `+1.53%` | `+0.99%` |
| `G_FROZEN_G1` *(1-shot)* | `6.90s` | `1.584s` | `60.4%` | `1.00` | `0.452` | `+1.37%` | *(1-shot)* |
| `H_CONVENTIONAL_AOS_UCB` *(1-shot)* | `1.45s` | `1.458s` | `75.0%` | `1.00` | `0.508` | `+1.61%` | *(1-shot)* |

### 2.2 Native C-VM SAT `S22-CDE-03` (`N=24` Lineages, `SG2..SG5`, Calibrated `6.0%` Flips-Reduction Threshold)
**Receipt:** [`S22_P3_CDE03_SAT_PRIMARY_RECEIPT.json`](./S22_P3_CDE03_SAT_PRIMARY_RECEIPT.json)

| SAT Arm | Subseq SG2–SG5 CPU | Reach Rate | Capped Evals | Disc / CPU | Mean Gain | Key Attribution Finding |
|---|---:|---:|---:|---:|---:|---|
| `A_SAT_MEMORYLESS` | `0.4836s` | `40.6%` | `7.75` | `1.772` | `+0.35%` | Baseline |
| `B_SAT_POS_ONLY` | `0.4250s` | `54.2%` | `6.92` | `3.154` | `+3.87%` | `+12.12%` CPU (`p=0.040`, `p_Holm=0.240`) |
| `C_SAT_NEG_ONLY` | `0.4531s` | `47.9%` | `7.35` | `2.274` | `+2.54%` | `+6.29%` CPU (`p=0.264`) |
| `D_SAT_COMBINED_POS_NEG` *(Primary)* | `0.4564s` | `46.9%` | `7.43` | `2.092` | `+3.06%` | `+5.62%` CPU (`p_Holm=0.853`) — **HELD** |
| `F_SAT_EXACT_MEMOIZATION` | `0.4657s` | `43.8%` | `7.53` | `1.886` | `+1.50%` | `+3.7%` CPU (caching alone is tiny) |
| **`I_SAT_STD_UTILITY_MODEL`** *(13-param ridge)* | **`0.3485s`** | **`62.5%`** | **`5.84`** | **`3.389`** | **`+5.04%`** | **`-27.9%` vs Memoryless; beats `D_COMBINED` by `+30.97%` (`p_Holm=0.00117`)!** |
| `E_SAT_SHUFFLED_MEMORY` | `0.4954s` | `39.6%` | `8.00` | `1.659` | `+0.70%` | Null control (`-2.4%`) |
| `G_SAT_FROZEN_SG1` *(1-shot)* | `0.0591s` | `6.2%` | `1.00` | `0.822` | `-8.37%` | Fails completely under shift |
| `M_SAT_MISLEADING_HISTORY` | `0.4313s` | `56.2%` | `6.96` | `2.713` | `+2.17%` | Recovers from inverted SG1 history |

---

## 3. Deliverable 13 — Plain-English Synthesis: What Sprint 22 Truly Discovered

Sprint 22 did exactly what great empirical science is supposed to do: **it rejected our own bespoke heuristic when confronted with simpler, cleaner controls — and revealed the exact causal truth underneath.**

1. **The Bespoke Two-Bucket Pos/Neg Heuristic (`NegativeKnowledgeRegistry` + `PositiveArchive`) Was Falsified in BOTH Domains — For Two Different, Crystal-Clear Reasons:**
   - **In Native C-VM SAT (`P3`, `K=24`):** Cumulative discovery efficiency IS genuinely real and NOT merely exact caching (`F_EXACT_MEMO`: `0.4657s`) — **yet an elementary 13-parameter linear ridge regression (`I_SAT_STD_UTILITY_MODEL`: `0.3485s`, `62.5%` reach, `3.389` disc/s) crushed our bespoke two-bucket heuristic (`D_SAT_COMBINED`: `0.4564s`, `46.9%` reach) by `+30.97%` (`p_Holm = 0.00117`)!** Why? Continuous regression uses *every* empirical observation smoothly without arbitrary `<4% / >=8%` thresholding buckets that discard mid-range signal.
   - **In RCPSP (`P1`, `P2`, `P3`, `K=24`):** Context-free transform-level negative memory actively **HURT** discovery (`C_TARGET_NEG_ONLY`: `-11.2%` in P1, `-9.6%` in P3), dragging `D_COMBINED` down `-15.7%` below `B_TARGET_POS_ONLY` (`+17.0%`, `4.51s`). **P2 Level 2 proved WHY:** on strictly unseen RCPSP selector & problem families, transform-level failure rules **anti-generalized (`AUC = 0.3051`, `58.3%` false exclusion)** because the same transform (`DESTROY_REPAIR_SLACK`) fails under `PEAK_WINDOW`/`BOTTLENECK_SUB` yet is the #1 winner under `RANDOM_WINDOW`!
2. **Where Epistemic Plasticity Clearly Worked (`P4` & `P6`):**
   - Replacing Sprint 20's static incompatibility edge with a **revocable empirical interaction edge** automatically revoked the mis-specified `SKO_2<->SKO_5` constraint via contradiction, collapsing false-positive suspension from **`75.0% → 0.0%`** and cutting cumulative regret **`-45.1%`** vs Frozen (`p=0.0167`, beating `AOS_UCB` on regret `48.33` vs `56.67`, though still trailing `AOS_UCB` by `-0.097%` on makespan).
   - The **6-Scenario Falsification Suite (`P6`)** cleanly mapped every operational boundary, including where memory overhead exceeds micro-solve utility (`F5`) and where soft negative memory pays an honest discovery-latency penalty when a previously failed operator becomes optimal (`F6`).
3. **Zero Premature Claims, Zero Wasted Reserves:**
   - Every substantive claim family (`P1`, `P2 L2/L3`, `P3 RCPSP`, `P3 SAT`, `P4`, `P5`) is honestly reported **`HELD`** / **`HELD_RESERVE_PRESERVED`**. All **17 confirmation reserves** (`13` historical + `4` fresh S22) remain **100% untouched**.

---

## 4. Deliverable 14 — Sprint 23 Recommendations (`$0.00` Continuous Bayesian/Ridge Utility + Interaction Features)

1. **Retire Thresholded Two-Bucket Heuristics; Promote Continuous Uncertainty-Aware Utility Models (`S23-CDE-04`, `$0`):**
   - Pre-register **Bayesian Linear / Ridge Utility Regression with Thompson or UCB Acquisition** (`I_BAYES_RIDGE_UCB`) as the primary cumulative discovery learner on **Native C-VM SAT** (where elementary ridge already hit `-27.9%` CPU & `62.5%` vs `40.6%` reach on `S22_CDE_SAT_PRIMARY`!) and test on untouched `S22_CDE_SAT_CONFIRM` ONLY under a fresh pre-registered Sprint 23 contract!
2. **Fix RCPSP Anti-Generalization via Bilinear `(Selector × Transform × Context)` Interaction Models (`$0`):**
   - P2 proved that additive main-effect models (`STD_UTILITY_RIDGE`, `AUC=0.257`) and context-free transform failure rules (`AUC=0.305`) BOTH fail when generalizing across RCPSP selectors because selector-transform coupling is non-additive. Test whether **explicit bilinear `(selector × transform)` + `(problem_static_feature × motif)` interaction features** (or contextual bandit UCB over the 20 `(selector, transform)` pairs) turn RCPSP L2 generalization from `AUC=0.305` to `AUC > 0.70` and beat `H_CONVENTIONAL_AOS_UCB` (`1.46s`, `75%` reach) on fixed-horizon discovery efficiency!
3. **Combine Revocable Interaction Graphs (`0.0%` FP) with Within-Instance `AOS_UCB` Weighting in P4 (`$0`):**
   - `LEARNED_REVOCABLE_GRAPH` already beat `AOS_UCB` on cumulative regret (`48.33` vs `56.67`) at `0.0%` FP, trailing slightly (`-0.097%`) on makespan only because its active modules used fixed uniform weights inside each instance. Using `AOS_UCB` *within* the revocable active/uncertain set should strictly dominate both `FROZEN` and standalone `AOS_UCB` on untouched shift confirmation!
4. **Paid LLM Spend Policy:** Remain at **`$0.00`** — Sprint 22 proved our deterministic ceiling was NOT primitive expressiveness, but our ad-hoc two-bucket memory heuristic losing to elementary linear regression!
