# PROMETHEUS SPRINT 26 — VERIFIED CAPABILITY LEDGER (P0 CONSOLIDATION)

Updated strictly from frozen repository custody through **`sprint25/structural-discovery @ 05774a014`** (`$0.00` paid LLM spend; `21/21` historical reserves untouched; `2` fresh S25 confirmation reserves consumed once and verified).

## 1. Conventional Mechanisms (Verified Baselines)
- **Exact SAT Solving & Conventional Preprocessing (S25):** Complete DPLL+BCP+JW (`0` solver disagreements), SatELite-style BVE, and CryptoMiniSat-style explicit XOR + GF(2) RREF upper-reference oracle (still dominates local rewrites on parity-dominated workloads).
- **Persistent Conventional Operator Selection (S23–S24):** Frozen `S24SATAgent('AOS_UCB_PERSISTENT')` (`616 B` learned state) confirmed between-problem cumulative learning on fixed-budget SAT quality (`EIRA(64) = 3.232x`), reused as a conventional adaptive baseline in S26 P5.
- **Exact Sufficient-Statistic Compression (S23):** Incremental recursive Bayes ridge (`O(d^2)` exact fitted-model sufficient statistics).

## 2. Autonomous Rediscovery (Verified Within Scope — S25 P2)
- Autonomously rediscovered **`8`** syntactically distinct, `100%`-sound local Boolean schemas (`6,184 B`) from strictly metadata-stripped `S25_STRUCT_DEV` (`0` supplied domain primitives, AST-verified `F2`).
- **P0/P1 Semantic Audit Finding:** Under exact semantic truth-table orbit equivalence (introduced in S26 P1), two of the eight S25 schemas (`S25_SCH_K3_TOTAL_0e9836b6` `[2,2,3]` and `S25_SCH_K3_TOTAL_4bb3083d` `[3,3,3,3]`) represent the exact same 3-variable Boolean NOR/AND functional relation (`N1` semantic duplicate!), and `S25_SCH_K3_LOCAL_2a0b7de2` strictly contains `S25_SCH_K2_LOCAL_cbaf54d8`. Thus S25's 8 syntactic schemas compress to **6 minimal semantically distinct schemas** (`INDEP_COMP`, `FORCED2`, `EQUIV2`, `UNSAT2`, `AND3`, `XOR3`).

## 3. Executable Abstraction (Verified Within Scope — S25 P3)
- Safe zero-`exec`/`eval` compiled symmetry-orbit rewrite pass reduced held-out `S25_STRUCT_VAL` search nodes by **`84.33%`** (`p_Holm=0.00080`), primitive ops by **`74.55%`**, and wall time by **`9.92%`** with `0` soundness errors, beating SatELite-style BVE (`-86.89%` nodes) while trailing the domain-specific GF(2) oracle on parity-heavy instances.

## 4. Structural Transfer (Verified Within Scope — S25 P4 & S25 Confirm)
- Zero-shot transfer across 7 disjoint regimes (`140` instances, `0` errors, `0` exact-memo hits, `24/24` exact `T2`-vs-`T1` invariance, `9.063x` compression vs raw DEV archive).
- One-shot untouched `S25_STRUCT_CONFIRM` (`N=40` scaled): **`-84.01%` nodes** (`p_Holm=0.00320`), **`-84.31%` prim_ops**, **`-52.50%` wall (`2.11x`, `p=0.03650`)**, `0` errors.
- **Known Failure / Overhead Regime:** On trivially easy instances (`< 0.5 ms` plain DPLL, e.g., `T5/T6/T7`), runtime matching overhead exceeds search savings.

## 5. Knowledge-Assisted Discovery (Verified Within Scope — S25 P5 & S25 Confirm)
- One-step Stage-1 -> Stage-2 compositional bridge collapse discovered 100% strictly novel (`F13`) Stage-2 schemas with matched expressivity (`F12`):
  - Primary (`K=24`): `KADA_ops = 1.65x`, `KADA_wall = 1.28x`, `KADA_cand = 77.04x` (`p_Holm=0.00100`).
  - Untouched Confirm (`K=24`): `KADA_ops = 1.484x`, `KADA_wall = 1.241x`, `KADA_cand = 76.71x` (`p_Holm=0.00100`).

## 6. Economic Benefit (UNPROVEN / PARTIALLY UNAMORTIZED as of S25)
- Standalone P5 acquisition-inclusive amortization was **`0.447x < 1.0`** at `m = 24` Stage-2 tasks (projected break-even `m* = 100` primary / `132` confirm). Direct empirical verification of break-even and mixed-workload net savings is **UNRESOLVED** -> tested directly in Sprint 26 P4.

## 7. Unresolved Hypotheses Under Test in Sprint 26
- `S26-CKD-01`: Sustained multi-generation knowledge-assisted discovery (`P2`).
- `S26-CKD-02`: Causal generational composition (`IGB(g) > 1` beyond frozen initial library across `>= 2` successive acquired generations — `P2/P3`).
- `S26-CKD-03`: Exact semantic abstraction beyond syntactic hash deduplication (`P1/P2`).
- `S26-CKD-04`: Direct empirical net economic amortization across mixed workloads up to 512 tasks (`P4`).
- `S26-CKD-05`: Cost-aware metacognitive governance eliminating easy-instance overhead (`P5`, gated).
- `S26-CKD-06`: Architecture generality on an additional exact relational substrate (`FD-CSP`, `P6`, gated).
- **Explicitly Falsified Historical Claims (Never Reopened):** S22 bespoke context-independent Pos+Neg heuristic; S24 RCPSP delayed single-step utility.
