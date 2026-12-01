# Prometheus — Sprint 16 Stage 0 External Review Return (Logged Verbatim)

**Logged Date:** 2026-11-30  
**Reviewed Commit:** `sprint16/transition-causality @ e2bba4084`  
**Reviewer Verdict:** **PROCEED conditionally with SAT calibration and residual discovery; HOLD expensive post-RREF tensor discovery; preserve intrinsic reachability as a separate pathway; authorize `$30` maximum paid LLM spend through sequential experimental gates (`$0` P0A/P2A → `$5` P3A pilot → `$10` expansion → `$10` P4 cumulative vs. memoryless → `$5` confirmation reserve).**

---

## 1. Logged Review Findings & Blocking Integrity Repairs (Adopted 100%)

1. **Stage 0 Accepted:** Offline economic gate successfully prevented a `$20` low-SNR tensor experiment, matched Sprint 15 ablations strengthened Level 4A attribution while exposing wall-clock accounting gaps, and the SAT pilot revealed context-dependent operator epistasis ($V(B \mid A) \neq V(B \mid \varnothing)$).
2. **Literature Classification:** Breakcount (`WalkSAT`), net gain (`GSAT`), and variable age (`HSAT`/`Novelty`/`Tabu`) are established SAT heuristics — their recovery is classified as **real-domain calibration**, NOT Level 5 novel discovery. True Level 4B requires beating a known-SAT-saturated baseline (`WalkSAT`, `probSAT`, `Score+Age`).
3. **Five Blocking P0A Code Repairs Adopted Prior to Any Paid Calls:**
   - **A.** Full canonical clause-set + witness-commitment SAT manifests + final-clause mutation test + harder diverse `n = 75..125` Stage 1 benchmarks.
   - **B.** Strict binary value enforcement (`0` or `1` integers only) in `verify_sat_assignment`.
   - **C.** Tamper-evident `VerifiedKnowledgeStore` separating `claim_id`, `evidence_id`, full-record tamper digest verified on `load()`, `COMPOSED_UNVERIFIED` default until promoted by independent evaluation receipt, and graceful unlearning lifecycle (`DISCOVERED`, `VERIFIED`, `CONTEXT_DEPENDENT`, `DORMANT`, `SUPERSEDED`, `REVOKED`).
   - **D.** Three-way bounded reachability outcomes (`ESCAPE_WITNESSED`, `NO_ESCAPE_WITHIN_DEPTH`, `SEARCH_CENSORED`) in `compute_bounded_escape_distance`.
   - **E.** Per-episode randomized opaque feature mappings (`f0..f9`), candidate order permutation, and pure-noise distractor features to eliminate semantic leakage.
4. **Gated Stage 1 Plan Adopted:**
   - **P2A (`$0`):** Known-SAT saturation benchmark (`OFF`, `WalkSAT`, `Score+Age`, `probSAT`, `$0 SYMBOLIC`) across diverse satisfiable families with PAR-2 penalized runtimes, solve-rate curves, and task-clustered CIs.
   - **P3A (`$5` pilot; `$10` conditional expansion):** Blinded 4-arm discovery (`REAL`, `SHUFFLED`, `NONE`, `$0 SYMBOLIC`) on randomized `f0..f9`.
   - **P4 (`$10` cap):** Verified `A`/`B`/`A+B` composition + **Cumulative vs. Memoryless** research lineage comparison on residual failures of the saturated SAT baseline.
   - **Confirmation (`$5` reserve):** Fresh sealed ID/OOD confirmation before any Level 4B promotion.
