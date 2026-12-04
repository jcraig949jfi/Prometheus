# Project Prometheus — Sprint 20 Pre-Registered Experimental Contract
## "Composable Structural Intelligence and Cumulative Sagacity"

**Branch:** `sprint20/composable-structural-intelligence`  
**Base Commit:** `sprint19/structural-knowledge-translation @ b9a409208`  
**Authorized Paid LLM Spend:** **`$0.00`** (Deterministic CPU-first; 2-hour pilot cap)  
**Pre-Registration Lock:** Committed BEFORE any execution of P0–P6 or any touch of sequestered `S20_*_CONFIRM_*`.

---

## 1. Non-Negotiable Constraints & Provenance Governance
1. **Zero LLM adjudication or evaluation:** All promotion, composition, unlearning, revival, and confirmation decisions execute deterministically under verifier-owned code (`VerificationAuthority`).
2. **Custody preservation:** Frozen `rso/` (`0` bytes modified), all Sprint 1–19 receipts, AND `S18_SAT_CONFIRM_ID` (`1ec6b52f...`) & `S18_SAT_CONFIRM_OOD` (`7d792a17...`) remain **`100%` untouched**.
3. **No arbitrary code execution / no unrestricted self-modification:** Structural operators compile into statically type-checked, bounded-budget programs (`MAX_SEQ_LEN = 6`, `MAX_PRIM_WORK_PER_STEP`) with transactional rollback and independent reference-interpreter verification.
4. **Elimination of operator-access confound:** Arms B, C, D, E, F, G ALL operate over the **exact same registered structural operator primitives** and equalized wall-clock AND primitive-work budgets.
5. **Full provenance tagging:** Every strategy/operator is tagged `LITERATURE_DERIVED` | `HUMAN_PRIMITIVE_VOCAB` | `DETERMINISTIC_TARGET_SYNTHESIS` | `SOURCE_TRANSLATED` | `COMPOSITION_DERIVED`.
6. **Honest reserve-preservation stopping rule:** If a claim family fails to demonstrate meaningful DEV/VAL effects, it is reported **`HELD`** and its confirmation reserve is **preserved untouched** rather than consumed unnecessarily.

---

## 2. Locked Fresh Benchmark Manifests (`0` Overlap with S16–S19; PSPLIB `NC/RF/RS` Parameterized)

| Split | Role & Parameters | Scale | Status | Locked SHA-256 Manifest |
|---|---|---|---|---|
| `S20_RCPSP_DEV` | P2/P3 DEV screening (`NC/RF/RS` 4-fam) | `N=24`, `36..52` jobs | DEV | `3b737c3518e6bfd175d3cb0cdb14b72b524e5580eeb45d9d6dc25bf4610a32f6` |
| `S20_RCPSP_VAL` | P2/P3 VAL selection (`NC/RF/RS` 4-fam) | `N=30`, `40..60` jobs | VAL | `2748e2b4313bf3c22acaa4d5c28620aee65b0e2db18e0ad3a2ff984e3e5b162c` |
| `S20_RCPSP_CONFIRM_ID` | P6 ID confirmation (`J40..J60`) | `N=36`, `40..60` jobs | **SEQUESTERED** | `b76eb6f0c38fb1c010f6f29c7efbb4d6a728c05a821aa21bcbb13d7c6d0ed6e4` |
| `S20_RCPSP_CONFIRM_OOD` | P6 OOD confirmation (`J60..J90`) | `N=32`, `60..90` jobs | **SEQUESTERED** | `d440b2776a345fe0e8f0fed551d3a3afce181a641362b1ac308c1d193edc218f` |
| `S20_SHIFT_DEV_A_TIGHT_BOT` | P4 DEV Regime A (`RS=0.15, RF=0.90`) | `N=16`, `40..52` jobs | DEV | `565eceef3f07c46beab414ff49f0446c4374fbc84e252f22fecd249db73051e1` |
| `S20_SHIFT_DEV_B_DEEP_SPARSE` | P4 DEV Regime B (`NC=2.4, RS=0.75`) | `N=16`, `40..52` jobs | DEV | `9167dd5d1aae093e50a5e6bb1b466381dd9d74eaf53921368f12ec78e4acab39` |
| `S20_SHIFT_DEV_C_BIMODAL_COUPLED` | P4 DEV Regime C (bimodal coupled) | `N=16`, `40..52` jobs | DEV | `16aec4a5379810fa7ce583768ce4808a87f219de3ba624cedca4fc947b985a1b` |
| `S20_SHIFT_CONFIRM_A_TIGHT_BOT` | P6 A→B→C→A confirm Regime A | `N=20`, `44..60` jobs | **SEQUESTERED** | `09468ad57725fec94d742963e6709a5ae7a2d8933656bc3e6eb96096a1b4ba24` |
| `S20_SHIFT_CONFIRM_B_DEEP_SPARSE` | P6 A→B→C→A confirm Regime B | `N=20`, `44..60` jobs | **SEQUESTERED** | `78fdbbd29a34532c5aa758ef5377aa8113be2f516122648d0af890d447eff478` |
| `S20_SHIFT_CONFIRM_C_BIMODAL_COUPLED` | P6 A→B→C→A confirm Regime C | `N=20`, `44..60` jobs | **SEQUESTERED** | `0e7c1c6fabd250e64198f329b40b89884a1aa5639fa178226d68c843e8623479` |
| `S20_CDE_G1..G5` (10 splits) | P5 5-generation cumulative discovery | `5 x (12 DEV + 16 EVAL)` | P5 CDE | Verified in `s20_benchmarks.py` |
| `S20_SAT_DEV` / `S20_SAT_VAL` | P1/P2/P3 structural SAT operators | `N=24` / `N=24` | DEV/VAL | `5461f12e...` / `7572414f...` |

---

## 3. Six Independently Adjudicated Claim Families & Pre-Registered Gates

**Statistical Estimands:** Instance-level paired means across deterministic seeds, `2,000`-resample paired bootstrap 95% CI, `5,000`-flip two-sided exact/MC paired permutation test (`p_perm`), secondary Wilcoxon `p_wilc`, global Holm–Bonferroni (`p_Holm < 0.05`) within each claim family.

1. **Claim Family 1 — Structural VM Integrity & Bounded Execution:**
   - `0` differential errors vs independent reference interpreter across randomized + Hypothesis fuzz tests; `100%` exact RCPSP schedule feasibility & SAT witness verification; rejection of all malformed/unbounded programs; bit-for-bit deterministic replay & transactional rollback.
2. **Claim Family 2 — Practical Optimization Improvement (Preserved S18–S19 Gate!):**
   - Over frozen Sprint 19 strong baseline (`ARM_A` — BOTH `ILS_LFT_FBI` AND Sprint 19 `ALNS` reported separately; never substituting weak baselines for strong matched controls!): **`>= 1.50%` makespan reduction OR `>= 8.00%` CPM gap reduction**, `95% CI > 0`, `p_Holm < 0.05`, `100%` feasibility on **BOTH** `S20_RCPSP_CONFIRM_ID` (`0.12s`) and `S20_RCPSP_CONFIRM_OOD` (`0.22s`).
3. **Claim Family 3 — Structural Composition Advantage (Under Matched Primitives!):**
   - Composed structural operator (`ARM_D`/`ARM_E`/`ARM_G`) beats BOTH its single best constituent primitive AND matched conventional adaptive operator selection (`ARM_C`, operating over identical primitives) with `95% CI > 0` and `p_Holm < 0.05` on BOTH `CONFIRM_ID` and `CONFIRM_OOD`, AND P3 `64`-subset factorial exposes statistically verified positive synergy or verified antagonism (`p < 0.05`).
4. **Claim Family 4 — Cross-Domain Structural Knowledge Transfer (Under Matched Primitives!):**
   - Source-informed structural operator translation (`ARM_E`) beats shuffled/irrelevant control (`ARM_F`) AND achieves either strictly better quality OR matched quality at strictly lower target discovery budget vs target-only synthesis (`ARM_D`) with `95% CI > 0`, `p_Holm < 0.05` on BOTH `CONFIRM_ID` and `CONFIRM_OOD`.
5. **Claim Family 5 — Multi-Module Selective Portfolio Plasticity (`A → B → C → A`, Zero Oracle Labels!):**
   - Dependency-aware selective unlearning (`>=6` SKOs) achieves: (a) **`>= 25%` cumulative regret reduction vs Frozen** (`95% CI > 0`, `p_Holm < 0.05`), (b) **beats Global-Reset or Conventional AOS** (`p_Holm < 0.05`), (c) **`100%` preservation of unrelated/invariant modules** & epistemic non-falsification, (d) **blinded invalidation accuracy** (detects shifted modules without oracle labels, FP rate `<= 15%`), and (e) **strictly lower amortized compute than Memoryless Rediscovery**.
6. **Claim Family 6 — Cumulative Discovery Efficiency (`S20-CDE-01`, 5 Generations):**
   - Across Generations `G2..G5`, Cumulative Knowledge Retention reduces **amortized compute-to-threshold** (including storage, retrieval, verification, failed candidates, and prior acquisition) OR increases **threshold-reach rate (including censored runs)** vs Memoryless Deterministic Discovery AND Shuffled Historical Knowledge (`95% CI > 0`, `p_Holm < 0.05`).
