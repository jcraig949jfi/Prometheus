# PROMETHEUS SPRINT 25 — PRE-REGISTERED EXPERIMENTAL CONTRACT
## Autonomous Structural Discovery, Proof-Carrying Abstraction & Knowledge-Assisted Discovery

- **Branch:** `sprint25/structural-discovery`
- **Frozen Parent:** `sprint24/temporal-abstraction @ 08985de8a`
- **Additional Paid LLM Budget:** `$0.0000` (runtime LLM reasoning & adjudication strictly prohibited)
- **Execution Mode:** Single-worker, independent, deterministic offline verification (`<= 60 min` budget, staged termination gates)
- **Contract Status:** **FROZEN BEFORE P2–P6 EXECUTION** (locked immediately after P0 audit and P1 substrate calibration)

---

## 1. Research Hypotheses (Pre-Registered)

- **S25-SDH-01 — Autonomous Structural Discovery:** Starting from strictly metadata-stripped Boolean CNF formulas (`RawCNF(n_vars, clauses)` only) and an elementary non-domain-specific Boolean primitive basis, a bounded offline discovery architecture can autonomously discover and exactly verify valid mathematical structural relationships without being supplied those relationships or their transformations.
- **S25-SDH-02 — Executable Abstraction:** Mathematically verified structural relationships can be compiled into safe, bounded, zero-`exec`/`eval` proof-carrying executable transformations with exact witness reconstruction that reduce verified end-to-end reasoning cost (all matching, verification, transformation, and reconstruction costs charged).
- **S25-SDH-03 — Structural Transfer:** Previously discovered canonical mathematical schemas can be instantiated and independently verified on strictly unseen, representation-scrambled (variable-permuted, polarity-flipped, clause-shuffled), combined, scaled, mixed, and unfamiliar problem families while abstaining safely (`0%` false soundness errors) on negative controls.
- **S25-SDH-04 — Knowledge-Assisted Discovery (`KADA`):** A verified Stage-1 schema library can reduce the computational discovery cost (`KADA(n) = C_DISCOVERY_RESET / C_DISCOVERY_WITH_LIBRARY(n)`) of autonomously discovering strictly novel higher-order Stage-2 schemas absent from the Stage-1 library, relative to an expressivity-matched library-reset baseline, with full acquisition and verification costs accounted for.
- **S25-SDH-05 — Structural Compression & Representation Invariance:** Canonical symmetry-normalized schema representations require compact storage compared to raw solution archives and remain strictly invariant under arbitrary variable permutations, literal polarity negations, and clause/literal reorderings.

---

## 2. Non-Supplied Primitive Grammar & Prohibition Policy (`F2`)

### 2.1 Permitted Elementary Primitives in P2 Discovery
1. Clause/literal accessors (`abs(lit)`, `sign(lit)`).
2. Local variable-clause incidence graph traversal:
   - Pure graph connected-component partitioning (`0` crossing clauses),
   - Local connected `k`-variable clause-subset enumeration (`k <= 3` in Stage 1; `k <= 5` in Stage 2).
3. Exact finite Boolean evaluation (`NOT`, `AND`, `OR`) over `{0, 1}^k` truth tables (`<= 2^k` rows).
4. Exact existential projection & **general functional determinacy check**:
   - Case A (Functional Elimination): Does there exist a variable `v_e` among the `k` local variables such that for EVERY assignment to the remaining `k - 1` variables that admits at least one satisfying row of the local clause subset, `v_e` is uniquely determined (`v_e = f(x_{-e})`) AND the remaining variables are not trivially unconstrained into an empty clause set?
   - Case B (Local Refutation): Does the local clause subset admit `0` satisfying rows (`UNSAT` certificate)?
5. Exact finite-group symmetry canonicalization (`2^k * k!` variable permutation + polarity negation orbit minimum) to produce a canonical SHA-256 schema identifier.

### 2.2 Strictly Prohibited Supplied Primitives in Discovery
The P2 discovery engine MUST NOT contain or call `detect_xor`, `detect_parity`, `detect_equivalence`, `detect_and_gate`, `gaussian_elimination`, `gf2_rref`, `satelite_bve`, or any family-specific template/label. Conventional `conv_preprocess_bve` (SatELite-style) and `conv_preprocess_gf2_oracle` (CryptoMiniSat-style XOR+GF(2)) live strictly inside the evaluator (`s25_exact_solver.py`) as strong conventional baseline/oracle controls.

---

## 3. Exact Verification Policy & 5-State Artifact Lifecycle

Mathematical validity is strictly separated from empirical operational utility via five explicit lifecycle states:
1. `PROPOSED`: Candidate local clause pattern enumerated from raw problem constraints.
2. `MATHEMATICALLY_VERIFIED`: Exhaustive $2^k$ truth-table certificate proves either (a) exact total functional determinacy `v_e = f(x_{-e})` with exact witness reconstruction truth table and exact projected residual clauses, OR (b) `0` satisfying rows (local UNSAT certificate).
3. `EXECUTABLY_COMPILED`: Wrapped into a safe, bounded, zero-`exec`/`eval` proof-carrying rewrite operator with explicit clause-blowup guard (`max_delta_clauses`) and reversible witness reconstruction stack.
4. `EMPIRICALLY_BENEFICIAL`: Demonstrates `>= 5%` verified end-to-end operational reduction on held-out `S25_STRUCT_VAL` against reversible disabled ablation (`p_Holm < 0.05`, `0` soundness errors).
5. `REJECTED_OR_ABSTAINED`: Rejected during soundness verification (`F5`), rejected by empirical gate, or safely abstained when applicability preconditions do not match (`T6`).

---

## 4. Locked Sprint 25 Manifests (12 Fresh Disjoint Suites)

Locked from `comp_sprint25_structural/receipts/S25_P1_STRUCTURAL_SUBSTRATE_RECEIPT.json` (`all_non_t2_instances_unique == True`, `dev_exact_solver_disagreements == 0`):

| Suite | N | Role | Locked SHA-256 Prefix |
|---|---:|---|---|
| `S25_STRUCT_DEV` | 40 | P2 discovery & P3 calibration | `24cd6a429987018b` |
| `S25_STRUCT_VAL` | 40 | P3 held-out executable abstraction gate | `f8acb2cf6f84178a` |
| `S25_T1_UNSEEN_FAMILIAR` | 24 | P4 transfer: unseen familiar families | `7e5f2179830936e1` |
| `S25_T2_RELABELED_ISOMORPHIC` | 24 | P4 transfer & `F7`: isomorphic scrambled copies of T1 | `f2ec792afb5cbba6` |
| `S25_T3_UNSEEN_COMBINATIONS` | 18 | P4 transfer: unseen cross-family compositions | `a072f7243b92906b` |
| `S25_T4_SCALED_LARGER` | 20 | P4 transfer: scaled larger instances | `f65a17a572035e27` |
| `S25_T5_MIXED_RELEVANT_IRRELEVANT` | 18 | P4 transfer: structured + unstructured 3-SAT noise | `21b3dcf660cf1487` |
| `S25_T6_NEGATIVE_CONTROLS` | 18 | P4 transfer & `F10`: pure random 3-SAT & broken parity | `a3d20fb582e32fd6` |
| `S25_T7_UNFAMILIAR_FAMILY` | 18 | P4 transfer: unseen 4-bit ripple parity-adder circuit | `2454da68eb102de6` |
| `S25_KADA_STAGE2_PRIMARY` | 24 | P5 primary KADA Stage-2 discovery (`N1, N2, N3`) | `d0a588e5ba6f8ae2` |
| `S25_KADA_STAGE2_CONFIRM` | 24 | **SEQUESTERED** untouched P5 KADA confirmation | `bb07e7a8d7fa0d96` |
| `S25_STRUCT_CONFIRM` | 40 | **SEQUESTERED** untouched scaled confirmation | `2693d34b993992c9` |

### Historical Confirmation Reserve Custody
All **21 untouched historical confirmation reserve groups** from Sprints 18–24 (`17` S18–S22 + `S23_SAT_CONFIRM` + `S23_RCPSP_CONFIRM` + `S24_RCPSP_CONFIRM_ID` + `S24_RCPSP_CONFIRM_OOD`) remain **100% UNTOUCHED** and verified in `S25_P0_AUDIT_RECEIPT.json` and `S25_CONFIRMATION_AND_CUSTODY_RECEIPT.json`.

---

## 5. Staged Termination Gates, Statistical Rules & Minimum Practical Effects

- **Statistical Test:** Exact/Monte-Carlo paired two-sided permutation test (`10,000` permutations, deterministic seed) + 95% bootstrap CI + Holm-Bonferroni correction across family-wise comparisons (`alpha = 0.05`).
- **Soundness Invariant (Hard):** `100.0%` exact SAT/UNSAT correctness and independent `O(m)` witness verification (`0` false SAT, `0` false UNSAT, `0` witness failures). Any single soundness error triggers immediate `FALSIFIED`.
- **Gate P2 (Autonomous Discovery):** Must autonomously discover and verify `>= 1` non-supplied canonical structural schema from metadata-stripped `S25_STRUCT_DEV` with `100%` soundness and outperform random candidate generation (`Arm E`).
- **Gate P3 (Executable Abstraction):** Must compile verified schemas without `exec`/`eval` and achieve `>= 5%` verified end-to-end cost reduction (nodes and/or CPU, ALL runtime matching/verification/rewrite/witness-reconstruction costs charged) on `S25_STRUCT_VAL` vs `DISCOVERED_ABSTRACTION_DISABLED` (`p_Holm < 0.05`, `0` soundness errors).
- **Gate P4 (Structural Transfer):** Frozen DEV library evaluated across `T1..T7`: must achieve `100%` exact canonical invariance on `T2` vs `T1`, `0%` unsoundness / `0%` broken-parity false application on `T6`, and verified positive transfer on unseen regimes without runtime LLM or rediscovery.
- **Gate P5 (Knowledge-Assisted Discovery — GATED on P2–P4):** Executed ONLY if P2–P4 pass. Evaluates all 8 mandatory arms (`A..H`) on `S25_KADA_STAGE2_PRIMARY` (`K = 24`). Every discovered Stage-2 schema MUST pass strict `F13` canonical SHA-256 non-membership against the Stage-1 library. Practical threshold: `>= 10%` discovery-cost reduction (`KADA(n) >= 1.111x`, `p_Holm < 0.05`) vs `C_LIBRARY_RESET` with matched expressivity (`F12`), plus explicit acquisition-inclusive amortized `KADA_AMORTIZED(n, m)`.
- **Confirmation Gate:**
  - Open `S25_STRUCT_CONFIRM` ONLY if P3 and P4 pass DEV/VAL gates.
  - Open `S25_KADA_STAGE2_CONFIRM` ONLY if P5 clears `>= 10%` discovery-cost reduction (`p_Holm < 0.05`) on `S25_KADA_STAGE2_PRIMARY`.
- **P6 Adversarial Falsification (`F1–F14`):** All 14 mandatory adversarial attacks execute regardless of confirmation outcome and report raw pass/fail/caveat evidence.

---

## 6. Permitted Final Verdicts (Exclusive)

Every hypothesis and work package MUST resolve strictly to one of:
- `VERIFIED_CONVENTIONAL_BASELINE`
- `VERIFIED_AUTONOMOUS_REDISCOVERY`
- `VERIFIED_EXECUTABLE_ABSTRACTION`
- `VERIFIED_STRUCTURAL_TRANSFER`
- `VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY`
- `HELD`
- `FALSIFIED`
- `INDETERMINATE`
- `NOT_EXECUTED_GATE_FAILED`

No claim of novel mathematics, universal transfer, general intelligence, or unbounded recursive self-improvement is permitted.
