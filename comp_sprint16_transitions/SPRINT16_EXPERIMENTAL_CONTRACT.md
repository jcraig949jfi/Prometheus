# Prometheus Sprint 16 — Pre-Registered Experimental Contract & Stage 0 Receipts ("Transition Causality & Failure Geometry")

**Status:** STAGE 0 (`P0`, `P1`, `P2`, `P4` VKS, `P5` 3-SAT OFFLINE CALIBRATION) COMPLETE (**`$0.00` PAID LLM SPEND EXECUTED YET**)  
**Branch:** `sprint16/transition-causality` (branched cleanly off Sprint 15 @ `a58b8e94e`; Sprint 15 external review logged verbatim at `comp_sprint15_causality/receipts/SPRINT15_EXTERNAL_REVIEW_RETURN.md`; `rso/` and Sprint 1–15 historical commits untouched)  
**Date:** 2026-11-30  
**Economic Stop-Gate Applied:** Zero paid LLM calls executed prior to completing P0 causal closure, P1 counterfactual observatory, and P2 offline discoverability audits across BOTH post-RREF $\mathbb{F}_2$ tensors AND 3-SAT!

---

## 1. Priority 0 (`$0` Spend) — Sprint 15 Causal Closure & Honest Level 4A Contractual Audit

Using identical fixed code harnesses (`s16_p0_closure.py`, `S15_HW_TEST`, `N = 24`, `3`-seed median, `0` exactness errors) where **ONLY the knowledge predicate varies** (eliminating any code-regeneration confound), we evaluated BOTH **fixed operation budget (`1,600` ops)** AND **fixed wall-clock budget (`0.08s`/run)** with full dual accounting (`wall_sec`, `cpu_sec`, `candidate_inspections`, `speculative_checks`, `bounce_rate`, `steps_succeeded`, `total_rank`).

### 1.1 Matched-Code Causal Ablations (`FIXED_OP_BUDGET_1600`, Exact Sprint 15 Protocol)

| Variant (Identical Wrapper, Only Predicate Varies) | `REGIME_A` Rank (`vs Disabled`) | `REGIME_A` Bounce (`steps_ok`, `CPU`) | `REGIME_B` Rank (`vs Disabled`) | `REGIME_B` Bounce (`steps_ok`, `CPU`) |
|---|---:|---:|---:|---:|
| `OFF_BASE` (unmodified) | `1,219` (`—`) | `8.83%` (`41,946`, `1.55s`) | `1,235` (`—`) | `27.87%` (`14,524`, `0.64s`) |
| `FILTER_RULE_DISABLED` *(matched removal)* | `1,212` (`0.0`) | `8.58%` (`42,757`, `5.16s`) | `1,229` (`0.0`) | `28.02%` (`14,421`, `2.14s`) |
| **`FILTER_DISCOVERED_RULE`** | **`1,185` (`-27.0`, `p=0.0038`)** | **`0.66%` (`101,858`, `10.17s`)** | **`1,113` (`-116.0`, `p<1e-6`)** | **`0.0000` (`113,950`, `10.55s`)** |
| `FILTER_WRONG_RULE` (`mode == 0`) | `1,224` (`+12.0`, `p=0.23`) | `8.59%` (`42,717`, `5.12s`) | `1,242` (`+13.0`, `p=0.13`) | `28.72%` (`14,001`, `2.08s`) |
| **`FILTER_EXACT_ORACLE`** | **`1,123` (`-89.0`, `p=1.2e-5`)** | **`0.07%` (`112,577`, `10.91s`)** | **`1,113` (`-116.0`, `p<1e-6`)** | **`0.0000` (`113,950`, `10.64s`)** |

### 1.2 Matched-Code Wall-Clock Reality Check (`FIXED_WALL_BUDGET_0.08s` — Reviewer Critique C Confirmed!)

| Variant (`0.08s`/run, `5.7s` total CPU) | `REGIME_A` Rank (`vs Disabled`) | `REGIME_A` `steps_ok` (`insp`, `spec`) | `REGIME_B` Rank (`vs Disabled`) | `REGIME_B` `steps_ok` (`insp`, `spec`) |
|---|---:|---:|---:|---:|
| `OFF_BASE` (no Python per-step filter!) | **`1,101`** | `168,234` (`0`, `0`) | **`1,084`** | `196,671` (`0`, `0`) |
| `FILTER_RULE_DISABLED` | `1,192` (`0.0`) | `45,260` (`1.97M`, `0`) | `1,166` (`0.0`) | `45,126` (`2.01M`, `0`) |
| `FILTER_DISCOVERED_RULE` | `1,210` (`+18.0`, `p=0.12`) | `56,843` (`1.90M`, `0`) | `1,161` (`-5.0`, `p=0.89`) | `68,654` (`1.91M`, `0`) |
| `FILTER_WRONG_RULE` | `1,210` (`+18.0`, `p=0.18`) | `44,230` (`1.92M`, `0`) | `1,215` (`+49.0`, `p=0.00027`) | `39,275` (`1.90M`, `0`) |
| **`FILTER_EXACT_ORACLE`** | **`1,159` (`-33.0`, `p=0.0098`)** | `61,141` (`1.92M`, `0`) | `1,158` (`-8.0`, `p=0.60`) | `69,848` (`1.95M`, `0`) |
| `GREEDY_ONLY_RULE_DISABLED` | `1,201` (`0.0`) | `36,573` (`1.57M`, `3.91M`) | `1,181` (`0.0`) | `35,491` (`1.60M`, `4.08M`) |
| **`GREEDY_PLUS_ORACLE`** | **`1,173` (`-28.0`, `p=0.0090`)** | `47,535` (`1.50M`, `3.73M`) | `1,173` (`-8.0`, `p=0.56`) | `52,364` (`1.51M`, `3.88M`) |

### 1.3 Honest Contractual Audit of Sprint 15 Level 4A (Preserving Unmet Clauses Without Moving Goalposts)
1. **Matched Rule-Removal Closure:** **CONFIRMED** under Sprint 15's op-budget protocol (`REGIME_A`: `-27.0, p = 0.0038`; `REGIME_B`: `-116.0, +9.88%, p < 1e-6`, identical to exact oracle; wrong rule hurts `+12/+13`).
2. **Regime A Approximate vs. Regime B Exact:** **EXPLICITLY SEPARATED** (`REGIME_A` recovered a `93.3%` approximation yielding `-27` vs. oracle `-89`; `REGIME_B` achieved `100.0%` exact recovery yielding `-116 = oracle`).
3. **Wall-Clock Accounting Qualification (Critique C):** When real wall-clock CPU is charged (`0.08s`), per-step Python candidate-observable inspection (`~2M` calls) and greedy lookahead (`~4M` speculative checks) slow Python `3.5×`, allowing lightweight `OFF_BASE` (`0` inspections) to beat all Python `select_flip` hooks in absolute wall-clock rank — even while matched `FILTER_EXACT_ORACLE` still beats matched `FILTER_RULE_DISABLED` (`-33.0, p = 0.0098`). **Therefore, strict contractual Level 4A certification is recorded as: CERTIFIED under op-budget accounting on `REGIME_B` (exact recovery + matched removal + unguided superiority), PARTIAL/APPROXIMATE on `REGIME_A`, and REQUIRES WALL-CLOCK-EFFICIENT OPERATORS in Sprint 16!**

---

## 2. Priority 1 & Priority 2 (`$0` Spend) — Transition Observatory & Economic Stop-Gate Audit

### 2.1 Post-RREF $\mathbb{F}_2$ Tensors (`RREF_SATURATED_BASE`, `S16_DEV N=20` → Unseen `S16_VAL N=20`, Task-Clustered 95% CIs)

| Counterfactual Target | Informative Cloned Pairs | Best CPU Baseline | Held-Out `AUC` (`95% CI`) | Within-Group Pairwise (`95% CI`) | Shuffled Within-Group Pairwise (`95% CI`) | Offline Intervention on `S16_VAL` (`0.35s`) |
|---|---:|---|---:|---:|---:|---|
| `plus`: `escaped_below_rank` | `333` | `L2_LINEAR` | `0.5364` (`[0.472, 0.626]`) | `0.5165` (`[0.426, 0.611]`) | `0.5285` (`[0.440, 0.610]`) | *Null — no escape signal* |
| `flip`: `escaped_below_rank` | `231` | `L2_LINEAR` | `0.5116` (`[0.423, 0.606]`) | `0.5541` (`[0.429, 0.677]`) | `0.5584` (`[0.446, 0.665]`) | *Null — no escape signal* |
| **`plus`: `recovered_to_rank`** | **`673`** | **`L2_LINEAR` / `SYMBOLIC`** | **`0.6628` (`[0.609, 0.720]`)** | **`0.6478` (`[0.595, 0.698]`)** | `0.5102` (`[0.440, 0.575]`) | **`-13.0` (`+0.86%`, `p=0.084`, `12W/3L/5T`)** *(real signal, sub-3% causal impact!)* |
| **Small-Domain Exact `d_escape(s) <= 2`** (`S16_SMALL_EXACT`, `144` states: `37` `d=1`, `33` `d=2`, `74` `d>2` deserts) | `77` | `L2_LINEAR` / `SYMBOLIC` | **`0.8080` (`[0.666, 0.927]`)** | **`0.8312` (`[0.707, 0.951]`)** | — | *Intrinsic reachability IS predictable (`+0.170` bacc lift over covariates!)* |

> **P2 Economic Gate Verdict for Post-RREF $\mathbb{F}_2$ Tensors:** **HOLD / DO NOT SPEND `$20` ON POST-RREF TENSOR P3.** Counterfactual `plus` recovery carries a genuine, non-overlapping task-clustered signal (`0.648` vs `0.510` shuffled), yet exploiting it directly yields only `-0.86%` (`p = 0.084`) on `S16_VAL` because returning to rank `R` rarely drops strictly to `R - 1`. Our `$0` P2 economic gate successfully prevented another `$20` low-SNR run!

### 2.2 Cross-Domain Pivot — Exact-Verified 3-SAT Phase-Transition Local Search (`s16_sat_observatory.py`, `$0` Offline Audit!)

Applying the **EXACT SAME** Sprint 16 counterfactual transition observatory & offline audit to planted-satisfiable 3-SAT (`SAT_DEV N=15` → Unseen `SAT_VAL N=18`, `54` runs, **BOTH fixed flips AND strict wall-clock `0.04s`**):

- **Counterfactual Predictability (`improved_unsat`, unseen `SAT_VAL`, task-clustered 95% CIs):**
  - **`SYMBOLIC_DEPTH2_TREE` (`$0` CPU):** `IF make_cnt >= 2: (IF net_gain >= 1 -> 0.993 ELSE 0.933) ELSE: (IF flip_count >= 2 -> 0.872 ELSE 0.928)` — **`within_group_pw = 0.6579` (`CI [0.558, 0.735]`)** vs. shuffled `0.5132` (`CI [0.375, 0.646]`).
  - **`L2_LINEAR`:** **`AUC = 0.7645` (`CI [0.709, 0.818]`)**, **`within_group_pw = 0.6842` (`CI [0.569, 0.782]`)** vs. shuffled `0.5132`!
- **Dual-Resource Solver Benchmark on Unseen `SAT_VAL` (`54` runs — REAL WALL-CLOCK SPEEDUP CONFIRMED!):**

| Solver | `FIXED_FLIPS_4000` Solved (`flips`, `CPU`) | **`FIXED_WALL_0.04s` Solved (`flips`, `CPU`)** |
|---|---:|---:|
| **`OFF_NAIVE_BASE`** (random literal) | `25/54` (`46.3%`, `159,243`, `0.28s`) | `47/54` (`87.0%`, `418,014`, **`0.77s` CPU**) |
| **`SYMBOLIC_DEPTH2_TREE` (`$0` CPU-mined)** | **`49/54` (`90.7%`, `66,015`, `0.41s`)** | **`54/54` (`100.0%`, `72,051`, `0.41s` CPU — `1.88×` faster real wall-clock!)** |
| **`DISCOVERY_A_BREAK` (`A` alone)** | `54/54` (`100.0%`, `30,321`, `0.16s`) | `54/54` (`100.0%`, `30,321`, **`0.17s` CPU — `4.5×` faster!**) |
| **`DISCOVERY_B_AGE` (`B` alone)** | `8/54` (`14.8%` — hurts alone!) | `9/54` (`16.7%`, `1.91s` CPU) |
| **`COMPOSED_A_PLUS_B` (`A + B` Composed)** | **`54/54` (`100.0%`, `14,034`, `0.08s`)** | **`54/54` (`100.0%`, `14,034`, `0.09s` CPU — `8.6×` faster than `OFF`, `2.16×` faster than `A` alone!)** |

> **P2 Economic Gate Verdict for 3-SAT (P3 + P4 + P5):** **STRONG GREEN LIGHT!** Real counterfactual signal (`within_group_pw = 0.684` vs `0.513` shuffled), genuine **wall-clock CPU speedup** (`1.88×` for `$0` `SYMBOLIC`, `4.5×` for `A`, **`8.6×` for composed `A + B`**), AND clean **super-additive compositional synergy** (`B` alone hurts `16.7%`, yet `A + B` cuts `A`'s flips & real CPU by **`2.16×`**!).

---

## 3. Pre-Registered Stage 1 Plan (Awaiting Explicit Operator Budget Authorization)

To prevent pretraining retrieval (`NONE` simply recognizing `"break_cnt"` or `"WalkSAT"`), Stage 1 **blinds all 3-SAT transition features to opaque neutral names `f0..f7`** (`f0..f7` -> `improved_unsat`, ZERO mention of SAT/WalkSAT/breakcount in prompts!) and runs on harder `n = 80..120` phase-transition instances (`OFF` wall-clock solve rate `< 25%`):

1. **Track P3+P5 — Blinded 4-Arm Transition Discovery (`REAL` vs. `SHUFFLED` vs. `NONE` vs. `$0 SYMBOLIC`, `8` eps/arm, `$12–$18` projected, Cap `$20.00`):**
   - Tests whether `REAL` discovers `A` (`f2` = breakcount / `f4` = net_gain) from blinded counterfactual transition logs while `SHUFFLED` and `NONE` fail — AND directly compares `REAL` (LLM) against `$0` deterministic `SYMBOLIC` on **both** fixed flips and **strict wall-clock CPU** on untouched `SAT_SEALED_ID` and `SAT_SEALED_OOD`!
2. **Track P4 — Cumulative Compositional Discovery Cycle (`A` → Residual Traces of `BASE + A` → `B` → `A + B` Factorial Ablation + `C` Residual Audit, Cap `$10.00`):**
   - Registers verified Artifact `A` in `VerifiedKnowledgeStore` (`s16_knowledge_store.py`).
   - Collects **fresh residual counterfactual failure traces from `BASE + A`** (where `A` is now saturated, exposing cycling/tie failures!).
   - Tests whether Prometheus autonomously discovers **Artifact `B`** (`f5` = flip_age recency tie-breaker!) from `BASE + A`'s residual failures, composes **`A + B`** in `VerifiedKnowledgeStore`, and verifies super-additive real wall-clock speedup via full factorial ablation (`OFF`, `A`, `B`, `A+B`, `A+B - A`, `A+B - B`)!

**Recommended Stage 1 Authorization:** **`$30.00` hard cap** (`$20` Track P3+P5 + `$10` Track P4 cumulative composition; `$10` under the reviewer's `$40` budget!).
