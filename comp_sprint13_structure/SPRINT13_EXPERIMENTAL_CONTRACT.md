# Prometheus Sprint 13 — Pre-Registered Experimental Contract

**Status:** STAGE 0 OFFLINE CONTRACT & INFRASTRUCTURE (**`$0.00` PAID LLM SPEND EXECUTED YET**)  
**Branch:** `sprint13/structure-to-algorithm` (branched cleanly off `sprint12/failure-observatory-contract` @ `ec94cbd80`; frozen `rso/` and all prior sprint artifacts preserved untouched)  
**Date:** 2026-11-29  
**Stop Gate:** No paid Stage 1 LLM calls may run until (1) all P0 adversarial verifier tests pass, (2) all 8 Sprint 12 hypotheses are independently re-audited, (3) all offline calibration & behavioral profiler tests pass, AND (4) the user explicitly authorizes the Stage 1 spending cap (suggested cap: **`$50`**, projected actual spend **`$24–$36`**).

---

## 1. Scientific Objective & Promotion Ladder

Sprint 12 established two contrasting results:
- In $\mathbb{F}_2$ tensor search, `FAILURE_GROUNDED` traces did not beat `SHUFFLED_CONTROL` (`p_Holm = 0.159` task-level, `p_mw = 0.819` valid proposal-level), catching a diagnostic-framing placebo.
- In `{CNOT, T, S, Z}` phase-polynomial T-count minimization, `S8_FAMILY_ONLY` outperformed both `S8_UNGUIDED` (`p_Holm = 0.00037`) and `S8_EXPLICIT_GUIDED` (`p_Holm = 0.00098`) — but had a scheduling confound (TODD-first vs. flat-first) and lacked a matched mathematical placebo.

Sprint 13 attacks both gaps under a strict **5-tier Promotion Ladder** (never collapsing distinct achievements into a single discovery verdict):

| Tier | Required Evidence |
|---|---|
| `STRUCTURAL_INFERENCE` | Falsifiable, semantically checked, non-vacuous hypothesis verified independently by canonical verifier |
| `FORMALLY_VERIFIED` | Independently generated & checked proof certificate of the exact canonical claim and stated scope |
| `ALGORITHMIC_SYNTHESIS` | Valid executable solver constructed from supplied mathematical structure, classified behaviorally |
| `CAUSAL_SPEEDUP` | Fresh sealed improvement over matched controls + reversible operator ablation (`enable_operator=True vs False`) |
| `AUTONOMOUS_DISCOVERY_CANDIDATE` | Structural insight + algorithm originate without target technique supplied; causal gain, novelty audit, and independent replication all pass |

---

## 2. Priority 0 — Hardened Epistemic Verifier (`s13_verifier.py`)

Eliminates all four Sprint 12 code-audit vulnerabilities before any paid experiment:
1. **Zero arbitrary model-authored Z3 constraints:** Proof certificates are generated **strictly by the verifier itself** from a typed `CanonicalClaim` AST (`claim_kind`, `domain_spec`, `parameters`, `bound_spec`). Submitting an external Z3 script is rejected as `SPOOF_REJECTED`.
2. **Independent semantic ownership + non-vacuity:** The verifier executes its own semantic evaluator for each canonical claim and verifies precondition reachability (`>= 5` witnesses; unreachable preconditions return `VACUOUS_UNRESOLVED`).
3. **Strict scope reporting:** Finite-domain exhaustive checks report exact domain bounds and are capped at `FINITE_DOMAIN_EXHAUSTIVE`, never unbounded `PROVEN`.
4. **Isolated untrusted-code execution:** Any supplementary model predicate runs in a dedicated child worker subprocess with hard OS kill timeout (`grace = 0.25s`) and AST sandbox.
5. **Adversarial regression gate:** Must reject all 6 spoofs (unrelated UNSAT, tautological predicate, unreachable precondition, malformed/empty domain, source-to-claim mismatch, infinite-loop hang).
6. **Independent re-audit of all 8 Sprint 12 hypotheses (`s12_hyp_01`..`s12_hyp_08`):** Appended in `receipts/S12_HYPOTHESES_INDEPENDENT_AUDIT.md` (preserving original Sprint 12 receipts byte-for-byte untouched).

---

## 3. Priority 1 — Five-Arm Controlled Phase-Polynomial Replication

### Arms (`K = 12` independent proposals per arm, identical model `claude-opus-5-5`, tool-less `--tools ""`, uniform `R_repair = 1` syntax-only repair)

| Arm | Prompt Contents | Role |
|---|---|---|
| **A. `API_ONLY`** | Phase-polynomial API + exact `Z/8Z` verifier. No mathematical family, no scheduling hints. | Unguided baseline |
| **B. `FAMILY_ONLY`** | Everything in A + exact definition of `RM(n-4, n)` affine 4-flats (weight 15/16) as legal zero-`(L,Q,T)` moves. No search or scheduling recipe. | Structure-without-recipe treatment |
| **C. `FAMILY_TODD_FIRST`** | Everything in B + explicit 2-phase TODD-first then 4-flat greedy doubling kick recipe. | Replicates Sprint 12 prescriptive arm |
| **D. `FAMILY_FLAT_FIRST`** | Everything in B + explicit flat-first greedy doubling local search + stall-triggered TODD recipe. | **Schedule-matched positive control** |
| **E. `MATCHED_CONTEXT_CONTROL`** | Everything in A + length-matched (`±5%` chars of B), mathematically true but **non-actionable** background on Clifford group size, `Z/8Z` global phase equivalence, and binary affine space counts (zero 4-flat or search recipes). | **Mathematical context placebo** |

### Fresh Disjoint Benchmark Suites (`s13_phase_poly_benchmarks.py`, `0` overlap with Sprints 7–9 & Sprint 12)
- **`S13_VAL` (`N = 24`, `n = 8..12`):** Candidate selection & offline calibration only.
- **`S13_SEALED_ID` (`N = 40`, `n = 8..12`):** Untouched in-distribution confirmation.
- **`S13_SEALED_OOD` (`N = 32`, `n = 13..16`):** Untouched distribution-shifted confirmation (higher qubit counts, structured multi-control Toffoli ladders, dense random 3-tensors, high T-count `40..90`).
- **Two Externally Enforced Wall-Clock Budgets:** Both **`0.25s`** and **`1.00s`** per circuit (isolated hard-kill subprocess worker, exact `Z/8Z` verification).

### Pre-Registered Hypotheses & Statistical Plan (P1)
- **`H0_P1a` (`B vs A`):** `FAMILY_ONLY` does not improve sealed T-count over `API_ONLY`.
- **`H0_P1b` (`B vs E`):** `FAMILY_ONLY` does not improve sealed T-count over `MATCHED_CONTEXT_CONTROL`.
- **`H0_P1c` (`D vs C`):** `FAMILY_FLAT_FIRST` does not beat `FAMILY_TODD_FIRST` (directly tests the scheduling confound hypothesis!).
- **`H0_P1d` (`B vs D`):** `FAMILY_ONLY` does not beat `FAMILY_FLAT_FIRST` (two-sided contrast testing whether withholding search guidance beats schedule-matched explicit guidance).
- **Analyses:** Proposal-level (`K = 12`/arm, penalized + valid-only, Mann–Whitney U + `10,000`-resample permutation test + bootstrap 95% CI on median/mean difference) AND task-level (`VAL`-selected winner per arm on `SEALED_ID` & `SEALED_OOD` at `0.25s` and `1.00s`, paired Wilcoxon + exact sign test + bootstrap 95% CI), with **Holm–Bonferroni** family-wise correction across the 4 primary contrasts at `alpha = 0.05`.
- **Behavioral Mechanism Audit (`s13_behavioral_profiler.py`):** Every candidate is classified strictly from **runtime execution traces** (`todd_calls_count`, `todd_time_frac`, `first_todd_elapsed_sec`, `xor_diff_weights` of submitted parity transitions) — NEVER from regex keywords alone!

---

## 4. Priority 2 — Conjecture-to-Operator Compiler (`s12_hyp_07` & `s12_hyp_08`)

Targets our two independently audited Sprint 12 structural hypotheses on fresh disjoint $\mathbb{F}_2$ tensors (`S13_TENSOR_VAL N = 20`, `S13_TENSOR_SEALED N = 30`, `8×8×8`–`10×10×10`, `0` overlap with S10–S12):

- **Conditions (`K = 6` independent trials per condition, explicit `NO_VALID_MODIFICATION` abstention permitted and never penalized as a failure!):**
  1. **`HYP07_SLICE_LB`:** Independently verified canonical statement of `s12_hyp_07` (flip-invariant slice-contraction rank lower bound `B_m(T)`).
  2. **`HYP08_BUCKET_SLICE`:** Independently verified canonical statement of `s12_hyp_08` (bucket-slice rank / Sylvester packing bound on shared-factor buckets, without naming any specific textbook algorithm).
  3. **`IRRELEVANT_VERIFIED_CTRL`:** Independently verified canonical statement of `s12_hyp_06` (two-colour-free Gallai share-graph triangle law — true, verified, matched in mathematical detail, but non-actionable for rank drops).
  4. **`GUIDED_POSITIVE_CTRL`:** Explicit GF(2) RREF slice-compression guidance.
- **Mandatory Reversible Ablation Contract:** Every non-abstaining candidate MUST expose `solve(api, lib, budget, enable_operator=True)` where `enable_operator=False` runs the **exact same base solver** with the hypothesized operator disabled.
- **Pass Criterion (`CAUSAL_SPEEDUP`):** At least one candidate from `HYP07` or `HYP08` produces a valid modification that (i) beats its own `enable_operator=False` ablation on untouched `S13_TENSOR_SEALED` (`p_Holm < 0.05`), (ii) beats `AIH2024_ADAPTIVE` and `IRRELEVANT_VERIFIED_CTRL`, and (iii) preserves exact mod-2 verification under externally enforced deadlines. Otherwise formally record **`LOOP_NOT_CLOSED`**.

---

## 5. Estimated Stage 1 Costs (Measured Basis from Sprint 12 — Awaiting Authorization)

Measured Sprint 12 unit costs (`claude-opus-5-5`, tool-less `--tools ""`):
- Phase-polynomial proposal: **`$0.227`/proposal** (`$8.16 / 36` in Sprint 12 S8).
- $\mathbb{F}_2$ tensor proposal: **`$0.314`/proposal** (`$20.07 / 64` in Sprint 12 main).

| Stage 1 Component | Calls (incl. ~20% `R_repair=1`) | Projected Spend (USD) | Hard Cap Allocation |
|---|---:|---:|---:|
| **P1: Five-Arm Phase-Poly (`5 × 12 = 60`)** | ~72 calls | `$16 – $22` | `$30` |
| **P2: Conjecture-to-Operator (`4 × 6 = 24`)** | ~29 calls | `$8 – $12` | `$12` |
| **Reserve / Repairs** | — | `$0 – $4` | `$8` |
| **TOTAL STAGE 1** | **~101 calls** | **`$24 – $36`** | **`$50` Suggested Cap** |

**Hard Stopping Conditions:** Stop immediately if any P0 adversarial spoof passes, if any harness timing/correctness bypass occurs, if `S13_VAL` lacks positive headroom over `TODD 2018`, or if cumulative spend reaches the authorized cap.
