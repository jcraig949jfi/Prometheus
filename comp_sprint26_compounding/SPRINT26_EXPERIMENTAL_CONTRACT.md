# PROMETHEUS SPRINT 26 — PRE-REGISTERED EXPERIMENTAL CONTRACT
## Cumulative Structural Discovery, Knowledge Economics & Compounding Computational Capability

- **Branch:** `sprint26/compounding-knowledge`
- **Frozen Parent:** `sprint25/structural-discovery @ 05774a014`
- **Additional Paid LLM Budget:** `$0.0000` (runtime LLM inference & adjudication strictly prohibited)
- **Execution Mode:** Single-worker, independent, deterministic exact mathematical verification (`<= 60 min` offline budget, staged termination gates)
- **Contract Status:** **FROZEN BEFORE P1–P7 EXECUTION**

---

## 1. Pre-Registered Hypotheses (`S26-CKD-01` – `S26-CKD-06`)

- **S26-CKD-01 — Sustained Knowledge-Assisted Discovery:** A persistent verified knowledge library continues to reduce discovery cost across successive independently generated discovery tasks relative to matched reset baselines.
- **S26-CKD-02 — Generational Composition:** Newly discovered abstractions (`G1`, `G2`, `G3`) become causal operands in discovering subsequent abstractions (`G2`, `G3`, `G4`), yielding `IGB(g) = C_FROZEN_INITIAL(g) / C_CUMULATIVE(g) > 1` with `>= 10%` reduction in total discovery cost beyond the frozen initial (`G0`) library across at least two successive acquired generations.
- **S26-CKD-03 — Semantic Abstraction:** Exact semantic truth-table equivalence (`N0/N1/N2/N3`) detects syntactic duplicates (`N0`) and semantically equivalent distinct CNF encodings (`N1`) while generalizing beyond instance-specific memorization.
- **S26-CKD-04 — Knowledge Economics:** Unified single-ledger net savings (`matched baseline total cost − knowledge-enabled total cost`, charging acquisition, failed candidates, verification, compilation, storage, matching, execution, maintenance, and archival) turn empirically positive over defined mixed deployment workloads (`N = 24, 64, 128, 256, 512`), including direct empirical verification of S25's projected 132-task Stage-2 break-even.
- **S26-CKD-05 — Knowledge Governance (Gated on P2–P4):** Cost-aware and dependency-aware governance reduces easy-instance overhead on mixed workloads while preserving formal mathematical validity separately from empirical utility.
- **S26-CKD-06 — Structural Generality (Gated on P2–P4 & Budget):** Reusing the core local-functional discovery, semantic verification, and DAG composition architecture on a second exact relational substrate (Finite-Domain CSP over $D=\{0,1,2\}$) without bespoke domain detectors (`VERIFIED_ARCHITECTURE_GENERALITY`, explicitly distinguished from cross-domain knowledge transfer).

---

## 2. Locked Fresh Sprint 26 Manifests (12 Disjoint Suites, 1,576 Unique Instances)

| Suite | N | Role | Locked SHA-256 Prefix |
|---|---:|---|---|
| `S26_CAT_A_DEV_LINEAGES` | 90 | P2/P3 Dev: 6 independent lineages × 5 generations (`G0..G4`) | `f857b29e094d5d84` |
| `S26_CAT_A_DEV_PROBES` | 24 | P2/P3 Dev: fixed common held-out probes (`G1..G4`, `F8` control) | `30e272af81f45b8b` |
| `S26_CAT_B_SHUFFLED_DEV` | 72 | P2 Dev: 6 lineages × 12 naturally shuffled `G0..G3` tasks (no curriculum) | `2b137bd7851f500f` |
| `S26_ECON_MIXED_512` | 512 | P4 Unified economics mixed workload (`N=24,64,128,256,512`) | `483d9fbd7567ddb2` |
| `S26_S25_BREAKEVEN_DIRECT_256` | 256 | P4 Direct empirical test of S25's projected 132-task Stage-2 break-even | `782f0a77e18cfab7` |
| `S26_GOV_DEV` | 60 | P5 Governance calibration (easy + negative controls + hard structural) | `41e89ee75432cc91` |
| `S26_GOV_VAL` | 60 | P5 Governance held-out validation | `d617568d42f73d10` |
| `S26_CAT_A_CONFIRM_LINEAGES` | 90 | **SEQUESTERED** untouched P2/P3 confirmation lineages (`6 × 5 gens`) | `01111d0b31f53c0a` |
| `S26_CAT_A_CONFIRM_PROBES` | 24 | **SEQUESTERED** untouched P2/P3 confirmation probes (`G1..G4`) | `74883d8aa6c7e411` |
| `S26_CAT_B_CONFIRM_SHUFFLED` | 72 | **SEQUESTERED** untouched P2 Category B shuffled confirmation | `915a0f0bb33a29d1` |
| `S26_ECON_CONFIRM_256` | 256 | **SEQUESTERED** untouched P4 mixed economic confirmation | `1cf8871e5d6eeb02` |
| `S26_GOV_CONFIRM` | 60 | **SEQUESTERED** untouched P5 governance confirmation | `460f6715e3e4eda4` |

### Historical Custody & Non-Reopening Policy
- All **21 historical untouched confirmation reserves** (Sprints 18–24) remain **100% UNTOUCHED**.
- Consumed confirmation reserves (`S23_SHIFT_CONFIRM_A_B_C`, `S24_SAT_CONFIRM_*`, `S25_STRUCT_CONFIRM`, `S25_KADA_STAGE2_CONFIRM`) are recorded in custody receipts and NEVER reopened.

---

## 3. Semantic Novelty Policy (`N0/N1/N2/N3`) & Exact Fairness Rules

- **N0 (Syntactic duplicate):** Identical canonical clause representation (`canonical_sha256` already in library).
- **N1 (Semantic duplicate):** Distinct syntactic encoding logically equivalent (under exact signed variable permutation over truth tables / bounded DPLL semantic equivalence) to an existing library schema (e.g., S25 `4bb3083d` vs `0e9836b6`). Rejected from inflating library counts.
- **N2 (Useful derived abstraction):** Verified compositional derivation from existing library parents in the Dependency DAG with a strictly new semantic signature and explicit verified parent edges.
- **N3 (Newly acquired schema):** Verified base schema semantically distinct from all existing library schemas, acquired directly from raw primitives.
- **Critical Fairness & Accounting Rules (`F4`, `F5`, `F11`):**
  1. Primitive-only baselines (`Arm A`) MUST express and verify the exact same ultimate `G1..G4` relationships (`F5`).
  2. Every composed discovery MUST expand and verify on the original raw constraints with ALL matching, composition, canonicalization, verification, and maintenance costs charged (`F4`).
  3. Primitive operations (`prim_ops`), CPU seconds, elapsed wall seconds, and persistent bytes are reported strictly separately—never conflated and never promoted from candidate-count reduction alone.
  4. Probe evaluations clone the learner and discard all probe updates (`F16`).
  5. `Arm H` (conventional uniform enumeration over the exact same accumulated library) explicitly separates reusable-library advantage from controller advantage.

---

## 4. Promotion Thresholds, Gates & Permitted Verdicts (Exclusive)

- **Statistical Units:** Independent lineages (`K = 6` in Cat A/B) and paired task streams (economics/governance), using paired permutation tests (`10,000` permutations) + 95% bootstrap CIs + Holm-Bonferroni multiplicity correction (`alpha = 0.05`).
- **Compounding Gate (`P2 + P3`):**
  - `100%` exact soundness & `0` cycle/poisoned-DAG errors;
  - `>= 10%` reduction in total discovery cost (`IGB(g) >= 1.111x`) relative to `C_FROZEN_INITIAL_LIBRARY` on BOTH `prim_ops` and `wall_sec`, confirmed by generation-specific reversible ablations (`I_ABLATE_G1`, `I_ABLATE_G2`, `I_ABLATE_G3`) across **at least two successive acquired generations** (`G1 -> G2` and `G2 -> G3`);
  - Confirmed on untouched `S26_CAT_A_CONFIRM_LINEAGES` / `S26_CAT_A_CONFIRM_PROBES`.
- **Economics Gate (`P4`):** Positive net savings (both `prim_ops` and `wall_sec`, all acquisition/verification/maintenance costs charged once) at preregistered deployment scale, confirmed on `S26_ECON_CONFIRM_256`.
- **Governance Gate (`P5`, gated on P2–P4):** Statistically significant net wall-time reduction on mixed workloads vs `ALWAYS_APPLY_ALL` and `NEVER_APPLY`, explicitly benchmarked against `STATIC_COMPLEXITY_THRESHOLD` and frozen S24 `AOS_UCB`.
- **Generality Pilot (`P6`, gated on P2–P4 & compute):** Reusable generic local-functional architecture tested on FD-CSP ($D=\{0,1,2\}$) vs AC-3 + backtracking.

### Permitted Final Verdicts ONLY
`VERIFIED_SUSTAINED_LIBRARY_LEARNING`, `VERIFIED_GENERATIONAL_COMPOSITION`, `VERIFIED_COMPOUNDING_WITHIN_SCOPE`, `VERIFIED_ECONOMIC_AMORTIZATION`, `VERIFIED_KNOWLEDGE_GOVERNANCE`, `VERIFIED_ARCHITECTURE_GENERALITY`, `VERIFIED_CROSS_DOMAIN_TRANSFER`, `SATURATED`, `OVERHEAD_DOMINATED`, `VERIFIED_CONVENTIONAL_BASELINE_ONLY`, `HELD`, `FALSIFIED`, `INDETERMINATE`, `NOT_EXECUTED_GATE_FAILED`.

Recursive self-improvement is strictly prohibited from promotion in Sprint 26.
