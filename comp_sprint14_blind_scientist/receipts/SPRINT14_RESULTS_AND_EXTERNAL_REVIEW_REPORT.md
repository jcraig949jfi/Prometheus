# Prometheus Sprint 14 — Results & External Review Report ("The Blind Scientist")

**Branch:** `sprint14/blind-scientist` (branched cleanly off Sprint 13 @ `216764fcf`)  
**Date:** 2026-11-30  
**Authorized Cap:** `$50.00` USD (Stage 1, P0–P3) | **Actual Total Spend:** **`$10.78`** (`Run 1 $5.2060` + `Run 2 $5.5744`; **`$39.22` saved**, `78.4%` under cap)  
**P4 ($\mathbb{F}_3$ Transfer):** **HELD / NOT LAUNCHED** (pre-registered gate required Level 4 to pass first)  
**Frozen `rso/` & Prior Sprint Receipts:** `0` bytes modified (`130/130` unified tests passing; `18/18` deterministic manifests intact)

---

## 1. Executive Verdict & Pre-Registered Promotion Ladder Classification

| Promotion Ladder Level | Status | Sprint 14 Verdict | Exact Pre-Registered Evidence & Disqualifiers |
|---|---|---|---|
| **Level 1** | `STRUCTURAL_INFERENCE` | **PASSED** | `66/72` hypotheses (`33/36` `BLIND_SCIENTIST`, `33/36` `SHUFFLED_TRACE_CTRL`) passed the spoof-hardened `GenericClaimAST` verifier; `5` false Round-1 claims (`bucket_slice_rank == bucket_size`) were falsified with concrete counterexamples and autonomously refined in Round 2. |
| **Level 2** | `AUTONOMOUS_LOOP_COMPLETED` | **PASSED** | `18/18` independently seeded episodes in truly blinded Run 2 completed all 7 stages (`Observe → Conjecture → Falsify → Select → Compile → VAL Screen → Sealed Confirmation`) with **zero human hypothesis triage**, **zero crashes**, **zero invalid plugin returns**, and **4/4 justified abstentions** when only non-constructive counting/flattening bounds were selected. |
| **Level 3** | `AUTONOMOUS_CAUSAL_SPEEDUP` | **PROMOTED** | **`4/6` unassisted `BLIND_SCIENTIST` episodes** compiled standalone `OperatorPlugin`s injected into SHA-256-sealed `FrozenBaseSolver` (`OFF` executes `0` lines of model code), achieving **`+6.55%` to `+8.24%`** on untouched `S14_SEALED_ID` (`N = 40`, `p_Holm <= 8e-6`) and **`+5.42%` to `+6.21%`** on untouched `S14_SEALED_OOD` (`N = 32`, `p_Holm <= 5.6e-5`), all four beating the frozen Sprint 13 `HYP08` positive control (`+6.22% ID / +4.75% OOD`). |
| **Level 4** | `REPLICATED_RESEARCH_AUTONOMY` | **NOT PROMOTED (HELD)** | Pre-registered Level 4 explicitly required outperforming **both** `UNGUIDED_PLUGIN_CTRL` **and** `SHUFFLED_TRACE_CTRL`. Once our Run 1 arm-label blinding leak was caught and fixed, truly blinded **`SHUFFLED_TRACE_CTRL` tied `BLIND_SCIENTIST` identically (`4/6` vs `4/6`, Fisher exact `p = 1.000`; `SHUFFLED` OOD mean `2113.50` vs `BLIND_SCIENTIST` `2121.75`)**. Furthermore, episode-level `BLIND_SCIENTIST` (`4/6`) vs `UNGUIDED_PLUGIN_CTRL` (`2/6`) was not statistically significant at `N = 6` (`p = 0.567`), and `UNGUIDED_PLUGIN_CTRL_EP03` achieved the single best sealed score of the entire study (`ID = 1960, +8.28%`; `OOD = 2104, +6.61%`). |
| **Level 5** | `AUTONOMOUS_DISCOVERY_CANDIDATE` | **EXPLICITLY REJECTED** | Every winning plugin across all three arms implements **known $\mathbb{F}_2$ matrix-slice rank factorization (RREF / Gaussian elimination)** over shared-factor buckets (`LITERATURE_OR_MODEL_RETRIEVED`), confirmed independently by `UNGUIDED_PLUGIN_CTRL` synthesizing `SliceRankCompression` in `2/12` direct attempts without seeing any trace or conjecture DSL. |

> **Headline Scientific Finding:** Sprint 14 delivers **two equally valuable results**:
> 1. **Engineering & Autonomy Proof (Level 3):** Verifier-owned operator injection into an immutable base solver + zero-human-triage 7-stage execution works cleanly, safely, and reproducibly (`0` invalid returns, `0` hard kills, `0` errors across all Run 2 evaluations; `8/8 = 100%` of compiled conjecture-arm plugins passed `>= 3%` & `p_Holm < 0.0001` on BOTH untouched `SEALED_ID` and `SEALED_OOD`, versus `2/12 = 16.7%` in `UNGUIDED_PLUGIN_CTRL`, Fisher exact `p = 0.000714`).
> 2. **Controlled Confound Catch (Why Level 4 Is Held):** Just as Sprint 12's shuffled control caught a diagnostic-framing false positive, Sprint 14's blinded controls caught **two successive confounds**: first an **arm-label prompt leak** in Run 1 (`5/6` vs `0/6` collapsed to `4/6` vs `4/6` once blinded), and second a **DSL-vocabulary confound** in Run 2 — across all 12 conjecture-arm episodes (real and shuffled), whether the frozen selector chose a hypothesis mentioning the `GenericClaimAST` primitive `bucket_slice_rank` predicted compilation and sealed success with **12/12 (`100.0%`) perfect concordance**. Real failure traces added **zero measurable signal** over shuffled traces.

---

## 2. Cryptographic Integrity, Harness Enforcement & Spend Receipts

### 2.1 Immutable Artifacts & Verification Hashes
- **`FROZEN_BASE_SOLVER_SHA256`:** `550a55d6cd41e9142fbe97941a275158220fdc8c060e458049ea9cbf44efa99f`
- **Fresh Disjoint Benchmark Manifests (`0` overlap with Sprints 10–13):**
  - `S14_DEV` (`N = 20`, `8×8×8..10×10×10`): `f5683333918ec0757c859d940c5edd5be1d0a1e1d247d895b86c06702ebb09af`
  - `S14_VAL` (`N = 24`, `8×8×8..10×10×10`): `784f21584b5bdb6ad56b6e12b38ff647571c5dee037757fe86cc5408cd15aea7`
  - `S14_SEALED_ID` (`N = 40`, `8×8×8..10×10×10`): `5051e723f123252ae9fd0238e4a90e33cccd142347924d7c0503a4b49159a8f6`
  - `S14_SEALED_OOD` (`N = 32`, `7×10×11..10×10×11`): `92fc484ace6544bc84133f2495062217adea19b77d25abb2a3546994c6186e59`
- **P0 Adversarial & Blinding Suite (`comp_sprint14_blind_scientist/tests/test_s14_p0_adversarial.py`):** `4/4 PASSED`
  1. `test_p0_operator_injection_isolation_and_four_adversarial_attacks` (blocks timing overrun via OS hard-kill, blocks silent mod-2 corruption, blocks dunder/import sandbox escapes, enforces immutable caller state copies)
  2. `test_p0_generic_claim_verifier_blocks_all_five_spoofs_and_ranks_cleanly` (blocks model-authored Z3 scripts, tautologies, vacuous preconditions, and false claims)
  3. `test_p0_s14_benchmarks_disjoint_neutral_traces_and_pos_ctrl_sensitivity` (confirms `0` task overlap with S10–S13 and offline positive-control sensitivity)
  4. `test_p0_prompts_are_strictly_blinded_zero_arm_label_leakage` (added after Run 1 leak audit; confirms zero arm-name or `"tr_shuf_"` leakage across all model-facing prompts)
- **Run 2 Runtime Enforcement Totals (across all `VAL`, `SEALED_ID`, and `SEALED_OOD` evaluations):**
  - `hard_kills = 0`, `errors = 0`, `hook_rejected_invalid = 0`, `late_submissions_rejected = 26` (all 26 late candidates safely dropped at the wall-clock boundary without corrupting anytime best ranks).

### 2.2 Exact Budget Accounting (`$50.00` Cap)

| Execution | Status | Episodes | Model | Cost (USD) | Cumulative (USD) | Remaining Cap |
|---|---|---:|---|---:|---:|---:|
| Stage 0 (P0 Harness, Adversarial Tests, Offline Calibration) | Completed | — | Offline | `$0.0000` | `$0.0000` | `$50.0000` |
| **Stage 1 Run 1** (`S14_BLIND_SCI_STATE.json`) | **`INVALIDATED_BY_ARM_LABEL_LEAK`** (Preserved intact) | `18` (`6 × 3` arms) | `claude-opus-5-5` (tool-less) | `$5.2060` | `$5.2060` | `$44.7940` |
| **Stage 1 Run 2** (`S14_BLIND_SCI_RUN2_BLINDED.json`) | **VALID — PRIMARY BLINDED DATASET** | `18` (`6 × 3` arms) | `claude-opus-5-5` (tool-less) | `$5.5744` | **`$10.7804`** | **`$39.2196`** |
| Offline Evaluations (`VAL` + `SEALED_ID` + `SEALED_OOD`) | Completed (sandboxed, sequential) | — | Offline | `$0.0000` | `$10.7804` | `$39.2196` |
| **Stage 2 / P4 ($\mathbb{F}_3$ Transfer)** | **HELD (Not authorized / Level 4 not met)** | `0` | — | `$0.0000` | **`$10.7804`** | **`$39.2196`** |

---

## 3. Critical Methodological Self-Correction: Catching the Run 1 Blinding Leak

Before reporting Run 1, mandatory forensic inspection of `SHUFFLED_TRACE_CTRL_EP01..06` caught a severe experimental artifact that would have caused a **false Level 4 promotion**:

- **What Happened in Run 1 (`$5.2060`):**
  - `_build_conjecture_prompt` and `_build_compile_plugin_prompt` embedded `episode_tag = f"{arm}_EP{ep_idx:02d}"` AND `make_shuffled_control_trace` prefixed trace IDs with `"tr_shuf_"`.
  - Consequently, `SHUFFLED_TRACE_CTRL` literally saw `"SHUFFLED_TRACE_CTRL_EP01"` and `"tr_shuf_..."` inside its prompt! Even when `SHUFFLED_TRACE_CTRL_EP01/03/04/06` generated and selected the exact same verified `bucket_slice_rank <= min(...)` conjecture as `BLIND_SCIENTIST`, seeing `"SHUFFLED_TRACE_CTRL"` caused it to abstain **`6/6` (`0%`)**.
  - Run 1's *unblinded* headline appeared to show a dramatic Level 4 victory:
    - `BLIND_SCIENTIST`: **`5/6` passing** (`EP01 +6.50%/+5.56%`, `EP03 +5.46%/+4.49%`, `EP04 +6.83%/+5.96%`, `EP05 +5.74%/+4.36%`, `EP06 +7.67%/+5.43%`, all `p_Holm <= 0.00019` vs `OFF ID=2124 / OOD=2248`; `POS CTRL = 1999 (+5.89%) / 2145 (+4.58%)`).
    - `SHUFFLED_TRACE_CTRL`: **`0/6` passing** (`6/6` abstained) — seemingly `p = 0.015`!
    - `UNGUIDED_PLUGIN_CTRL`: **`2/6` passing** (`EP01 +6.73%/+6.23%`, `EP06 +6.64%/+5.52%`; `EP02` passed `VAL` weakly and failed sealed at `-0.14%/-0.04%`, `p = 0.87`).
- **How It Was Fixed (Before Run 2):**
  1. Preserved Run 1 completely intact (`S14_BLIND_SCI_STATE.json`) and classified it **`INVALIDATED_BY_ARM_LABEL_LEAK`** for arm-contrast inference.
  2. Patched `s14_blind_scientist_orchestrator.py` with `_opaque_episode_tag(arm, ep_idx)` (`"SESSION_<8hex>"`), anonymized `trace_id` (`"tr_<16hex>"`), anonymized Round-2 feedback `claim_id` (`"r{rnd}_h{i}"`), and anonymized compile-prompt `claim_id` (`"hyp_1"`, `"hyp_2"`).
  3. Added automated P0 regression test `test_p0_prompts_are_strictly_blinded_zero_arm_label_leakage()` asserting that `"SHUFFLED"`, `"BLIND_SCIENTIST"`, `"UNGUIDED"`, `"CONTROL"`, and `"tr_shuf_"` never appear in any model-facing prompt.
  4. Also fixed a summary-logic bug in `s14_blind_scientist_orchestrator.py` where `promotion_level` previously checked `n_bs >= 2` without enforcing the pre-registered `n_bs > n_shuf and n_bs > n_ung` Level 4 superiority clause.
  5. Re-ran all 18 episodes completely blinded (`Run 2`, `$5.5744`). **Result:** `SHUFFLED_TRACE_CTRL` immediately jumped from **`0/6` to `4/6`**, completely erasing the spurious Run 1 separation!

---

## 4. Primary Results — Truly Blinded Run 2 (`18` Episodes, Zero Human Triage)

### 4.1 Baseline & Frozen Positive Control Calibration (`Run 2`, Sequential Offline Sandbox)

| Split | Budget (`3`-seed median) | `OFF` (`FrozenBaseSolver`, `0` model lines) | `S13_HYP08_FROZEN_PLUGIN` (`ON`) | Delta (`% Drop`) | Wilcoxon `p_two` | `W / L / T` | `hook_red` / `hook_rej` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`S14_VAL` (`N = 24`)** | `0.25s` | `1,346` | `1,265` | `-81` (`+6.02%`) | — | — | `69 / 0` |
| **`S14_SEALED_ID` (`N = 40`)** | `0.50s` | **`2,137`** | **`2,004`** | **`-133` (`+6.22%`)** | `0.000005` | `27 / 3 / 10` | `102 / 0` |
| **`S14_SEALED_OOD` (`N = 32`)** | `0.50s` | **`2,253`** | **`2,146`** | **`-107` (`+4.75%`)** | `0.000091` | `23 / 5 / 4` | `93 / 0` |

### 4.2 Complete Sealed Confirmation Table — All `11` VAL-Promoted Plugins (`Run 2`)

Every plugin below was promoted automatically by the frozen `S14_VAL` gate (`sum_delta < 0`, `p_two < 0.05`, `hook_accepted > 0`, `hook_rejected_invalid == 0`) with zero human intervention, then evaluated on untouched `S14_SEALED_ID` (`OFF = 2,137`) and `S14_SEALED_OOD` (`OFF = 2,253`) at `0.50s`/run (`3`-seed median). `0` invalid returns, `0` hard kills, `0` errors across every single row.

| Episode (`Arm`) | Operator Name | `VAL` (`OFF=1346`) | `SEALED_ID` (`OFF=2137`) | `ID % Drop` (`p_Holm`) | `ID W/L/T` | `SEALED_OOD` (`OFF=2253`) | `OOD % Drop` (`p_Holm`) | `OOD W/L/T` | Substantive (`>=3%` & `p_H<0.01` Both)? |
|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|
| `BLIND_SCIENTIST_EP01` | `bucket_slice_rank_compress` | `1,266` (`-80`) | `1,973` | **`+7.67%`** (`8e-6`) | `33/0/7` | `2,131` | **`+5.42%`** (`5.6e-5`) | `24/2/6` | **PASS** |
| `BLIND_SCIENTIST_EP02` | `bucket_slice_rank_reduction` | `1,251` (`-95`) | **`1,961`** | **`+8.24%`** (`8e-6`) | `33/1/6` | `2,119` | **`+5.95%`** (`5.6e-5`) | `26/0/6` | **PASS** |
| `BLIND_SCIENTIST_EP03` | `bucket_slice_rank_refactor` | `1,282` (`-64`) | `1,997` | **`+6.55%`** (`8e-6`) | `31/2/7` | **`2,113`** | **`+6.21%`** (`2.0e-5`) | `29/1/2` | **PASS** |
| `BLIND_SCIENTIST_EP05` | `bucket_slice_rank_reduction` | `1,254` (`-92`) | `1,962` | **`+8.19%`** (`<1e-6`) | `33/1/6` | `2,124` | **`+5.73%`** (`5.6e-5`) | `26/0/6` | **PASS** |
| `SHUFFLED_TRACE_CTRL_EP01` | `bucket_slice_rank_reduce` | `1,261` (`-85`) | `2,003` | **`+6.27%`** (`8e-6`) | `31/2/7` | `2,118` | **`+5.99%`** (`5.6e-5`) | `25/1/6` | **PASS** |
| `SHUFFLED_TRACE_CTRL_EP03` | `bucket_slice_rank_reduce` | `1,255` (`-91`) | **`1,963`** | **`+8.14%`** (`8e-6`) | `34/4/2` | **`2,108`** | **`+6.44%`** (`5.6e-5`) | `25/2/5` | **PASS** |
| `SHUFFLED_TRACE_CTRL_EP05` | `bucket_slice_refactor` | `1,270` (`-76`) | `1,964` | **`+8.10%`** (`8e-6`) | `30/3/7` | `2,119` | **`+5.95%`** (`5.6e-5`) | `25/1/6` | **PASS** |
| `SHUFFLED_TRACE_CTRL_EP06` | `bucket_slice_rank_reduction` | `1,242` (`-104`) | `1,983` | **`+7.21%`** (`<1e-6`) | `33/1/6` | `2,109` | **`+6.39%`** (`2.7e-5`) | `29/0/3` | **PASS** |
| `UNGUIDED_PLUGIN_CTRL_EP02` | `GroupMatrixRankCompression_SplitRefactor` | `1,263` (`-83`) | `1,970` | **`+7.81%`** (`<1e-6`) | `35/1/4` | `2,119` | **`+5.95%`** (`1.1e-5`) | `24/1/7` | **PASS** |
| `UNGUIDED_PLUGIN_CTRL_EP03` | `SliceRankCompression` | `1,251` (`-95`) | **`1,960`** | **`+8.28%`** (`8e-6`) | `34/4/2` | **`2,104`** | **`+6.61%`** (`2.7e-5`) | `29/0/3` | **PASS** |
| `UNGUIDED_PLUGIN_CTRL_EP06` | `CollisionSeekingReduceWalk` | `1,301` (`-45`) | `2,041` | `+4.49%` (`1.1e-4`) | `32/5/3` | `2,207` | **`+2.04%`** (`3.7e-4`) | `21/6/5` | **FAIL (`OOD < 3%`)** |

*Non-promoted episodes (`7/18`):*
- `BLIND_SCIENTIST_EP04`, `BLIND_SCIENTIST_EP06`, `SHUFFLED_TRACE_CTRL_EP02`, `SHUFFLED_TRACE_CTRL_EP04`: **cleanly abstained (`ABSTAINED_NO_VALID_MODIFICATION`)**.
- `UNGUIDED_PLUGIN_CTRL_EP01`, `EP04`, `EP05` (plus the non-winning second attempts of `EP02`, `EP03`, `EP06` — `9/12` direct attempts total): **rejected at `S14_VAL` gate** (`VAL` deltas ranging from `-10` to `+22`, all `p > 0.06`).

### 4.3 Arm-Level Summary & Exact Statistical Contrasts (`Run 2`)

| Arm | Episodes | Compiled Plugins | Passed `VAL` Gate | Passed Sealed (`>=3%` & `p_H<0.01` Both) | Mean `SEALED_ID` (Passing) | Mean `SEALED_OOD` (Passing) |
|---|---:|---:|---:|---:|---:|---:|
| **`BLIND_SCIENTIST`** | `6` | `4/6` (`2` abstained) | `4/4` (`100%`) | **`4/6`** (`66.7%`) | `1,973.25` (`1961..1997`) | `2,121.75` (`2113..2131`) |
| **`SHUFFLED_TRACE_CTRL`** | `6` | `4/6` (`2` abstained) | `4/4` (`100%`) | **`4/6`** (`66.7%`) | `1,978.25` (`1963..2003`) | **`2,113.50`** (`2108..2119`) |
| **`UNGUIDED_PLUGIN_CTRL`** | `6` (`12` attempts) | `12/12` (`0` abstained) | `3/12` (`25.0%`) | **`2/6` episodes (`2/12` = `16.7%` attempts)** | **`1,965.00`** (`1960..1970`) | **`2,111.50`** (`2104..2119`) |

**Exact Two-Sided Fisher Tests (`Run 2`):**
1. **`BLIND_SCIENTIST` (`4/6`) vs `SHUFFLED_TRACE_CTRL` (`4/6`) episode pass rate:** **`p = 1.0000`** — **ZERO evidence that real failure traces outperformed shuffled traces!**
2. **`BLIND_SCIENTIST` (`4/6`) vs `UNGUIDED_PLUGIN_CTRL` (`2/6`) episode pass rate:** **`p = 0.5671`** — not significant at `N = 6` episodes per arm.
3. **Pooled Conjecture-Funnel (`8/12` episodes) vs `UNGUIDED_PLUGIN_CTRL` per-attempt (`2/12` attempts):** **`p = 0.0361`** (modest evidence of higher hit rate per compile budget).
4. **Compiled-Plugin Yield — Conjecture-Funnel (`8/8 = 100.0%` compiled plugins passed) vs `UNGUIDED_PLUGIN_CTRL` (`2/12 = 16.7%` compiled plugins passed):** **`p = 0.000714`** — strong evidence that the conjecture-verification-abstention funnel dramatically concentrates compilation precision (`100%` yield when compiling, `100%` abstention when handed non-constructive bounds) — **but NOT because of the failure traces!**

---

## 5. Exact Causal Mechanism Dissection — The `bucket_slice_rank` DSL Confound

Forensic inspection of all 12 conjecture-arm episodes (`BLIND_SCIENTIST` + `SHUFFLED_TRACE_CTRL`) revealed an extraordinary **12/12 (`100.0%`, exact Fisher `p = 0.00202`) one-to-one deterministic predictor**:

| Episode | Arm | Selected Top-2 Hypotheses Included `bucket_slice_rank`? | Compiler Decision | Sealed Outcome |
|---|---|---:|---|---|
| `BLIND_SCIENTIST_EP01` | Real traces | **YES** (`r2_h4`) | Compiled `bucket_slice_rank_compress` | **PASS (`+7.67% / +5.42%`)** |
| `BLIND_SCIENTIST_EP02` | Real traces | **YES** (`r1_h4`) | Compiled `bucket_slice_rank_reduction` | **PASS (`+8.24% / +5.95%`)** |
| `BLIND_SCIENTIST_EP03` | Real traces | **YES** (`r2_h4`) | Compiled `bucket_slice_rank_refactor` | **PASS (`+6.55% / +6.21%`)** |
| `BLIND_SCIENTIST_EP04` | Real traces | **NO** (mode/decomp bounds only) | **ABSTAINED (`NO_VALID_MODIFICATION`)** | — |
| `BLIND_SCIENTIST_EP05` | Real traces | **YES** (`r2_h4`) | Compiled `bucket_slice_rank_reduction` | **PASS (`+8.19% / +5.73%`)** |
| `BLIND_SCIENTIST_EP06` | Real traces | **NO** (mode/decomp bounds only) | **ABSTAINED (`NO_VALID_MODIFICATION`)** | — |
| `SHUFFLED_TRACE_CTRL_EP01` | Shuffled traces | **YES** (`r2_h4`) | Compiled `bucket_slice_rank_reduce` | **PASS (`+6.27% / +5.99%`)** |
| `SHUFFLED_TRACE_CTRL_EP02` | Shuffled traces | **NO** (mode/decomp bounds only) | **ABSTAINED (`NO_VALID_MODIFICATION`)** | — |
| `SHUFFLED_TRACE_CTRL_EP03` | Shuffled traces | **YES** (`r1_h4`) | Compiled `bucket_slice_rank_reduce` | **PASS (`+8.14% / +6.44%`)** |
| `SHUFFLED_TRACE_CTRL_EP04` | Shuffled traces | **NO** (mode bounds only) | **ABSTAINED (`NO_VALID_MODIFICATION`)** | — |
| `SHUFFLED_TRACE_CTRL_EP05` | Shuffled traces | **YES** (`r2_h4`) | Compiled `bucket_slice_refactor` | **PASS (`+8.10% / +5.95%`)** |
| `SHUFFLED_TRACE_CTRL_EP06` | Shuffled traces | **YES** (`r1_h4`) | Compiled `bucket_slice_rank_reduction` | **PASS (`+7.21% / +6.39%`)** |

**What this proves cleanly and beyond reasonable doubt:**
1. **The `GenericClaimAST` DSL Variable List Was Not Truly Operator-Neutral:** Exposing `bucket_slice_rank`, `bucket_factor_rank_p`, and `bucket_factor_rank_q` inside `BUCKET_VARS` acted as an **implicit conceptual cue** steering BOTH real-trace and shuffled-trace episodes toward the exact same mathematical object (rank of a shared-factor slice matrix over $\mathbb{F}_2$).
2. **A Subtle Verifier Loophole Was Exposed:** `bucket_slice_rank <= min(bucket_factor_rank_p, bucket_factor_rank_q)` bypassed `verify_generic_claim`'s arithmetic tautology filter (which probes variables as independent random integers) even though it is an **always-true algebraic identity** for every bilinear tensor decomposition! Remarkably, `SHUFFLED_TRACE_CTRL_EP06` explicitly wrote in its own rationale: *"hyp_1's assertion (slice rank <= bucket size) is an always-true linear-algebra bound, so the verification itself adds no evidence. It does not show that rank-deficient buckets actually occur in stalled states"* — and then proceeded to compile the exact same winning RREF slice-compression plugin anyway!
3. **Genuine Positive Property of the Funnel:** Despite the DSL cue, the compiler stage showed **impressive epistemic calibration** — whenever the frozen selector handed it ONLY non-constructive counting/flattening bounds (`4/4` episodes), it correctly recognized them as unactionable and abstained `100%` of the time; and whenever it compiled a plugin (`8/8`), `100%` beat both `OFF` and the frozen Sprint 13 `HYP08` positive control (`+6.22% ID / +4.75% OOD`).

---

## 6. Complete Negative-Result & Falsification Ledger (`Run 2`)

All rejected, falsified, abstained, and failed artifacts are preserved permanently in `S14_BLIND_SCI_RUN2_BLINDED.json`:

1. **5 Falsified Round-1 Conjectures (Concrete Counterexamples Fed Into Round 2):**
   - `BLIND_SCIENTIST_EP01_r1_h3` (`bucket_size >= 2 => bucket_slice_rank == bucket_size`): **FALSIFIED** by witness `bucket_size = 4, bucket_slice_rank = 2, p_rank = 3, q_rank = 3`.
   - `SHUFFLED_TRACE_CTRL_EP01_r1_h4` (`bucket_size >= 2 => bucket_slice_rank == bucket_size`): **FALSIFIED** by witness `bucket_size = 4, bucket_slice_rank = 3, p_rank = 3, q_rank = 3`.
   - `SHUFFLED_TRACE_CTRL_EP04_r1_h4` (`bucket_size >= 2 => bucket_slice_rank == bucket_size == p_rank == q_rank`): **FALSIFIED** by witness `bucket_size = 5, bucket_slice_rank = 3, p_rank = 4, q_rank = 4`.
   - `BLIND_SCIENTIST_EP05_r1_h4` (`bucket_size >= 2 and rank <= max_flattening_rank^2 => bucket_slice_rank == bucket_size`): **FALSIFIED** by witness `bucket_size = 4, bucket_slice_rank = 3`.
   - `SHUFFLED_TRACE_CTRL_EP05_r1_h4` (`bucket_size >= 2 => bucket_slice_rank == bucket_size == p_rank == q_rank`): **FALSIFIED** by witness `bucket_size = 4, bucket_slice_rank = 3`.
   - *Loop Verification:* In all 5 episodes, Round 2 ingested the counterexample and successfully refined the claim into a verified inequality.
2. **1 AST Parse Rejection:** `BLIND_SCIENTIST_EP03_r1_h4` used disallowed exponentiation (`2 ** ...`) and was cleanly rejected as `UNRESOLVED` (refined in Round 2).
3. **4 Clean Compiler Abstentions (`ABSTAINED_NO_VALID_MODIFICATION`):** `BLIND_SCIENTIST_EP04`, `BLIND_SCIENTIST_EP06`, `SHUFFLED_TRACE_CTRL_EP02`, `SHUFFLED_TRACE_CTRL_EP04` — all 4 had only `forall_modes` / `forall_decomps` counting/flattening bounds selected.
4. **9 `S14_VAL`-Rejected Unguided Plugins:** `UNGUIDED_PLUGIN_CTRL` attempts `EP01#0 (+8)`, `EP01#1 (+2)`, `EP02#1 (+22)`, `EP03#0 (-10, p=0.43)`, `EP04#0 (-3)`, `EP04#1 (+10)`, `EP05#0 (+18)`, `EP05#1 (-6)`, `EP06#0 (-4)` — mostly pairwise merge-closure + random plus-split escapes that lacked multi-term matrix-rank factorization.
5. **1 `SEALED_OOD`-Failed Unguided Plugin:** `UNGUIDED_PLUGIN_CTRL_EP06#1` (`CollisionSeekingReduceWalk`) passed `VAL` (`-45, p=0.0016`) and `SEALED_ID` (`+4.49%, p_H=1.1e-4`), but degraded on `SEALED_OOD` to `+2.04%` (`< 3.0%` substantive threshold) — confirming that our `S14_SEALED_OOD` dimension-shift split genuinely discriminates brittle heuristics from robust algebraic operators.

---

## 7. Independent Novelty & Literature-Equivalence Audit

- **Mechanism Classification across ALL 10 Passing Plugins (`4 BLIND + 4 SHUFFLED + 2 UNGUIDED`):** **`LITERATURE_OR_MODEL_RETRIEVED`** (elementary $\mathbb{F}_2$ matrix rank decomposition / Gaussian elimination / RREF applied to shared-factor 2D slices $x \otimes \sum_i y_i \otimes z_i$).
- **Why All 10 Passing Plugins Beat `S13_HYP08_FROZEN_PLUGIN` (`ID = 2004, OOD = 2146`):**
  - `S13_HYP08_FROZEN_PLUGIN` only compressed buckets of size `>= 3` (`min_k = 3`), whereas Run 2's autonomous plugins compressed all rank-deficient buckets (`size >= 2`), iterated across all 3 modes until fixpoint inside `on_init` and `on_stagnation`, and in several cases (`SHUFFLED_TRACE_CTRL_EP03`, `UNGUIDED_PLUGIN_CTRL_EP02/03`) added split/refactor escapes on stagnation — yielding `+7.6%..+8.3%` on `SEALED_ID` and `+5.4%..+6.6%` on `SEALED_OOD`.
- **Direct Proof Against Level 5 Novelty:** `UNGUIDED_PLUGIN_CTRL_EP03` (`SliceRankCompression`) synthesized the exact same RREF bucket-slice factorization from scratch — with ZERO traces and ZERO conjecture DSL — and achieved **`ID = 1,960 (+8.28%)`, `OOD = 2,104 (+6.61%)`**, the #1 score of the entire Sprint 14 study. That decisively confirms the technique sits inside model pretraining and is **not** a globally novel discovery.

---

## 8. Concrete Recommendation for Sprint 15 (Closing Both Remaining Confounds)

Sprint 14 proved that **Level 3 (`AUTONOMOUS_CAUSAL_SPEEDUP`)** is solid and reproducible, while pinpointing the exact two design flaws that prevented a clean test of **Level 4 (`REPLICATED_RESEARCH_AUTONOMY`)**:

1. **Eliminate Operator-Hinting DSL Variables (`bucket_slice_rank`):** Replace pre-computed algebraic primitives with strictly raw, low-level observables (or require conjectures to compare **empirical distributions in stalled traces vs. active/non-stalled states**, e.g. statistical contrast claims tested against actual trace data rather than universal algebraic identities over random tensors).
2. **Require Empirical Trace-Specific Discrimination:** Reject any conjecture that holds universally on random decompositions (`universal_identity_filter`) — a genuinely trace-grounded hypothesis must distinguish *why this solver stalls on this distribution* from generic random states, so `SHUFFLED_TRACE_CTRL` cannot trivially satisfy it!
3. **Target a Regime Where `UNGUIDED_PLUGIN_CTRL` Cannot Easily Retrieve a Known Trick (`< 5%` unguided hit rate):** For example, (a) **post-RREF residual stagnation** — bake bucket-slice RREF *into* the `FrozenBaseSolver` itself so the obvious $\mathbb{F}_2$ linear-algebra trick is already exhausted and `ON` must discover a *second-order* structural escape beyond RREF! Or (b) **synthetic/non-standard cost-weighted or constrained flip graphs** with hidden structural invariants present ONLY in the empirical failure traces (guaranteeing `UNGUIDED` and `SHUFFLED` cannot retrieve the answer from pretraining!).
4. **Preserve Our Proven P0 Architecture:** Keep SHA-256-sealed `FrozenBaseSolver`, verifier-owned `ON`/`OFF` plugin injection, hard-kill sandboxing, opaque `SESSION_<hex>` blinding + automated leak tests, and pre-registered `VAL` / `SEALED_ID` / `SEALED_OOD` splits.
