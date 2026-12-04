# Project Prometheus — Sprint 20 External Review Packet & Final Report
## "Composable Structural Intelligence and Cumulative Sagacity"

**Branch:** `sprint20/composable-structural-intelligence` (branched cleanly off `sprint19/structural-knowledge-translation @ b9a409208`)  
**Date:** 2026-12-04  
**Total Sprint 20 Paid LLM Expenditure:** **`$0.0000`** (`100%` deterministic CPU; zero LLM adjudication)  
**Total Offline Compute:** `~1,724s` wall (`~28.7 min`, well inside the 2-hour pilot cap)  
**Frozen `rso/` & Prior Sprint Receipts (S1–S19):** `0` bytes modified  
**Preserved Untouched Confirmation Reserves:**
- Historical SAT reserves: **`S18_SAT_CONFIRM_ID`**, **`S18_SAT_CONFIRM_OOD`** (`100%` UNTOUCHED)
- Sprint 20 RCPSP reserves: **`S20_RCPSP_CONFIRM_ID`**, **`S20_RCPSP_CONFIRM_OOD`** (`100%` PRESERVED UNTOUCHED per P6 reserve rule!)
- Sprint 20 Shift reserves: **`S20_SHIFT_CONFIRM_A_TIGHT_BOT`**, **`S20_SHIFT_CONFIRM_B_DEEP_SPARSE`**, **`S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED`** (`100%` PRESERVED UNTOUCHED per P6 reserve rule!)

**Tamper-Evident Final EKG:** [`S20_FINAL_EKG.json`](./S20_FINAL_EKG.json) (`8` artifacts, `verify_graph_integrity() == True`, `0` errors)

---

## 1. Executive Scorecard — Six Independently Adjudicated Claim Families

| Claim Family / Work Package | Honest Verdict | Exact Empirical Evidence & Disqualifiers |
|---|---|---|
| **P0 Sprint 19 Closure & Attribution Audit** | **PROMOTE** | Verified all S19 receipts & EKG (`0` errors). **Honest downgrade of S19 `+0.291%` OOD edge (`ARM_E vs ARM_G_16`):** fails 2-split & 6-contrast Holm (`p_Holm = 0.0768`) AND suffered grammar asymmetry (`ARM_G_16` omitted `s19_restart_gate`). **Bootstrap stability (`2,000` resamples on fresh S20 DEV):** `structure_preservation` (`P_opp = 99.3%`) and `search_stagnation` (`P_opp = 98.5%`) confirmed as rock-solid polarity reversals; `constraint_pressure` (`28.2%`) and `marginal_improvement` (`69.7%`) were NOT stable. **C-vs-VM factorization:** `29.04× = 25.62×` C kernel `× 1.134×` compiled VM modular retention (`95.0%` vs `83.8%` Python). |
| **Claim Family 1 — Structural Operator VM Integrity (`P1`)** | **`VERIFIED_AUTHENTICATED`** | Typed, bounded transactional Structural Operator DSL & VM (`11` RCPSP + `6` SAT primitives, `MAX_SEQ_LEN=6`, `MAX_PRIM_WORK=24`) with independent reference interpreter. **`0` differential errors** across RCPSP/SAT differential + Hypothesis fuzz tests; `6/6` malformed/over-budget programs rejected; exact transactional rollback verified; `100%` exact RCPSP feasibility & SAT witness verification (never claiming UNSAT on failed search). |
| **Claim Family 2 — Practical Optimization Gate (`>=1.5%` mk / `>=8%` gap)** | **`HELD_RESERVE_PRESERVED`** | Once operator-access was matched on `S20_RCPSP_VAL` (`N=30`, `0.12s`), fixed round-robin `ARM_B` over `{M0..M5}` scored **`+1.72%`** vs `ILS` (`p=0.00033`, beating matched `ARM_C_AOS` by `+0.41%`, `p=0.032`), **but did not beat frozen S19 `ALNS` (`+2.06%`)**, and DEV-selected `ARM_G` (`+1.09%`) fell below `1.5%`. Per P6 contract, `S20_RCPSP_CONFIRM_ID/OOD` preserved untouched! |
| **Claim Family 3 — Structural Composition Advantage (`P3`)** | **`HELD_RESERVE_PRESERVED`** | Complete **`2^6 = 64` subset factorial** on `S20_RCPSP_DEV` discovered genuine **super-additive synergy** (`M1 [-0.17%] + M2 [-0.35%] -> +0.29%`, `+0.46%` emergence; `M3 + M4 -> +1.51%`, `+0.22%` synergy) AND strong **antagonism** (`M3 + M5 -> -0.67%` below `M3` alone!). However, DEV-selected `ARM_G` (`101101`) overfit 2-seed `0.035s` DEV and lost on held-out `S20_RCPSP_VAL` (`+1.09%` vs `+1.31%` matched AOS and `+1.72%` full round-robin `ARM_B`). |
| **Claim Family 4 — Cross-Domain Transfer Under Matched Primitives (`P2`)** | **`HELD_RESERVE_PRESERVED`** | Under strictly matched primitives and applicability grammars on `S20_RCPSP_VAL`: source-translated `ARM_E` beat shuffled `ARM_F` by **`+1.054%` (`p=0.0007`)**, **but LOST to grammar-matched target-only `ARM_D` (`+1.45%` vs `+0.96%`, `-0.489%`, `p=0.021`)** because SAT-derived templates excluded `RANDOM_WINDOW + SLACK` (the strongest native RCPSP primitive!). |
| **Claim Family 5 — Multi-Module Selective Plasticity (`P4`, `A→B→C→A`)** | **`HELD_RESERVE_PRESERVED`** | Mechanically clean (`1–2` inst shift detection, `0` orphan/incompatibility violations, `100%` unrelated invariant preservation, `1` activation rollback cleanly separated from `3,650` search rollbacks, `65.3%` CPU savings vs rediscovery). **Falsified on DEV performance:** single-instance `0.0175s` shift probing caused `26.6%` FP deactivation and lost to continuous `CONVENTIONAL_AOS_UCB` (`199.73` vs `199.08`), while Regime B (`RS=0.75`) already hit exact CPM optimality on iter 0. Shift reserves preserved untouched! |
| **Claim Family 6 — Cumulative Discovery (`P5: S20-CDE-01`, 5 Gens)** | **`HELD` (DIRECTIONAL #1, NS VS MEMORYLESS)** | Across `4` lineages × `5` sequential distinct families (`G2..G5`, frozen generation snapshots, censored-run & amortized prior-CPU accounting): **`CUMULATIVE_TRANSLATED` ranked #1 across all 6 arms** (`50%` reach, `6.94` evals, `11.93s` amort CPU, `+1.50%` gain, `6.44` failed cands), **significantly beating Frozen (`+30.2%` gain `p=0.009`), AOS (`+52.9%` gain `p=0.00075`), and Shuffled History (`+27.5%` fewer evals `p=0.026`, `+22.6%` less amort CPU `p=0.040`)**, **YET its directional `+11.9%` eval / `+5.7%` amort-CPU edge over `MEMORYLESS` (`6.94` vs `7.88` evals, `11.93s` vs `12.65s`) was NOT statistically significant (`p=0.371` / `0.610`)**, and pure `TARGET_ONLY_CUMULATIVE` (`8.12` evals, `-3.2%`, `p=0.823`) did not beat memoryless! |

---

## 2. Detailed Empirical Tables (Deliverables 1–10)

### 2.1 P0 — Sprint 19 Closure, Polarity Bootstrap Stability & C-Kernel vs VM Factorization
**Receipt:** [`S20_P0_CLOSURE_AUDIT_RECEIPT.json`](./S20_P0_CLOSURE_AUDIT_RECEIPT.json)
- **Sprint 19 `+0.291%` OOD (`ARM_E vs ARM_G_16`) Reclassification:** `EXPLORATORY_ONLY_FAILS_MULTIPLICITY_AND_GRAMMAR_ASYMMETRY` (`raw p = 0.0384`, `2-split Holm p = 0.0768`, `6-contrast Holm p = 0.0768`; `ARM_G_16` omitted `s19_restart_gate` while `ARM_E` included it).
- **2,000-Resample Polarity Stability on Fresh S20 DEV:**
  - `structure_preservation`: SAT `r = -0.249 [-0.418, -0.076]` vs RCPSP `r = +0.130 [+0.030, +0.207]` → **`P(opp) = 0.993` (`STABLE`)**
  - `search_stagnation`: SAT `r = +0.157 [+0.060, +0.252]` vs RCPSP `r = -0.125 [-0.243, -0.013]` → **`P(opp) = 0.985` (`STABLE`)**
  - `constraint_pressure` (`P=0.282`), `structural_criticality` (`P=0.254`), `neighborhood_mobility` (`P=0.502`), `marginal_improvement_rate` (`P=0.697`): **NOT stable across fresh S20 PSPLIB distributions.**
- **Speedup Decomposition (`S20_SAT_DEV`):** `Python Base = 319k flips/s`, `Python Active Interp = 267k (83.8% retention)`, `C Base Hardcoded = 8.18M flips/s` (**`25.62×` C-kernel factor**), `C Active VM = 7.76M flips/s` (**`95.0%` retention = `1.134×` VM modular efficiency gain**; combined `29.04×`).

### 2.2 P2 & P3 — Complete `2^6 = 64` Subset Factorial & Operator-Matched `S20_RCPSP_VAL` (`N=30`, `5` Seeds, `0.12s`)
**Receipt:** [`S20_P2_P3_COMPOSITION_VAL_RECEIPT.json`](./S20_P2_P3_COMPOSITION_VAL_RECEIPT.json)
- **64-Subset DEV Factorial Highlights (`107.2s` CPU):**
  - *Super-additive emergence:* `M1_BOT_LFT (-0.17%) + M2_CRIT_REINSERT (-0.35%) → +0.29%` (**`+0.46%`** above best constituent!).
  - *Positive synergy:* `M3_RAND_SLACK (+1.29%) + M4_STAG_ESCAPE (+0.46%) → +1.51%` (**`+0.22%`** synergy!).
  - *Verified antagonism:* `M3_RAND_SLACK (+1.29%) + M5_ADJ_REFINE (-0.30%) → +0.61%` (**`-0.67%`** harmful interference!).

| Arm (`S20_RCPSP_VAL`, `0.12s`, `100%` Exact Feasibility) | Mean Mk | Prim Work | vs `ILS` (`p`) | vs `S19 ALNS` (`p`) | vs Matched `AOS` (`p`) | vs Best Single (`p`) |
|---|---:|---:|---:|---:|---:|---:|
| `ARM_A1_S19_ILS_BASE` | `190.79` | `1,899` | `BASE` | — | — | — |
| `ARM_A2_S19_ALNS_BASE` *(literature)* | **`186.87`** | `1,833` | **`+2.06%` (`0.0003`)** | `0.00%` | `+0.75%` (`0.0007`) | `+0.81%` (`0.0013`) |
| **`ARM_B_FIXED_PRIM_PORTFOLIO`** *(all 6 RR)* | **`187.51`** | `1,756` | **`+1.72%` (`0.0003`)** | `-0.34%` (`0.129`) | **`+0.41%` (`0.032`)** | `+0.47%` (`0.112`) |
| `ARM_C_MATCHED_AOS_UCB` *(same 6 prims)* | `188.29` | `1,707` | `+1.31%` (`0.0003`) | `-0.76%` (`0.0007`) | `0.00%` | `+0.05%` (`0.808`) |
| `ARM_D_TARGET_ONLY_SYNTH` *(matched 16 evals)* | `188.03` | `1,712` | `+1.45%` (`0.0003`) | `-0.62%` (`0.014`) | `+0.14%` (`0.498`) | `+0.19%` (`0.440`) |
| `ARM_E_SOURCE_TRANSLATED` *(matched 16 evals)* | `188.95` | `1,711` | `+0.96%` (`0.0003`) | `-1.11%` (`0.0003`) | `-0.35%` (`0.025`) | `-0.30%` (`0.203`) |
| `ARM_F_SHUFFLED_SOURCE_CTRL` *(matched 16 evals)* | `190.97` | `1,358` | `-0.09%` (`0.537`) | `-2.19%` (`0.0003`) | `-1.42%` (`0.0003`) | `-1.37%` (`0.0003`) |
| `ARM_G_COMPOSED_FACTORIAL` *(`101101`)* | `188.72` | `1,626` | `+1.09%` (`0.0003`) | `-0.99%` (`0.0003`) | `-0.23%` (`0.256`) | `-0.17%` (`0.434`) |
| `ARM_SINGLE_BEST_CONSTITUENT` *(`M3`)* | `188.39` | `1,749` | `+1.26%` (`0.0003`) | `-0.81%` (`0.0013`) | `-0.05%` (`0.808`) | `0.00%` |

### 2.3 P5 — `S20-CDE-01`: 5-Generation Sequential Cumulative Discovery (`G2..G5`, `4` Lineages × `6` Arms)
**Receipt:** [`S20_P5_CDE_01_RECEIPT.json`](./S20_P5_CDE_01_RECEIPT.json)

| Discovery Arm (`G2..G5`, Frozen Threshold `tau_t = -1.60%` vs `ILS`) | Reach Rate | Censored Evals | Amortized CPU (incl. Prior) | Mean Best Gain | Failed Cands |
|---|---:|---:|---:|---:|---:|
| **`CUMULATIVE_TRANSLATED`** *(SAT prior + archive)* | **`50.0%`** | **`6.94`** | **`11.93s`** | **`+1.50%`** | **`6.44`** |
| `MEMORYLESS_DISCOVERY` | `50.0%` | `7.88` | `12.65s` | `+1.41%` | `7.38` |
| `TARGET_ONLY_CUMULATIVE` | `43.8%` | `8.12` | `13.08s` | `+1.42%` | `7.69` |
| `SHUFFLED_HISTORICAL_KNOWLEDGE` | `43.8%` | `9.56` | `15.41s` | `+1.41%` | `9.12` |
| `CONVENTIONAL_AOS_UCB` *(1 eval, fixed 6 prims)* | `25.0%` | `9.25` | `1.30s` | `+0.98%` | `0.00` |
| `FROZEN_INITIAL_KNOWLEDGE` *(1 eval, frozen G1)* | `18.8%` | `9.94` | `1.30s` | `+1.15%` | `0.00` |

*Key paired contrasts (`G2..G5`):* `CUMULATIVE_TRANSLATED` beat `SHUFFLED` (`+27.5%` fewer evals `p=0.0255`, `+22.6%` less amort CPU `p=0.0400`), `FROZEN` (`+30.2%` gain `p=0.0092`), and `AOS` (`+52.9%` gain `p=0.00075`), while its `+11.9%` eval / `+5.7%` amort-CPU edge over `MEMORYLESS` was **non-significant (`p=0.371` / `0.610`) → `HELD`.**

---

## 3. Deliverable 11 — Plain-English Explanation: What Was Learned, What Was Falsified & What It Means for Prometheus

1. **What Sprint 20 cleanly PROVED:**
   - **Prometheus can now build, verify, and execute composable structural reasoning operators safely (`P1`):** Moving from scalar knobs to typed, transactional structural move pipelines (destroy-repair, bottleneck selection, critical reinsertion, SAT conflict-neighborhood reassignment) worked on the first try with `0` differential errors, `100%` feasibility, exact rollback, and `100%` rejection of invalid programs.
   - **Knowledge modules genuinely interact — both synergistically AND antagonistically (`P3` 64-subset factorial):** Two individually harmful operators (`M1` `-0.17%` + `M2` `-0.35%`) combined into a net positive operator (`+0.29%`, `+0.46%` super-additive emergence), while combining `M3` (`+1.29%`) with `M5` (`-0.30%`) destroyed half of `M3`'s gain (`-0.67%` antagonism!).
   - **Two cross-domain polarity reversals (`structure_preservation` `99.3%` and `search_stagnation` `98.5%`) are genuinely robust across independent distributions (`P0`), while two others were noise.**
   - **Retaining corrupted/shuffled history actively hurts future discovery (`P5`):** `SHUFFLED_HISTORICAL_KNOWLEDGE` wasted `+27.5%` more evaluations and `+22.6%` more amortized CPU than `CUMULATIVE_TRANSLATED` (`p < 0.04`), proving that what you keep in memory matters!

2. **What Sprint 20 honestly FALSIFIED (and why those negative results are gold):**
   - **Falsification #1 (P0):** Sprint 19's `+0.291%` OOD edge over target-only `ARM_G_16` did NOT survive multiplicity (`p_Holm = 0.077`) and had a grammar asymmetry (`ARM_G_16` lacked `s19_restart_gate`).
   - **Falsification #2 (P2):** Once we gave target-only discovery (`ARM_D`) the EXACT same structural primitives and applicability grammar as source-translated `ARM_E`, **`ARM_D` beat `ARM_E` (`+1.45%` vs `+0.96%`, `p=0.021`)!** Why? Because hand-narrowing `ARM_E`'s search space to SAT-inspired templates accidentally locked out RCPSP's strongest native primitive (`RANDOM_WINDOW + SLACK`). *Lesson: cross-domain knowledge should act as a **soft prior / warm-start**, NEVER as a hard cage that excludes native target primitives!*
   - **Falsification #3 (P3 & P4):** Selecting a composed operator portfolio on a tiny 2-seed DEV budget (`ARM_G`) or making an irreversible unlearning decision from a single `0.0175s` probe (`P4`) **overfits to noise**, losing to simple round-robin (`ARM_B +1.72%`) or continuous `AOS_UCB`.
   - **Falsification #4 (P5 `S20-CDE-01`):** Simply storing past winning operators and doing random 1-step mutations over 5 shifting generations gave only a **non-significant directional `+11.9%` eval / `+5.7%` CPU edge (`p=0.371`)** over memoryless discovery — **NOT YET** statistically confirmed cumulative intelligence!

3. **What this means for Prometheus:**
   - **Scientific discipline is working at peak strength:** Every confirmation reserve where DEV/VAL failed (`S20_RCPSP_CONFIRM_*`, `S20_SHIFT_CONFIRM_*`, `S18_SAT_CONFIRM_*`) was preserved untouched rather than burned on weak signals.
   - **We now know the EXACT missing mechanism for Sprint 21:** Right now, Prometheus remembers *whole surface programs* (`op_i`), not **compressed reusable sub-operator motifs & negative-interaction constraints (what NOT to try!)**. In `S20-CDE-01`, `MEMORYLESS` wasted half its budget trying antagonistic/weak combinations (like `ADJACENT_SHAKE` or tiny windows); if the cumulative engine explicitly retains **verified negative-knowledge / pruning rules (tabu motifs & incompatibility constraints)** alongside **soft-prior warm starts** (never hard-locking out target primitives!), subsequent discovery can eliminate bad regions of the search space rather than merely repeating one prior winner!

---

## 4. Deliverable 12 — Sprint 21 Recommendations (`$0.00` First, Soft Priors + Negative-Knowledge Pruning + Continuous Unlearning)

1. **P1 — Negative-Knowledge Pruning & Motif Compression in `S21-CDE-02` (`$0`):** Instead of only saving past winning programs, store **verified incompatibility & low-utility pruning constraints** (discovered from P3 factorial & failed candidates) + **soft-prior sampling** (so source knowledge biases early search without locking out native primitives!) and re-test 5-generation cumulative discovery (`N >= 8` lineages with the newly upgraded +32 GB RAM machine!) to measure whether pruning + compression achieves statistically significant (`p_Holm < 0.05`) amortized speedup over `MEMORYLESS`.
2. **P2 — Continuous Rolling-Evidence Selective Plasticity (`$0`):** Replace P4's noisy 1-instance shift probe with a **rolling multi-instance Bayesian/Thompson or sliding-window UCB + dependency-graph unlearner** over genuinely hard, non-CPM-saturated regimes (lowering Regime B's `RS` from `0.75` to `0.35` so iter-0 LFT does NOT trivially solve it!), testing whether selective unlearning finally beats `CONVENTIONAL_AOS_UCB` on DEV before exposing `S20_SHIFT_CONFIRM_*`!
3. **P3 — Multi-Seed Variance-Controlled Composition (`$0`):** Eliminate P3's DEV overfitting by selecting composed portfolios via multi-seed paired lower-confidence-bound (`LCB`) rather than raw 2-seed DEV means, and test on the untouched `S20_RCPSP_CONFIRM_ID/OOD` reserves ONLY if LCB composition beats BOTH `ARM_B` (`+1.72%`) and `S19 ALNS` (`+2.06%`) on `S20_RCPSP_VAL`!
4. **P4 — Native C-VM SAT Cumulative Discovery Pilot (`$0`):** Leverage P1's `7.8M flips/sec` C-VM SAT engine to test `S21-CDE-02` on SAT as well (keeping `S18_SAT_CONFIRM_*` untouched until VAL warrants confirmation).
5. **Paid LLM Spend Policy:** Remain at **`$0.00`** until deterministic soft-prior + negative-knowledge pruning establishes its own baseline ceiling.
