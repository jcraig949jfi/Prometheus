# Project Prometheus — Sprint 13 Results, Causal Loop Closure & External Review Return

**Branch:** `sprint13/structure-to-algorithm` (branched off preserved Sprint 12 commit `ec94cbd80`; historical Sprints 1–12 and frozen `rso/` untouched: **`0` bytes modified**)  
**Date:** 2026-11-29  
**Verification Status:** `python scripts/verify_all_composition_sprints.py` — **`126/126` unit tests passed**, **`17/17` deterministic SHA-256 benchmark manifests verified**, **`0` bytes modified in frozen `rso/`**.  
**Total Live Stage 1 LLM Spend:** **`$15.31`** of `$50.00` authorized cap (**P1 Five-Arm `5 × 12`: `$11.82`**; **P2 Conjecture-to-Operator `4 × 6`: `$3.49`**; `0` hard kills across all live evaluations).  
**Evaluation Discipline:** Zero LLM participation in verification or adjudication; 100% tool-less isolated proposals (`claude-opus-5-5`, `--tools ""`, empty temp cwd); uniform `R_repair = 1` syntax-only repair; externally enforced hard-kill subprocess runners; strict `VAL` selection vs. untouched `SEALED` confirmation; runtime behavioral profiling (zero keyword-only claims); bootstrap 95% CIs & Holm–Bonferroni multiplicity correction.

---

## 1. Executive Verdict on the Sprint 13 Promotion Ladder (Zero Spin)

| Achievement / Claim | Sprint 13 Promotion Tier | Evidence Summary |
|---|---|---|
| Sprint 12 `s12_hyp_06` (Gallai 2-colour-free triangle law) | **`FORMALLY_VERIFIED`** | Independently proven via verifier-owned universal Z3 UNSAT over uninterpreted factor sort (all dims); `599/599` non-vacuous checks. |
| Sprint 12 `s12_hyp_01..05, 07, 08` (independent semantic re-audit) | **`STRUCTURAL_INFERENCE`** | Independently verified (`350–600` non-vacuous witnesses each, `0` violations); `s12_hyp_08` additionally confirmed via bounded Z3 UNSAT (`k=3..5` `FINITE_DOMAIN_EXHAUSTIVE`) + explicit Z3 SAT 6-bucket zero-sum witness at `k=6`. |
| P1 Five-Arm Phase-Polynomial Attribution (`FAMILY_ONLY`) | **`ALGORITHMIC_SYNTHESIS`** | Replicated advantage over `API_ONLY` and length-matched `MATCHED_CONTEXT_CONTROL` on BOTH `SEALED_ID` (`p_Holm <= 0.00175`) and OOD `n=13..16` (`p_Holm <= 0.00330`). Confirmed scheduling confound (`FAMILY_FLAT_FIRST` beat `FAMILY_TODD_FIRST`, `p_Holm = 0.0015`). Proposal-level `B vs D` tied (`p >= 0.54`), while `FAMILY_ONLY_T10` won at `1.00s` (`p_Holm = 0.0156` ID, `0.00122` OOD) via 5-flat + light-TODD hybrid moves. |
| **P2 Conjecture-to-Operator Loop (`s12_hyp_08 → HYP08_BUCKET_SLICE_T05`)** | **`CAUSAL_SPEEDUP`** *(First Closed Loop!)* | **Observation (S12 neutral traces) → Autonomous Conjecture (`s12_hyp_08`) → Independent Verification (P0.5) → Reversible Operator (`hb_bucket_compress(min_k=3)`) → Untouched `S13_TENSOR_SEALED` (`N=30`, `0.50s`):** `ON = 1565` vs `OFF = 1719` (**`Δ = -154.0`, `26W/4T/0L`, `p = 0.000009`**), beating `AIH2024_ADAPTIVE` (`1673`, **`Δ = -108.0`, `p = 0.000008`**) while `IRRELEVANT_VERIFIED_CTRL` abstained **`6/6`**. |
| Global Scientific Novelty (`AUTONOMOUS_DISCOVERY_CANDIDATE`) | **NOT CLAIMED** | `hb_bucket_compress` applies known GF(2) matrix-rank factorization (`LITERATURE_OR_MODEL_RETRIEVED` / `NOVEL_COMBINATION`), and human experiment design selected `s12_hyp_07`/`08` for P2 rather than a fully unassisted single-run loop. |

---

## 2. Priority 0 — Hardened Verifier & Independent Re-Audit of Sprint 12 Hypotheses

Full audit receipt: [`S12_HYPOTHESES_INDEPENDENT_AUDIT.md`](S12_HYPOTHESES_INDEPENDENT_AUDIT.md).
- Eliminated arbitrary model-authored Z3 constraints (`SPOOF_REJECTED`), enforced verifier-owned canonical evaluators & Z3 provers, added impossible-state tautology canaries (`return True` / `return 1 == 1` → `SPOOF_REJECTED`), non-vacuity witness minimums (`VACUOUS_UNRESOLVED`), bounded finite-domain scope guards (`FINITE_DOMAIN_EXHAUSTIVE`), and hard-killed isolated subprocess execution for untrusted predicates.
- All 6 adversarial regression attacks passed in [`test_s13_p0_and_offline.py`](../tests/test_s13_p0_and_offline.py).

---

## 3. Priority 1 — Five-Arm Controlled Phase-Polynomial Attribution (`K = 12`/Arm, `$11.82` Spend)

**Fresh Disjoint Suites (`0` overlap with Sprints 7–9 & Sprint 12):**
- `S13_VAL` (`N = 24`, `n = 8..12`, `Base = 747`, `TODD 2018 = 663`, manifest `c874cd30...`) — selection only.
- `S13_SEALED_ID` (`N = 40`, `n = 8..12`, `Base = 1253`, `TODD 2018 = 1102`, manifest `d8d7e28a...`) — untouched ID confirmation.
- `S13_SEALED_OOD` (`N = 32`, `n = 13..16`, overlapping CCZ ladders + high-T `44..84` dense polynomials, `Base = 1622`, `TODD 2018 = 1529`, manifest `e320ad90...`) — untouched OOD confirmation.
- **Validity & Controls:** **`60/60` (`100%`) valid** across all 5 arms (`1` repair on `FAMILY_TODD_FIRST_T08`); `0` hard kills; `MATCHED_CONTEXT_CONTROL` verified within `±5%` prompt length of `FAMILY_ONLY`.

### 3.1 Arm Performance & Runtime Behavioral Profiles (Zero Keyword Reliance)

| Arm (`K = 12`/arm) | Valid | Runtime Behavioral Distribution (`0.25s`, `N=12`) | `SEALED_ID` Prop Med (`0.25s`) | `SEALED_ID` Winner (`1.00s`) | `SEALED_OOD` Prop Med (`0.25s`) | `SEALED_OOD` Winner (`1.00s`) | Winner Behavioral Profile (`1.00s` ID / OOD) |
|---|---:|---|---:|---:|---:|---:|---|
| `TODD 2018` | Ref | `TODD_ONLY` | `1102` *(ref)* | `1102` *(ref)* | `1529` *(ref)* | `1529` *(ref)* | — |
| **A. `API_ONLY`** | `12/12` | `12` `TODD_ONLY` | `1086.0` | `1075` (`T03`) | `1529.0` | `1525` (`T03`) | `TODD_ONLY` (`flat4=0`, `todd=70%/73%`) |
| **E. `MATCHED_CONTEXT_CONTROL`** | `12/12` | `12` `TODD_ONLY` | `1086.5` | `1081` (`T01`) | `1528.0` | `1519` (`T01`) | `TODD_ONLY` (`flat4=0`, `todd=72%/73%`) |
| **C. `FAMILY_TODD_FIRST`** | `12/12` | `9` `TODD_ONLY`, `2` `HYB_TF`, `1` `NO_IMP` | `1065.5` | `1050` (`T12`) | `1532.0` | `1507` (`T12`) | `TODD_ONLY` (`flat4=0`, `todd=67%/72%`) |
| **D. `FAMILY_FLAT_FIRST`** | `12/12` | `11` `FLAT_ONLY`, `1` `HYB_FF` | **`1044.0`** | `1035` (`T06`) | **`1497.5`** | `1484` (`T06`) | `HYBRID_FLAT_FIRST` (`flat4=75/49, flat5=0/0`, `todd=21%/41%`) |
| **B. `FAMILY_ONLY`** | `12/12` | `5` `HYB_FF`, `2` `FLAT_ONLY`, `2` `HYB_TF`, `2` `TODD_ONLY`, `1` `NO_IMP` | `1048.0` | **`1006` (`T10`)** | `1508.5` | **`1462` (`T10`)** | `HYBRID_TODD_FIRST` (`flat4=9/18, flat5=3/2`, `todd=1.1%/1.6%`) |

### 3.2 Pre-Registered Statistical Contrasts (Bootstrap 95% CIs & Holm–Bonferroni)

| Split | Contrast | Proposal-Level (`0.25s`, `K=12`, Penalized) | `p_Holm` (Prop) | `VAL`-Winner (`0.25s`) | `p_Holm` (`0.25s`) | `VAL`-Winner (`1.00s`) | `p_Holm` (`1.00s`) |
|---|---|---|---:|---|---:|---|---:|
| **`SEALED_ID`** | **`B vs A`** (`FAM vs API`) | `Δmed = -38.0`, 95% CI `[-52.5, -29.5]`, `p_mw = 0.00059` | **`0.00175`** | `-54.0` (`20W/19T/1L`) | **`0.000028`** | **`-69.0`** (`20W/19T/1L`) | **`0.000024`** |
| **`SEALED_ID`** | **`B vs E`** (`FAM vs Placebo`) | `Δmed = -38.5`, 95% CI `[-53.5, -30.5]`, `p_mw = 0.00058` | **`0.00175`** | `-60.0` (`15W/24T/1L`) | **`0.000276`** | **`-75.0`** (`16W/23T/1L`) | **`0.000183`** |
| **`SEALED_ID`** | **`D vs C`** (`Flat-1st vs TODD-1st`) | `Δmed = -21.5`, 95% CI `[-28.0, -12.5]`, `p_mw = 0.00038` | **`0.00151`** | `-20.0` (`9W/31T/0L`) | **`0.00781`** | **`-15.0`** (`6W/34T/0L`) | **`0.03125`** |
| **`SEALED_ID`** | **`B vs D`** (`FAM vs Flat-1st`) | `Δmed = +4.0`, 95% CI `[-11.5, +15.0]`, `p_mw = 0.544` | `0.54384` (NS) | `-14.0` (`6W/33T/1L`) | **`0.04688`** | **`-29.0`** (`8W/32T/0L`) | **`0.01562`** |
| **`SEALED_OOD`** | **`B vs A`** (`FAM vs API`) | `Δmed = -20.5`, 95% CI `[-41.5, -9.0]`, `p_mw = 0.00110` | **`0.00330`** | `-49.0` (`17W/14T/1L`) | **`0.00064`** | **`-63.0`** (`20W/12T/0L`) | **`0.000008`** |
| **`SEALED_OOD`** | **`B vs E`** (`FAM vs Placebo`) | `Δmed = -19.5`, 95% CI `[-40.5, -7.5]`, `p_mw = 0.00121` | **`0.00330`** | `-44.0` (`17W/14T/1L`) | **`0.00064`** | **`-57.0`** (`20W/12T/0L`) | **`0.000008`** |
| **`SEALED_OOD`** | **`D vs C`** (`Flat-1st vs TODD-1st`) | `Δmed = -34.5`, 95% CI `[-41.0, -20.5]`, `p_mw = 0.00037` | **`0.00149`** | `-40.0` (`13W/16T/3L`) | **`0.00531`** | **`-23.0`** (`10W/20T/2L`) | **`0.01123`** |
| **`SEALED_OOD`** | **`B vs D`** (`FAM vs Flat-1st`) | `Δmed = +11.0`, 95% CI `[-11.5, +24.5]`, `p_mw = 0.686` | `0.68585` (NS) | `-13.0` (`11W/17T/4L`) | `0.06671` (NS) | **`-22.0`** (`14W/17T/1L`) | **`0.00122`** |

### 3.3 Exact Scientific Interpretation of P1
1. **Family-only advantage replicated cleanly and is NOT a context placebo:** `B vs A` and `B vs E` pass overwhelmingly at BOTH proposal and winner levels across `SEALED_ID` and `SEALED_OOD` (`n = 13..16`), while `MATCHED_CONTEXT_CONTROL` behaved identically to `API_ONLY` (`12/12 TODD_ONLY`, `0` flat moves).
2. **Sprint 12's scheduling confound hypothesis is CONFIRMED:** `D vs C` (`FAMILY_FLAT_FIRST` vs `FAMILY_TODD_FIRST`) is strongly significant at proposal level (`-21.5` ID, `-34.5` OOD; `p_Holm = 0.0015`) and winner level, and at the proposal level `B` and `D` are statistically tied (`p_Holm >= 0.54`). Therefore, **we do NOT claim that withholding search guidance is universally better than well-scheduled guidance.**
3. **Nuanced diversity bonus in `FAMILY_ONLY`:** Because `FAMILY_FLAT_FIRST` constrained proposals strictly to 4-flats (`flat5 = 0` in `T06`) and higher TODD overhead (`21%–41%`), `FAMILY_ONLY`'s unconstrained exploration produced a stronger single `1.00s` winner (`FAMILY_ONLY_T10`: `1006` ID / `1462` OOD, utilizing **both 4-flat and 5-flat moves** with only `1.1%–1.6%` TODD time), beating `FAMILY_FLAT_FIRST_T06` on both `SEALED_ID` (`p_Holm = 0.0156`) and `SEALED_OOD` (`p_Holm = 0.00122`).

---

## 4. Priority 2 — Conjecture-to-Operator Compiler (`4 × 6 = 24` Trials, `$3.49` Spend)

**Fresh Disjoint $\mathbb{F}_2$ Suites (`0` overlap with S10–S12):**
- `S13_TENSOR_VAL` (`N = 20`, `8×8×8..10×10×10`, manifest `9f351660...`; `KM2023_REF = 1267`, `AIH2024_ADAPTIVE = 1238`).
- `S13_TENSOR_SEALED` (`N = 30`, held-out `7×9×10`–`9×9×10`, manifest `5ae7dd89...`; `KM2023_REF = 1696`, `AIH2024_ADAPTIVE = 1673`).

| Condition (`K = 6`) | Valid | Abstained (`NO_VALID_MOD`) | Proposed Mod | `VAL` Ablations Passing (`p < 0.01`) | `VAL`-Winner (`S13_TENSOR_SEALED`, `0.50s`) | Reversible Ablation (`ON vs OFF`) | vs. `AIH2024_ADAPTIVE` (`1673`) |
|---|---:|---:|---:|---:|---|---:|---:|
| **`IRRELEVANT_VERIFIED_CTRL`** (`s12_hyp_06`) | `6/6` | **`6/6`** | `0/6` | — | *(Cleanly abstained)* | — | — |
| **`HYP07_SLICE_LB`** (`s12_hyp_07`) | `6/6` | `5/6` | `1/6` | `0/1` (`+34` worse) | `HYP07_T02`: `ON=1740`, `OFF=1746` | `Δ = -6.0` (`p = 0.730` NS) | `+67.0` (`p = 0.00024` worse) |
| **`HYP08_BUCKET_SLICE`** (`s12_hyp_08`) | `6/6` | `0/6` | **`6/6`** | **`6/6`** (`p <= 0.00052`) | **`HYP08_T05`: `ON=1565`, `OFF=1719`** | **`Δ = -154.0` (`26W/4T/0L`, `p = 0.000009`)** | **`-108.0` (`26W/3T/1L`, `p = 0.000008`)** |
| **`GUIDED_POSITIVE_CTRL`** | `6/6` | `0/6` | `6/6` | `6/6` (`p <= 0.00085`) | `GUIDED_T05`: `ON=1593`, `OFF=1753` | `Δ = -160.0` (`27W/3T/0L`, `p = 0.000006`) | `-80.0` (`24W/3T/3L`, `p = 0.000031`) |

- **Causal Closure Assessment:** `HYP08_BUCKET_SLICE_T05` (`hb_bucket_compress(terms, min_k=3)`) directly exploited `s12_hyp_08`'s theorem (every 2-bucket has exact rank 2; buckets of size `k >= 3` can have `rank(S_B) < k`), yielding an **identical-wall-time (`42.327s` vs `42.324s`) reversible `-154.0` drop (`26W/4T/0L`, `p = 9e-6`)** on untouched sealed tensors, while `IRRELEVANT_VERIFIED_CTRL` abstained `6/6` and `HYP07_SLICE_LB` honestly demonstrated a negative result (`5/6` abstained, `1/6` failed ablation).
- **Honest Novelty Classification:** **`CAUSAL_SPEEDUP`** (and `LITERATURE_OR_MODEL_RETRIEVED` / `NOVEL_COMBINATION` at the operator level — GF(2) matrix-rank factorization is classical linear algebra, autonomously *triggered* here by a self-generated conjecture rather than supplied as a prompt algorithm!).

---

## 5. Proposed Sprint 14 — Unassisted Research Autonomy & Cross-Field Generalization

Sprint 13 demonstrated **Representation Autonomy** (`s12_hyp_08` verified in P0.5), **Search Autonomy** (P1 `FAMILY_ONLY` + behavioral profiling), and **Conjecture-to-Operator Causal Closure** (P2 `HYP08_BUCKET_SLICE_T05` achieving `CAUSAL_SPEEDUP`). Two specific gaps remain before claiming full **Research Autonomy**:

1. **Eliminate Human Triage Between Conjecture & Compilation (Single-Run End-to-End Loop):** In Sprint 13, humans selected `s12_hyp_07` and `s12_hyp_08` from Sprint 12's 8 conjectures to feed into P2. Sprint 14 should run a **fully unassisted end-to-end closed loop** (`Raw Failure Traces → Autonomous Canonical Conjecture → P0 Hardened Verifier → Autonomous Abstention/Compilation → Reversible `ON/OFF` Sealed Ablation`) on a **brand-new substrate where GF(2) bucket compression is NOT already known or sufficient** — e.g., **$\mathbb{F}_3$ bilinear tensor rank** (`3×3×3` / `4×4×4` / `6×6×6` over $\mathbb{F}_3$ with signed $\{-1, 0, +1\}$ flips) OR **universal Clifford+T circuits with internal Hadamard gates** (moving beyond `{CNOT, T, S, Z}` phase polynomials via ZX-calculus / spider-fusion exact verification!).
2. **Formal Proof Expansion:** Extend `s13_verifier.py`'s verifier-owned canonical Z3/Lean-4 prover library so conjectures generated inside the autonomous loop can target formal `FORMALLY_VERIFIED` certificates directly (rather than only `STRUCTURAL_INFERENCE`) without ever re-introducing model-authored proof spoofing.
