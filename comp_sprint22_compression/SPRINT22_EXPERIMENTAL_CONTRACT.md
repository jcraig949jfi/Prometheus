# Project Prometheus — Sprint 22 Pre-Registered Experimental Contract
## "Failure Compression and Cumulative Sagacity" (`S22-CDE-03`)

**Branch:** `sprint22/failure-compression`  
**Base Commit:** `sprint21/epistemic-plasticity @ a616bb45b`  
**Authorized Paid LLM Spend:** **`$0.00`** (Deterministic CPU-only; 2-hour aggregate pilot budget)  
**Pre-Registration Lock:** Frozen BEFORE any execution of P1–P6 or exposure of any sequestered S22 confirmation split.

---

## 1. Non-Negotiable Scientific & Custody Rules

1. **Zero LLM adjudication or evaluation:** 100% deterministic verifier-owned code (`VerificationAuthority`).
2. **Absolute preservation of frozen `rso/`, S1–S21 artifacts/verdicts, and ALL 13 existing untouched historical confirmation reserves:**
   - `S18_SAT_CONFIRM_ID`, `S18_SAT_CONFIRM_OOD`
   - `S20_RCPSP_CONFIRM_ID`, `S20_RCPSP_CONFIRM_OOD`
   - `S20_SHIFT_CONFIRM_A_TIGHT_BOT`, `S20_SHIFT_CONFIRM_B_DEEP_SPARSE`, `S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED`
   - `S21_RCPSP_CONFIRM_ID`, `S21_RCPSP_CONFIRM_OOD`
   - `S21_SHIFT_CONFIRM_A_TIGHT_BOT`, `S21_SHIFT_CONFIRM_B_DEEP_COUPLED`, `S21_SHIFT_CONFIRM_C_BIMODAL_COUPLED`
   - `S21_CDE_CONFIRM_G1..G5`
3. **Single-worker independence & zero vocabulary bloat:** Reuse existing 17 verified structural primitives (`s20_structural_op_vm.py`) and compiled C-VM (`s19_dsl_vm.py`). No external integrations or new domains.
4. **Reject simpler explanations first:** Every cumulative-intelligence claim must explicitly distinguish itself from exact caching/memoization (`L1`), elementary context-sensitive utility prediction (`STD_UTILITY_MODEL`), and adaptive operator selection (`AOS_UCB`).
5. **Independent domain adjudication:** Adjudicate RCPSP and SAT separately. Never infer a general cross-domain law from pooled results when mechanisms differ.
6. **Honest stopping & reserve custody:** If DEV/VAL/Primary fails a pre-registered promotion gate, report `HELD` and preserve the corresponding fresh S22 confirmation split untouched.

---

## 2. Locked Fresh Sprint 22 Benchmark Manifests (`0` Overlap with S16–S21; 50 Manifests)

| Split | Role | Scale | Status | Locked SHA-256 Prefix |
|---|---|---|---|---|
| `S22_RCPSP_DEV` / `VAL` | P1/P2/P5 RCPSP DEV & VAL (`0%` CPM sat) | `N=20` / `N=24` | DEV / VAL | `6fe0d821` / `d81c610d` |
| `S22_RCPSP_CONFIRM_ID` / `OOD` | P5/P6 untouched RCPSP confirmation | `N=30` / `N=28` | **SEQUESTERED** | `7f36704e` / `c42a35ad` |
| `S22_SHIFT_DEV_{A,B,C}` | P4 non-saturated `A→B→C→A` DEV (`min gap >=94%`) | `3 × N=16` | DEV | `9183e96c` / `801a130b` / `2edc836e` |
| `S22_SHIFT_CONFIRM_{A,B,C}` | P4/P6 untouched shift confirmation | `3 × N=20` | **SEQUESTERED** | `88effb63` / `bf19677e` / `8ba05ec6` |
| `S22_CDE_RCPSP_G1..G5` | P3 primary 5-gen RCPSP CDE-03 | `5 × (8 DEV + 12 EVAL)` | P3 Primary | `ab838d43` .. `a4b2c4e4` |
| `S22_CDE_RCPSP_CONFIRM_G1..G5` | P3/P6 untouched RCPSP CDE-03 confirm | `5 × (8 DEV + 12 EVAL)` | **SEQUESTERED** | `f7cd47e7` .. `92520043` |
| `S22_CDE_SAT_SG1..SG5` | P3 primary 5-gen Native C-VM SAT CDE-03 | `5 × (8 DEV + 12 EVAL)` | P3 Primary | `91516e60` .. `1c3ca8de` |
| `S22_CDE_SAT_SG1..SG5_CONFIRM` | P3/P6 untouched SAT CDE-03 confirm | `5 × (8 DEV + 12 EVAL)` | **SEQUESTERED** | `f267a496` .. `cbf0d3d6` |

---

## 3. Pre-Registered Claim Families, Statistical Procedures & Promotion Gates

- **Primary Inference Unit (P3 `S22-CDE-03`):** Independent lineage level (`K = 24` independent lineages per arm, aggregating Generations `G2..G5` into one scalar per lineage before two-sided paired sign-flip permutation + `2,000`-resample lineage bootstrap 95% CI). Repeated generations within a lineage are NEVER treated as independent observations.
- **Cost Accounting Ledger:** Every arm separates `initial_acquisition_cpu_sec` from `subsequent_discovery_cpu_sec` (charging unsuccessful attempts, verification, maintenance, compression, retrieval, and reassessment). Unsuccessful iterative runs are charged full budget-capped cost (`B_max` evals + full CPU).
- **Effect-Size Reporting:** Every primary contrast reports point estimate, 95% CI, whether `CI_low > 0%` (positive effect established), and whether `CI_low >= 10%` (minimum meaningful effect established).

### Separate Adjudicated Claim Families

1. **P1 — Clean Target-Domain 2×2 Memory Factorial (`CF-Factorial`):**
   - Primary 2×2 arms (zero external priors): `MEMORYLESS`, `TARGET_POS_ONLY`, `TARGET_NEG_ONLY`, `TARGET_COMBINED_POS_NEG`.
   - Attribution controls: `EXACT_MEMOIZATION`, `STD_UTILITY_MODEL` (ridge/empirical context-feature regression), `SHUFFLED_MEMORY`, `FROZEN_MEMORY`, `CONVENTIONAL_AOS_UCB`, plus separate `EXTERNAL_SOFT_PRIOR` arm with real measured acquisition ledger.
   - Primary contrast: `TARGET_COMBINED_POS_NEG` vs `MEMORYLESS`. Secondary contrasts: Pos main effect, Neg main effect, Pos×Neg factorial interaction, and vs `EXACT_MEMOIZATION` / `STD_UTILITY_MODEL` / `SHUFFLED_MEMORY`.
2. **P2 — Three-Level Failure Compression & Generalization (`CF-L1-Recall`, `CF-L2-Gen`, `CF-L3-Constructive`):**
   - **L1 (Exact Failure Recall):** Compare exact `(candidate_sig, context_bin, verifier_ver)` memoization vs `NegativeKnowledgeRegistry` on repeated vs novel candidates.
   - **L2 (Structural Failure Generalization):** Train on held-in operator/problem families; predict utility/failure of **strictly unseen operator families AND unseen problem families** (0 exact-ID or near-duplicate overlap!). Measure AUC/calibration (Brier/ECE), false-exclusion rate, recall, and compare vs `STD_UTILITY_MODEL`, uncompressed storage, and shuffled motif labels.
   - **L3 (Constructive Failure Knowledge):** Bounded deterministic synthesis that uses failed motifs + counterevidence to construct **genuinely novel operators (guaranteed not present in memory archive!)** by replacing failed structural components with untested complementary components. Verify via reversible evidence-removal ablation (`CONSTRUCTIVE_WITH_FAIL_MEM` vs `CONSTRUCTIVE_ABLATED_NO_FAIL_MEM` vs `TARGET_ONLY_SYNTH`).
3. **P3 — `S22-CDE-03` Cumulative Discovery Replication (`CF-CDE-RCPSP` & `CF-CDE-SAT`, Adjudicated Independently!):**
   - Provisional `K = 24` independent lineages × `5` generations (`G1..G5`), verified via prospective variance/power pilot.
   - Four primary outcomes: (1) budget-capped fully accounted CPU to threshold, (2) target-reaching probability `P(reach)`, (3) total fixed-horizon discovery cost, (4) verified useful discoveries per CPU second.
   - Conditions: structurally **related**, **unrelated**, and **misleading** historical-task sequences.
   - **Promotion Gate (independently for RCPSP and SAT):**
     1. **`>= 10.0%` fully accounted computational savings** of `TARGET_COMBINED_POS_NEG` vs `MEMORYLESS` (primary pre-registered contrast).
     2. **Multiplicity-adjusted statistical significance** (`p_Holm < 0.05` across primary CPU + fixed-horizon cost + discoveries/CPU endpoints; 95% CI excluding 0).
     3. **Noninferiority on target-reaching probability:** lower 95% CI of `(P_reach(COMBINED) - P_reach(MEMORYLESS)) >= -0.05`.
     4. **Beats `EXACT_MEMOIZATION` or demonstrates non-caching generalization** (attributed transparently!).
     5. **Independent untouched confirmation** on sequestered `S22_CDE_*_CONFIRM` clearing the same criteria!
4. **P4 — Empirically Learned & Revocable Interaction Graphs (`CF-Plasticity`):**
   - Strictly separate **formal dependency edges** (verifier-checked preconditions) from **empirical interaction edges** (context-indexed effect, SE, supporting/contradictory evidence, revocable!).
   - Compare: `FROZEN_GRAPH` (S20 static edge), `NO_GRAPH` (fixed portfolio), `INDEPENDENT_ROLLING`, `LEARNED_REVOCABLE_GRAPH`, `AOS_UCB`, `MEMORYLESS_REDISCOVERY`.
   - Gate on `S22_SHIFT_DEV` → untouched `S22_SHIFT_CONFIRM`: `>= 25%` regret reduction vs Frozen, beats `AOS_UCB` or `FROZEN_GRAPH` (`p_Holm < 0.05`), **`<= 5.0%` FP suspension**, `0` formal dependency violations, `100%` unrelated invariants & epistemic non-falsification.
5. **P5 — Adaptive Composition of Verified Interaction Motifs (`CF-Composition`):**
   - Dynamic `AOS_UCB` over verified composed motifs (reusing exact 17 primitives) vs Best Single, Fixed Composition, Fixed RR-6, Matched Native AOS, and Frozen `ALNS`.
   - Includes out-of-sample pre-evaluation interaction prediction test (predicting positive/negative/redundant interactions before evaluation!).
   - Preserves practical optimization gate (`>= 1.5%` mk OR `>= 8%` gap vs strong baseline + beats `ALNS` before confirmation exposure).
6. **P6 — 6-Scenario Falsification Challenge Suite & Gated Confirmation:**
   - Architecture MUST be tested on 6 explicit adversarial/edge scenarios (exact repeats favoring memoization; novel unseen failures; uninformative/random history; misleading history; overhead > utility tiny budget; historically failed candidate becomes optimal) where failures are expected and reported honestly!
