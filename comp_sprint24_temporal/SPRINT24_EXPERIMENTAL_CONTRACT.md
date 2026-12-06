# Project Prometheus — Sprint 24 Pre-Registered Experimental Contract
## "Temporal Abstraction, Delayed Utility & Autonomous Executable Strategy Discovery"

**Branch:** `sprint24/temporal-abstraction`  
**Parent Commit:** `sprint23/contextual-knowledge @ 21db70c7a` (verified ancestor; `0` bytes modified in `rso/` and S1–S23)  
**Authorized Additional Paid LLM Spend:** **`$0.0000`** (single-worker, independent, offline deterministic CPU, <= 60 min compute cap)  
**Pre-Registration Lock:** Frozen AFTER P0 custody/arithmetic audit (`S24_P0_AUDIT_RECEIPT.json`) and BEFORE any execution of P1–P6.

---

## 1. Custody, Discipline & Permitted Verdicts

1. **Zero LLM adjudication or runtime reasoning.** All evaluation is 100% deterministic verifier-owned code.
2. **All 19 Historical Confirmation Reserves Preserved `100%` UNTOUCHED:**
   - 17 S18–S22 historical reserves + `S23_SAT_CONFIRM` + `S23_RCPSP_CONFIRM`.
   - `S23_SHIFT_CONFIRM` is formally recorded as `CONSUMED_AFTER_GATE` with its original `HELD` verdict and is NEVER reopened.
3. **Staged Termination Discipline:**
   - Execute **P1** (RCPSP Temporal Utility & Counterfactual Horizon Audit) and **P2** (Independent SAT Cumulative Learning Confirmation) unconditionally.
   - **P3, P4, P5 are STRICTLY GATED on P1!** If P1 fails to establish practically useful, continuation-robust delayed utility beyond `H=1`, random continuation effects, smoothing, and extra work, **terminate P3–P5 immediately** and record `NOT_EXECUTED_GATE_FAILED` in their receipts.
   - Execute **P6** (`F1–F12` Falsification Suite) across all evaluated findings regardless of P1 outcome.
4. **Permitted Verdicts Only:**
   `VERIFIED_DELAYED_SIGNAL`, `VERIFIED_BASELINE_CUMULATIVE_LEARNING`, `VERIFIED_EXECUTABLE_STRATEGY`, `VERIFIED_STRATEGY_TRANSFER`, `VERIFIED_HIERARCHICAL_COMPOSITION`, `HELD`, `FALSIFIED`, `INDETERMINATE`, `NOT_EXECUTED_GATE_FAILED`.
   No general temporal-abstraction claim may be promoted solely from a synthetic diagnostic environment.

---

## 2. Locked Fresh Sprint 24 Disjoint Manifests (`0` Overlap with S16–S23; 9 Manifests)

Verified programmatically in [`S24_P0_AUDIT_RECEIPT.json`](./receipts/S24_P0_AUDIT_RECEIPT.json): `6,216` fresh SAT instances (`0` overlap S16–S23) and `108` fresh non-saturated RCPSP instances (`0` overlap S18–S23, `min_cpm_gap_pct = 68.32% >= 15.0%`).

| Manifest | Role | Scale | Custody | Locked SHA-256 Prefix |
|---|---|---|---|---|
| `S24_RCPSP_DEV` | P1/P3 RCPSP training & discovery | `N=20` | DEV | `705a231eaa3d3bba` |
| `S24_RCPSP_VAL_ID` | P1/P3/P4 familiar-family validation | `N=20` | VAL | `7d272341c2c86b5a` |
| `S24_RCPSP_VAL_OOD` | P1/P3/P4 unseen-family validation | `N=20` | VAL | `d698bb432092012f` |
| `S24_RCPSP_CONFIRM_ID` | Gated P3–P5 untouched confirm ID | `N=24` | **SEQUESTERED** | `a39af5f03400151e` |
| `S24_RCPSP_CONFIRM_OOD` | Gated P3–P5 untouched confirm OOD | `N=24` | **SEQUESTERED** | `1b2335a0c47384cd` |
| `S24_SAT_DEV` | P2 SAT threshold calibration | `N=24` | DEV | `4a3305707aebf209` |
| `S24_SAT_CONFIRM_LINEAGES_K24_T256` | P2 fresh S24 confirmation lineages | `K=24 × T=256` | P2 CONFIRM | `52822fa5338d9b42` |
| `S24_SAT_CONFIRM_PROBE_ID` | P2 paired ID confirmation probes | `N=24` | P2 CONFIRM | `0dd662466594cd51` |
| `S24_SAT_CONFIRM_PROBE_SHIFT` | P2 paired shifted-family probes | `N=24` | P2 CONFIRM | `84a7f8b2b0a01551` |

---

## 3. Work Packages, Estimands & Frozen Gates

### P1 — RCPSP Temporal Utility & Counterfactual Horizon Audit (`S24-TAH-01`)
- **Design:** Cloned verified states across `S24_RCPSP_DEV` (`20`), `VAL_ID` (`20`), `VAL_OOD` (`20`) × `2` distinct search stages (`EARLY_FBI`, `STAGNATED_20`) × `20` initial operators × `6` horizons `H ∈ {1, 2, 4, 8, 16, 32}` × `2` frozen continuation policies (`UNIFORM_RANDOM`, `FROZEN_AOS_UCB`) × `R=2` replicates with matched CRN streams.
- **Estimand:** $U_H(s, a; \pi) = \mathbb{E}[Q(S_H) \mid S_0=s, A_0=a, \pi] - \mathbb{E}[Q(S_H) \mid S_0=s, \bar{a}_{\text{ref}}, \pi]$, strictly separating terminal current-solution quality `Q_cur`, incumbent quality `Q_best`, and work-normalized `Q_best / work_H`.
- **Anti-Smoothing Gate for P3–P5:** Every horizon-trained model `f_H` (`H=1..32`) is evaluated on the **exact same unseen downstream target (`U_16`, `U_32`)** on `VAL_ID` and `VAL_OOD`. P1 passes ONLY if delayed horizon training beats `H=1` by `>= 5.0%` counterfactual regret reduction (`p_Holm < 0.05`) OR establishes continuation-robust (`cross_policy_Spearman >= 0.40`) delayed signal beating `SHUFFLED` on both `VAL_ID` & `VAL_OOD` with strictly higher Spearman than `H=1` (`+0.05`).

### P2 — Independent Confirmation of Conventional Cumulative SAT Learning
- **Design:** Frozen S23 `AOS_UCB` vs `MEMORYLESS`, `RESET_EACH_PROBLEM` (within-problem UCB reset per problem), `EXACT_MEMOIZATION`, `FROZEN_PRETRAINED` (frozen after 1 problem), `SHUFFLED_EXPERIENCE`, `BEST_FIXED_CONVENTIONAL` (selected strictly on `S24_SAT_DEV`), and `S22_RIDGE_13`.
- **Scale:** `K=24` strictly independent lineages × `T=256` sequential problems, evaluated on paired independent probes (`S24_SAT_CONFIRM_PROBE_ID` `N=24` and `S24_SAT_CONFIRM_PROBE_SHIFT` `N=24`) at checkpoints **`0, 1, 4, 16, 64, 256`**. Locked target threshold from DEV: `10.0%` flips reduction (`max_evals = 6`).
- **Separate Verdicts & Metrics:**
  1. **Fixed-budget quality (pp):** Direct percentage-point improvement over `RESET_EACH_PROBLEM`, `MEMORYLESS`, `EXACT_MEMOIZATION`, `FROZEN_PRETRAINED`, `SHUFFLED_EXPERIENCE` (`p_Holm < 0.05`, `CI > 0`).
  2. **Equal-quality acceleration (`EIRA(n)`):** $C_{\text{RESET}} / C_{\text{EXPERIENCED}}(n)$ at equivalent verified quality (reporting time-to-target with explicit right-censoring rates).
  3. **Amortized economic benefit (`EIRA_AMORTIZED(n, m)`):** $C_{\text{RESET}}(m) / [C_{\text{ACQ\_INC}}(n) + C_{\text{EXP}}(n, m) + C_{\text{MAINT}}]$ distinguishing byproduct experience ($C_{\text{ACQ\_INC}} = 0$) from dedicated offline training, reporting exact deployment break-even `m*`.

### P3, P4, P5 (Strictly Gated on P1) & P6 (`F1–F12` Mandatory Falsification)
- **P3 (Autonomous Strategy Discovery):** Typed `ExecutableStrategy` (applicability predicate, 2–4 primitive ops, termination, work cap, provenance) compared across Attribution Arms `A..J`. Minimum practical effect for promotion: `>= 5.0%` verified end-to-end improvement over strongest resource-matched conventional baseline (`AOS_UCB`, `ALNS`).
- **P4 (Strategy Transfer & Reversible Ablations):** Unseen instances/families/isomorphisms + reversible ablations (remove op, swap order, random substitute, disable termination/applicability, reset utility) under strictly matched primitive work.
- **P5 (Hierarchical Composition & Selective Strategy Revision):** Executed ONLY if P3/P4 verify a useful flat strategy library.
- **P6 (`F1–F12` Mandatory Falsification Suite):** Executes all 12 attacks honestly across every active Sprint 24 claim.
