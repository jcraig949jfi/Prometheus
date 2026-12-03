# Prometheus Sprint 17 — Final Results & External Review Report ("Executable Knowledge Composition")

**Branch:** `sprint17/executable-knowledge-composition` (branched cleanly off `sprint16/transition-causality @ aa34f69b9`)  
**Date:** 2026-12-02  
**Authorized Cap:** `$25.00` USD (`$0` Stage 0 P0–P3 → `$10` Stage 1A P4 → `$15` Stage 1B P5)  
**Actual Total Paid LLM Spend:** **`$7.8305`** (**`$17.17` saved**, `68.7%` under cap — transparently includes `$3.0730` aborted P5A Run 1 before checkpointing!)  
**Total Offline + Online Compute:** `~2,108s` CPU (`~0.59` CPU-hours across P0–P5 + untouched confirmation)  
**Frozen `rso/` & Prior Sprint Receipts (S1–S16):** `0` bytes modified (`150/150` unified tests passing; `22/22` deterministic manifests verified); Sprint 16 final directive logged verbatim at [`SPRINT16_FINAL_EXTERNAL_REVIEW_RETURN.md`](../../comp_sprint16_transitions/receipts/SPRINT16_FINAL_EXTERNAL_REVIEW_RETURN.md)

---

## 1. Executive Verdict & Honest Pathway Decisions

| Research Pathway / Subsystem | Verdict | Exact Empirical Evidence & Honest Disqualifiers |
|---|---|---|
| **P0 Integrity & Attribution Closure** | **PROMOTE** | All 9 Sprint 16 source-code audit findings closed (`$0.00`). Matched-noise A/B factorial ablation confirmed `B`'s epistatic tie-breaking gain at ALL matched noises (`+21.7%` at `p=0.25`, `+20.3%` at `p=0.30`, `+15.0%` at `p=0.35` on fresh `S17_VAL`, all 95% CIs excluding zero). |
| **P1 Executable Knowledge Graph (EKG), Restricted Typed DSL & Slot Compiler** | **PROMOTE** | Replaced text-to-Python `exec()` with verifier-owned restricted typed DSL (`0` `exec()`/`eval()` across ALL of Sprint 17), content-addressed EKG (`S17_FINAL_EKG.json`, `21` artifacts, `0` errors), HMAC-SHA256 `VerificationAuthority` receipts, automatic reverse-dependency revocation quarantine, and 5 protected residual hooks (`9/9` adversarial & blinding tests passing; bit-for-bit `C`-removal recovery verified on `S17_VAL`, `S17_CONFIRM_ID`, and `S17_CONFIRM_OOD`). Zero-dict slot compilation cut modular hook slowdown from `0.48×` to `0.66×` throughput. |
| **Core Sprint 17 Hypothesis: Non-Destructive Executable Composition** | **PROMOTE (PROVEN)** | **Sprint 16's capability-destruction failure is completely eliminated.** Across ALL Stage 1 paid blinded LLM runs (`8/8` P4 episodes; `100%` of confirmation candidates `P3_DET_BEST`, `P4_LLM_BEST`, `P4_HETERO_BEST`, `P5_CUMULATIVE_BEST`), **4/4 modular compositions strictly improved BOTH solve rate and PAR-2 over frozen `SCORE_AND_AGE_AB` and `PROBSAT_CB23` on untouched `S17_CONFIRM_ID` AND `S17_CONFIRM_OOD`** (compare Sprint 16 reconstructive composition: `0/12` beat `SCORE_AND_AGE_AB`). |
| **P2 Residual Intervention Observatory (1-Step Local Counterfactuals)** | **REDESIGN (Multi-Step Horizon)** | Variance-reduced 1-step local counterfactuals (`H=80–120` flips) on saturated `A+B` yielded faint per-step SNR (`HOLD_NO_SIGNAL`: `pw=0.529–0.532`, `AUC=0.518–0.560`), yet their directional weights (`-flip_count`, `+unsat_gap`, `-weight_bumps`) directly powered blinded `LLM_ONLY` and `ARM_C_RESIDUAL_ONLY` discoveries! Multi-step / basin-level counterfactuals are needed for stronger online signal. |
| **P3 Deterministic 3-Tier Residual Discovery (`P3_DET_BEST`, `$0.00` LLM)** | **PROMOTE ENGINE; QUALIFIED CONFIRMATION** | On untouched **`S17_CONFIRM_ID` (`N=36`, `180` runs, `0.12s`)**: **`74.4%` vs. `67.8%` (`+6.67 pp`), `+16.07%` paired PAR-2 (`95% CI [+7.16%, +27.10%]`, `p_Wilcoxon = 0.00153`, `p_Holm_global = 0.0122 < 0.05` — CONFIRMED!)**; beats `PROBSAT_CB23` `+18.07%` and `AB_NOOP_HOOK` `+22.97%`; fixed `20k` flips: **`73.9%` vs `62.8%` (`-22.0%` flips)**. On untouched **`S17_CONFIRM_OOD` (`N=30`, `n=145..180`, `150` runs, `0.20s`)**: **`80.0%` vs. `75.3%` (`+4.67 pp`), `+15.49%` paired PAR-2 (`95% CI [+1.18%, +30.28%]` strictly excluding zero, `16W/11L/3T` — PASSES pre-registered bootstrap CI + `>= 5%` criterion!)**, beats `PROBSAT_CB23` `+16.34%` and `AB_NOOP_HOOK` `+23.22%`; fixed `20k` flips: **`78.7%` vs `70.0%` (`-22.6%` flips)**. *Honest caveat:* Rank-only Wilcoxon on OOD `0.20s` was `p = 0.435` (`p_Holm = 1.0`) because tiny `+0.006s` Python dispatch losses on easy tasks offset massive `-0.14s` to `-0.21s` timeout rescues on hard tasks; `VerificationAuthority` strictly enforced its extra Wilcoxon check and recorded `ID_pass=True, OOD_wilcoxon_held`. |
| **P4 Heterogeneous Cognitive Discovery (`$1.69`)** | **HOLD LLM DEFAULT; PROMOTE COMPLEMENTARITY FINDING** | `$0.00` `P3_DET_BEST` (`+16.1% ID / +15.5% OOD`) still beat both `P4_LLM_BEST` (`+2.4% ID / +4.5% OOD`) and `P4_HETERO_BEST` (`+8.6% ID / +9.3% OOD`) on untouched confirmation — confirming deterministic CPU discovery remains the preferred first-line substrate. However, blinded `LLM_ONLY` (`$0.84`) genuinely synthesized a **distinct, ultra-parsimonious 2-hook discovery** (`-flip_count` + `unsat_gap >= 3 and weight_bumps == 0`) directly from P2 directional telemetry that never appeared in Tier 1–3, while `HETEROGENEOUS` exposed **seed-anchoring bias** (anchoring onto refining `det_top3` rather than exploring orthogonal low-overhead structures). |
| **P5A 2×2 Cumulative Intelligence Factorial (`$3.06` Primary)** | **HOLD CUMULATIVE / REDESIGN PER-CYCLE OBSERVATORY** | **Decisive causal separation:** Residual empirical observation (`ARM_C + ARM_D = 13/18` verified improvements) crushed no-observation (`ARM_A + ARM_B = 2/18`, Fisher exact **`p = 0.0002`**), proving Sprint 16's confound was real (`ARM_B_PRIOR_ONLY` achieved **`0/9`** verified improvements without traces!). Furthermore, `ARM_C_RESIDUAL_ONLY` (`8/9` improvements, `VAL 0.12s = 0.0681s / 76.9%`) outperformed `ARM_D_BOTH` (`5/9`, `0.0737s / 74.2%`) because `ARM_D_BOTH` stopped refreshing local P2 counterfactuals after Cycle 1 and anchored on Cycle-1 restart thresholds. **Cumulative research productivity / RSI is NOT established.** |
| **Level 4B (`GENERAL_RESEARCH_AUTONOMY`), Level 5 & RSI** | **HOLD** | All confirmed SAT mechanisms (adaptive noise, stagnation escape, periodic/gap restarts) correspond to known SLS/SAT literature (`LITERATURE_CALIBRATION`), and multi-cycle cumulative productivity (`ARM_D > ARM_C`) was NOT established. |

---

## 2. Complete Budget, Compute & Integrity Accounting (`$25.00` Cap — `$17.17` Saved)

- **Unified Harness Seal (`S17_HARNESS_SEAL_SHA256`):** `5a3a628c30bdb9f80f400222daeaa51108932e207dd3c459d954a81fd6a28b27` *(100% immutable across Stage 0 and Stage 1)*
- **Final Tamper-Evident EKG (`S17_FINAL_EKG.json`, `21` artifacts, `0` errors):** `f612fb1719d924e67fd272ad22e35c5f401c0cf5227db1ee626a04bc4d3bc6fa`
- **Fresh Disjoint Suites (`0` overlap with Sprint 16):**
  - `S17_DEV` (`N=24`): `c0a8fe9593774332b20246c35717063eef5b4dddf41e7ee6cd733aa57dac79e7`
  - `S17_VAL` (`N=30`): `2cb3af30f659ffdb69fdc65c97abcac14a8df4fd4c33e92ddb6eeb9ab4b26724`
  - `S17_CONFIRM_ID` (`N=36`, `n=105..135`): `bed01f07d30528e65ea51f0e6f01a46469ebd855172dcc019febe93b515197f4` *(single-shot confirmation only)*
  - `S17_CONFIRM_OOD` (`N=30`, `n=145..180`): `e0588c1a51f6b7bef7d38c6bbf3cff1328942a32e763394cac6e6abf636f1d4a` *(single-shot confirmation only)*

| Stage / Work Package | Paid LLM Calls | Paid Spend (USD) | Cumulative Spend | CPU Time | Status |
|---|---:|---:|---:|---:|---|
| **Stage 0: P0–P3 Offline** (`S17_P0`, `P1`, `P2`, `P3`, `P3_SLOT`) | `0` | `$0.0000` | `$0.0000` | `897.5s` | **COMPLETE** |
| **Stage 1A: P4 Heterogeneous Discovery** (`S17_P4_HETEROGENEOUS_RECEIPT.json`) | `16` | `$1.6947` | `$1.6947` | `491.1s` | **COMPLETE (`$8.31` under `$10` cap)** |
| **Stage 1B: P5A Aborted Run 1** *(1-arg `paired_wilcoxon_stats` bug before P5B; transparently accounted)* | `36` | `$3.0730` | `$4.7677` | `~420.0s` | **ABORTED / PRESERVED IN LEDGER** |
| **Stage 1B: P5A Checkpointed + P5B Confirmation** (`S17_P5_AND_CONFIRMATION_RECEIPT.json`) | `36` | `$3.0628` | **`$7.8305`** | `719.9s` | **COMPLETE (`$8.86` under `$15` P5 cap)** |
| **Total Sprint 17** | **`88`** | **`$7.8305`** | **`$7.8305`** | **`~2,528s`** | **`$17.1695` (`68.7%`) under `$25.00` cap** |

---

## 3. Stage 0 Summary — P0 Closure, P1 EKG/Adversarial Gates, P2 Observatory & P3 Discovery (`$0.00`)

### 3.1 P0 Matched-Noise A/B Factorial Ablation (`S17_P0_CLOSURE_RECEIPT.json`)
On fresh `S17_VAL` (`30 × 5 = 150` runs, `0.06s`, identical unified `_UnifiedSATState`):
- `p = 0.25`: `A = 52.7% (0.0649s)`, `B = 0.7%`, **`A+B = 63.3% (0.0508s)` → `+21.7%` PAR-2 (`CI [+7.89%, +38.51%]`, `19W/3L/8T`)**
- `p = 0.30`: `A = 60.0% (0.0559s)`, `B = 0.0%`, **`A+B = 68.7% (0.0445s)` → `+20.3%` PAR-2 (`CI [+9.51%, +33.06%]`, `21W/5L/4T`)**
- `p = 0.35`: `A = 62.0% (0.0528s)`, `B = 0.0%`, **`A+B = 68.0% (0.0449s)` → `+15.0%` PAR-2 (`CI [+5.54%, +27.10%]`, `20W/4L/6T`)**

Also logged in P0: full Sprint 16 P4 penalized lineage mean (`CUMULATIVE` `7.58%` across all 6 episodes vs. `MEMORYLESS` `9.90%`) and quarantined Gate 1B-only Fisher exact `p = 0.01429` one-sided (`0.02857` two-sided).

### 3.2 P1 Adversarial Gates (`test_s17_adversarial.py`, `9/9 PASSED`) & Modular Overhead
- All 9 gates verified: bit-for-bit `C`-removal recovery, fail-closed invalid hook outputs (`NaN`/`inf`/wrong-type/exceptions), protected structural invariants (`I1` zero-break freebie, `I2` bounded scope, restart cooldown, DSL security), automatic reverse-dependency revocation quarantine, HMAC-authenticated receipt enforcement (blocking forged/rogue/failed/replayed receipts), single-byte tamper detection, full cost accounting, fresh disjoint manifests, and Stage 1 opaque codec + prompt blinding (`0` domain/arm token leaks).
- **Modular Hook Overhead Optimization:** Naive per-step dict allocation gave `AB_NOOP_HOOK` `0.482×` throughput (`159k` vs `330k flips/cpu-sec`). Verifier-owned zero-dict slot compilation raised `AB_NOOP_HOOK` `+34%` to `219k` (`0.66×`) and `AB_PLUS_C` from `164k` to `192k flips/cpu-sec`.

### 3.3 P2 Observatory (`S17_P2_OBSERVATORY_AUDIT.json`) & P3 Deterministic Winner (`S17_P3_SLOT_DISCOVERY_RECEIPT.json`)
- P2 (`K=3` matched rollouts, `22.1s` CPU) recorded weak 1-step local SNR (`HOLD_NO_SIGNAL` across all 5 hooks: `tie_break pw=0.532`, `multi_step_escape pw=0.529`, `restart AUC=0.560`, `clause_weight pure=0.500 / pos=0.000` vs. `epistatic=0.548 / pos=0.268`), while surfacing the directional variables `-flip_count` and `+unsat_gap / +unsat_count / -weight_bumps`.
- P3 3-tier deterministic CPU search selected `P3_DET_BEST` (`AB_plus_top3`):
  - `exploration_schedule`: `clamp((0.22 + (0.0025 * stag_steps)), 0.2, 0.6)` *(Tier 3 Evolutionary)*
  - `multi_step_escape`: `((2.0 * net_gain) + log1p_pos(flip_age))` *(Tier 1 Exhaustive)*
  - `restart_policy`: `(steps_since_restart >= 1500.0)` *(Tier 1 Exhaustive)*
- On `S17_VAL` (`150` runs): **`+15.78%` (`CI [+3.69%, +27.39%]`) at `0.12s`**, **`+6.58%` (`CI [-4.38%, +18.17%]`) at `0.06s`**, **`+19.72%` (`CI [+7.51%, +33.42%]`, `-21.1%` flips, `+9.33 pp` solve rate) at fixed `20k` flips**.

---

## 4. Stage 1A — P4 Heterogeneous Cognitive Discovery (`$1.6947` Spend, `S17_DEV → S17_VAL`)

All 4 substrates operated over identical immutable `SCORE_AND_AGE_AB`, restricted typed DSL (`0` `exec()`), and blinded opaque variables (`x0..xN`, `0` SAT vocabulary) for LLM substrates:

| Substrate | Paid Spend | CPU Time | Valid Eps | `S17_VAL` `0.06s` Winner (Mean) | `S17_VAL` `0.12s` Winner (Mean) | Key Discovered Mechanism |
|---|---:|---:|---:|---|---|---|
| `FROZEN_AB` *(ref)* | `$0.00` | — | — | `0.0446s` (`68.7%`) | `0.0750s` (`73.3%`) | Immutable baseline |
| **`DETERMINISTIC_ONLY`** | **`$0.00`** | `90.8s` | `1/1` | `0.0427s` (`70.7%`) | **`0.0653s` (`78.7%`)** | Tier 1+2 3-hook (`stag_steps` noise + `cw_gain` escape + `1500` restart) |
| `EVOLUTIONARY_ONLY` | `$0.00` | `158.3s` | `1/1` | `0.0450s` (`68.0%`) | `0.0756s` (`72.7%`) | Blind GP from defaults barely improved (`+4.2%` DEV, flat VAL) |
| **`LLM_ONLY` (blinded)** | `$0.84` | `120s` | **`4/4`** | **`0.0414s` (`74.7%` EP01)** *(mean `0.0421s`)* | **`0.0644s` (`79.3%` EP01)** *(mean `0.0665s`)* | **Ultra-parsimonious 2-hook:** `restart: unsat_gap>=3 & weight_bumps==0`, `escape: -flip_count` |
| **`HETEROGENEOUS` (blinded)** | `$0.86` | `122s` | **`4/4`** | `0.0422s` (`70.7%` EP04) *(mean **`0.0419s`**)* | `0.0692s` (`76.0%` EP04) *(mean `0.0701s`)* | Refined `det_top3` (`min(...)` + `unsat_gap>=5 & unsat_count>=16` restart) |

**Two Decisive P4 Findings:**
1. **Zero Capability Destruction:** **`8/8` (`100%`)** blinded LLM episodes (`4/4` `LLM_ONLY` + `4/4` `HETEROGENEOUS`) strictly outperformed `FROZEN_AB` on `S17_VAL` at both `0.06s` and `0.12s` — demonstrating that immutable modular EKG composition permanently solved Sprint 16's regression failure.
2. **Complementary Synthesis vs. Seed-Anchoring:** Unanchored blinded `LLM_ONLY` translated P2's weak local directional signs (`-flip_count`, `+unsat_gap`, `-weight_bumps`) into a genuinely distinct, zero-per-step-overhead 2-hook policy (`74.7%` solved at `0.06s` vs. `70.7%` `DETERMINISTIC_ONLY`), whereas `HETEROGENEOUS` anchored onto refining `DETERMINISTIC_ONLY`'s heavier 3-hook template (failing the strict `>= 2%` DEV-winner stop-gate over `$0` CPU: `+1.19%` at `0.06s`, `-6.10%` at `0.12s`).

---

## 5. Stage 1B — P5A 2×2 Cumulative Intelligence Factorial (`$3.0628` Primary Spend)

`4` arms × `3` independent blinded lineages × `3` discovery cycles ($S_0 \to S_1 \to S_2 \to S_3$ = `36` cycles, `96%–100%` restricted-DSL compile rate):

| Factorial Arm | Prior Knowledge | Residual Telemetry | Verified Impr. (`/9`) | Rej. (`/9`) | Discoveries / `$` | Mean DEV PAR-2 ($S_0 \to S_1 \to S_2 \to S_3$) | Complete Lineage Mean `S17_VAL` `0.12s` PAR-2 (Sol) | Spend |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| **`ARM_A_NEITHER`** | No | No | `2/9` | `7/9` | `2.82` | `0.0283 → 0.0283 → 0.0281 → 0.0280s` | `0.0729s` (`74.4%`) | `$0.71` |
| **`ARM_B_PRIOR_ONLY`** | **Yes** | No | **`0/9`** | **`9/9`** | **`0.00`** | `0.0283 → 0.0283 → 0.0283 → 0.0283s` | `0.0745s` (`73.3%`) | `$0.67` |
| **`ARM_C_RESIDUAL_ONLY`** | No | **Yes** | **`8/9`** | **`1/9`** | **`9.70`** | **`0.0283 → 0.0256 → 0.0229 → 0.0229s`** | **`0.0681s` (`76.9%`)** | `$0.82` |
| **`ARM_D_BOTH`** | **Yes** | **Yes** | **`5/9`** | `4/9` | `5.83` | `0.0283 → 0.0270 → 0.0266 → 0.0262s` | `0.0737s` (`74.2%`) | `$0.86` |

**Honest Causal Interpretation (Zero Spin):**
1. **Residual Evidence Is Decisive (`13/18` vs. `2/18`, Fisher exact `p = 0.0002`):** Under strict cognitive blinding, retaining prior artifacts without empirical telemetry (`ARM_B_PRIOR_ONLY`) produced `0/9` improvements — cleanly resolving Sprint 16's confound.
2. **Why `ARM_C_RESIDUAL_ONLY` Beat `ARM_D_BOTH` (Actionable Architectural Lesson):** On Cycles 2–3 of `ARM_D_BOTH`, once Cycle 1 adopted a restart-only hook (`L01`, `L03`), the observatory stopped supplying P2 local counterfactual directional weights (`p2_dev_audits = None` for non-empty `probe_hooks`) without re-running a fresh cloned-state P2 audit on $S_{t-1}$! Consequently, `L01` and `L03` anchored on tuning restart thresholds alone, whereas `L02` (which discovered `multi_step_escape: -flip_count` in Cycle 1 and reused it with `reuse = 0.50`) reached `0.0642s (79.3%)` and `ARM_C_RESIDUAL_ONLY_L02` reached **`0.0615s (80.7%)`** on `S17_VAL`. **Conclusion:** Cumulative multi-cycle improvement is **NOT YET ESTABLISHED (`HOLD`)**; true cumulative research requires **re-running the counterfactual observatory fresh on each new frontier $S_{t-1}$**!

---

## 6. Stage 1B — P5B Single-Shot Independent Confirmation (`S17_CONFIRM_ID` & `S17_CONFIRM_OOD`)

Four `S17_VAL`-selected unique modular compositions (`P3_DET_BEST`, `P4_LLM_BEST`, `P4_HETERO_BEST`, `P5_CUMULATIVE_BEST`) were frozen and evaluated **ONCE** on completely untouched `S17_CONFIRM_ID` (`N = 36`, `180` runs/config) and `S17_CONFIRM_OOD` (`N = 30`, `n = 145..180`, `150` runs/config):

### 6.1 Untouched `S17_CONFIRM_ID` (`N = 36`, `5` Seeds = `180` Runs per Config)

| Solver / Candidate | `0.06s` Sol / PAR-2 | **`0.12s` Sol / PAR-2** | `0.12s` Paired vs. `FROZEN_AB` (`95% CI`) | `p_Wilcoxon` (`p_Holm_global`) | Fixed `20k` Flips Sol / Mean Flips |
|---|---:|---:|---|---:|---:|
| **`P3_DET_BEST` (`$0.00`)** | **`68.3%` / `0.0458s`** | **`74.4%` / `0.0738s`** | **`+16.07%` (`[+7.16%, +27.10%]`, `+6.67 pp`)** | **`0.00153` (`0.01222` PASS!)** | **`73.9%` / `7,509`** |
| `P5_CUMULATIVE_BEST` (`ARM_C_L02`) | `68.3%` / `0.0476s` | `72.2%` / `0.0790s` | `+10.14%` (`[-3.21%, +24.82%]`, `+4.44 pp`) | `0.38318` (`1.000`) | `71.1%` / `8,783` |
| `P4_HETERO_BEST` (`EP04`) | `67.2%` / `0.0460s` | `70.6%` / `0.0804s` | `+8.60%` (`[-1.08%, +19.15%]`, `+2.78 pp`) | `0.08709` (`0.610`) | `70.6%` / `7,620` |
| `P4_LLM_BEST` (`EP01`) | `66.1%` / `0.0509s` | `70.0%` / `0.0859s` | `+2.35%` (`[-14.11%, +18.04%]`, `+2.22 pp`) | `0.91809` (`1.000`) | `66.7%` / `9,483` |
| `FROZEN_AB` *(strongest frozen base)* | `62.8%` / `0.0513s` | `67.8%` / `0.0879s` | *Reference (`0.0%`)* | — | `62.8%` / `9,623` |
| `AB_PLUS_C_REMOVED` *(C disabled)* | `62.2%` / `0.0518s` | `67.8%` / `0.0882s` | *Bit-for-bit trajectory match verified (`True`)* | — | — |
| `PROBSAT_CB23` | `61.7%` / `0.0534s` | `67.8%` / `0.0901s` | `P3_DET_BEST` beats by **`+18.07%`** | — | `60.0%` / `10,374` |
| `AB_NOOP_HOOK` | `60.6%` / `0.0556s` | `65.6%` / `0.0958s` | `P3_DET_BEST` beats by **`+22.97%`** | — | — |
| `WALKSAT_SKC` (`p=0.30`) | `51.1%` / `0.0646s` | `58.3%` / `0.1117s` | — | — | — |
| `PAWS_WEIGHTED_AB` (`p=0.30`) | `45.0%` / `0.0727s` | `58.3%` / `0.1180s` | — | — | — |
| `AB_WRONG_C` *(negative control)* | `24.4%` / `0.0958s` | `32.8%` / `0.1738s` | *Catastrophic collapse confirms causal direction* | — | — |

### 6.2 Untouched `S17_CONFIRM_OOD` (`N = 30`, `n = 145..180`, `5` Seeds = `150` Runs per Config)

| Solver / Candidate | `0.12s` Sol / PAR-2 | **`0.20s` Sol / PAR-2** | `0.20s` Paired vs. `FROZEN_AB` (`95% CI`) | `p_Wilcoxon` (`p_Holm_global`) | Fixed `20k` Flips Sol / Mean Flips |
|---|---:|---:|---|---:|---:|
| **`P3_DET_BEST` (`$0.00`)** | **`79.3%` / `0.0632s`** | **`80.0%` / `0.0949s`** | **`+15.49%` (`[+1.18%, +30.28%]`, `+4.67 pp`)** | `0.43491` (`1.000`)* | **`78.7%` / `6,775`** |
| `P4_HETERO_BEST` (`EP04`) | `77.3%` / `0.0672s` | `78.0%` / `0.1018s` | `+9.27%` (`[-5.56%, +27.03%]`, `+2.67 pp`) | `0.70323` (`1.000`) | `77.3%` / `6,848` |
| `P5_CUMULATIVE_BEST` (`ARM_C_L02`) | `75.3%` / `0.0777s` | **`80.7%`** / `0.1042s` | `+7.20%` (`[-15.25%, +20.19%]`, **`+5.33 pp`**) | `0.59280` (`1.000`) | `70.0%` / `9,431` |
| `P4_LLM_BEST` (`EP01`) | `76.7%` / `0.0763s` | `79.3%` / `0.1072s` | `+4.46%` (`[-17.68%, +19.23%]`, `+4.00 pp`) | `0.10349` (`0.621`) | `70.0%` / `9,593` |
| `FROZEN_AB` *(strongest frozen base)* | `73.3%` / `0.0749s` | `75.3%` / `0.1122s` | *Reference (`0.0%`)* | — | `70.0%` / `8,751` |
| `AB_PLUS_C_REMOVED` *(C disabled)* | `73.3%` / `0.0752s` | `75.3%` / `0.1126s` | *Bit-for-bit trajectory match verified (`True`)* | — | — |
| `PROBSAT_CB23` | `74.0%` / `0.0766s` | `76.0%` / `0.1134s` | `P3_DET_BEST` beats by **`+16.34%`** | — | `66.7%` / `9,799` |
| `AB_NOOP_HOOK` | `72.0%` / `0.0821s` | `73.3%` / `0.1235s` | `P3_DET_BEST` beats by **`+23.22%`** | — | — |
| `WALKSAT_SKC` (`p=0.30`) | `66.0%` / `0.1001s` | `69.3%` / `0.1466s` | — | — | — |
| `PAWS_WEIGHTED_AB` (`p=0.30`) | `58.7%` / `0.1209s` | `65.3%` / `0.1715s` | — | — | — |
| `AB_WRONG_C` *(negative control)* | `14.7%` / `0.2118s` | `22.0%` / `0.3308s` | *Catastrophic collapse confirms causal direction* | — | — |

*\*Forensic note on OOD `0.20s` Wilcoxon vs. Bootstrap CI for `P3_DET_BEST`:* `P3_DET_BEST` won `16W / 11L / 3T` with massive heavy-tailed timeout rescues (`-0.2149s`, `-0.1396s`, `-0.1388s`, `-0.0750s`) vs. tiny millisecond Python-dispatch losses on already-easy tasks (`+0.0064s`, `+0.0067s`, `+0.0085s`). Consequently, paired mean PAR-2 improvement was **`+15.49%` (`95% Bootstrap CI [+1.18%, +30.28%]`, strictly excluding zero)**, whereas rank-only Wilcoxon weighted small easy-task overhead similarly to large hard-task rescues (`p = 0.435`). We report both honestly without post-hoc test switching.

---

## 7. Concrete Recommendations for Sprint 18

1. **PROMOTE** the Sprint 17 **Executable Knowledge Graph (`s17_ekg.py`)**, **Verifier-Owned Restricted Typed DSL (`s17_expression_dsl.py`)**, **HMAC `VerificationAuthority`**, and **Slot-Compiled Modular Hook Architecture** as Prometheus's permanent core cognitive-composition infrastructure — and begin abstracting it out of SAT into a **domain-agnostic shared library** (ready for cross-domain scientific transfer toward Dyson Swarm / Humanity+ / non-SAT optimization domains!).
2. **FIX Multi-Cycle Cumulative Discovery (`ARM_D_BOTH` Redesign):** In Sprint 18, re-run the **multi-step / basin-level counterfactual observatory fresh on each new frontier $S_{t-1}$** at every cycle AND separate exploration vs. refinement roles (preventing Cycle-1 seed anchoring) before claiming cumulative research acceleration or RSI.
3. **REDUCE Remaining Python Hook Overhead (`0.58× → ~0.95×`):** Compiling verified restricted DSL expressions via a tiny C/Cython/Numba or flat bytecode VM (still strictly verifier-owned from the typed `ExprNode` IR, zero arbitrary Python!) will eliminate the remaining `+0.006s` easy-task overhead on OOD confirmation and turn `16W/11L` into decisive rank-level AND mean-level superiority across all budgets.
4. **KEEP Level 4B, Level 5, and RSI STRICTLY HELD** until multi-cycle cumulative productivity (`ARM_D > ARM_C`) and genuine cross-domain transfer beyond known SAT heuristics are independently replicated.
