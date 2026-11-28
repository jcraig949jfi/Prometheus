# Project Prometheus — External Review Brief (Sprints 1–11)

**Repository:** `github.com/jcraig949jfi/Prometheus`  
**Audit Branch:** `sprint11/audit-attribution-discovery` (branched off preserved historical base `reset/verified-composition-2026-11` @ `be71271f3`; core Sprint 11 implementation commit `3b966356d`)  
**Date:** 2026-11-28  
**Verification Status:** `python scripts/verify_all_composition_sprints.py` — **116/116 unit tests passed**, **14/14 deterministic SHA-256 benchmark manifests verified**, **0 bytes modified in frozen `rso/`**.  
**Evaluation Discipline:** Zero LLM participation in verification or adjudication; exact mathematical equivalence checking throughout; real wall-clock efficiency reported alongside abstract operation budgets; distinct benchmark tasks only (repeated seeds aggregated via per-task median, never counted as independent tasks); no self-assigned or LLM-assigned scientific grades.

---

## 1. Executive Summary for External Reviewers

Project Prometheus investigates whether an LLM-driven synthesis loop constrained by exact mathematical verifiers, tamper-evident audit infrastructure (`rso/`), and strict resource metering can progress from **verified software synthesis** to **autonomous algorithmic discovery**.

Sprints 1–10 built a five-domain verified synthesis harness (XAG logic synthesis, 16-bit Z3 bit-vector superoptimization, quantum CNOT synthesis, `{CNOT, T, S, Z}` phase-polynomial T-count optimization, and $\mathbb{F}_2$ bilinear tensor rank / AlphaTensor flip graphs). Sprint 10 initially reported a `-75` multiplication advantage (`-13` on classic matrix multiplication) over our implemented Kauers–Moosbauer (2023) baseline.

**Sprint 11 executed a formal scientific audit, controlled attribution experiment, evolutionary ceiling diagnosis, and deterministic counterexample/theorem loop.** Its headline conclusions are candid and decisive:

1. **Retraction & Correction of Sprint 10's Headline Margin (Phase A):** Our Sprint 10 `A1_FLIP_GRAPH` baseline was artificially throttled and stayed at rank `27` on $3\times 3\times 3$ over $\mathbb{F}_2$. Re-implementing Kauers–Moosbauer (2023) faithfully with $O(1)$ incremental mode/pair maps, long walks (`L = 8,000`), pool restarts, and exact fused atomic Plus transitions reproduced published ranks including **`3×3×3 → 23` in `4.00s`**. At exact matched wall-clock time (`0.50s`/run, 3-seed median per distinct task, `N = 60`), Sprint 10's `-75` margin shrank to **`-18.0` overall (`15W / 44T / 1L`, `p_two = 0.000427`)**, driven by procedural tensors (`-15.0`, `p = 0.0027`), while **classic matrix multiplication (`N = 12`) became statistically indistinguishable (`-3.0`, `p_two = 0.250`; `3×3×3` tied at `24`)**.
2. **Attribution Resolved — Guided Implementation, Not Autonomous Discovery (Phase B):** On a fresh, disjoint, immutable `N = 40` benchmark suite (`0` overlap with Sprint 10, `K = 4` independent tool-less trials per arm, equalized `0.50s`/run wall-clock and `OpBudget v3`), **`UNGUIDED` minimal-spec proposals never invented GF(2) slice-rank compression or lookahead (`0/2` valid; `2/4` schema failures)** and did not beat faithful KM-2023 (`517`, `535` vs `525`; `p >= 0.18`). In contrast, `GUIDED_T2` (implementing prompt-supplied `gf2_rref` slice-rank compression + lookahead) reached **`507` (`-18` vs KM-2023, `p_two = 0.0013`)** and beat `best_unguided` (`517`) **`8W / 32T / 0L` (`p_two = 0.007812`)**. Sprint 10's surviving edge is therefore **causally attributable to prompt-supplied mathematical strategies**.
3. **Evolutionary Ceiling Diagnosed (Phase C):** Repeated `PRIOR_SATURATED` outcomes across `G1–G3` were jointly caused by **(H1) benchmark saturation** (`S10_G0` already hit `255` vs `255` known planted rank upper bound on `N = 20` planted tensors) and **(H2) interface blindness** (showing parent export names only caused `+47.0` mean regression and `0/3` cross-gen calls, whereas exposing full signatures cut regression `9.4×` to `+5.0` and unlocked `301,654` cross-gen calls).
4. **Machine-Checked Falsification Works, Strategy Payoff Neutral (Phase D):** A `$0.00` deterministic loop disproved flip-only completeness via an exact exhaustive-BFS counterexample in $\mathbb{F}_2^{3\times 3\times 3}$ (`rank = 7`, `flip_deg = 0`, `component_size = 1`, true `rank* <= 5`), auto-tightened a loose draft lemma into a verified theorem (**Proposition P1**: `431/431` checks, `0` violations, exact `min_isolated_flip_deg_gain = 3`), and honestly reported that deploying P1 on general non-isolated tensors (`N = 40`, equalized `60.1s` vs `60.2s`) was **not statistically significant (`526` vs `529`, `p_two = 0.531`)**.

---

## 2. Explicit Errata & Novelty Separation (Sprints 1–10)

Full table and references: [`ERRATA_AND_SCIENTIFIC_AUDIT_S1_S10.md`](ERRATA_AND_SCIENTIFIC_AUDIT_S1_S10.md).

### Mandatory Corrections Issued in Sprint 11
- **Erratum 1 (Sprint 10 Baseline):** Retracts "-75 multiplications (-9.1%) and -13 on classic matmul over Kauers–Moosbauer (2023)". Replaces with wall-clock-equalized **`-18` overall (`p = 0.00043`)** and **null difference on classic matmul (`-3`, `p = 0.25`)** against faithful fused KM-2023.
- **Erratum 2 (Sprint 9 Verifier Scope):** Clarifies that Sprint 9's exact $O(m \cdot n^3)$ $\mathbb{Z}/8\mathbb{Z}$ verifier and $O(m \cdot n^2)$ Clifford completion cover strictly the **phase-polynomial / CNOT-dihedral (`{CNOT, T, S, Z}`) sub-class** (matching published `T-par`, `TODD`, and `FastTODD`), not universal Clifford+T circuits containing internal Hadamard `H` gates.
- **Erratum 3 (Accounting & Grading):** Enforces distinct-task sample sizes (`N = 200` in S9, `N = 60` in S10, `N = 40` in S11 Phase B) with repeated seeds collapsed to per-task medians; removes self-assigned or LLM-assigned scientific grades as success criteria.

### Condensed Four-Bucket Audit

| Domain / Artifact | Known Mathematics | Engineering / Implementation Gain | Verified Empirical Win? | Genuine Autonomous Discovery? |
|---|---|---|---|---|
| **S1–S4 XAG (`mod_g2_net`)** | Ashenhurst–Curtis, Davio, XAG rewriting | TFO-only incremental mutable netlist + Law 1–4 metering | Yes (`p_Holm = 0.006`, 30% faster wall) | **No** |
| **S4–S5 16-Bit Z3 BV** | Algebraic BV identities, SMT peepholes | Isolated `z3.Context()` `rlimit` metering (`0.000` jitter) | Yes (`29W/0L`, `p = 3e-6`) | **No** |
| **S5 Quantum CNOT** | `GL(n, F_2)` Gaussian elim., PMH (2008) | Transposition-deduped bidirectional incremental beam | Yes vs PMH (`-28.5%`, `p < 1e-6`); directional vs `A2` | **No** |
| **S7–S9 Phase-Poly `{CNOT, T, S, Z}`** | Amy–Mosca `Z/8Z` algebra; Heyfron–Campbell `TODD`; `RM(n-4, n)` 4-flats | `C(n, 2)` involutive `chi_z` basis; **greedy iterative doubling 4-flat voter (`g2_flat_kick`)** | Yes vs `FastTODD 2022` on `n=8..12` (`p_Holm = 0.0024`); transfers to `n=12..16` vs `TODD` (loses to uncapped `FastTODD` at `2.5x` wall) | **Partial** (prompt supplied `RM(n-4, n)` 4-flat family; model synthesized the greedy doubling voter heuristic) |
| **S10 AlphaTensor `F_2`** | Kauers–Moosbauer (2023) flip graphs & Plus; GF(2) matrix rank | Incremental pair maps + 1-step lookahead + `gf2_rref` slice compression (all 3 prompted) | **Corrected:** `-18` vs faithful KM-2023 (`p = 0.00043`), tied on classic Matmul (`p = 0.25`) | **No** (proven prompt-attributed in Phase B) |

---

## 3. Experimental Evidence (Sprint 11)

Full data tables and spend accounting (`$3.34` total LLM spend; `$0.00` for Phases A & D): [`SPRINT11_ATTRIBUTION_CEILING_THEOREM_ASSESSMENT.md`](SPRINT11_ATTRIBUTION_CEILING_THEOREM_ASSESSMENT.md).

### 3.1 Phase A — Faithful KM-2023 Reproduction & Wall-Clock Re-Evaluation ([`phase_a_km2023.py`](../phase_a_km2023.py))
- **Published $\mathbb{F}_2$ Matrix Multiplication Benchmarks Reproduced (Stop Condition #1 Passed):**
  - `2×2×2 → 7` (`0.50s`), `2×2×3 → 11` (`0.50s`), `2×3×3 → 15` (`1.00s`), `2×2×4 → 14` (`1.00s`), **`3×3×3 → 23` (`4.00s`, `551k` flips)**.
- **Wall-Clock-Equalized Head-to-Head (`0.50s`/run, 3-seed median per distinct task, `N = 60` Sprint 10 tasks):**

| Solver (`0.50s`/run) | Matmul / Alg (`N=12`) | Planted (`N=24`) | Sparse Rand (`N=24`) | **All-60 Total** | Total Wall (180 runs) |
|---|---:|---:|---:|---:|---:|
| S10 Throttled `A1_FLIP_GRAPH` *(retracted)* | 172 | 342 | 306 | 820 | 49.4s *(throttled)* |
| **Faithful Fused KM-2023** | **160** | **300** | **298** | **758** | **90.2s** |
| **Sprint 10 `S10_G0`** | **157** | **292** | **291** | **740** | **89.2s** |

### 3.2 Phase B — Controlled Attribution: `UNGUIDED` vs. `GUIDED` ([`phase_b_attribution.py`](../phase_b_attribution.py))
- **Disjoint Benchmark Suite:** `N = 40` immutable $\mathbb{F}_2$ bilinear 3-tensors (`manifest sha256 = da9e6bfc555a4cc4...`, `0` overlap with Sprint 10: `20` planted low-rank with `Base = 549, Planted UB = 255` + `20` sparse random; total `Base = 939`).
- **Controls:** 100% tool-less (`--tools ""` + isolated temp cwd), identical model (`claude-opus-5-5`), 1 call/trial, `K = 4` trials per arm, equalized `0.50s`/run wall time and `OpBudget v3` (`1.8M`). All failures preserved.

| Arm / Trial | Valid | Wall-Equalized Total (`0.50s`/run) | Planted (`UB=255`) | Delta vs KM-2023 | `p_two` vs KM-2023 | Mechanisms Synthesized |
|---|---:|---:|---:|---:|---:|---|
| **Faithful KM-2023** | ✓ | **`525`** (`60.1s`) | 266 | `0` | — | Reference baseline |
| `UNGUIDED_T1` | ✓ | `517` (`59.8s`) | 261 | `-8` | `0.1846` (NS) | Flip walk + Plus (no GF(2) slice, no lookahead) |
| `UNGUIDED_T2` | ✓ | `535` (`59.7s`) | 277 | `+10` | `0.5219` (NS) | Flip walk + Plus (no GF(2) slice, no lookahead) |
| `UNGUIDED_T3`, `T4` | ✗ | *(Schema fail)* | — | — | — | Preserved failures (`Missing new_modules`) |
| `GUIDED_T1` | ✓ | `519` (`59.7s`) | 265 | `-6` | `0.2437` (NS) | Pair maps + GF(2) slice + lookahead + Plus |
| **`GUIDED_T2`** | **✓** | **`507`** (`59.4s`) | **`252` (`< UB`)** | **`-18`** | **`0.0013`** | **`mod_gf2::gf2_rref` + lookahead + Plus** |
| `GUIDED_T3` | ✓ | `532` (`59.6s`) | 273 | `+7` | `0.2324` (NS) | Lookahead only (omitted GF(2) slice & Plus) |
| `GUIDED_T4` | ✓ | `526` (`59.7s`) | 270 | `+1` | `0.7513` (NS) | Lookahead + Plus (omitted GF(2) slice) |

- **Direct Attribution Contrast:** `GUIDED_T2 (507)` vs `UNGUIDED_T1 (517)` → **`8W / 32T / 0L` (`p_two = 0.007812`)**. Notably, the two guided trials that omitted `gf2_rref` (`GUIDED_T3`, `T4`) also failed to beat KM-2023, isolating the prompt-supplied GF(2) slice-rank mechanism as the causal driver.

### 3.3 Phase C — Evolutionary Ceiling Diagnosis ([`phase_c_ceiling.py`](../phase_c_ceiling.py))
- **H1 (Benchmark Saturation — Confirmed):** On `N = 20` planted tensors (`Base = 549, Planted UB = 255`), `KM-2023` scored `264 (+9)`, whereas `S10_G0` already hit **`255 (+0)`** under `v3` and **`254 (-1)`** under `0.50s` wall time (`17/20` at or below planted UB).
- **H2 (Interface Blindness — Confirmed):** Across `K = 3` tool-less trials per arm evolving `G1` on `S10_G0`:
  - `NAMES_ONLY`: `255 → 290, 332, 284` (**`+47.0` mean regression**, **`0/3` cross-gen calls**).
  - `FULL_SIGNATURES_AND_ORCH`: `255 → 260, 260, 260` (**`+5.0` mean regression — `9.4×` smaller**, **`301,654` cross-gen calls unlocked on `T2`**).
- **H3 (Single-Seed Variance — Minor):** Five seeds of KM-2023 on `N = 20` random tensors spanned `[262, 259, 260, 262, 262]` (total range `3`, mean per-task range `1.05`, null diff `p = 0.613`), justifying 3-seed medians for small effects.

### 3.4 Phase D — Machine-Checked Counterexample & Theorem Prototype ([`phase_d_theorem_loop.py`](../phase_d_theorem_loop.py))
- **Cycle 1 (`REJECTED_BY_MACHINE_CHECKED_COUNTEREXAMPLE`):** Exhaustive BFS proved that the $\mathbb{F}_2^{3\times 3\times 3}$ diagonal decomposition `D = [(x, x, x) for x in 1..7]` (`tensor_mask = 0x10402840`) has `rank = 7`, `flip_degree = 0`, `component_size = 1` (`complete = True`), yet exact verified true `rank* <= 5` — refuting flip-only reachability (H1).
- **Cycle 2 (`RETAINED_MACHINE_CHECKED_THEOREM` — Proposition P1):** Automated testing falsified a looser draft bound on non-isolated vertices (`deg_flip > 0`) and verified the sharpened theorem:
  1. `deg_flip(D) == 0` iff all three factor modes have pairwise distinct vectors (`500/500`, `0` violations).
  2. On any flip-isolated decomposition (`deg_flip == 0`) containing an XOR triangle `f_c = f_a ^ f_b`, the fused XOR-Triangle Plus-Bridge preserves `T` identically and yields either immediate rank reduction (`33` cases) or `deg_flip(D') >= 3` (`431/431` checks, `0` violations, exact `min_isolated_flip_deg_gain = 3`).
- **Offline Strategy Test (`N = 40`, equalized `60.1s` vs `60.2s`):** `KM-2023 + XOR-Triangle Plus` (`526`) vs unmodified `KM-2023` (`529`) yielded `4W / 34T / 2L`, **`p_two = 0.531` (NOT statistically significant)**. The local theorem is mathematically exact but empirically neutral on general tensors where `deg_flip == 0` traps rarely occur.

---

## 4. Independent Verification & Reproducibility Commands

An external reviewer can independently reproduce every audit check locally from a clean checkout of `sprint11/audit-attribution-discovery`:

```bash
# 1. Verify frozen rso/ integrity (0 bytes modified), all 14 deterministic manifests, and all 116 unit tests
python scripts/verify_all_composition_sprints.py

# 2. Run Sprint 11 targeted verification tests (KM-2023 exactness, Phase B manifest disjointness, Phase D counterexample & P1)
pytest comp_sprint11_audit/tests/test_s11_audit.py -v

# 3. Independently verify KM-2023 3x3x3 rank-23 reproduction & Phase A wall-clock audit (offline, $0)
python -m comp_sprint11_audit.phase_a_km2023

# 4. Independently verify Phase D machine-checked counterexample, Proposition P1, and offline strategy ablation ($0)
python -m comp_sprint11_audit.phase_d_theorem_loop
```

---

## 5. Questions for External Reviewers & Proposed Sprint 12 Gate

What Prometheus **has** built is a tamper-evident, exact-verifier-backed synthesis and falsification harness capable of turning mathematical strategies into verified fast solvers and deterministically falsifying local structural conjectures. What it **has not yet demonstrated** is autonomous, unguided discovery of a generalizable algorithmic mechanism that improves wall-clock performance over strong published baselines.

We specifically invite external critique on three questions before launching Sprint 12:
1. **Experimental Design for Failure-Grounded Autonomous Discovery:** If we remove all human mathematical hints from the prompt (as in Phase B `UNGUIDED`), move to an **unsaturated regime** (e.g., $4\times 4\times 4$–$8\times 8\times 8$ over $\mathbb{F}_2$/$\mathbb{F}_3$ with full parent signatures exposed per Phase C), and supply *only* raw empirical failure diagnostics from stalled states (never naming algorithms or textbooks), is a statistically significant wall-clock win over both faithful KM-2023 and zero-telemetry `UNGUIDED` a clean, falsifiable threshold for genuine discovery?
2. **Scope of Machine-Checked Conjectures:** In Phase D, automated counterexample checking caught a real flaw in a draft lemma, but the isolated-vertex predicate was too rare to move the general benchmark. Should Sprint 12 mine structural predicates directly from *dense non-isolated stagnation basins* (`deg_flip > 0` cycles/plateaus) and require both exact verification and a pre-registered wall-clock ablation before retention?
3. **Attribution Standard Across Domains:** Should Sprint 8's `g2_flat_kick` (currently our only partial candidate for heuristic invention under a prompt-supplied mathematical family) undergo the same Phase B `UNGUIDED` vs. `GUIDED` ablation before any discovery claim is retained for that domain?
