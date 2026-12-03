# Prometheus Sprint 18 — Final Results & External Review Report ("Adaptive Knowledge Plasticity & Cross-Domain Executable Transfer")

**Branch:** `sprint18/adaptive-knowledge-plasticity` (branched cleanly off `sprint17/executable-knowledge-composition @ afa2005f2`)  
**Date:** 2026-12-03  
**Total Sprint 18 Paid LLM Spend:** **`$0.0000` of `$20.00` proposed Stage 1 cap (`100.0%` preserved untouched via offline economic stop-gates & Option A `$0` confirmation!)**  
**Total Offline Compute:** `~1,232s` CPU (`~0.34` CPU-hours across Stage 0 P0–P5 [`707.6s`] + Stage 1 Option A single-shot untouched RCPSP confirmation [`524.9s`])  
**Frozen `rso/` & Prior Sprint Receipts (S1–S17):** `0` bytes modified (`24/24` deterministic SHA-256 manifests verified; `22/22` S16–S18 adversarial tests passing); Sprint 17 final external review logged verbatim at [`SPRINT17_FINAL_EXTERNAL_REVIEW_RETURN.md`](../../comp_sprint17_composition/receipts/SPRINT17_FINAL_EXTERNAL_REVIEW_RETURN.md)  
**Confirmation Suite Status:**
- `S18_RCPSP_CONFIRM_ID` (`N=36`) & `S18_RCPSP_CONFIRM_OOD` (`N=30`): **EVALUATED ONCE (SINGLE-SHOT, `$0.00`)** — [`S18_P4_RCPSP_CONFIRMATION_RECEIPT.json`](./S18_P4_RCPSP_CONFIRMATION_RECEIPT.json), [`S18_RCPSP_FINAL_EKG.json`](./S18_RCPSP_FINAL_EKG.json)
- `S18_SAT_CONFIRM_ID` (`N=36`) & `S18_SAT_CONFIRM_OOD` (`N=30`): **100% UNTOUCHED (LOCKED)**

---

## 1. Executive Verdict & Honest Pathway Decisions

| Research Pathway / Subsystem | Verdict | Exact Empirical Evidence & Honest Disqualifiers |
|---|---|---|
| **P0 Sprint 17 Closure & Lineage-Level Reanalysis** | **PROMOTE** | Verified all S17 EKGs (`S17_STAGE0_EKG.json`, `S17_FINAL_EKG.json` `0` errors), manifests, and spend (`$7.83 / $25.00`); preserved failed S17 OOD Wilcoxon gate (`p = 0.435`, `p_Holm = 1.0`) untouched. Correcting S17 P5A to **independent lineages (`N = 6 vs 6`, `924` exact permutations)** confirmed residual observations drove verified DEV improvements (`p = 0.0130`) and final DEV PAR-2 (`p = 0.00217`), while held-out `S17_VAL` `0.12s` PAR-2 was non-significant (`p = 0.366` residual obs; `p = 0.253` prior knowledge). |
| **P1 Adaptive Transition Observatory** | **PROMOTE** | Policy-versioned counterfactuals (`source_policy_digest` + drift detection) proved that `FROZEN_OBS` collapses to worse-than-random alignment (`0.4850`, dropping to `0.4492` by $S_3$) when architecture evolution changes the failure landscape (`clause_weight` positive rate jumps `0.000 → 0.267`). Under matched total CPU budgets, `PARTIAL_REFRESH` (`0.5416`, `4.22s`) and `ADAPTIVE_REFRESH` (`0.5352`, `4.17s`) cut observation CPU **`-41%`** vs. `FULL_REFRESH` (`0.5519`, `7.03s`) while preserving `80%–85%` of alignment gain. |
| **P2 Knowledge Plasticity Layer** | **PROMOTE INFRASTRUCTURE** | `PlasticKnowledgeGraph` strictly enforces epistemic/operational orthogonality (`DORMANT`/`DECAYED`/`SUPERSEDED` NEVER falsify factual validity; only `VerificationAuthority`-authenticated falsification receipts revoke and quarantine transitive dependents; `6/6` adversarial tests passing). Empirical revival audit on `S18_SAT_VAL` demonstrated **fail-safe verifier-gated revival**: reviving dormant `cw_40` on evolved `S1` regressed `-35.7%` and was safely caught and rolled back bit-for-bit without falsifying its contextual validity. |
| **P3 Controlled 5-Arm Cumulative Plasticity Factorial (SAT, `$0` Offline)** | **HOLD (DO NOT SPEND `$5` ON SAT LLM)** | Across `K = 6` independent lineages × `5` arms (`30` lineages × `3` cycles under matched total CPU budgets including observation costs), `ARM_D_ADAPTIVE_FRESH` achieved the best `12k`-flip DEV score (`6,829` vs `7,478` `FROZEN_AB` and `7,142` `ARM_A_MEMORYLESS`) and highest DEV productivity (`273.7` vs `134.3` disc/cpu-hr, `p = 0.139` NS), **yet on real wall-clock `S18_SAT_VAL` (`0.12s`, `86.7%` baseline), ALL 5 independent lineage-level contrasts were NULL (`p = 0.51–0.97`)** because Python per-step hook dispatch (`0.58×` throughput) erased flip-budget gains on wall-clock. **Cumulative intelligence & RSI remain strictly HELD.** |
| **P4 Cross-Domain Transfer — Non-SAT RCPSP (`$0` Offline + Single-Shot Untouched Confirmation)** | **PROMOTE INFRASTRUCTURE TRANSFER; HOLD ALGORITHMIC TRANSFER & PROMOTION GATE** | Shared `s17_expression_dsl` + `s17_ekg` + deterministic discovery transferred cleanly to exact-verified RCPSP (`100.0%` feasibility across all `6,270` confirmation schedules; `< 1%` modular overhead, `NOOP = 0.98–1.09×`; bit-for-bit `C`-removal verified on both ID & OOD). On untouched single-shot confirmation, **`ILS_PLUS_C_WINNER` (`perturb_rate = 0.30`) beat strong `ILS_LFT_FBI_BASE` significantly across all 6 budgets (`CONFIRM_ID 0.10s: +0.732%`, `CI [+0.401%, +1.104%]`, `27W/6L/3T`, global `p_perm_Holm = 0.0008`; `CONFIRM_OOD 0.20s: +0.502%`, `CI [+0.210%, +0.840%]`, `17W/8L/5T`, global `p_perm_Holm = 0.0168`)**, **YET fell below the pre-registered `>= 1.5%` makespan / `>= 8.0%` CPM gap practical promotion threshold on both splits (`HELD_BELOW_PRE_REGISTERED_THRESHOLD`)** as effect size decayed with instance size (`+1.55%` on `36..48`-job VAL → `+0.73%` on `40..52`-job ID → `+0.50%` on `56..72`-job OOD). **Crucially, `SAT_PRINCIPLES_TRANSFER_ONLY` was FALSIFIED on untouched larger instances** (`CONFIRM_ID 0.10s: -0.073%`, `p_Holm = 0.757`; `CONFIRM_OOD 0.10s: -0.392%`, `p_perm = 0.015` degradation; `CONFIRM_OOD 0.20s: -0.255%`, `p_Holm = 0.298`) — decisively separating confirmed **infrastructure transfer** from unconfirmed **cross-domain algorithmic transfer**. |
| **P5 Cognitive Resource Allocator (`$0`)** | **PROMOTE (WITH COLD-START REFINEMENT)** | Across `90` paired multi-domain campaigns grounded in real measured S17 SAT + S18 RCPSP + shifted-regime pools, `ADAPTIVE_UCB_ALLOCATOR` beat `FIXED_EXACT_TIER1` (`+8.2%`, `p = 0.0047`), `FIXED_SYMBOLIC_TIER2` (`+196%`, `p = 0.00033`), `FIXED_EVOLUTIONARY_TIER3` (`+5.7%`, `p = 0.00033`), and `RANDOM_ROUTING` (`+15.6%`, `p = 0.00033`). On small total budgets (`12` units), `CHEAPEST_FIRST` held a `+2.6%` (`p = 0.040`) overall productivity edge because UCB paid 1 mandatory cold-start probe on expensive `NEURAL_LLM_EMPIRICAL`, while `ADAPTIVE_UCB` beat `CHEAPEST_FIRST` on `RCPSP_DOMAIN`, `SHIFTED_REGIME_DOMAIN`, and best verified gain (`+0.12`). |
| **Level 4B, Level 5, Heterogeneous Superiority & RSI** | **HOLD** | Explicitly NOT claimed; `$20.00` Stage 1 paid budget preserved `100%` untouched. |

---

## 2. Fresh Disjoint Suites & Compute Accounting (`$0.00` Paid Spend)

- **Fresh `S18_SAT` Suites (`0` overlap with S16 & S17):**
  - `S18_SAT_DEV` (`N=24`): `5505dc42e37eee4b53c077a2e8274fc2b29202bf530baaaa88aeb87341c04875`
  - `S18_SAT_VAL` (`N=30`): `58bd28f539c7873a83ff35b9d1b17782f670fda769fdf26dab50121f4507f182`
  - `S18_SAT_CONFIRM_ID` (`N=36`): `1ec6b52f0155581a853abfb4304b3f9f0b98a9f2b977270f3690417f2372cfa8` *(LOCKED)*
  - `S18_SAT_CONFIRM_OOD` (`N=30`): `7d792a1768d0c036e3918d93c99268bc0eedb0df979116cc0e880a9cfb1fb848` *(LOCKED)*
- **Fresh `S18_RCPSP` Suites (Non-SAT 4-Resource Precedence DAG Scheduling):**
  - `S18_RCPSP_DEV` (`N=24`, `36..48` jobs): `6abaa12bbfa8dbe4c3684525e57cee607af5fc69ac245b4b86c41255db0816ff`
  - `S18_RCPSP_VAL` (`N=30`, `36..48` jobs): `b9c637192c2ecdf1ffcbc641856a22984cecfd9ef6088c459d5a19ceae04b20c`
  - `S18_RCPSP_CONFIRM_ID` (`N=36`, `40..52` jobs): `c2088a2ea39d4cec826daa007bf3c046aa5b6dd4ef283e8d88ff1304ebae2a24` *(EVALUATED ONCE — OPTION A)*
  - `S18_RCPSP_CONFIRM_OOD` (`N=30`, `56..72` jobs): `8dfa6bb00d46ab87035bba5ac8ef9042a16cfb4bc5745b9b6f1585bf5921fa33` *(EVALUATED ONCE — OPTION A)*

| Work Package | Receipt File | Paid USD | CPU Time | Status |
|---|---|---:|---:|---|
| P0 Scientific Closure | `S18_P0_CLOSURE_RECEIPT.json` | `$0.0000` | `3.3s` | **COMPLETE** |
| P1 Adaptive Observatory | `S18_P1_OBSERVATORY_RECEIPT.json` | `$0.0000` | `26.1s` | **COMPLETE** |
| P2 Knowledge Plasticity | `S18_P2_PLASTICITY_RECEIPT.json` | `$0.0000` | `24.2s` | **COMPLETE** |
| P3 Offline 5-Arm Factorial (`30` lineages) | `S18_P3_OFFLINE_FACTORIAL_RECEIPT.json` | `$0.0000` | `409.5s` | **COMPLETE** |
| P4 RCPSP Cross-Domain Transfer (DEV/VAL) | `S18_P4_RCPSP_OFFLINE_RECEIPT.json` | `$0.0000` | `242.2s` | **COMPLETE** |
| P5 Cognitive Resource Allocator | `S18_P5_ALLOCATOR_RECEIPT.json` | `$0.0000` | `0.3s` | **COMPLETE** |
| S18 Adversarial Verification Suite (`7/7`) | `tests/test_s18_adversarial.py` | `$0.0000` | `2.0s` | **7/7 PASSED** |
| Stage 1 Option A: Single-Shot RCPSP Confirmation | `S18_P4_RCPSP_CONFIRMATION_RECEIPT.json` | `$0.0000` | `524.9s` | **COMPLETE (SINGLE-SHOT)** |
| **Total Sprint 18 (Stage 0 + Stage 1 Option A)** | | **`$0.0000`** | **`1,232.5s`** | **`$20.00` Cap 100% Preserved** |

---

## 3. Detailed Empirical Tables (Stage 0)

### 3.1 P0 — Independent Lineage-Level Reanalysis of Sprint 17 P5A (`N = 6 vs N = 6`, `924` Exact Permutations)
| S17 P5A Contrast (Independent Lineages Only) | Mean A | Mean B | Diff (`A - B`) | Exact Two-Sided `p` | Honest Verdict |
|---|---:|---:|---:|---:|---|
| Residual Obs (Yes vs No) → Verified DEV Improvements | `2.167` | `0.333` | `+1.833` | **`0.01299`** | Confirmed at lineage level |
| Residual Obs (Yes vs No) → Final DEV PAR-2 (`0.04s`) | `0.02453s` | `0.02815s` | `-0.00361s` | **`0.00217`** | Confirmed at lineage level |
| Residual Obs (Yes vs No) → Held-Out `S17_VAL` `0.12s` PAR-2 | `0.07090s` | `0.07372s` | `-0.00283s` | `0.36580` (NS) | **Null on VAL at N=6** |
| Prior Knowledge (Yes vs No) → Held-Out `S17_VAL` `0.12s` PAR-2 | `0.07412s` | `0.07050s` | `+0.00361s` | `0.25325` (NS) | **Null on VAL at N=6** |

### 3.2 P1 — Observation Refresh Policies Under Matched Total CPU Budget (`16.0s` across 4 Evolving Stages)
| Refresh Strategy | Obs CPU (`%` Budget) | Remaining Search CPU | Evolved Alignment ($S_1..S_3$) | `S3` Alignment (`cw_pos = 0.267`) |
|---|---:|---:|---:|---:|
| `FROZEN_OBS` *(stale $S_0$)* | `3.42s` (`21.4%`) | `12.58s` | **`0.4850`** *(worse than random!)* | `0.4492` |
| `FULL_REFRESH` | `7.03s` (`44.0%`) | `8.97s` | **`0.5519`** | `0.5607` |
| `PARTIAL_REFRESH` *(top-2 drifted hooks)* | `4.22s` (`26.4%`) | `11.78s` | `0.5416` | `0.5369` |
| **`ADAPTIVE_REFRESH`** *(drift-gated targeted)* | **`4.17s` (`26.1%`)** | **`11.83s`** | `0.5352` | `0.5151` |

### 3.3 P3 — Controlled 5-Arm Deterministic Cumulative Plasticity Factorial (`K = 6` Independent Lineages/Arm, `$0`)
| Arm (`K = 6` Independent Lineages × `3` Cycles) | Mean Obs CPU | Mean Impr/Lin | Disc/CPU-hr | Mean DEV `12k` Flips | Mean `S18_SAT_VAL` `0.12s` PAR-2 (Sol, vs `FROZEN_AB`) |
|---|---:|---:|---:|---:|---|
| `FROZEN_AB` *(ref)* | — | — | — | `7,477.7` | `0.0469s` (`86.7%`, `0.00%`) |
| `ARM_A_MEMORYLESS_FRESH` | `1.62s` | `0.50` | `134.3` | `7,142.4` | `0.0470s` (`86.2%`, `-0.26%`) |
| `ARM_B_ACCUMULATED_FROZEN` | `1.47s` | `1.00` | `271.8` | `6,926.3` | `0.0473s` (`86.0%`, `-0.84%`) |
| `ARM_C_ACCUMULATED_FRESH` | `2.30s` | `0.67` | `185.8` | `7,083.5` | `0.0452s` (`87.1%`, `+3.65%`) |
| `ARM_D_ADAPTIVE_FRESH` | `1.56s` | `1.00` | **`273.7`** | **`6,829.0`** | `0.0479s` (`85.9%`, `-2.10%`) |
| `ARM_R_RESET_EXPLANATORY` *(reset ctrl)* | `1.47s` | `1.00` | `250.6` | `7,094.6` | `0.0457s` (`87.0%`, `+2.60%`) |

*All 5 pre-registered independent lineage-level permutation contrasts on `S18_SAT_VAL` `0.12s` PAR-2 were non-significant (`p = 0.51–0.97`); `D vs A` discovery productivity was directional (`+139.4` disc/hr, `p = 0.1385`, NS at `N = 6`).*

### 3.4 P4 — Non-SAT RCPSP Cross-Domain Transfer on `S18_RCPSP_VAL` (`N = 30`, `5` Seeds = `150` Runs, `100%` Exact Feasibility)
| Method (`S18_RCPSP_VAL`) | `0.05s` Makespan (Gap) | **`0.10s` Makespan (Gap)** | Fixed `60` Iters Makespan | `0.10s` Paired vs. `ILS_LFT_FBI` (`95% CI`, `W/L/T`, `p_perm`) |
|---|---:|---:|---:|---|
| `SSGS_EST` / `SSGS_LFT` / `SSGS_GRPW` | `135.7` / `128.5` / `127.3` | — | — | *Single-pass classic baselines* |
| `SSGS_LFT_FBI` *(Li & Willis 1992)* | `124.13` (`43.40`) | — | — | *Single-pass + FBI baseline* |
| `ILS_LFT_FBI_BASE` *(frozen metaheuristic)* | `117.95` (`37.21`) | `117.13` (`36.40`) | `118.76` | *Reference (`0.00%`; `NOOP = 1.008×` throughput!)* |
| `ILS_NOOP_HOOK` *(modular overhead ctrl)* | `117.91` (`37.17`) | `117.11` (`36.38`) | `118.76` | *`< 1%` overhead; bit-for-bit fixed-iter match!* |
| **`ILS_PLUS_C_WINNER`** (`perturb_rate = 0.3`) | **`116.41` (`35.67`)** | **`115.32` (`34.59`)** | **`117.19`** | **`+1.548%` (`[+0.983%, +2.249%]`, `+4.98%` gap, `26W/1L/3T`, `p=0.0005`)** |
| **`SAT_PRINCIPLES_TRANSFER_ONLY`** *(0 RCPSP vars)* | `117.49` (`36.76`) | **`116.19` (`35.46`)** | `118.17` | **`+0.803%` (`[+0.334%, +1.323%]`, `+2.58%` gap, `19W/8L/3T`, `p=0.0050`)** |

### 3.5 P5 — Cognitive Resource Allocator (`90` Paired Multi-Domain Campaigns: SAT + RCPSP + Shifted Regime)
| Contrast (`ADAPTIVE_UCB_ALLOCATOR` vs. Baseline) | Productivity Delta (`Rel %`) | Best Gain Delta | Paired Permutation `p` |
|---|---:|---:|---:|
| vs. `FIXED_EXACT_TIER1` | **`+0.1681` (`+8.2%`)** | **`+2.07`** | **`0.00467`** |
| vs. `FIXED_SYMBOLIC_TIER2` | **`+1.4600` (`+196.0%`)** | **`+10.25`** | **`0.00033`** |
| vs. `FIXED_EVOLUTIONARY_TIER3` | **`+0.1194` (`+5.7%`)** | `+0.01` | **`0.00033`** |
| vs. `RANDOM_ROUTING` | **`+0.2972` (`+15.6%`)** | **`+0.84`** | **`0.00033`** |
| vs. `CHEAPEST_FIRST` *(with 3-zero saturation switch)* | `-0.0583` (`-2.6%`) | `+0.12` | `0.03999` *(cold-start LLM tax on SAT)* |

### 3.6 Stage 1 Option A (`$0.00` Spend) — Single-Shot Untouched RCPSP Confirmation (`S18_RCPSP_CONFIRM_ID` & `S18_RCPSP_CONFIRM_OOD`)

**Receipt:** [`S18_P4_RCPSP_CONFIRMATION_RECEIPT.json`](./S18_P4_RCPSP_CONFIRMATION_RECEIPT.json)  
**Final RCPSP EKG:** [`S18_RCPSP_FINAL_EKG.json`](./S18_RCPSP_FINAL_EKG.json) (`7` artifacts, `verify_graph_integrity() == True`, `0` errors, digest `1febfe4b22e050ee2a0dae6a8d2b13dd4a92ea118483e800e60c6d61b022c241`)  
**Feasibility & Controls:** `100.0%` exact precedence & resource-capacity feasibility across all `6,270` confirmation schedules (`0` violations); bit-for-bit `C`-removal verified on BOTH `S18_RCPSP_CONFIRM_ID[0]` and `S18_RCPSP_CONFIRM_OOD[0]` (`exact_c_removal_verified = {ID: True, OOD: True}` and exact fixed-iter makespan identity `131.794 == 131.794` ID, `174.773 == 174.773` OOD).

#### A. Untouched `S18_RCPSP_CONFIRM_ID` (`N = 36`, `40..52` Jobs, `5` Seeds = `180` Runs/Config)
*Classic single-pass baselines (`0` ILS iterations): `SSGS_EST = 151.222 (gap 65.417)`, `SSGS_MTS = 143.528 (57.722)`, `SSGS_LFT = 143.250 (57.444)`, `SSGS_GRPW = 142.833 (57.028)`, `SSGS_LFT_FBI = 137.806 (52.000)`.*

| Method (`S18_RCPSP_CONFIRM_ID`) | `0.05s` Mk (Gap) | **`0.10s` Mk (Gap)** *(Primary)* | Fixed `60` Iters Mk | `0.10s` Paired vs. `ILS_LFT_FBI_BASE` (`95% CI`, CPM Gap, `W/L/T`, `p_perm`, `p_Holm`, `p_wilc`) |
|---|---:|---:|---:|---|
| `ILS_LFT_FBI_BASE` *(frozen strong baseline)* | `130.972` (`45.167`) | `129.817` (`44.011`) | `131.794` | *Reference (`0.00%`; `NOOP = 1.0016×` throughput at `0.10s`)* |
| `ILS_NOOP_HOOK` *(modular overhead ctrl)* | `130.978` (`45.172`) | `129.822` (`44.017`) | `131.794` | *`0.9797×–1.0016×` wall throughput; bit-for-bit fixed-iter match* |
| `ILS_PLUS_C_REMOVED` *(reversibility ctrl)* | `131.000` (`45.194`) | `129.806` (`44.000`) | `131.794` | *Bit-for-bit trajectory & schedule recovery verified* |
| `ILS_WRONG_C` *(negative causal ctrl)* | `135.372` (`49.567`) | `134.889` (`49.083`) | `135.717` | *Severe regression (`ILS_PLUS_C_WINNER` beats it by `+4.465%`, `p=0.0005`)* |
| **`ILS_PLUS_C_WINNER`** (`perturb = 0.30`) | **`129.889` (`44.083`)** | **`128.867` (`43.061`)** | **`130.428`** | **`+0.732%` (`[+0.401%, +1.104%]`, `+2.16%` gap, `27W/6L/3T`, `p=0.0002`, `p_Holm=0.0008`, `p_wilc=0.000111`)** *(Stat. sig., `< 1.5%` gate)* |
| **`SAT_PRINCIPLES_TRANSFER_ONLY`** | `131.033` (`45.228`) | `129.911` (`44.106`) | `131.606` | **`-0.073%` (`[-0.457%, +0.333%]`, `-0.21%` gap, `12W/21L/3T`, `p=0.757`, `p_Holm=0.757`, `p_wilc=0.230`)** *(NULL — failed to generalize)* |

*Additional `ILS_PLUS_C_WINNER` ID budgets: `0.05s = +0.827%` (`[+0.523%, +1.172%]`, `27W/4L/5T`, `p=0.0002`); `fixed_60_iters = +1.037%` (`[+0.700%, +1.390%]`, `30W/4L/2T`, `p=0.0002`); vs `ILS_NOOP_HOOK (0.10s) = +0.736%` (`p=0.0005`).*

#### B. Untouched `S18_RCPSP_CONFIRM_OOD` (`N = 30`, `56..72` Jobs, `5` Seeds = `150` Runs/Config)
*Classic single-pass baselines (`0` ILS iterations): `SSGS_EST = 201.133 (gap 82.600)`, `SSGS_MTS = 191.567 (73.033)`, `SSGS_LFT = 190.433 (71.900)`, `SSGS_GRPW = 189.400 (70.867)`, `SSGS_LFT_FBI = 183.100 (64.567)`.*

| Method (`S18_RCPSP_CONFIRM_OOD`) | `0.10s` Mk (Gap) | **`0.20s` Mk (Gap)** *(Primary)* | Fixed `60` Iters Mk | `0.20s` Paired vs. `ILS_LFT_FBI_BASE` (`95% CI`, CPM Gap, `W/L/T`, `p_perm`, `p_Holm`, `p_wilc`) |
|---|---:|---:|---:|---|
| `ILS_LFT_FBI_BASE` *(frozen strong baseline)* | `173.293` (`54.760`) | `172.600` (`54.067`) | `174.773` | *Reference (`0.00%`; `NOOP = 1.094×` throughput at `0.20s`)* |
| `ILS_NOOP_HOOK` *(modular overhead ctrl)* | `173.400` (`54.867`) | `172.447` (`53.913`) | `174.773` | *`0.9575×–1.094×` wall throughput; bit-for-bit fixed-iter match* |
| `ILS_PLUS_C_REMOVED` *(reversibility ctrl)* | `173.333` (`54.800`) | `172.653` (`54.120`) | `174.773` | *Bit-for-bit trajectory & schedule recovery verified* |
| `ILS_WRONG_C` *(negative causal ctrl)* | `178.847` (`60.313`) | `178.473` (`59.940`) | `179.653` | *Severe regression (`ILS_PLUS_C_WINNER` beats it by `+3.776%`, `p=0.0005`)* |
| **`ILS_PLUS_C_WINNER`** (`perturb = 0.30`) | **`172.253` (`53.720`)** | **`171.733` (`53.200`)** | **`173.627`** | **`+0.502%` (`[+0.210%, +0.840%]`, `+1.60%` gap, `17W/8L/5T`, `p=0.0056`, `p_Holm=0.0168`, `p_wilc=0.008576`)** *(Stat. sig., `< 1.5%` gate)* |
| **`SAT_PRINCIPLES_TRANSFER_ONLY`** | `173.973` (`55.440`) | `173.040` (`54.507`) | `175.147` | **`-0.255%` (`[-0.576%, +0.074%]`, `-0.81%` gap, `8W/19L/3T`, `p=0.149`, `p_Holm=0.298`, `p_wilc=0.077`)** *(REGRESSION at `0.10s`: `-0.392%`, `p=0.015`!)* |

*Additional `ILS_PLUS_C_WINNER` OOD budgets: `0.10s = +0.600%` (`[+0.345%, +0.868%]`, `21W/5L/4T`, `p=0.0002`); `fixed_60_iters = +0.656%` (`[+0.374%, +0.955%]`, `23W/4L/3T`, `p=0.0002`); vs `ILS_NOOP_HOOK (0.20s) = +0.414%` (`p=0.010`).*

#### C. `VerificationAuthority` Promotion Decisions (Pre-Registered Gates Preserved Untouched)
- **`ILS_PLUS_C_WINNER`** (`rcpt_d3bdcf5aaf8da10251b61b77`): **`HELD_BELOW_PRE_REGISTERED_THRESHOLD`** — passed exact feasibility (`100%`), bootstrap 95% CI exclusion of zero, and global Holm–Bonferroni (`p_Holm = 0.0008` ID, `0.0168` OOD) on both splits, **but failed the pre-registered practical magnitude gate (`>= 1.5%` makespan OR `>= 8.0%` CPM gap)** (`+0.732%` ID, `+0.502%` OOD). We do **not** lower the pre-registered threshold retrospectively.
- **`SAT_PRINCIPLES_TRANSFER_ONLY`** (`rcpt_7e7f1eff3a73e2d6d5ad004d`): **`HELD_BELOW_PRE_REGISTERED_THRESHOLD`** — **falsified** on untouched larger schedules (`-0.073%` ID, `-0.392%` OOD `0.10s` [`p=0.015`], `-0.255%` OOD `0.20s`). The fixed `30`-iteration SAT restart trigger prematurely disrupted partially optimized schedules on larger `56..72`-job RCPSP DAGs.

---

## 4. Scientific Synthesis, Economic Discipline & Next-Sprint Readiness (`$0.00` Spent / `$20.00` Preserved)

1. **Why `$0.00` Paid Spend Was the Right Scientific Decision:**
   - On SAT (P3), Stage 0 offline testing showed that Python per-step DSL hook dispatch (`0.58×` wall-clock throughput) masked real flip-budget gains (`6,829` vs `7,478` flips) on wall-clock `S18_SAT_VAL`. Spending `$5` on SAT LLMs before removing the Python dispatch tax would have been scientifically wasted.
   - On RCPSP (P4), single-shot untouched confirmation delivered two crystal-clear, high-value findings at `$0.00` paid cost:
     1. **Infrastructure transfer works cleanly across domains:** The shared restricted DSL, typed hook architecture (`NOOP = 0.98–1.09×`), exact verifier, tamper-evident EKG, and deterministic discovery transferred to a completely non-SAT scheduling domain and produced statistically significant (`p_Holm = 0.0008` ID, `0.0168` OOD), `100%` feasible, bit-for-bit reversible gains across all 6 confirmation regimes—while faithfully holding promotion because a simple perturbation-rate tune (`0.15 → 0.30`) yielded `+0.50%–+0.73%` rather than clearing the ambitious `>= 1.5%` threshold on larger `40..72`-job instances.
     2. **Cross-domain algorithmic transfer was honestly falsified on larger untouched instances:** What looked like `+0.803%` transfer on `36..48`-job `S18_RCPSP_VAL` collapsed to `-0.073%` (ID) and `-0.392%` (OOD `0.10s`) when instance scale increased—proving why scale-shifted untouched OOD confirmation is non-negotiable.
2. **Concrete Engineering & Research Prerequisites for Sprint 19 (and Optional `$5` P4 Exploration):**
   - **Compiled Verifier-Owned DSL Execution (C/Cython/Numba VM, `$0`):** Eliminating the `0.58×` Python per-step hook tax on SAT is the #1 systems unlock so that flip-budget gains (`ARM_D_ADAPTIVE_FRESH` `-8.7%` flips, `2×` DEV discovery productivity) can translate directly into wall-clock SAT improvements.
   - **Richer Domain-Structural RCPSP Hooks (Optional `$5.00` Blinded RCPSP Trial or Sprint 19):** Constant perturbation rate (`0.30`) hits a diminishing-returns ceiling (`+0.50%` on `56..72` jobs). Clearing `>= 1.5%` on large RCPSP instances (and advancing toward Dyson Swarm scheduling) will require structural hooks over critical-path slack, resource-profile peaks, and scale-normalized restart budgets rather than fixed-iteration constants.
   - **Untouched Sealed Reserve:** `S18_SAT_CONFIRM_ID` and `S18_SAT_CONFIRM_OOD` remain `100%` untouched, and the full `$20.00` Stage 1 paid budget remains `100%` unspent.
