# Project Prometheus — Sprint 21 Pre-Registered Experimental Contract
## "Epistemic Plasticity, Failure Compression and Cumulative Discovery" (`EPH-01` / `S21-CDE-02`)

**Branch:** `sprint21/epistemic-plasticity`  
**Base Commit:** `sprint20/composable-structural-intelligence @ f042daf9f`  
**Authorized Paid LLM Spend:** **`$0.00`** (Deterministic CPU-first; 2-hour pilot budget; scale only when pilot justifies)  
**Pre-Registration Lock:** Committed BEFORE any execution of P1–P6 or any exposure of sequestered S21 confirmation suites.

---

## 1. Non-Negotiable Scientific & Custody Constraints

1. **Zero LLM adjudication or evaluation:** All promotion, composition, failure-compression, suspension, revival, and confirmation decisions execute deterministically under verifier-owned code (`VerificationAuthority`).
2. **Absolute custody preservation (`0` bytes modified in `rso/`, S1–S20 receipts, or any historical reserve):**
   All **7 historical confirmation reserves** remain **100% untouched**:
   - `S18_SAT_CONFIRM_ID`, `S18_SAT_CONFIRM_OOD`
   - `S20_RCPSP_CONFIRM_ID`, `S20_RCPSP_CONFIRM_OOD`
   - `S20_SHIFT_CONFIRM_A_TIGHT_BOT`, `S20_SHIFT_CONFIRM_B_DEEP_SPARSE`, `S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED`
3. **Single-worker operational independence:** Zero dependencies on Archimedes, Dyson Swarm, Cognifusion, or Humanity+.
4. **Reuse existing verified 17 structural primitives & bounded transactional VM (`comp_sprint20_operators/s20_structural_op_vm.py`):** No primitive vocabulary expansion unless an experiment documents a necessary missing operation; no arbitrary code execution or unrestricted self-modification.
5. **Equalized budgets & full cost accounting:** Every comparison charges knowledge acquisition, retrieval, failure recording/compression/reassessment, verification, translation, and runtime overhead transparently.
6. **Honest stopping & reserve-preservation rule:** If DEV/VAL fails to justify confirmation exposure, report **`HELD_RESERVE_PRESERVED`** and leave the corresponding sequestered S21 confirmation split untouched. Never retune thresholds after seeing results.

---

## 2. Locked Fresh Sprint 21 Benchmark Manifests (`0` Overlap with S16–S20; 50 Manifests)

| Split | Role | Scale | Status | Locked SHA-256 Prefix |
|---|---|---|---|---|
| `S21_RCPSP_DEV` | P1/P2/P3 DEV screening | `N=24`, `36..52` jobs | DEV | `333ac1b74ead8bd43c7eb786` |
| `S21_RCPSP_VAL` | P1/P2/P3 held-out VAL | `N=30`, `40..60` jobs | VAL | `f5653f6615130bb8ddcf7ee3` |
| `S21_RCPSP_CONFIRM_ID` | P6 ID confirmation | `N=36`, `40..60` jobs | **SEQUESTERED** | `bc0428db823d1885e0efd453` |
| `S21_RCPSP_CONFIRM_OOD` | P6 OOD confirmation | `N=32`, `60..90` jobs | **SEQUESTERED** | `1a2ee5ff93c8c3f506342692` |
| `S21_SHIFT_DEV_A_TIGHT_BOT` | P4 DEV Regime A (`0%` CPM sat, mean gap `417%`) | `N=16`, `40..52` jobs | DEV | `dd9b49a365d4f1960e86bea6` |
| `S21_SHIFT_DEV_B_DEEP_COUPLED` | P4 DEV Regime B (`0%` CPM sat, mean gap `127%`) | `N=16`, `40..52` jobs | DEV | `f2828047e1e36f960b943b4c` |
| `S21_SHIFT_DEV_C_BIMODAL_COUPLED` | P4 DEV Regime C (`0%` CPM sat, mean gap `184%`) | `N=16`, `40..52` jobs | DEV | `0c951063b80403a897471a30` |
| `S21_SHIFT_CONFIRM_A..C` | P6 untouched shift confirmation | `3 × N=20`, `44..60` jobs | **SEQUESTERED** | `afe5f3c6` / `20bd6e4a` / `1e956748` |
| `S21_CDE_G1..G5` (DEV + EVAL) | P5 primary 5-gen CDE-02 | `5 × (10 DEV + 12 EVAL)` | P5 Primary | `ad74a529` .. `8ebe67b2` |
| `S21_CDE_CONFIRM_G1..G5` | P6 untouched 5-gen CDE-02 confirmation | `5 × (10 DEV + 12 EVAL)` | **SEQUESTERED** | `ade3fa2f` .. `be1d485b` |
| `S21_SAT_CDE_SG1..SG5` | P6 native C-VM SAT 5-gen replication | `5 × (8 DEV + 12 EVAL)` | P6 SAT Pilot | `7670fdde` .. `b55ff223` |
| `S21_SAT_CDE_SG1..SG5_CONFIRM` | P6 untouched SAT confirmation | `5 × (8 DEV + 12 EVAL)` | **SEQUESTERED** | `37c39a55` .. `ac9a71eb` |

---

## 3. Pre-Registered Statistical Procedures & Independent Claim-Family Gates

- **Primary Inference Unit:**
  - Single-split comparisons (P1, P2, P3, P4): instance-level paired means across deterministic seeds, `2,000`-resample paired bootstrap 95% CI, two-sided paired sign-flip permutation (`p_perm`), global Holm–Bonferroni (`p_Holm < 0.05`) per claim family.
  - Sequential multi-generation discovery (`S21-CDE-02`, P5 & P6): **independent-lineage-level inference ONLY** (aggregating generations `G2..G5` into one scalar summary per independent lineage before running exact/MC paired sign-flip permutation + lineage bootstrap 95% CI). Repeated generations within a lineage are NEVER treated as independent observations.
- **Censoring & Cost Accounting Rule:**
  - Every iterative discovery arm uses identical budget cap `B_max` evaluations per generation.
  - Unsuccessful runs failing to reach frozen target threshold `tau_t` within `B_max` are charged the **full budget-capped cost** (all `B_max` evals + full wall/CPU + retrieval/memory/compression/prior amortized cost).
  - Target-reaching probability `P(reach)` is reported alongside budget-capped cost (`evals` and `amortized_cpu_sec`) and mean best gain; never rely solely on averages conditioned on success.

### Independent Claim Families & Promotion Gates

1. **P1 — Soft-Prior Structural Knowledge Transfer (CF-Transfer):**
   - Full admissible grammar coverage (`100%` of selectors, transforms, guards reachable under soft prior; `0` empirical hard exclusions).
   - Controlled causal ablation isolating `RANDOM_WINDOW + SLACK` exclusion.
   - Gate: Soft source-informed transfer eliminates S20's negative transfer vs hard transfer (`p_Holm < 0.05`) AND matches or beats target-only discovery (`ARM_D`) without degrading candidate-space coverage.
2. **P2 — Executable Negative Knowledge & Failure Compression (CF-NegMem):**
   - 2×2 factorial (`A: No Memory`, `B: Positive Only`, `C: Negative Only`, `D: Combined Pos+Neg`) + `Hard-Pruning`, `Frozen`, and `Shuffled` controls.
   - Gate: Negative memory reduces repeated unproductive/low-utility evaluations while keeping all empirically unsuccessful candidates soft-reassessable (distinct from formal VM rejections), with full memory-management overhead accounted for.
3. **P3 — Uncertainty-Aware Structural Composition (CF-Composition & Practical Gate):**
   - Multi-instance, multi-seed LCB selection (`mean - z * SE`, `z = 1.0`) vs Raw-Mean selection vs Matched `AOS_UCB` vs Fixed Round-Robin vs Best Single Constituent.
   - True $2^6$ Yates/ANOVA marginal main effects and 2-way interactions verified on independent `VAL`.
   - Practical Optimization Gate (preserved unchanged): **`>= 1.50%` makespan reduction OR `>= 8.00%` CPM gap reduction** vs frozen strong baselines (`ILS` AND `ALNS` reported separately), `95% CI > 0`, `p_Holm < 0.05`, `100%` feasibility on both ID and OOD confirmation.
4. **P4 — Continuous Rolling-Evidence Plasticity (CF-Plasticity):**
   - Bounded rolling-evidence accumulator with distinguishable `ACTIVE`, `UNCERTAIN`, `DORMANT` states, hysteresis, minimum evidence count, dependency-aware suspension, periodic reassessment, and context-matched revival; ZERO oracle labels.
   - Non-CPM-saturated `A -> B -> C -> A` shift environments (`0%` CPM saturation).
   - Gate on untouched `S21_SHIFT_CONFIRM_*` (exposed ONLY if DEV passes): (a) beats Frozen (`>= 25%` regret reduction vs fixed regime reference, `p_Holm < 0.05`), (b) beats `AOS_UCB` or `Global Reset` (`p_Holm < 0.05`), (c) false-positive deactivation rate **`<= 5.0%`**, (d) `100%` unrelated invariant preservation & epistemic non-falsification, (e) lower amortized compute than memoryless rediscovery.
5. **P5 — `S21-CDE-02` Cumulative Discovery Efficiency (PRIMARY HYPOTHESIS `EPH-01`):**
   - Provisional design: `5` sequential generations × `K = 16` independent lineages (verified via prospective variance/power pilot before running full experiment).
   - **Pre-Registered Primary Comparison:** `COMBINED_POS_NEG_CUMULATIVE` vs `MEMORYLESS_DISCOVERY` on Generations `G2..G5` at the **independent-lineage level**.
   - **Pre-Registered Secondary Contrasts (Holm-corrected):**
     - Positive-memory utility: `POS_ONLY` vs `MEMORYLESS`
     - Negative-memory utility: `NEG_ONLY` vs `MEMORYLESS` and `COMBINED` vs `POS_ONLY`
     - Cross-domain prior utility: `SOURCE_POS_CUMULATIVE` vs `TARGET_POS_CUMULATIVE`
     - Memory integrity control: `COMBINED` vs `SHUFFLED_CUMULATIVE`
   - **Pre-Registered Promotion Condition (ALL FOUR required):**
     1. **`>= 10.0%` reduction** in fully accounted budget-capped discovery cost (`amortized_cpu_to_threshold` AND `budget_capped_evals`) vs `MEMORYLESS_DISCOVERY`.
     2. **Corrected statistical significance** (`p_Holm < 0.05`, lineage-level 95% CI excluding 0).
     3. **Noninferiority on target-reaching probability:** lower 95% CI of `(P_reach(COMBINED) - P_reach(MEMORYLESS))` >= **`-0.05`** (5 percentage-point prospective noninferiority margin).
     4. **Independent untouched confirmation** on sequestered `S21_CDE_CONFIRM_G1..G5` passing the same criteria.
   - **Scope Boundary:** A positive result demonstrates cumulative discovery efficiency within bounded structural operator grammars; it does NOT establish recursive self-improvement or exponential intelligence growth.
6. **P6 — Native C-VM SAT Replication & Untouched Confirmation:**
   - Replicate the minimal cumulative-discovery mechanism on the native C-VM SAT kernel (`S21_SAT_CDE_SG1..SG5`, with related, unrelated, and misleading transfer conditions) after RCPSP P5 justifies replication or reveals a domain-specific boundary.
   - Untouched confirmation runs ONLY for claim families clearing DEV/VAL gates.
