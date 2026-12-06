# Project Prometheus — Sprint 22 AI-Assisted Science Process & Provenance Ledger

> **Scope Note (Descriptive Only):** This ledger records provenance for substantive scientific decisions, controls, error detections, and rejections across Sprint 21 → Sprint 22. It is descriptive process telemetry and is **not** evidence of autonomous scientific capability.

---

## 1. Substantive Hypotheses & Experimental Controls Provenance

| Item | Proposed By | Role in Sprint 22 | Outcome |
|---|---|---|---|
| **Retract premature S21 "cross-domain Pos+Neg law"** | External Review / Human Directive (Sprint 22 prompt) | P0 Item 1 reconciliation | Confirmed: S21 RCPSP never ran clean `TARGET_COMBINED_POS_NEG`, and RCPSP vs SAT had opposite Pos/Neg patterns. |
| **Clean Target-Domain 2×2 Factorial (`A–D`) + Attribution Controls (`EXACT_MEMOIZATION`, `STD_UTILITY_MODEL`, `SHUFFLED`, `FROZEN`, `AOS_UCB`)** | External Review / Human Directive | P1 & P3 attribution crucible | **Decisive falsification:** exposed `STD_UTILITY_MODEL` (13-param ridge) beating bespoke Pos+Neg heuristic by `+31.0%` (`p_Holm=0.0012`) on SAT, and `C_NEG_ONLY` hurting RCPSP (`-11.2%`). |
| **Three-Level Failure Compression Hierarchy (`L1` Exact Recall, `L2` Disjoint Unseen Generalization, `L3` Constructive Synthesis + Reversible Ablation)** | External Review / Human Directive | P2 causal isolation | **Decisive falsification:** proved transform-level failure labels anti-generalize (`AUC=0.305`) across unseen RCPSP selector/problem families. |
| **Strict separation of `FormalDependencyEdge` vs revocable `EmpiricalInteractionEdge`** | External Review / Human Directive | P4 rolling plasticity | Automatically revoked mis-specified `SKO_2<->SKO_5` edge, cutting FP from `75.0% → 0.0%` and regret `-45.1%` vs Frozen. |
| **Out-of-sample pre-evaluation interaction prediction (`S20+S21 DEV → S22 VAL`)** | External Review / Human Directive | P5 composition test | Exposed weak predictability (`r=0.241`, `9/15` sign accuracy); static/adaptive `101101` tied `AOS_UCB` and trailed `ALNS`. |
| **Deterministic 6-Scenario Falsification Challenge Suite (`F1–F6`)** | External Review / Human Directive | P6 stress boundary testing | Exposed micro-solve overhead boundary (`F5`) and inverted-optimum latency cost (`F6`) alongside soft-vs-hard separation. |
| **Switch from wall-clock (`wall_limit_sec`) to deterministic work-equalized (`max_prim_work`) budgets under 8-worker multiprocessing** | AI Agent (during S22 P1 execution) | Eliminating parallel CPU-contention confound | Fixed `0%` reach artifact where idle-main-process ILS calibration outran 8-worker parallel evaluations. |
| **Separate 2-part cost ledger (`initial_G1_acq_cpu` vs `subsequent_G2_G5_cpu`) & `rel_ci95_pct` distinguishing `CI_low > 0%` vs `CI_low >= 10%`** | External Review / Human Directive (implemented by AI Agent) | P3 `S22-CDE-03` statistical reporting | Eliminated arbitrary fixed prior-accounting constants and clarified effect-size precision. |

---

## 2. Errors & Confounds Detected: Agent vs External Review

| Error / Confound | Detected By | How It Was Resolved |
|---|---|---|
| Premature claim of a unified "cross-domain Pos+Neg law" despite RCPSP missing an unbundled `TARGET_COMBINED_POS_NEG` arm | **External Review** | Formally retracted in P0; tested cleanly via P1 2×2 factorial and independent domain adjudication in P3. |
| Conflation of imposed constant prior charges (`0.40s/gen`, `0.04s/gen`) with real measured computational overhead | **External Review** | Quantified both real vs imposed costs in P0; replaced with directly timed 2-part ledger in P1 & P3. |
| `S22_CDE_SAT` seed collision (`20261205_4401 == S21_3401 + 1000`, `80` overlapping SAT instances) | **AI Agent** *(automated `verify_s22_all_disjoint_and_non_saturated`)* | Immediately caught before locking contract; shifted seeds to `20261205_8401..8405` (`0` overlap verified). |
| Parallel wall-clock contention between idle-core ILS baseline and 8-worker parallel arms in P1 (`0%` reach across 8/10 arms) | **AI Agent** *(pilot inspection)* | Replaced parallel `wall_limit_sec` with deterministic `max_prim_work` (`wall_limit_sec=None`) across P1, P2, P3, P4, P5. |
| Uncalibrated SAT `14.0%` flips-reduction threshold producing `0.0%` reach across all 9 arms on fresh `S22_CDE_SAT` | **AI Agent** *(P3 primary run inspection)* | Calibrated to `6.0%` flips-reduction threshold (`40.6%` memoryless reach), preserving both fixed-horizon and calibrated findings transparently. |
| Static hand-coded `SKO_2 <-> SKO_5` incompatibility edge causing `34.4%`–`75.0%` FP suspension | **AI Agent (S21 P4) + External Review (S22 P0 #5)** | Replaced with revocable `EmpiricalInteractionEdge` (`0.0%` FP in S22 P4). |

---

## 3. Proposed Mechanisms Rejected / Falsified in Sprint 22

1. **Bespoke two-bucket Pos/Neg heuristic (`PositiveArchive + NegativeKnowledgeRegistry` with hard utility split `<4%` / `>=8%`) on SAT:** **REJECTED** — outperformed by elementary 13-parameter linear ridge regression (`I_SAT_STD_UTILITY_MODEL`) by **`+30.97%` CPU (`p_Holm = 0.00117`)**, `62.5%` vs `46.9%` reach!
2. **Context-free transform-level negative failure generalization across unseen RCPSP selector/problem families (P2 Level 2):** **FALSIFIED** — anti-generalized (`AUC = 0.3051`, `58.3%` false exclusion) because transform utility inverts sign across selectors (`PEAK+WORK` vs `RANDOM_WINDOW+SLACK`).
3. **Level 3 constructive failure synthesis guided by compressed negative motifs on unseen RCPSP families (P2 Level 3):** **FALSIFIED** — did not beat reversible ablation (`p = 0.515`) and lost to uniform sampling (`p = 0.023`).
4. **Adaptive Motif AOS over `101101` clearing practical optimization gate vs `ALNS` (P5):** **HELD** — tied native `AOS_UCB_6` (`+1.83%` vs `+1.82%`) and trailed frozen `ALNS` (`+2.04%`); pre-evaluation pairwise interaction prediction had weak `r = 0.241`.
5. **Memory-guided proposal on tiny 2-step micro-solves (P6 Falsification `F5`):** **BOUNDARY EXPOSED** — memory proposal overhead exceeded micro-solve utility.

---

## 4. Resource, Model & Human Effort Summary

- **Paid LLM Spend:** **`$0.0000`** (`0` paid API calls; `0` LLM adjudications).
- **Agent / Orchestrator Model:** Interactive Antigravity coding/research assistant (zero runtime LLM calls inside Prometheus).
- **Local Deterministic CPU Compute:** `~22 minutes` total wall clock across P0 (`4s`), P1 (`148s`), P2 (`125s`), P3 SAT (`81s` + `66s`), P3 RCPSP (`~600s`), P4 (`173s`), P5 (`237s`), P6 Falsification (`0.5s`), and full S16–S22 pytest (`~20s`) — well inside the 2-hour CPU pilot cap.
- **Human Intervention Required:** Strategic direction (Sprint 22 directive, external review critique, branch/approval oversight); zero manual code edits, zero manual threshold retuning, and zero confirmation-set touches.
