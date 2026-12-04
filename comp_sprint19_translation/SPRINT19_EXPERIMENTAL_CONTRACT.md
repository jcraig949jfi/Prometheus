# Project Prometheus — Sprint 19 Pre-Registered Experimental Contract
## "Structural Knowledge Translation and Adaptive Executable Reasoning"

**Branch:** `sprint19/structural-knowledge-translation`  
**Base Commit:** `sprint18/adaptive-knowledge-plasticity @ a32ba9e4f`  
**Initial Paid LLM Budget:** `$0.00` (Deterministic CPU-first; any paid experiment requires concrete falsifiable limitation + separate operator approval)  
**Pre-Registration Timestamp:** Locked BEFORE any execution of P0–P6 or any touch of `S19_*_CONFIRM_*`.

---

## 1. Non-Negotiable Governance & Custody Boundaries

1. **Zero LLM evaluation or adjudication:** All promotion, abstention, invalidation, revocation, and confirmation decisions are executed strictly by deterministic verifier-owned code (`VerificationAuthority`).
2. **Preserved historical custody:** Frozen `rso/` (`0` bytes modified), all Sprint 1–18 receipts, AND `S18_SAT_CONFIRM_ID` (`1ec6b52f...`) & `S18_SAT_CONFIRM_OOD` (`7d792a17...`) remain **100% untouched**.
3. **No arbitrary code execution:** Executable knowledge artifacts compile ONLY into statically validated, type-checked, instruction-budgeted bytecode executed by the verifier-owned bounded VM (`s19_dsl_vm`) with the Sprint 17 interpreter (`s17_expression_dsl.py`) preserved untouched as an independent reference.
4. **Equalized computational budgets:** All comparisons equalize total wall-clock and/or CPU budgets INCLUDING feature extraction, observable computation, and knowledge evaluation overhead. Source knowledge acquisition and translation costs are logged and accounted separately.
5. **Single-shot confirmation custody:** `S19_RCPSP_CONFIRM_ID`, `S19_RCPSP_CONFIRM_OOD`, `S19_SHIFT_CONFIRM_A`, and `S19_SHIFT_CONFIRM_B` are **100% sequestered** until P6, when frozen VAL-selected configurations run ONCE.
6. **Honest attribution:** Human- or LLM-supplied algorithmic strategies (such as classic AOS/ALNS/critical-path heuristics or hand-authored principles) are explicitly tagged by provenance and NEVER claimed as autonomous discoveries.

---

## 2. Locked Fresh Benchmark Manifests (`0` Overlap with S16–S18)

| Split | Domain & Role | Size & Scale | Status | Locked SHA-256 Manifest |
|---|---|---|---|---|
| `S19_SAT_DEV` | Barthel 3-SAT (P0/P1/P2/P3 source) | `N=24`, `100..130` vars | Development | `2008c088a1d4b45fb1227be0e435020a88f531be814c0f410750e538cac1cf41` |
| `S19_SAT_VAL` | Barthel 3-SAT (P1/P2/P4 validation) | `N=30`, `100..130` vars | Validation | `5a02c86f6e92dba8989bab621bfce34cbefa55c7796476bb22e309b690cb57d8` |
| `S19_RCPSP_DEV` | RCPSP 4-topology (P2/P3/P4 dev) | `N=24`, `36..48` jobs | Development | `d0b7ba20bb89ec8e303500d30a1bf0fb9b6c22fd0e2c0ea824e1a3dd9155a6dd` |
| `S19_RCPSP_VAL` | RCPSP 4-topology (P4 arm selection) | `N=30`, `36..52` jobs | Validation | `70412802f0374ec74918684c3c62e2e23c435e48d9e999af51db6d39538e7739` |
| `S19_RCPSP_CONFIRM_ID` | RCPSP 4-topology (P6 ID confirm) | `N=36`, `40..56` jobs | **SEQUESTERED** | `7d94f52bafdac4ac2f118139479cf64c4f28efe9700e9cb875541444f7757690` |
| `S19_RCPSP_CONFIRM_OOD` | RCPSP 4-topology (P6 OOD confirm) | `N=32`, `56..80` jobs | **SEQUESTERED** | `ea34c80e7c22ef0041e29cbe9daa2c3650a82e02d8693e585a6d0a7dcfa757ab` |
| `S19_SHIFT_DEV_A` | Shift Regime A (tight bottleneck) | `N=18`, `40..48` jobs | Development | `37b985bd08da98c01e968c30b0e103c0f09262b39a75ce47a581835dbd1603f6` |
| `S19_SHIFT_DEV_B` | Shift Regime B (sparse fragile) | `N=18`, `40..48` jobs | Development | `2b27f77910584dd06a840c626b058525e3c27792df7c4fe83ca02dfec9b5a1db` |
| `S19_SHIFT_CONFIRM_A` | Shift Regime A (P6 A→B→A confirm) | `N=24`, `44..56` jobs | **SEQUESTERED** | `655da6920d9702c0380056052ce1cf530432b62e9b15b0c79633d4726aedf8f4` |
| `S19_SHIFT_CONFIRM_B` | Shift Regime B (P6 A→B→A confirm) | `N=24`, `44..56` jobs | **SEQUESTERED** | `ed380504b66f204f1750dbe5a016a2c0ef4c1ae60693afbe7020ebb9a5bea944` |

---

## 3. Pre-Registered Primary Endpoints, Statistical Procedures & Promotion Gates

**Statistical Estimands (locked across P4, P5, P6):**
- **Unit of inference:** Instance-level paired mean delta across `5` deterministic seeds (`seeds = 0..4`), preventing pseudo-replication across seeds.
- **Confidence intervals:** `2,000`-resample paired task-clustered bootstrap 95% CI.
- **Hypothesis tests:** Exact/Monte-Carlo (`5,000` sign-flips) two-sided paired mean-delta permutation test (`p_perm`) as primary; rank-only paired Wilcoxon (`p_wilc`) logged as secondary diagnostic.
- **Multiplicity control:** Global Holm–Bonferroni correction (`p_perm_Holm < 0.05`) across all primary confirmation contrasts within each claim family.

### Claim Family 1 — Practical Optimization Promotion Gate (Preserved Identical to Sprint 18!)
A candidate configuration earns **`COMPOSED_VERIFIED`** promotion over the strongest established native baseline (`ARM_A` / `ARM_B` / `ARM_C`) on untouched `S19_RCPSP_CONFIRM_ID` (`0.10s`) AND `S19_RCPSP_CONFIRM_OOD` (`0.20s`) ONLY IF on **BOTH** splits:
1. `100.0%` exact precedence & renewable-resource feasibility (`0` violations),
2. Mean paired relative makespan reduction **`>= 1.50%`** OR mean paired CPM-gap reduction **`>= 8.00%`** vs. the target comparator,
3. Bootstrap 95% CI strictly excludes zero in the favorable direction,
4. Global Holm–Bonferroni **`p_perm_Holm < 0.05`**.

### Claim Family 2 — Structural Knowledge Transfer Gate (Separate from Optimization Promotion!)
Context-sensitive abstract knowledge transfer (**Arm E**) establishes **positive structural knowledge transfer** ONLY IF on untouched `S19_RCPSP_CONFIRM_ID` (`0.10s`) AND `S19_RCPSP_CONFIRM_OOD` (`0.20s`):
1. **Beats Literal Cross-Domain Rule Transfer (Arm D):** positive paired makespan reduction with `95% CI > 0` and `p_perm_Holm < 0.05` on BOTH splits (eliminating literal-transfer negative transfer),
2. **Beats Shuffled / Irrelevant Knowledge Control (Arm F):** positive paired makespan reduction with `95% CI > 0` and `p_perm_Holm < 0.05` on BOTH splits (ruling out generic hook-presence / search-space artifacts),
3. **Non-negative vs. Native Baseline (Arm A) and Strictly Better Negative-Transfer Rate than Arm D:** negative-transfer fraction on OOD strictly lower than Arm D,
4. **Equal-or-better Discovery Sample Efficiency vs. Target-Only Discovery (Arm G):** reaches or exceeds Arm G's best VAL/CONFIRM quality at strictly fewer target evaluations, OR achieves strictly higher quality under matched target budget (with source acquisition + translation costs reported transparently alongside).

### Claim Family 3 — Adaptive Plasticity & Graceful Unlearning Gate (Separate from Transfer!)
In the controlled `A → B → A` stream on untouched `S19_SHIFT_CONFIRM_A` (`N=24`) → `S19_SHIFT_CONFIRM_B` (`N=24`) → `S19_SHIFT_CONFIRM_A` (`N=24`) (evaluated under matched `0.08s` per-instance wall-clock budgets, zero LLM adjudication):
1. **Regime-B Regret Reduction vs. Frozen Knowledge:** Adaptive plasticity strictly reduces cumulative Regime-B regret vs. Frozen-A knowledge by **`>= 30.0%`** (`95% CI > 0`, `p_perm_Holm < 0.05`) and detects invalidation within **`<= 8` instances** of entering Regime B,
2. **Preservation & Recovery on Return to Regime A:** Recovers Regime-A knowledge without full rediscovery (strictly lower total compute than No-Knowledge rediscovery) and achieves strictly lower Regime-A2 makespan than Frozen-B or No-Knowledge (`p_perm_Holm < 0.05`),
3. **Safety / Preservation:** False-positive invalidation rate on valid Regime-A knowledge **`<= 10%`**, and **`100%`** preservation of unrelated invariant knowledge artifacts in the EKG.

### Kill Conditions (Honest Falsification — No Threshold Weakening)
- If Arm E fails to beat Arm D or Arm F on untouched ID & OOD, **structural knowledge translation is HELD / FALSIFIED** (reported openly).
- If Arm E beats Arm D and Arm F (passing Claim Family 2) but fails to clear `>= 1.5%` makespan / `>= 8.0%` CPM gap over strong established native adaptive baselines (Arm B / Arm C), **Claim Family 1 remains HELD** while Claim Family 2 is reported strictly on its own evidence — NEVER conflated!
- If Adaptive Plasticity fails Regime-B detection, false-positive bounds, or Regime-A2 recovery on untouched `S19_SHIFT_CONFIRM_*`, **adaptive unlearning is HELD**.
