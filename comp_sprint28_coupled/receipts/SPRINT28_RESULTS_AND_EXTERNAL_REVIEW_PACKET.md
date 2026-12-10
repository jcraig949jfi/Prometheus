# Project Prometheus — Sprint 28 Results & External Review Packet
## Coupled Cognitive Learning, Sustained Discovery Economics & Verified Synergy

**Branch:** `sprint28/coupled-cognition`
**Parent Commit:** `sprint27/natural-discovery @ 6a20688fd0a011f73c0968959a36ae47b0a12b83`
**Paid LLM Spend:** `$0.0000` (runtime LLM inference & adjudication strictly prohibited; `0` AST violations)
**Execution:** Single-worker deterministic CPU, independent exact raw-CNF verification, `204.901s` (`3.42 min`) total offline wall time (limit `60 min`)
**Frozen Codebase Integrity:** `0` bytes modified in `rso/` or `comp_sprint16..27`
**Falsification Suite (`F1–F18`):** `18/18` PASSED (`S28_FALSIFICATION_RECEIPT.json`)
**Final EKG:** `receipts/S28_FINAL_EKG.json` (`13` artifacts, `0` integrity errors, SHA-256 `bb35d991c44141c449b1282eff2812d90171ada43fba799dbb06501f1ede99cc`)
**Untouched Confirmation Reserves Preserved:** `31` (`27` historical S18–S27 + `4` untouched fresh S28 splits: `S28_P1_META_CONFIRM`, `S28_P1_FAMILY_HOLDOUT_CONFIRM`, `S28_P3_COUPLED_CONFIRM`, `S28_P3_PROBES_CONFIRM`)

> **Authentication vs. Scientific Truth:** Cryptographic SHA-256 receipt authentication certifies tamper-evident deterministic provenance only. Each work package's scientific claim status below is adjudicated independently against preregistered gates, exact target-semantic verification, and matched conventional baselines. Recursive self-improvement, general intelligence, and useful cross-domain transfer are **NOT** claimed.

---

## 1. Executive Scientific Scorecard

| Work Package | Hypothesis | DEV Verdict | Gated One-Shot Confirmation | Final Scoped Verdict | Primary Numerical Headline (`K = 16` Independent Lineages) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **P0** | Custody & 11-Item Audit | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | N/A | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | Exact S27 P4 DEV reproduction (`MPA_fa_ops = 2.398x`); `73.9%` wall time in raw verify + candidate enum. |
| **P1** | `S28-CC-02` Matched Metacognition Attribution | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | **NOT OPENED** (2 splits UNTOUCHED) | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | Matched-warmup `03_SIMPLE_FEATURE_RULE` (`78,395` FA_ops, `99.0%` exact) & `06_FROZEN_PRETRAINED` (`82,831`, `100%`) beat online `08_RIDGE` (`149,245`, `92.2%`) by `+80%–90%` (`p_Holm <= 0.0016`). On unseen family holdout `01_FROZEN_DEFAULT` wins. |
| **P2** | `S28-CC-01` Sustained 256-Task Natural Learning | `VERIFIED_SUSTAINED_NATURAL_LEARNING` | **CONFIRMED** (`S28_P2_SUSTAINED_CONFIRM` & `PROBES`) | **`VERIFIED_SUSTAINED_NATURAL_LEARNING`** | Confirm `E vs A_RESET`: **`+44.28%` FA_ops (`1.795x`)**, **`+37.23%` raw_ops (`1.593x`)**, **`+42.89%` FA_wall (`1.751x`)**, **`+18.61%` raw_wall (`1.229x`)**, all `p_Holm <= 0.0014`, `0.0000` neg FP; beats `C_FROZEN16` (`+21.85%` online, `+64.51%` probes) & `D_NOCOMP` (`+48.96%`). |
| **P3** | `S28-CC-03` & `CC-04` Coupled Factorial & Synergy | `HELD` | **NOT OPENED** (2 splits UNTOUCHED) | **`HELD`** | Pure `2×2` `I_fa_ops = +158,447` (`p = 0.0003`, `I_log = +0.3631`), **but `raw_ops` `I = -32,803` (`p = 0.240 NS`)**, and conventional **`G_KNOW_ON_SIMPLE_RULE` (`247,007` FA_ops, `98.55%` exact) beats `D_KNOW_ON_POL_ON` (`450,062`, `98.21%`) by `+82.21%` (`p_Holm = 0.0008`)**! |
| **P4** | `S28-CC-05` Utility-Aligned Learning | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | N/A (DEV diagnostic) | `VERIFIED_CONVENTIONAL_BASELINE_ONLY` | `R5_MEASURED_DOWNSTREAM_REUSE` solves `5/5` adversarial traps (`100%` acc, `+28.58%` net FA_ops vs `R2_RICHNESS`, `p_Holm = 0.0004`); `R2_RICHNESS` gets `20%`; `R6_COUNTERFACTUAL_VOC` is `OVERHEAD_DOMINATED` (`-662%` net FA_ops). |
| **P5** | `S28-CC-06` Native C99 Structural Kernel | `VERIFIED_NATIVE_REALIZATION` | N/A (Deterministic differential + 2×2) | **`VERIFIED_NATIVE_REALIZATION`** | `1,062/1,062` `F15` differential & corrupted-certificate tests (`0` divergences); `11.15x` kernel speedup; fair end-to-end wall gain `+15.69%` (`C_A vs Py_A`) & `+21.21%` (`C_E vs Py_E`, `p_Holm = 0.0006`), exact parity `0.9074 == 0.9074`. |
| **P6** | Unified Economics & Collision Scaling | `VERIFIED_ECONOMIC_AMORTIZATION` | **CONFIRMED** (`S28_P2_SUSTAINED_CONFIRM`) | **`VERIFIED_ECONOMIC_AMORTIZATION`** | Negative raw wall at `N=16` (`-10.88%`) & `N=32` (`-9.40%`), crossing break-even across **16/16 confirm lineages** at median `N*=14` (ops) / `N*=43` (raw wall); adversarial `k=5` scaling rejects universal `O(1)` indexing (`49` collisions -> `3.4x` checks / `4.03x` wall). |

---

## 2. P0 — External Review Audit & Methodological Remediation (`S28_P0_AUDIT_RECEIPT.json`)

All 11 external review audit items were executed deterministically on frozen code:
1. **Exact S27 P4 DEV reproduction:** Bit-exact `ctx_meta_fa_ops = 109,826.5` (`MPA_fa_ops = 2.398x`, `MPA_raw_ops = 1.716x`, `MPA_fa_wall = 2.333x`, `MPA_raw_wall = 1.156x`).
2. **Raw vs. Failure-Adjusted separation:** Confirmed S27 P4's large `FA_wall` gain (`2.333x`) came primarily from the `+8.3–13.0 pp` discovery-rate gain under the `0.02s` penalty, whereas raw wall gain was `1.156x`. Sprint 28 reports raw and failure-adjusted costs side by side plus zero-penalty sensitivity (`F6`).
3. **Warmup vs. Deployment cost separation:** Shared 12-task warmup cost (`228,179` ops, `0.03639s`) vs. per-lineage deployment (`69,315.3` ops, `0.01437s`) explicitly separated and counted once.
4. **Warmup composition & disjointness:** `0` clause-set overlap with eval splits; `1/3–1/3–1/3` regime mix matches eval distribution, motivating P1's **family-level holdout**.
5. **Matched warmup across competitors:** Remediated in P1 (all calibrated competitors receive identical 12-task warmup observations).
6. **Reward vs. `BINARY_FIRST` isolation:** Remediated in P1 via a `2×2` factorial.
7. **Accurate algorithm description:** Formally described as **ridge-based contextual strategy selection with a diagonal uncertainty proxy** (not exact full-inverse Mahalanobis LinUCB).
8. **Soft op-budget audit:** Confirmed stage/candidate loop boundary enforcement caused overshoot on `19/36` tasks (max overshoot `2,064` ops).
9. **Exact target-semantic adjudication (`F1`):** Replaced class+min-arity checking with exact signed truth-table equivalence against evaluator-only canonical target clauses (never exposed to learners), classifying valid off-target abstractions (e.g., `MAJ3` on `DISTRACTOR_VALID_PLUS_XOR_AND4`) strictly as `VALID_OFF_TARGET`.
10. **Micro-timing profile (`36` tasks):** `primitive_raw_verification_top8: 37.7%`, `primitive_candidate_enum: 36.2%`, `dag_schema_matching: 15.9%`, `relational_join_compose: 8.1%`, `feature_extraction: 2.1%` — directly guiding P5.
11. **S26 statistical backlog:** Preserved S27 P0 correction receipts intact and replicated sustained natural discovery and disjoint probe transfer at `K = 16` independent lineages in P2.

---

## 3. P1 — Matched Metacognition Attribution & `2×2` Reward Ablation (`VERIFIED_CONVENTIONAL_BASELINE_ONLY`)

### 3.1 Main Matched-Warmup Attribution (`K = 16` independent lineages × `18` tasks, constant library `75c1892519147ead`)
Shared full-information warmup cost: `278,578` ops (`0.04242s`), amortized over `K = 16` (`17,411` ops/lineage) across all calibrated arms. Bandit-only warmup: `73,280` ops.

| Arm | Exact Target | Valid Off-Target | Correct Abstain | Neg FP | Deploy Ops | Total Raw Ops | FA Ops | Raw Wall (s) | FA Wall (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_FROZEN_DEFAULT` | `0.8281` | `0.1719` | `1.0000` | `0.0000` | `165,782.4` | `165,782.4` | `289,532.4` | `0.02066` | `0.06191` |
| `02_BEST_FIXED_MODE_DEV_SELECTED` | **`1.0000`** | `0.0000` | `1.0000` | `0.0000` | `80,216.0` | `97,627.1` | `97,627.1` | `0.01689` | `0.01689` |
| **`03_SIMPLE_FEATURE_RULE`** (Winner) | **`0.9896`** | `0.0104` | `1.0000` | `0.0000` | **`53,484.3`** | **`70,895.4`** | **`78,395.4`** | **`0.01272`** | **`0.01522`** |
| `04_SHALLOW_DECISION_TREE` | `0.7865` | `0.1458` | `1.0000` | `0.0000` | `110,606.8` | `128,017.9` | `281,767.9` | `0.02026` | `0.07151` |
| `05_RESET_POLICY` | `0.9062` | `0.0677` | `1.0000` | `0.0000` | `124,992.9` | `124,992.9` | `192,492.9` | `0.02581` | `0.04831` |
| **`06_FROZEN_PRETRAINED_CONTEXTUAL`** | **`1.0000`** | `0.0000` | `1.0000` | `0.0000` | `65,420.1` | `82,831.2` | **`82,831.2`** | `0.01563` | `0.01563` |
| `07_MATCHED_WARMUP_UCB1` | `0.9271` | `0.0729` | `1.0000` | `0.0000` | `83,275.3` | `100,686.4` | `153,186.4` | `0.01916` | `0.03666` |
| `08_MATCHED_WARMUP_CONTEXTUAL_RIDGE` | `0.9219` | `0.0625` | `1.0000` | `0.0000` | `75,583.9` | `92,995.1` | `149,245.1` | `0.01815` | `0.03690` |
| `09_ONLINE_COLD_CONTEXTUAL` | `0.9271` | `0.0417` | `1.0000` | `0.0000` | `128,089.7` | `128,089.7` | `180,589.7` | `0.02472` | `0.04222` |
| `10_ONLINE_WARM_BANDIT_COLLECTION` | `0.9167` | `0.0521` | `1.0000` | `0.0000` | `110,636.8` | `115,216.8` | `175,216.8` | `0.02216` | `0.04216` |
| `11_SHUFFLED_EXPERIENCE` | `0.9271` | `0.0469` | `1.0000` | `0.0000` | `79,698.6` | `97,109.8` | `149,609.8` | `0.02059` | `0.03809` |

- **Key Matched-Warmup Contrasts (Holm-corrected, `K = 16`):**
  - `08_RIDGE vs 01_FROZEN_DEFAULT`: `+48.45%` FA_ops (`p_Holm = 0.0010`) — replicates S27 P4's improvement over default!
  - `08_RIDGE vs 03_SIMPLE_FEATURE_RULE`: **`-90.38%` (`0.525x`, `p_Holm = 0.0016`)** — simple calibrated feature rule CRUSHES online ridge!
  - `08_RIDGE vs 06_FROZEN_PRETRAINED`: **`-80.18%` (`0.555x`, `p_Holm = 0.0010`)** — online exploration drift after warmup actively HURTS performance vs. freezing the pretrained weights!
  - `08_RIDGE vs 02_BEST_FIXED_MODE`: **`-52.87%` (`0.654x`, `p_Holm = 0.0030`)**.
  - `08_RIDGE vs 07_MATCHED_WARMUP_UCB1`: `+2.57%` (`p_Holm = 1.000 NS`).
  - `08_RIDGE vs 11_SHUFFLED_EXPERIENCE`: `+0.24%` (`p_Holm = 1.000 NS`).

### 3.2 Family-Level Holdout (`K = 16 × 12` unseen structural families)
On completely unseen structural families, **`01_FROZEN_DEFAULT` (`98,351` FA_ops, `98.8%` exact)** beat every calibrated/online policy (`06_FROZEN_PRETRAINED`: `107,386`; `08_RIDGE`: `151,269`; `04_TREE`: `335,516`). Although `08_RIDGE` beat `11_SHUFFLED` (`+44.36%`, `p_Holm = 0.0096`), out-of-distribution generalization failed to beat the static default.

### 3.3 `2×2` Reward × `BINARY_FIRST` Execution-Semantics Ablation
| Cell | Exact Target | Valid Off-Target | FA Ops | FA Wall (s) | Finding |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `BIN_ORIG_BVE` | `0.5312` | `0.4688` | `408,374` | `0.1302s` | Severe BVE sub-problem reward aliasing (`46.9%` off-target!). |
| `BIN_CORR_SCC` | `0.8438` | `0.1198` | `195,571` | `0.0540s` | Restricting `BINARY_FIRST` to 2-SAT SCC fixes most aliasing. |
| **`RICH_ORIG_BVE`** | **`1.0000`** | **`0.0000`** | **`114,837`** | **`0.0258s`** | **Richness reward ALONE eliminated 100% of BVE aliasing** without changing `BINARY_FIRST`! |
| `RICH_CORR_SCC` | `0.9219` | `0.0625` | `149,245` | `0.0369s` | Both factors combined (S27 setting) slightly noisier than `RICH_ORIG_BVE`. |

**Disposition:** `S28-CC-02` is **NOT** promoted (`VERIFIED_CONVENTIONAL_BASELINE_ONLY`). Ordinary calibrated strategy selection (`03_SIMPLE_FEATURE_RULE` / `06_FROZEN_PRETRAINED`) explains and outperforms online contextual learning under matched warmup. `S28_P1_META_CONFIRM` and `S28_P1_FAMILY_HOLDOUT_CONFIRM` remain **100% UNTOUCHED**.

---

## 4. P2 — Sustained 256-Task Natural Discovery (`VERIFIED_SUSTAINED_NATURAL_LEARNING`)

Tested `K = 16` independent lineages × `256` randomly ordered multi-family tasks (regime shift at `t = 128`, distractors, missing prerequisites, negative controls, and non-template families `IND_NAND_OR_COMPOSED4`, `IND_CARD_EXACTLY1_4`, `IND_THRESHOLD_2OF4_NO_SHORTCUT`) with strictly disjoint `K = 16 × 8` held-out probes evaluated on cloned DAGs.

### 4.1 One-Shot Gated Confirmation Results at `N = 256` (`S28_P2_SUSTAINED_CONFIRM` & `PROBES`)
*(DEV `S28_P2_SUSTAINED_DEV` yielded virtually identical numbers; both receipts are sealed in the EKG.)*

| Arm (`N = 256`, Confirm) | Exact Target | Valid Off-Target | Neg FP | Raw Ops | FA Ops | Raw Wall (s) | FA Wall (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `A_PRIMITIVE_ONLY_RESET` | `0.8650` | `0.1128` | `0.0000` | `2,962,562.2` | `4,777,562.2` | `0.3211` | `0.9261` |
| `C_FROZEN_INITIAL_LIBRARY` (frozen @ 16) | `0.9208` | `0.0721` | `0.0000` | `2,341,396.9` | `3,406,396.9` | `0.3066` | `0.6616` |
| `D_CUMULATIVE_NO_COMPOSITION` | `0.8624` | `0.1235` | `0.0000` | `3,367,580.2` | `5,216,330.2` | `0.4096` | `1.0259` |
| **`E_CUMULATIVE_WITH_COMPOSITION`** | **`0.9403`** | **`0.0566`** | `0.0000` | **`1,859,721.6`** | **`2,662,221.6`** | **`0.2614`** | **`0.5289`** |
| `G_CONVENTIONAL_ENUM_SAME_LIB` | `0.9403` | `0.0566` | `0.0000` | `1,859,777.1` | `2,662,277.1` | `0.2597` | `0.5272` |
| `I_STRONG_SYMBOLIC_DP` | `0.8912` | `0.1088` | `0.0000` | `784,120.9` | `2,246,620.9` | `0.0929` | `0.5804` |

### 4.2 Holm-Corrected Confirmation Contrasts (`K = 16`, `10,000` Permutations)
| Contrast (`N = 256` Confirm) | Improvement (%) | Ratio (`B/A`) | `p_raw` | `p_Holm` | DEV Replication |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`E vs A_RESET` (`FA_ops`)** | **`+44.28%`** | **`1.795x`** | `0.00030` | **`0.00140`** | DEV `+43.78%` (`p_Holm=0.0012`) |
| **`E vs A_RESET` (`raw_ops`, zero penalty)** | **`+37.23%`** | **`1.593x`** | `0.00020` | **`0.00140`** | DEV `+37.43%` (`p_Holm=0.0012`) |
| **`E vs A_RESET` (`FA_wall`)** | **`+42.89%`** | **`1.751x`** | `0.00010` | **`0.00100`** | DEV `+41.97%` (`p_Holm=0.0010`) |
| **`E vs A_RESET` (`raw_wall`, zero penalty)** | **`+18.61%`** | **`1.229x`** | `0.00010` | **`0.00100`** | DEV `+18.27%` (`p_Holm=0.0010`) |
| **`E vs C_FROZEN16` (`FA_ops`)** | **`+21.85%`** | **`1.280x`** | `0.00020` | **`0.00140`** | DEV `+27.18%` (`p_Holm=0.0010`) |
| **`E vs C_FROZEN16` (`raw_wall`)** | **`+14.76%`** | **`1.173x`** | `0.00050` | **`0.00140`** | DEV `+14.74%` (`p_Holm=0.0010`) |
| **`E vs D_NOCOMP` (`FA_ops`)** | **`+48.96%`** | **`1.959x`** | `0.00020` | **`0.00140`** | DEV `+48.91%` (`p_Holm=0.0012`) |
| **`PROBE256: E vs C_FROZEN16` (`FA_ops`)** | **`+64.51%`** | **`2.818x`** | `0.00020` | **`0.00140`** | DEV `+56.45%` (`p_Holm=0.0012`) |
| `E vs G_BLIND_LIB_ENUM` (`FA_ops`) | `+0.00%` | `1.000x` | `0.00010` | `0.00100` | Library-driven attribution confirmed |
| `E vs I_STRONG_DP` (`FA_ops`) | `-18.50%` | `0.844x` | `0.00020` | `0.00140` | `I` faster on ops/raw_wall; `E` higher exact (`+4.91 pp`) & lower `FA_wall` (`0.529s` vs `0.580s`) |

- **Observed Acquisition-Inclusive Break-Even (`E vs A_RESET`, Confirm):** **16/16 independent lineages crossed break-even on ALL 4 metrics:**
  - `FA_ops`: median **`N* = 14`** (range `[8..44]`)
  - `raw_ops`: median **`N* = 14`** (range `[8..44]`)
  - `FA_wall`: median **`N* = 16`** (range `[8..50]`)
  - `raw_wall`: median **`N* = 43`** (range `[11..133]`)
- **Regime Shift (`1..128` -> `129..256`, DEV):** `E vs A` raw wall speedup jumped from `+5.59%` to **`+32.79%`** (`raw_ops`: `+21.43% -> +59.36%`, `FA_ops`: `+32.52% -> +56.05%`), directly resolving S27 P2's short-horizon `HELD` finding.

---

## 5. P3 — Coupled Knowledge × Policy `2×2` Factorial (`HELD`)

Evaluated `K = 16` paired independent lineages × `64` tasks (`warmup_shared_ops = 264,317`, `0.03736s`, charged identically to calibrated arms).

### 5.1 Complete `2×2` Factorial & Conventional Baseline Cell Means
| Arm | Exact Target | Valid Off-Target | Raw Ops | FA Ops | Raw Wall (s) | FA Wall (s) | End Arts |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `A_KNOW_OFF_POL_OFF` | `0.9096` | `0.0792` | `980,354.0` | `1,284,104.0` | `0.09595` | `0.19720` | `2.0` |
| `B_KNOW_ON_POL_OFF` | `0.9196` | `0.0781` | `907,971.9` | `1,177,971.9` | `0.09665` | `0.18665` | `13.0` |
| `C_KNOW_OFF_POL_ON` | `0.9152` | `0.0725` | `429,640.8` | `714,640.8` | `0.06148` | `0.15648` | `2.0` |
| `D_KNOW_ON_POL_ON` (Coupled Ridge) | `0.9821` | `0.0145` | `390,061.6` | `450,061.6` | `0.08377` | `0.10377` | `13.0` |
| `E_CONV_SAME_LIB_BLIND_ENUM` | `0.9821` | `0.0145` | `390,081.3` | `450,081.3` | `0.08360` | `0.10360` | `13.0` |
| `F_STRONG_SYMBOLIC_DP` | `0.9275` | `0.0725` | `171,901.6` | `415,651.6` | `0.02251` | `0.10376` | `2.0` |
| **`G_KNOW_ON_SIMPLE_RULE`** (Winner!) | **`0.9855`** | **`0.0145`** | **`198,257.1`** | **`247,007.1`** | **`0.04646`** | **`0.06271`** | `13.0` |

### 5.2 Interaction Estimands $I = C_B + C_C - C_A - C_D$ & Log Sensitivity $I_{\log}$
| Metric | Additive $I$ | 95% CI | `p_perm` | Log $I_{\log}$ | 95% CI | `p_perm` | Interpretation |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`fa_ops`** | **`+158,447.1`** | `[+106,904, +218,382]` | `0.00030` | **`+0.3631`** | `[+0.2911, +0.4404]` | `0.00010` | Positive interaction driven by `+6.25 pp` exact-rate jump! |
| **`fa_wall`** | **`+0.0421s`** | `[+0.0339, +0.0499]` | `0.00010` | **`+0.3544`** | `[+0.3025, +0.4074]` | `0.00020` | Positive interaction on failure-adjusted wall time. |
| **`raw_ops`** | **`-32,802.9`** | `[-80,937, +20,728]` | `0.24018` | **`-0.0053`** | `[-0.1217, +0.1155]` | `0.93361` | **ZERO superadditive interaction on raw ops (NS)!** |

### 5.3 Causal Ablations & Cross-Lineage Swap (Disjoint Probes)
- `1_FULL_D_COUPLED`: `exact = 1.0000`, `fa_ops = 30,055.2`, `fa_w = 0.00881s`
- `2_RESET_POLICY_KEEP_KNOW`: `exact = 1.0000`, **`fa_ops = 22,078.1`, `fa_w = 0.00548s`** (beats full `D`!)
- `3_RESET_KNOW_KEEP_POLICY`: **`exact = 0.7411`, `fa_ops = 147,496.6`, `fa_w = 0.04293s`** (catastrophic collapse without acquired knowledge!)
- `4_RESTORE_FROZEN_INITIAL_BOTH`: `exact = 0.9911`, `fa_ops = 69,864.0`, `fa_w = 0.00984s`
- `6_FREEZE_POLICY_AFTER_WARMUP`: `exact = 1.0000`, `fa_ops = 29,446.2`, `fa_w = 0.00855s`
- `7_REPLACE_POLICY_WITH_SIMPLE_RULE`: `exact = 1.0000`, **`fa_ops = 27,766.0`, `fa_w = 0.00625s`** (beats full `D`!)
- `10_CROSS_LINEAGE_STATE_SWAP`: `exact = 1.0000`, `fa_ops = 30,540.8` (`1.59%` diff — no lineage-specific co-adaptation required).

**Scientific Conclusion (`HELD`):** Although `D` beats both constituents (`+37.02%` vs `C`, `+61.79%` vs `B`, `p_Holm = 0.0008`) and exhibits positive `FA_ops` interaction, **combining the cumulative knowledge DAG with a 3-line deterministic feature rule (`G_KNOW_ON_SIMPLE_RULE`) beats `D` by `+82.21%` FA_ops (`p_Holm = 0.0008`), achieves higher exact discovery (`98.55%` vs `98.21%`), and even outperforms `F_STRONG_SYMBOLIC_DP` on both `FA_ops` (`247k` vs `416k`) and `FA_wall` (`0.0627s` vs `0.1038s`)!** Therefore, `S28-CC-03` & `S28-CC-04` are honestly **`HELD`**, and `S28_P3_COUPLED_CONFIRM` & `S28_P3_PROBES_CONFIRM` remain **100% UNTOUCHED**.

---

## 6. P4 — Utility-Aligned Learning Across 5 Adversarial Traps (`VERIFIED_CONVENTIONAL_BASELINE_ONLY`)

| Objective (`K = 16` seeds, 5 adversarial traps) | 5-Trap Acc | ADV1 (Small vs Large Irrel) | ADV2 (Prereq vs Dead-End) | ADV3 (Func vs Off-Target UNSAT) | ADV4 (Cycle vs Subprob) | ADV5 (Reusable vs 1-Shot) | Charged Eval Ops | Net FA Ops |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `R1_BINARY_DISCOVERY` | `22.5%` | `6.25%` | `0.0%` | `0.0%` | `100%` | `6.25%` | `20.0` | `89,999.4` |
| `R2_FROZEN_S27_RICHNESS` | `20.0%` | `0.0%` | `0.0%` | `0.0%` | `100%` | `0.0%` | `30.0` | `92,204.1` |
| `R3_COST_AWARE_RICHNESS` | `20.0%` | `0.0%` | `0.0%` | `0.0%` | `100%` | `0.0%` | `30.0` | `92,204.1` |
| `R4_OBSERVABLE_SIMPLIFICATION` | `40.0%` | `0.0%` | `100%` | `0.0%` | `100%` | `0.0%` | `40.0` | `89,296.2` |
| **`R5_MEASURED_DOWNSTREAM_REUSE`** | **`100.0%`** | **`100%`** | **`100%`** | **`100%`** | **`100%`** | **`100%`** | `1,218.2` | **`65,847.7`** |
| `R6_BOUNDED_COUNTERFACTUAL_VOC` | `66.2%` | `87.5%` | `0.0%` | `100%` | `56.25%` | `87.5%` | `433,153.0` | `502,051.1` |

`R5_MEASURED_DOWNSTREAM_REUSE` beats `R2_FROZEN_S27_RICHNESS` by **`+80.0 pp` trap accuracy** and **`+28.58%` net acquisition-inclusive FA_ops (`p_Holm = 0.00040`)**, while `R6_BOUNDED_COUNTERFACTUAL_VOC` is `OVERHEAD_DOMINATED` (`-662.44%` net FA_ops vs `R5`).

---

## 7. P5 — Native C99 Structural Kernel (`VERIFIED_NATIVE_REALIZATION`)

Compiled minimal bounded C99 source [`s28_native_tt.c`](file:///F:/prometheus/comp_sprint28_coupled/s28_native_tt.c) with `gcc -O3 -std=c99 -Wall -Wextra -Werror -shared`, retaining Python as reference and keeping the independent Python raw-CNF entailment verifier on every hit.
- **Differential Verification (`F15`):** **`1,062 / 1,062` PASSED** (`500` bitmask evals + `300` functional checks + `200` relational join+projections + `50` batch scans + `12/12` corrupted-certificate & error-code boundary tests, **`0` semantic divergences**).
- **Kernel Microbenchmark (`400 × 10` candidates):** **`11.15x`** wall speedup (`0.11599s -> 0.01040s`).
- **Fair End-to-End `2×2` Separation (`K = 16 × 64` paired tasks):**

| System | Exact Rate | Raw Ops | Raw Wall (s) | FA Wall (s) |
| :--- | :---: | :---: | :---: | :---: |
| `Py_A_PRIMITIVE_RESET` | `0.7578` | `1,247,377.1` | `0.11203` | `0.38328` |
| `Py_E_CUMULATIVE_COMP` | `0.9074` | `937,485.6` | `0.10029` | `0.20404` |
| `C_A_PRIMITIVE_RESET` (fairly accelerated baseline) | `0.7567` | `1,247,377.1` | `0.09446` | `0.36696` |
| `C_E_CUMULATIVE_COMP` (fairly accelerated cumulative) | `0.9074` | `937,557.2` | `0.07901` | `0.18276` |

- **Implementation Gain (Baseline `C_A vs Py_A`):** **`+15.69%` (`1.186x`, `p_Holm = 0.00060`)**
- **Implementation Gain (Cumulative `C_E vs Py_E`):** **`+21.21%` (`1.269x`, `p_Holm = 0.00060`)**
- **Algorithmic Gain (Python `Py_E vs Py_A`):** **`+10.49%` (`1.117x`, `p_Holm = 0.00060`)**
- **Algorithmic Gain (Native C `C_E vs C_A`):** **`+16.35%` raw wall (`1.195x`, `p_Holm = 0.00060`)** / **`+50.20%` FA wall (`2.008x`, `p_Holm = 0.00060`)**
- **Combined Gain (`C_E vs Py_A`):** `+29.47%` (`1.418x`) — explicitly decomposed rather than misattributed to algorithmic discovery. By Amdahl's Law, the `11.15x` kernel speedup converts to `1.19–1.27x` end-to-end because Python candidate enumeration (`36.2%`) and DAG matching (`15.9%`) remain in Python.

---

## 8. P6 — Acquisition-Inclusive Economics & Collision-Heavy Capacity Scaling (`VERIFIED_ECONOMIC_AMORTIZATION`)

### 8.1 Marginal vs. Cumulative Trajectory (`E vs A_RESET`, DEV `N = 16..256`)
| Horizon | Net `raw_ops` | Net `FA_ops` | Net `raw_wall` | Net `FA_wall` | Economic Regime |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `N = 16` | `+1.19%` | `+5.75%` | **`-10.88%`** | `+5.41%` | `OVERHEAD_OR_PRE_BREAKEVEN` |
| `N = 32` | `+4.94%` | `+9.67%` | **`-9.40%`** | `+8.39%` | `OVERHEAD_OR_PRE_BREAKEVEN` |
| `N = 64` | `+17.65%` | `+26.91%` | `+1.99%` | `+29.81%` | `NET_POSITIVE_AMORTIZED` |
| `N = 128` | `+21.43%` | `+32.52%` | `+5.59%` | `+36.90%` | `NET_POSITIVE_AMORTIZED` |
| **`N = 256`** | **`+37.43%`** | **`+43.78%`** | **`+18.26%`** | **`+41.97%`** | **`NET_POSITIVE_AMORTIZED`** (Confirmed: `+18.61%` raw wall) |

### 8.2 Benign Diverse vs. Adversarial Collision-Heavy Scaling (`L = 10 -> 500`)
- **Benign Diverse `k = 3..5` (`L = 500`, `50,813 B`):** `max_bucket(k, sig, color) = 2`, `k_sig_color_wall_ratio (500/10) = 1.03x` (favorable distribution mimics `O(1)`).
- **Adversarial Collision-Heavy `k = 5, sig = (5,)*16` (`49` semantically distinct N1-deduplicated schemas colliding in 1 bucket, `21,070 B`):** `max_bucket(k, sig) = 49` AND `max_bucket(k, sig, color) = 49` — BOTH `(k, sig)` AND `(k, sig, color)` collapse identically to linear scan (`checks_ratio = 3.40x == linear`, `wall_ratio = 4.03x`), while `by_k_tt_prof` partitions them to max bucket `7` and exact canonical SHA-256 remains `O(1)` only for exact syntactic hits. **Universal `O(1)` indexing is explicitly rejected.**

---

## 9. Falsification Summary (`F1–F18`: `18/18` PASSED) & Custody

All 18 mandatory attacks (`F1` exact target vs. valid off-target, `F2` reward aliasing, `F3` unmatched warmup, `F4` frozen pretrained policy, `F5` conventional strategy selection, `F6` zero-penalty sensitivity, `F7` randomized task ordering, `F8` metadata stripping, `F9` N0/N1 deduplication, `F10` frozen initial library, `F11` poisoned entailment & cyclic DAG parent, `F12` coupled factorial attribution, `F13` acquisition-inclusive break-even, `F14` op/timing symmetry, `F15` native semantic divergence, `F16` independent lineages & disjoint cloned probes, `F17` charged warmup & eval work, `F18` AST scan + `$0.00` spend) passed (`S28_FALSIFICATION_RECEIPT.json`).

**Custody Disposition (`S28_CONFIRMATION_AND_CUSTODY_RECEIPT.json`):**
- **31 Untouched Confirmation Reserves Preserved:** All `27` prior S18–S27 reserves + `4` untouched fresh S28 splits (`S28_P1_META_CONFIRM`, `S28_P1_FAMILY_HOLDOUT_CONFIRM`, `S28_P3_COUPLED_CONFIRM`, `S28_P3_PROBES_CONFIRM`).
- **11 Consumed Reserves Logged (Never Reopened):** `9` prior historical consumed reserves (including `S27_META_CONFIRM`) + `2` newly consumed S28 splits (`S28_P2_SUSTAINED_CONFIRM`, `S28_P2_PROBES_CONFIRM`).

---

## 10. Honest Limitations & Strongest Conventional Explanations

1. **No learned online meta-policy beat calibrated conventional routing:** Under matched warmup, `03_SIMPLE_FEATURE_RULE` beat online ridge by `+90.4%` in P1 and `G_KNOW_ON_SIMPLE_RULE` beat coupled ridge `D` by `+82.2%` in P3. The winning combined architecture in Sprint 28 is **cumulative verified relational knowledge + deterministic feature routing (`G_KNOW_ON_SIMPLE_RULE`)**, not an adaptive bandit/ridge meta-learner.
2. **Davis-Putnam bridge projection (`I_STRONG_SYMBOLIC_DP`) remains faster on raw ops/wall** on single-bridge tasks (`0.0929s` vs `0.2614s` raw wall at `N = 256`), though cumulative `E` beats `I` in exact discovery rate (`94.03%` vs `89.12%`) and failure-adjusted wall time (`0.5289s` vs `0.5804s`), and `G_KNOW_ON_SIMPLE_RULE` beats `I` on both `FA_ops` and `FA_wall` in P3 (`98.55%` vs `92.75%` exact).
3. **Boolean finite-domain scope only:** All Sprint 28 claims are scoped strictly to local Boolean CNF structural discovery (`k <= 6`). No cross-domain transfer, open-ended mathematical creativity, or recursive self-improvement is demonstrated.
