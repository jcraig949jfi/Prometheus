# Project Prometheus — Sprint 23 Pre-Registered Experimental Contract
## "Contextual Knowledge, Conditional Abstraction & Selective Unlearning" (`S23-CDE-04`)

**Branch:** `sprint23/contextual-knowledge`  
**Parent Commit:** `sprint22/failure-compression @ ca8b540d7` (verified ancestor; `0` bytes modified in `rso/` and S1–S22)  
**Authorized Marginal Paid LLM Spend:** **`$0.0000`** (100% deterministic CPU evaluation; `0` runtime LLM adjudications)  
**Pre-Registration Lock:** Frozen AFTER P0 custody/audit (`S23_P0_AUDIT_RECEIPT.json`) and BEFORE any execution of P1–P6 or exposure of any sequestered S23 confirmation manifest.

---

## 1. Non-Negotiable Scientific, Custody & Accounting Rules

1. **Zero LLM Adjudication:** 100% deterministic verifier-owned code (`verify_sat_assignment`, `verify_rcpsp_schedule`).
2. **Absolute Preservation of Prior Artifacts & All 17 Historical Reserve Groups (`100%` UNTOUCHED):**
   - `rso/` and all `comp_sprint16..22` modules/receipts: `0` bytes modified.
   - All **13 S18–S21 historical reserves** + all **4 S22 confirmation reserves** (`S22_RCPSP_CONFIRM_ID/OOD`, `S22_SHIFT_CONFIRM_A/B/C`, `S22_CDE_RCPSP_CONFIRM_G1..G5`, `S22_CDE_SAT_CONFIRM_SG1..SG5`) remain `100%` UNTOUCHED throughout Sprint 23.
3. **Single-Worker Operational Independence:** Reuse existing compiled C-VM SAT solver (`s19_dsl_vm`) and bounded 17-primitive RCPSP VM (`s20_structural_op_vm`). Deterministic work-equalized RCPSP budgets (`max_prim_work`, `wall_limit_sec=None`) under multiprocessing.
4. **Strict Separation of Cost Ledgers:**
   - Marginal paid LLM API expenditure (`$0.0000`) reported separately from subscription-equivalent assistant orchestration, wall-clock duration, CPU seconds, and logical work counters.
   - Every policy pays full end-to-end runtime cost: feature extraction, matrix/model updates, uncertainty calculation, acquisition scoring, exploration, and failed attempts.
5. **Strict Pre-Action & Representation-Invariant Features:** Zero post-action or future information may enter any feature vector. All SAT and RCPSP context descriptors are mathematically invariant to variable/clause/polarity or job relabeling.
6. **Denominator & Censoring Clarity:** All relative improvements explicitly state their baseline denominator (`100 * (B - A) / |B|`), report speedup factors (`B / A`) separately, and report BOTH fixed-budget solution quality AND time-to-target with explicit failure/right-censoring rates.
7. **Permitted Verdicts Only:** `PROMOTE`, `HELD`, `FALSIFIED`, `INDETERMINATE`, `VERIFIED_BASELINE_ONLY`, `NOT_EXECUTED_GATE_FAILED`. A conventional baseline winning is reported transparently as a scientifically valuable outcome.

---

## 2. Locked Fresh Sprint 23 Disjoint Manifests (`0` Overlap with S16–S22; 19 Manifests)

Verified programmatically in [`S23_P0_AUDIT_RECEIPT.json`](./receipts/S23_P0_AUDIT_RECEIPT.json): `2,716` fresh SAT instances (`0` overlap with S16–S22, `100%` internally unique) and `200` fresh non-saturated RCPSP/Shift instances (`0` overlap with S18–S22, `min_cpm_gap_pct = 86.44% >= 15.0%`).

| Manifest | Role | Scale | Custody Status | Locked SHA-256 Prefix |
|---|---|---|---|---|
| `S23_SAT_DEV` | P0/P1 calibration & variance pilot | `N=24` | DEV | `334721b47c52b671` |
| `S23_SAT_PHASE_A_TRAIN` | P1 Phase A fixed-observation train | `N=36` | DEV/TRAIN | `e2aab23e9f220d0d` |
| `S23_SAT_PHASE_A_TEST_ID` | P1 Phase A unseen ID evaluation | `N=24` | VAL | `015ba26b564a0b6a` |
| `S23_SAT_PHASE_A_TEST_OOD` | P1 Phase A unseen OOD regime | `N=24` | VAL | `601d709863f7f06b` |
| `S23_SAT_LINEAGES_PRIMARY_K20_T64` | P1 Phase B/C primary lineages | `K=20 × T=64` | PRIMARY | `1bafb333185aedcf` |
| `S23_SAT_PROBE_PRIMARY` | P1 Phase C paired independent probes | `N=24` | PRIMARY | `7c05cfd0cc2e0615` |
| `S23_SAT_LINEAGES_CONFIRM_K20_T64` | P1 untouched confirm lineages | `K=20 × T=64` | **SEQUESTERED** | `1158ae2e33747633` |
| `S23_SAT_PROBE_CONFIRM` | P1 untouched confirm paired probes | `N=24` | **SEQUESTERED** | `edd7de53a91dd798` |
| `S23_RCPSP_DEV` | P2 RCPSP training / DEV | `N=20` | DEV | `37dfd3a22e839a7a` |
| `S23_RCPSP_VAL_ID` | P2 unseen ID instances | `N=16` | VAL | `d7bd2570f3ea7fb4` |
| `S23_RCPSP_VAL_OOD` | P2 unseen problem families | `N=16` | VAL | `a42ab06eed119bab` |
| `S23_RCPSP_CONFIRM_ID` | P2 untouched confirm ID | `N=20` | **SEQUESTERED** | `9efbb043de1c9d96` |
| `S23_RCPSP_CONFIRM_OOD` | P2 untouched confirm OOD | `N=20` | **SEQUESTERED** | `63a587de814172fe` |
| `S23_SHIFT_DEV_{A,B,C}` | P3 natural `A→B→C→A` DEV shift | `3 × N=16` | DEV | `7fb3ef90` / `eb57e8c4` / `5ea2d2ad` |
| `S23_SHIFT_CONFIRM_{A,B,C}` | P3 untouched confirm shift | `3 × N=20` | **SEQUESTERED** | `3e1e6111` / `f98fe0ab` / `4689acfb` |

---

## 3. Hypotheses, Sample Sizes & Frozen Promotion Gates

Power justification from P0 (`S23_SAT_DEV` pilot: `4.286 ms` per 2-seed SAT eval; S22 lineage-level SD ~`23%` on single 4-gen block, dropping to `~8–10%` across `24` paired probes): `K = 20` strictly independent lineages (`T = 64` problems each) with `N = 24` paired independent probes provides `> 80%` power at `alpha = 0.05` (two-sided) to detect `>= 5.0%` computational reduction. All statistical inference is conducted strictly at the independent lineage or problem-family level with Holm-Bonferroni correction within each claim family.

### P1 — `S23-CDE-04`: SAT Cumulative Experience (`S23-CKH-01` & `S23-CKH-02`)
- **Arms (11):** `MEMORYLESS`, `EXACT_MEMOIZATION`, `S22_POS_NEG_COMBINED`, `S22_RIDGE_13` (context-free 13-param ridge), `RESET_EACH_PROBLEM`, `FROZEN_PRETRAINED_RIDGE`, `SHUFFLED_EXPERIENCE_RIDGE`, `CONTINUOUS_RIDGE_GREEDY` (contextual), `LINEAR_CONTEXTUAL_UCB` (LinUCB), `LINEAR_THOMPSON_SAMPLING` (Linear TS), and `AOS_UCB` (conventional context-free bandit).
- **Phase A (Fixed-Observation Prediction):** Identical offline random observations on `S23_SAT_PHASE_A_TRAIN` (`36 × 36` operator-instance evaluations); evaluate RMSE, ranking Spearman/top-1 accuracy, utility-sign accuracy, uncertainty calibration (90% interval coverage / NLL), false-exclusion rate, and top-choice regret on `TEST_ID` and `TEST_OOD`.
- **Phase B (Closed-Loop Stream) & Phase C (Experience Accumulation):** `K = 20` independent lineages × `T = 64` sequential SAT problems, evaluated on paired independent probe suite (`N = 24`) at checkpoints `0, 1, 4, 16, 64` prior problems. Target threshold locked from DEV: `>= 10.0%` flips reduction vs unhooked C-VM baseline (`max_evals = 8`, fixed-budget quality + time-to-target with explicit censoring).
- **Frozen Promotion Gates:**
  - **`S23-CKH-02` (Cumulative Experience):** Best persistent continuous learner achieves `>= 5.0%` fully accounted CPU reduction (`p_Holm < 0.05`, 95% CI > 0) AND non-inferior reach (`CI_low >= -0.05`) vs EACH of `MEMORYLESS`, `EXACT_MEMOIZATION`, `RESET_EACH_PROBLEM`, `SHUFFLED_EXPERIENCE_RIDGE`, and `FROZEN_PRETRAINED_RIDGE` at checkpoint `64` (showing monotonic/causal gain from `0 -> 64` on paired probes), verified independently on sequestered `S23_SAT_CONFIRM`.
  - **`S23-CKH-01` (Conditional Contextual Abstraction over Context-Free Baselines):** Contextual learner (`GREEDY` / `LinUCB` / `Linear TS`) additionally beats BOTH context-free `S22_RIDGE_13` AND conventional `AOS_UCB` by `>= 5.0%` CPU (`p_Holm < 0.05`) on unseen probes/confirm; otherwise honestly adjudicated `VERIFIED_BASELINE_ONLY` (if context-free ridge/AOS captures the gain) or `HELD`.

### P2 — RCPSP Context-Dependent Transformation Utility (`S23-CKH-01`)
- **Models & Baselines (9):** `MEMORYLESS`, `S22_POS_ONLY`, `S22_NEG_ONLY`, `STD_ADDITIVE_RIDGE`, `SELECTOR_SPECIFIC_RIDGE`, `ADDITIVE_CONTEXTUAL_RIDGE`, `INTERACTION_RIDGE`, `LOW_RANK_BILINEAR`, plus closed-loop `AOS_UCB` and `ALNS`.
- **Counterfactual Cloned-State Evaluation:** Evaluate transformations from identical cloned, verified solver states across selectors to isolate true selector-dependent utility from state-visitation confounds.
- **5 Distinct Evaluation Regimes:** (1) Unseen instances from familiar families (`VAL_ID`), (2) Unseen problem families (`VAL_OOD`), (3) Unseen selector combinations (using structural selector descriptors, never claiming extrapolation from categorical IDs alone), (4) Unseen transformations (using structural transform descriptors), (5) Joint selector + problem-family shifts.
- **Frozen Promotion Gate:** Interaction/bilinear model must achieve `AUC >= 0.65` AND significantly beat `ADDITIVE_CONTEXTUAL_RIDGE` and `SHUFFLED` (`p_Holm < 0.05`) across shifted regimes, AND demonstrate closed-loop utility vs `AOS_UCB` / `ALNS` before opening `S23_RCPSP_CONFIRM`. If additive ridge or `AOS_UCB`/`ALNS` wins, verdict is `VERIFIED_BASELINE_ONLY` or `HELD`.

### P3 — Selective Unlearning & Contextual Revocation (`S23-CKH-03`)
- **Environments:** (A) Controlled synthetic diagnostic environment with known ground-truth shifts (`A→B→C→A` recurrence, gradual drift, abrupt inversion, transient noise, and context-subspace-localized shift), AND (B) Natural RCPSP shift stream `S23_SHIFT_DEV_{A,B,C}` (`A→B→C→A`).
- **Policies (8):** `FROZEN_GRAPH`, `REVOCABLE_GRAPH_UNIFORM`, `CONTEXTUAL_UCB_NO_GRAPH`, `SW_UCB`, `D_UCB`, `PH_RESET_UCB`, `REVOCABLE_GRAPH_AOS_UCB`, `CONTEXT_LOCAL_REVOCABLE_CONTEXTUAL_UCB`.
- **Frozen Promotion Gate:** `>= 10.0%` cumulative regret reduction (`p_Holm < 0.05`, 95% CI > 0) vs `FROZEN_GRAPH` AND beats or demonstrates statistically significant selective-retention/reacquisition advantage over `SW_UCB`/`D_UCB`/`PH_RESET_UCB`, with `<= 5.0%` FP suspension and `0` formal dependency violations, before opening `S23_SHIFT_CONFIRM`.

### P4 — Compression & Representation Efficiency (`S23-CKH-04`)
- **Representations (8):** `FULL_HISTORY`, `EXACT_MEMOIZATION`, `INCREMENTAL_RIDGE_SUFF_STATS`, `REPLAY_BUFFER_FIFO`, `RESERVOIR_SAMPLING`, `CONTEXT_LOCAL_COMPRESSED_STATS`, `LOW_RANK_BILINEAR`, `REVOCABLE_GRAPH_PLUS_COMPRESSED_UTILITY`.
- **Frozen Promotion Gate:** `>= 2.0×` deployable serialized memory compression vs `FULL_HISTORY` with `<= 1.0%` performance loss on unseen predictive accuracy and downstream solver utility, plus intact contradiction recovery.

### P5 — Integrated Cognitive Composition (`S23-CKH-05`, Gated)
- Executed ONLY if P1–P3 demonstrate independently useful components warranting a `2×2×2` factorial (`Contextual Utility ON/OFF × Uncertainty Acquisition ON/OFF × Revocable Empirical Edges ON/OFF`) alongside strongest conventional baselines.
- **Frozen Promotion Gate for Superadditivity:** Combined architecture must beat the strongest single constituent AND exhibit a positive, statistically supported interaction (`p < 0.05`, 95% CI > 0) over the additive null model.

### P6 — Adversarial Falsification Suite (`F1`–`F10`)
- Deterministic execution of all 10 attacks: `F1` Exact-repeat contamination, `F2` Feature leakage, `F3` Experience destruction, `F4` Context inversion, `F5` Random environment, `F6` Overhead dominance, `F7` Catastrophic forgetting, `F8` Strong baseline substitution, `F9` Representation invariance (exact SAT var/clause/polarity relabeling & RCPSP job permutation), `F10` Reward proxy failure.
