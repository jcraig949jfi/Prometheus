# Project Prometheus — Sprint 12 Experimental Results & External Review Return

**Branch:** `sprint12/failure-observatory-contract` (branched cleanly off `sprint11/audit-attribution-discovery` @ `ff85566a7`; preserved historical `reset/verified-composition-2026-11` @ `be71271f3` and frozen `rso/` untouched: `0` bytes modified)  
**Date:** 2026-11-29  
**Total Live LLM Spend:** **`$29.95`** across all three live experiments (Main 4-Arm $\mathbb{F}_2$ `K = 16`/arm: `$20.07`; Autonomous Conjecture Loop `8` cycles: `$1.72`; Parallel Sprint 8 `K = 12`/arm: `$8.16`; all offline calibration, timing, and verification: `$0.00`).  
**Evaluation Discipline:** Zero LLM participation in verification or adjudication; 100% tool-less isolated proposals (`claude-opus-5-5`, `--tools ""`, empty temp cwd); uniform `R_repair = 1` syntax-only repair across all arms; strict separation of `DEV` tracing, `VAL` selection, and untouched `SEALED_TEST` confirmation; externally enforced subprocess hard-kill wall-clock limits (`0` hard kills across all live evaluations); distinct benchmark tasks only; Holm–Bonferroni multiplicity corrections; full failure preservation.

---

## 1. Executive Verdict (Zero Spin)

Sprint 12 executed the full pre-registered experimental redesign from [`SPRINT12_EXPERIMENTAL_CONTRACT.md`](../SPRINT12_EXPERIMENTAL_CONTRACT.md) and yields **three clear, empirically sharp conclusions**:

1. **Main 4-Arm $\mathbb{F}_2$ Tensor Discovery Study (`K = 16`/arm) — NO Autonomous Discovery Demonstrated (`H0_2` NOT Rejected; `SHUFFLED_CONTROL` Caught a Diagnostic-Framing Placebo):**
   - Without `SHUFFLED_CONTROL`, `FAILURE_GROUNDED` would have looked like a major win (`VAL`-selected `FAILURE_GROUNDED_T12 = 2263` beat `AIH2024_ADAPTIVE = 2454` by `-191`, `p_Holm < 1e-6`, and beat `API_ONLY_T05 = 2358` by `-95`, `p_Holm = 0.000132`).
   - **However, `SHUFFLED_CONTROL_T15` (`2286`) reproduced nearly the entire gain**, so `FAILURE_GROUNDED` vs. `SHUFFLED_CONTROL` **failed to reject `H0_2`** (`-23.0`, `19W / 6T / 15L`, **`p_Holm = 0.159`**, NS).
   - At the unbiased **proposal level (`K = 16`/arm, `0.25s`, untouched `SEALED_TEST`)**, `FAILURE_GROUNDED` (median `2457.5`) was **indistinguishable** from `API_ONLY` (`2483.0`, `p_mw = 0.214`) and `SHUFFLED_CONTROL` (valid median `2454.0`, **`p_mw = 0.819`**), whereas positive control `GUIDED_POSITIVE` (`2288.0`, winner `2069` at `0.50s`) beat all other arms overwhelmingly (`p_mw = 0.00056` vs `API_ONLY`, `p_mw = 0.00111` vs `FAILURE_GROUNDED`).
   - **Forensic cause:** Both `FAILURE_GROUNDED_T12` (`find_reducing`) and `SHUFFLED_CONTROL_T15` (`reduce_scan`) were nudged by the *diagnostic framing itself* to add a standard 1-step reduction scan, while **`0/16` `API_ONLY` and `0/16` `FAILURE_GROUNDED`** synthesized GF(2) slice compression (`13/16` in `GUIDED_POSITIVE`). **Per our stopping condition, we do NOT claim autonomous algorithmic discovery in $\mathbb{F}_2$ tensor search.**

2. **Autonomous Trace-Grounded Conjecture Loop (`8` Cycles) — Valid Structural Hypotheses, Loop Not Yet Closed to Speedup or Universal Proof:**
   - All `8/8` autonomous cycles produced valid, trace-grounded structural hypotheses (`s12_hyp_01`..`s12_hyp_08`) surviving `400/400` deterministic checks (`EMPIRICALLY_SUPPORTED` — strictly NOT promoted to `PROVEN` since none supplied a Z3 UNSAT certificate; `0` `FALSIFIED`), recorded in a tamper-evident `25`-node SHA-256 `ProvenanceLedger` (`integrity_ok = True`).
   - None of the 8 cycles emitted a `candidate_modification_spec` for solver ablation (`0/8` ablated). Thus Priority 4 demonstrates **autonomous trace-grounded hypothesis formulation + strict epistemic verification**, not yet closed-loop discovery-to-speedup.

3. **Parallel Small Experiment — Sprint 8 `g2_flat_kick` Three-Arm Attribution (`K = 12`/arm, Strictly Separate Domain):**
   - Given **only** the `RM(n-4, n)` affine 4-flat mathematical family (`S8_FAMILY_ONLY`, withholding greedy iterative doubling), **`7/11` valid proposals autonomously synthesized iterative flat-doubling** (`4/11` with explicit frequency voting, vs `1/12` in `S8_UNGUIDED`).
   - Surprisingly, **`S8_FAMILY_ONLY` beat BOTH `S8_UNGUIDED` AND `S8_EXPLICIT_GUIDED` AND `TODD 2018` on untouched `SEALED_TEST` (`N = 40`, `n = 8..12`)** at BOTH proposal level and task level:
     - Proposal-level valid median: `S8_FAMILY_ONLY = 990.0` vs `S8_EXPLICIT_GUIDED = 1014.5` (`p_mw = 6.2e-5`) and `S8_UNGUIDED = 1030.5` (`u = 0.0`, `p_mw = 5.5e-5`).
     - `VAL`-selected winner `S8_FAMILY_ONLY_T07 = 978` vs `S8_EXPLICIT_GUIDED_T01 = 1014` (`-36`, `12W/28T/0L`, `p_Holm = 0.000976`), `S8_UNGUIDED_T01 = 1025` (`-47`, `14W/26T/0L`, `p_Holm = 0.000366`), and `TODD 2018 = 1044` (`-66`, `21W/19T/0L`, `p = 1e-6`).
   - **Mechanism & Honest Novelty Classification:** `S8_EXPLICIT_GUIDED` followed our prescriptive 2-phase instruction (burning time in slow TODD passes first), whereas `S8_FAMILY_ONLY_T07` synthesized a **4/5-flat randomized top-`k` greedy doubling local search with neutral/uphill simulated-annealing moves and stall-triggered TODD** — classified under Priority 5 as **`NOVEL_COMBINATION`** (combining known `RM(n-4, n)` decoding with greedy flat-doubling + simulated annealing; strictly separate from $\mathbb{F}_2$ tensor discovery!).

---

## 2. Priority 0 & Offline Infrastructure Receipts (`$0.00` Spend)

- **Priority 0 Addendum:** [`SPRINT11_PRIORITY0_CORRECTIONS_ADDENDUM.md`](../../comp_sprint11_audit/receipts/SPRINT11_PRIORITY0_CORRECTIONS_ADDENDUM.md) (all 6 corrections appended; historical receipts untouched).
- **Hardware Recorded (`s12_timing.py`):** Windows 11, AMD64 Family 25 Model 97 (16 logical cores), Python 3.12.10; isolated worker subprocess with hard OS kill watchdog + timestamp-gated `submit_best` (tested against an adversarial infinite-loop solver in [`test_s12_offline.py`](../tests/test_s12_offline.py)).
- **Disjoint Benchmark Calibration & Unsaturated Headroom (`s12_dev_replay_fixtures.json`, `0.25s` enforced wall clock, 3-seed median):**
  - `CALIBRATION (N = 6)` certified optima (`2×2×2 → 7`, `2×2×3 → 11`, `2×2×4 → 14`, plus 3 flattening-certified `3..5`-rank tensors): **`6/6` exact optimum hit** by both `KM2023_REF` and `AIH2024_ADAPTIVE`.
  - `DEV (N = 24, 8×8×8..10×10×10)`: `Base = 1800`, `Witness_UB = 785`; **`KM2023_REF = 1509 (+724 headroom, 18.066s wall / 17.953s CPU)`**, **`AIH2024_ADAPTIVE = 1468 (+683 headroom, 18.070s wall / 17.969s CPU)`** (`HardKills = 0`, `MedInit = 95 µs`, `Verify = 0.375s`).

---

## 3. Main Four-Arm $\mathbb{F}_2$ Attribution Results (`K = 16`/Arm, `$20.07` Spend)

**Splits:** `VAL (N = 24, 8×8×8..10×10×10, manifest 93e53bf0...)` used strictly for single-winner selection; untouched `SEALED_TEST (N = 40, held-out 7×9×10, 8×10×11, 9×9×10, 10×10×10, manifest 7e917cd2..., Base = 3076, Witness_UB = 1407)` used strictly for confirmation.  
**Trace Parity:** `FAILURE_GROUNDED` (`16,692` prompt chars, neutral `DEV` traces `tr_346e49ab8cfb106d`, `tr_4056640e735d4ad7`) vs `SHUFFLED_CONTROL` (`16,694` prompt chars, `0.01%` size diff, `tr_shuf_6c5e97f45ed`, `tr_shuf_e4305d22fc4`).  
**Validity & Failures Preserved:** `62/64` valid (`16/16` `API_ONLY`, `16/16` `FAILURE_GROUNDED`, `14/16` `SHUFFLED_CONTROL` [`T11` & `T16` preserved 360s CLI timeouts; `T05` valid after `R_repair = 1`], `16/16` `GUIDED_POSITIVE`). `0` hard kills across all `VAL` and `SEALED_TEST` runs.

### 3.1 Summary Table (Selection on `VAL`, Confirmation on Untouched `SEALED_TEST`)

| Arm (`K = 16`/arm) | Valid | `VAL` Winner (`0.25s`, `N=24`) | **Sealed `0.25s` Prop Median (Valid)** | **Sealed `0.25s` Prop Mean (Penalized)** | **Sealed `0.50s` `VAL`-Winner (`N=40`)** | Winner Wall (`0.50s`) | `gf2_slice` Freq |
|---|---:|---|---:|---:|---:|---:|---:|
| `KM2023_REF` | Ref | `1468` | `2523` *(ref)* | — | `2475` (`+1068` vs UB) | `60.1s` | — |
| `AIH2024_ADAPTIVE` | Ref | `1451` | `2510` *(ref)* | — | `2454` (`+1047` vs UB) | `60.1s` | — |
| **A. `API_ONLY`** | `16/16` | `API_ONLY_T05` (`1391`) | `2483.0` | `2508.1` | `2358` | `54.1s` | `0/16` |
| **B. `FAILURE_GROUNDED`** | `16/16` | `FAILURE_GROUNDED_T12` (`1318`) | `2457.5` | `2472.9` | **`2263`** | `57.6s` | `0/16` |
| **C. `SHUFFLED_CONTROL`** | `14/16` | `SHUFFLED_CONTROL_T15` (`1362`) | `2454.0` | `2558.8` | **`2286`** | `56.5s` | `1/14` |
| **D. `GUIDED_POSITIVE`** | `16/16` | `GUIDED_POSITIVE_T14` (`1231`) | **`2288.0`** | **`2333.5`** | **`2069`** | `54.0s` | **`13/16`** |

### 3.2 Pre-Registered Statistical Tests on Untouched `SEALED_TEST` (`N = 40`)

| Contrast | Proposal-Level Penalized (`K=16`, `0.25s`) | Proposal-Level Valid-Only (`0.25s`) | Task-Level `VAL`-Winners (`0.50s`, `N=40`) | Holm–Bonferroni `p` (Primary 3) | Decision |
|---|---|---|---|---:|---|
| **`H0_1`: `FG` vs `API`** | `Δmed = -25.5`, `p_mw = 0.214`, `p_perm = 0.326` | `Δmed = -25.5`, `p_mw = 0.214` | `Δ = -95.0` (`27W/5T/8L`), `p_two = 6.6e-5` | **`0.000132`** | Winner-only win; **prop-level NS** |
| **`H0_2`: `FG` vs `SHUF`** | `Δmed = -3.0`, `p_mw = 0.418`, `p_perm = 0.130` | **`Δmed = +3.5`, `p_mw = 0.819`** | **`Δ = -23.0` (`19W/6T/15L`), `p_two = 0.159`** | **`0.158988` (NS)** | **FAIL TO REJECT `H0_2` (Placebo)** |
| **`H0_3`: `FG` vs `AIH2024`** | — | — | `Δ = -191.0` (`36W/3T/1L`), `p_two < 1e-6` | **`< 1e-6`** | Beats ref, but **not above `SHUF`** |
| *Positive Control: `GUIDED` vs `API`* | **`Δmed = -195.0`, `p_mw = 0.00056`, `p_perm = 0.0004`** | **`p_mw = 0.00056`** | `Δ = -289.0` (`34W/4T/2L`), `p_two < 1e-6` | *(positive ctrl)* | **Harness sensitivity confirmed** |
| *Positive Control: `GUIDED` vs `FG`* | **`Δmed = -169.5`, `p_mw = 0.00111`, `p_perm = 0.0024`** | **`p_mw = 0.00111`** | `Δ = -194.0` | *(positive ctrl)* | **Guidance dominates traces** |

---

## 4. Autonomous Trace-Grounded Conjecture Loop (`8` Cycles, `$1.72` Spend)

- **Provenance Integrity:** `25` hash-linked SHA-256 nodes in `ProvenanceLedger` (`integrity_ok = True`), grounded strictly in neutral `DEV` trace IDs (`tr_346e49ab8cfb106d`, `tr_4056640e735d4ad7`).
- **Epistemic Distribution (Strict 5-State Taxonomy):** `PROVEN = 0`, `FINITE_DOMAIN_EXHAUSTIVE = 0`, **`EMPIRICALLY_SUPPORTED = 8`** (`400/400` deterministic checks each), `FALSIFIED = 0`, `UNRESOLVED = 0`.
- **Ablations Executed:** `0/8` (all 8 cycles set `candidate_modification_spec = null`, focusing on structural invariants).

| Cycle | Verdict | Checks | Cost | Hypothesis Summary (Trace-Grounded) |
|---|---|---:|---:|---|
| `s12_hyp_01` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.161` | Shared-factor bucket law: reduced `deg_flip == sum_{m,x} C(k_m(x), 2) <= C(R, 2)`. |
| `s12_hyp_02` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.202` | Reduced fixed-point bucket injectivity & flattening-rank lower bound. |
| `s12_hyp_03` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.193` | Flattening-rank / bucket-count sandwich law (`mode_flip_deg >= R - U_m`). |
| `s12_hyp_04` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.264` | Flip-merge locality: reducing flips require sum-factor collisions (`x^x'` or `y^y'`). |
| `s12_hyp_05` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.275` | One-flip bucket-transport law predicting `E[ΔF] <= 0` on high-singleton plateaus. |
| `s12_hyp_06` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.196` | Two-colour-free triangle (Gallai) law of the mode-coloured share graph `G(D)`. |
| `s12_hyp_07` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.213` | Flip-invariant slice-contraction rank averaging lower bound `B_m(T) = 2^(1-n_m) sum_a rank(T x_m a) <= R`. |
| `s12_hyp_08` | `EMPIRICALLY_SUPPORTED` | 400 | `$0.217` | Bucket-slice packing bound: every reduced bucket of size `<= 5` is nonzero; minimum zero-sum bucket has size `6`. |

---

## 5. Parallel Small Experiment — Sprint 8 `g2_flat_kick` Three-Arm Attribution (`K = 12`/Arm, `$8.16` Spend)

*Strictly separate phase-polynomial `{CNOT, T, S, Z}` attribution experiment (`VAL N = 20`, manifest `72d78268...`; `SEALED_TEST N = 40`, manifest `ef50acc9...`; `0` overlap with Sprints 7–9; enforced `0.25s`/circuit hard-kill runner, `0` hard kills; `TODD 2018` baseline `1044` from `Base = 1164`).*

| Arm (`K = 12`/arm) | Valid | Doubling Loop / Voter Emerged | Sealed Prop Median (Valid) | Sealed Prop Median (Penalized) | `VAL`-Selected Winner (`SEALED N=40`) | vs. `TODD 2018` (`1044`) |
|---|---:|---|---:|---:|---|---:|
| **`S8_UNGUIDED`** | `12/12` | `1/12` loop (`1/12` voter) | `1030.5` | `1030.5` | `S8_UNGUIDED_T01` (`1025`) | `-19` (`11W/2L`, `p=0.0498`) |
| **`S8_FAMILY_ONLY`** | `11/12` | **`7/11` loop (`4/11` voter)** | **`990.0`** | **`990.5`** | **`S8_FAMILY_ONLY_T07` (`978`)** | **`-66` (`21W/0L`, `p=1e-6`)** |
| **`S8_EXPLICIT_GUIDED`** | `12/12` | `11/12` loop (`11/12` voter) | `1014.5` | `1014.5` | `S8_EXPLICIT_GUIDED_T01` (`1014`) | `-30` (`15W/1L`, `p=0.00021`) |

- **Confirmatory Statistics on Untouched `SEALED_TEST` (`N = 40`):**
  - `S8_FAMILY_ONLY` vs `S8_UNGUIDED`: **Proposal valid-only `u = 0.0`, `p_mw = 5.5e-5`, `p_perm = 0.0001`** (penalized `p_mw = 0.00059`); **Task winner `-47.0` (`14W/26T/0L`), `p_Holm = 0.000366`**.
  - `S8_FAMILY_ONLY` vs `S8_EXPLICIT_GUIDED`: **Proposal valid-only `p_mw = 6.2e-5`, `p_perm = 0.0001`** (penalized `p_mw = 0.00065`); **Task winner `-36.0` (`12W/28T/0L`), `p_Holm = 0.000976`** (in favor of `S8_FAMILY_ONLY`!).
- **Why `S8_FAMILY_ONLY` Beat `S8_EXPLICIT_GUIDED`:** Removing the prescriptive 2-phase TODD-first recipe freed `S8_FAMILY_ONLY` proposals (`T07 = 978`, `T06 = 979`, `T08 = 980`) to lead directly with fast randomized top-`k` greedy 4/5-flat doubling + neutral/uphill simulated-annealing moves and invoke slow `O(m^2)` TODD only on stalls.

---

## 6. Priority 5 — Literature-Equivalence & 4-Way Novelty Audit

| Surviving Mechanism | Domain / Source | Literature Equivalent Audit (2018–2026) | Priority 5 Classification |
|---|---|---|---|
| `API_ONLY_T05` fast dict/set incremental flip walk | $\mathbb{F}_2$ Tensors | Kauers & Moosbauer (ISSAC 2023) `flips` data structure | `LITERATURE_OR_MODEL_RETRIEVED` |
| `FAILURE_GROUNDED_T12` (`find_reducing` + mode-deg Plus) & `SHUFFLED_CONTROL_T15` (`reduce_scan`) | $\mathbb{F}_2$ Tensors | Standard 1-step greedy reduction lookahead + KM-2023 / AIH-2024 Plus | `LITERATURE_OR_MODEL_RETRIEVED` |
| `GUIDED_POSITIVE_T14` (`slice_factor` + `compress()` GF(2) RREF) | $\mathbb{F}_2$ Tensors | Explicitly supplied in prompt (`GUIDED_HINTS_BLOCK`) | `PROMPT_SUPPLIED` |
| `S8_FAMILY_ONLY_T07` (greedy top-`k` 4/5-flat doubling + neutral/uphill SA + stall-triggered TODD) | `{CNOT, T, S, Z}` Phase-Poly | Uses prompted `RM(n-4, n)` 4-flat family (Amy–Mosca 2019; Heyfron–Campbell 2018) combined with unprompted greedy doubling + SA flat-first scheduling | **`NOVEL_COMBINATION`** *(strictly separate from $\mathbb{F}_2$ tensors)* |

---

## 7. Honest Scientific Bottom Line & What Comes Next

Sprint 12's experimental apparatus worked **exactly as a real scientific instrument should**:
- It **prevented a false discovery claim** in $\mathbb{F}_2$ tensor search by catching the diagnostic-framing placebo via `SHUFFLED_CONTROL` (`H0_2: p_Holm = 0.159` NS; proposal-level `p_mw = 0.819` NS).
- It **positively confirmed harness sensitivity** via `GUIDED_POSITIVE` (`-385` vs `AIH2024_ADAPTIVE`, `p_mw = 0.00056`).
- It **revealed a genuine domain contrast** in the separate Sprint 8 attribution study: when given an exact algebraic move family (`RM(n-4, n)` 4-flats) *without* prescriptive search recipes, the model autonomously synthesized an effective greedy doubling + simulated-annealing flat-first solver that beat both unguided (`p_Holm = 0.00037`) and over-prescribed guided controls (`p_Holm = 0.00098`).
- **Remaining gap to the North Star:** In $\mathbb{F}_2$ tensor search, static summary traces (`s12_failure_trace_v1`) were not rich enough for the model to discover an algebraic compression operator like GF(2) slice factorization (`0/16` in `FAILURE_GROUNDED`), and the conjecture loop (`s12_hyp_08` actually *did* derive the bucket-slice rank view!) did not yet automatically compile its verified structural insights into solver modifications and Z3 proofs. Bridging **Cycle-8-style verified structural conjectures → mandatory candidate solver ablation + formal proof certificate** is the concrete next scientific frontier.
