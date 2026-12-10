# PROMETHEUS SPRINT 27 — PRE-REGISTERED EXPERIMENTAL CONTRACT
## Natural Discovery, Autonomous Curriculum Formation & Computational Metacognition

- **Branch:** `sprint27/natural-discovery`
- **Frozen Parent:** `sprint26/compounding-knowledge @ aae7afcd7`
- **Additional Paid LLM Budget:** `$0.0000` (runtime LLM inference & adjudication strictly prohibited)
- **Execution Mode:** Single-worker, independent, deterministic exact mathematical verification (`<= 60 min` offline budget, staged termination gates)
- **Contract Status:** **FROZEN BEFORE P1–P6 EXECUTION**

---

## 1. External Review Corrections Implemented From P0

All 10 external-review audit findings are logged in `receipts/S27_P0_AUDIT_AND_CORRECTION_RECEIPT.json` without modifying frozen artifacts:
1. **Statistical Power & Independence:** Increase independent lineages from `K = 6` to **`K = 16`** (`min exact two-sided p = 3.05e-5`, enabling Holm-Bonferroni significance under 8-way multiplicity). Give EVERY lineage **disjoint** stream/pool tasks AND **disjoint** held-out probes (eliminating shared-probe cross-lineage correlation and Lineage-0-only pooling).
2. **Failure-Adjusted Fairness & Cat B Bug Closure:** Fix S26's `INDEP_COMPONENTS` re-recognition defect; report fixed-budget discovery success rate AND pre-registered failure-adjusted cost `FA_cost = ops_spent + op_budget * (1 - success)` (so an arm with lower discovery rate cannot claim efficiency unless failure-adjusted utility justifies it).
3. **Grammar–Benchmark Decoupling:** Replace S26's template-coupled composition cases (Case A/B/C & `< 6` base threshold) with a **single uniform relational-join + existential-projection operator** over verified truth-table relations, evaluated on fresh P1 families generated independently of S26's `G0–G4` templates.
4. **Independent Raw-CNF Entailment Verification:** Every discovered/composed schema must pass an independent verifier that checks directly on the original `RawCNF` subclauses that every satisfying assignment of the raw subclauses satisfies every derived clause (zero shared assumptions with the composer).
5. **Receipt Authentication vs Scientific Status:** Every S27 receipt and EKG artifact strictly separates `receipt_authentication_status` (cryptographic provenance) from `scientific_claim_status` (scoped empirical verdict + limitations).

---

## 2. Pre-Registered Hypotheses (`S27-ND-01` – `S27-ND-05`)

- **S27-ND-01 — Natural Knowledge Accumulation (P2):** Under randomly ordered multi-family streams containing unrelated families, alternative CNF encodings (`N1`), missing prerequisites, valid-but-irrelevant distractors, and negative controls — under a fixed per-task primitive-op budget (`B = 60,000` ops) — cumulative library learning with uniform relational composition achieves higher fixed-budget discovery success and/or lower failure-adjusted cost & end-to-end wall time than primitive-only reset, frozen initial library, cumulative without composition, and irrelevant library, while explicitly benchmarking against blind same-library enumeration (`Arm G`), fixed conventional preprocessing (`Arm H`), and strong independent symbolic projection (`Arm I`).
- **S27-ND-02 — Autonomous Curriculum Construction (P3):** Given a bounded unlabelled pool of `16` raw-CNF tasks per lineage (zero prerequisite labels, zero target dependency graphs), test whether an autonomous curriculum selector improves pool discovery success, failure-adjusted cost, and held-out transfer relative to `RANDOM_ORDER` and `FIXED_ORDER`, and compare explicitly against `SIMPLE_COMPLEXITY_ORDER`, `CONV_UNCERTAINTY_UTILITY_ORDER`, and `HUMAN_ORACLE_CURRICULUM` (diagnostic upper reference), charging ALL task-selection, exploration, and failed acquisition costs.
- **S27-ND-03 — Computational Metacognition (P4, GATED on P2/P3 learning signal):** Holding the mathematical knowledge library **100% CONSTANT** across all arms, test whether a learned discovery policy achieves `Meta-Policy Acceleration (MPA) = C_FROZEN_DISCOVERY_POLICY / C_LEARNED_DISCOVERY_POLICY > 1` (`>= 10%` reduction on `prim_ops` and/or `wall_sec`) at equivalent or superior mathematical correctness and discovery success, beating `FROZEN_DEFAULT`, `RESET_POLICY`, `SHUFFLED_EXPERIENCE_CONTROL`, and explicitly benchmarked against `CONV_ADAPTIVE_BANDIT` (UCB1), charging all meta-policy feature, selection, and update costs.
- **S27-ND-04 — Knowledge Governance & Scaling (P5, GATED on P2):** Using S26's winning `STATIC_COMPLEXITY_THRESHOLD` as the conventional baseline, evaluate dependency-aware multi-level indexing and retention across library scales `L = 10, 50, 200, 500, 1,000` schemas (measuring memory, lookup, verification, archival, restoration, and maintenance costs) and test selective deployment on mixed + non-size-separable workloads while keeping `mathematical_validity` strictly separate from `deployment_eligible`.
- **S27-ND-05 — Exact Semantic Structural Translation Pilot (P6, Optional):** Test whether verified Boolean schemas ($D = \{0, 1\}$) can be translated via an exact semantic homomorphism $\phi: \{0,1\}^2 \leftrightarrow \{0,1,2,3\}$ into an unfamiliar quaternary Finite-Domain CSP ($D = \{0,1,2,3\}$), independently verified in the target domain, and improve target-domain discovery/solving relative to an empty target library while rejecting broken/shuffled translations `100%`.

---

## 3. Statistical Protocol, Multiplicity & Promotion Gates

- **Primary Statistical Unit:** `K = 16` independent lineages (with strictly disjoint per-lineage tasks and held-out probes) for P2, P3, and P4; paired tasks (`N = 120`) for P5; paired target instances (`N = 36`) for P6.
- **Hypothesis Tests:** Exact / `10,000`-permutation two-sided paired sign-flip tests + `95%` bootstrap CIs + Holm-Bonferroni correction (`alpha = 0.05`) across EVERY pre-registered primary contrast family.
- **Failure-Adjusted Cost Formula (Preregistered):** For each task with fixed primitive-op budget `B = 60,000`:
  - `FA_ops = prim_ops_spent + B * (0 if valid_discovery_or_correct_abstention else 1)`
  - `FA_wall = wall_sec_spent + wall_penalty_sec * (0 if valid_discovery_or_correct_abstention else 1)` (with `wall_penalty_sec = 0.02s`).
  - No arm may claim efficiency over a baseline with higher valid discovery rate unless `FA_ops` and `FA_wall` are both strictly favorable (`p_Holm < 0.05`).
- **Confirmation Gating Policy:** Fresh S27 confirmation manifests are opened **at most once** and ONLY for work packages passing their DEV/VAL gates. Held work packages preserve their confirmation split **100% UNTOUCHED**. All `22` prior untouched reserves (`21` S18–S24 + `S26_GOV_CONFIRM`) remain **100% UNTOUCHED**.

---

## 4. Exclusively Permitted Verdicts

`VERIFIED_NATURAL_ACCUMULATION`, `VERIFIED_AUTONOMOUS_CURRICULUM`, `VERIFIED_METACOGNITIVE_ACCELERATION`, `VERIFIED_GOVERNANCE_SCALING`, `VERIFIED_CROSS_DOMAIN_TRANSLATION_PILOT`, `VERIFIED_CONVENTIONAL_BASELINE_ONLY`, `OVERHEAD_DOMINATED`, `SATURATED`, `HELD`, `FALSIFIED`, `INDETERMINATE`, `NOT_EXECUTED_GATE_FAILED`.

Unrestricted compounding, exponential improvement, general intelligence, and recursive self-improvement are strictly prohibited from promotion in Sprint 27.
