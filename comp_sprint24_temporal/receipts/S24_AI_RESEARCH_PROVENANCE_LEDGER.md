# Project Prometheus — Sprint 24 AI-Assisted Research Process & Provenance Ledger

> **Scope Note (Descriptive Only):** Records descriptive provenance for hypotheses, bugs caught, terminated branches, and separated cost ledgers across Sprint 24. Not evidence of autonomous scientific capability.

---

## 1. Substantive Hypotheses & Experimental Controls Provenance

| Item | Proposed By | Role in Sprint 24 | Outcome |
|---|---|---|---|
| **S24-TAH-01..05 Temporal Abstraction hypotheses & strict P1 staged termination gate** | External Review / Human Directive (Sprint 24 prompt) | Pre-registered Sprint 24 architecture & termination discipline | P1 decisively falsified RCPSP delayed operator utility (`H=1..32`, 2 continuation policies), triggering clean termination of P3–P5 (`NOT_EXECUTED_GATE_FAILED`) and preserving `S24_RCPSP_CONFIRM_ID/OOD`. |
| **Exact reconciliation of S23 P5 `2×2×2` factorial arithmetic, P4 compression scope, P1 denominator, and F10 divergence** | External Review Directive (P0 #6–9) + Agent forensic audit | P0 arithmetic & scientific hygiene | Reconstructed `G_111 = 94.351` to `0.000`; exposed dominant 2-way interactions (`I_CTX_UNC=+36.633`, `I_UNC_REV=+41.169`) vs misreported marginal `I_CTX_REV=-2.393`; narrowed compression claim strictly to linear ridge coefficients; switched SAT quality deltas to direct percentage points (`pp`). |
| **Anti-smoothing held-out P1 evaluation (grading all `f_H` on the exact same unseen downstream `Q_best(16/32)` target)** | AI Agent (operationalizing Section 4 anti-smoothing rule) | Eliminating trajectory smoothing artifacts | Prevented any false positive from longer rollouts smoothing variance; proved `TRAIN_H4..H32` failed to beat `TRAIN_H1` or `SHUFFLED` on `VAL_ID`/`VAL_OOD`. |
| **Independent fresh S24 confirmation of conventional SAT `AOS_UCB` (`K=24 × T=256`, `ID` & `SHIFT` probes, equal-quality `EIRA` & `EIRA_AMORTIZED`)** | External Review Directive (Section 5) | P2 independent confirmation without touching `S23_SAT_CONFIRM` | Confirmed `VERIFIED_BASELINE_CUMULATIVE_LEARNING` across quality (`+18.16 pp` vs RESET, `p_Holm=0.0018`), TTT CPU (`+17.41%`, `p_Holm=0.0076`), shifted-family generalization (`+15.90 pp` vs RESET, `+2.68 pp` vs DEV-fixed, `p_Holm=0.024`), and exact equal-quality `EIRA = 3.23×–3.85×`. |

---

## 2. Bugs & Confounds Caught During Sprint 24

| Issue / Confound Caught | Detected By | How It Was Resolved |
|---|---|---|
| **S23 P5 `INT_CTX_x_REV` reported only half the `UNC=1` stratum (`+0.318`) and divided by `1e-9` when `mean_B=0`** | P0 arithmetic reconciliation | Published full 8-cell table, all 3 marginal main effects, all 3 marginal 2-way interactions, and exact 3-way decomposition in `S24_P0_AUDIT_RECEIPT.json`. |
| **P2 initial run stopped early at `g >= 10%` on checkpoints `1, 4, 16` (`full_budget_curve=False`) while running full `k=6` on `0, 64, 256`** | AI Agent (caught immediately because deterministic `BEST_FIXED_CONVENTIONAL` dipped from `+34.92` to `+22.63` at `1/4/16`!) | Fixed `_eval_agent_on_probes` to always execute full `k=6` for fixed-budget quality while recording exact early-stop step for time-to-target; re-ran P2 cleanly (`BEST_FIXED_CONVENTIONAL` strictly constant `+34.92` across all 6 checkpoints!). |
| **Typo `invs` vs `invariants` in `s24_final_adjudication_and_ekg._reg()`** | Runtime `TypeError` | Fixed parameter name and verified `S24_FINAL_EKG.json` integrity (`0` errors). |

---

## 3. Hypotheses Falsified & Branches Terminated

1. **S24-TAH-01 (RCPSP Delayed Single-Action Utility at `H = 2..32`):** **`FALSIFIED`** — Action-to-noise SNR *dropped* `6×` from `H=1` (`0.0502`) to `H=16` (`0.0080`), cross-policy rank agreement collapsed (`Spearman = -0.165` at `H=8`, `+0.044` at `H=32`), and delayed-horizon models failed to beat `H=1` (`0.00%`, `p_Holm=1.0` ID; worse OOD) or `SHUFFLED_NULL` on unseen downstream quality.
2. **P3 (Autonomous Executable Strategy Discovery), P4 (Strategy Transfer), P5 (Hierarchical Composition):** **`NOT_EXECUTED_GATE_FAILED`** — Cleanly terminated per preregistered P1 gate (zero wasted compute; `S24_RCPSP_CONFIRM_ID/OOD` preserved untouched).
3. **RCPSP Sequence-Order & Multi-Step Packaging (`P6 F3`, `F4`):** Live equalized-work (`600` work) RCPSP checks confirmed permuting `(A, B)` to `(B, A)` had `p = 0.797` (`0.18%` diff) and a random 3-op macro did not beat 20-op `AOS_UCB` (`-1.34%`, `p = 0.081`).
4. **Online `AOS_UCB` vs Offline DEV Ranking on In-Distribution SAT (`P6 F10`):** On `PROBE_ID`, offline DEV-selected `BEST_FIXED_CONVENTIONAL` (`+34.92 pp`, `160 B`) slightly led online `AOS_UCB_PERSISTENT` (`+32.85 pp`, `-2.07 pp`, `p_Holm=0.094`), whereas on shifted `PROBE_SHIFT`, online `AOS_UCB_PERSISTENT` (`+25.28 pp`) statistically beat `BEST_FIXED_CONVENTIONAL` (`+22.60 pp`, `+2.68 pp`, `p_Holm=0.024`)!

---

## 4. Separated Resource, Model & Computational Expenditure Ledgers

- **Additional Paid LLM API Spend:** **`$0.0000`** (`0` paid API calls; `0` runtime LLM reasoning or adjudication).
- **Subscription-Equivalent Development Usage:** Interactive Antigravity engineering/analysis session (tracked separately from `$0.00` runtime/API spend).
- **Measured Offline Deterministic Compute (Windows 11, 16 CPUs, well inside 60-min cap):**
  - P0 Custody, Arithmetic Reconciliation & 6,324-instance S24 Disjoint Verification: `30.0 s`
  - P1 RCPSP Multi-Horizon Counterfactual Audit (`60` instances × `2` stages × `20` ops × `2` reps × `2` policies × `32` steps): `86.2 s`
  - P2 SAT Cumulative Confirmation (`K=24 × T=256`, initial + post-bugfix clean rerun): `77.7 s + 77.9 s = 155.6 s`
  - P3–P5 Gate Termination Receipts + P6 `F1–F12` Suite + Final EKG: `~13 s`
  - **Total Measured S24 Compute Wall-Clock:** **`~4.7 minutes`** (`~285 s` wall; strictly single-worker, deterministic, work-equalized for all RCPSP comparisons).
