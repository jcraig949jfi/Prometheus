# Priority 0.5 — Independent Semantic Re-Audit of All Eight Sprint 12 Hypotheses

**Audited Target:** `sprint12/failure-observatory-contract` @ `ec94cbd80` (`s12_hyp_01`..`s12_hyp_08`)  
**Audit Branch:** `sprint13/structure-to-algorithm` (original Sprint 12 receipts preserved byte-for-byte untouched)  
**Audit Engine:** Verifier-owned canonical evaluators & verifier-owned Z3 formal provers in [`s13_verifier.py`](../s13_verifier.py) and [`s13_audit_s12_hypotheses.py`](../s13_audit_s12_hypotheses.py) — **ZERO reuse of model-authored `check_instance()` code and ZERO acceptance of model-authored Z3 scripts.**

---

## 1. Why This Re-Audit Was Required

External code review of commit `ec94cbd80` identified two genuine epistemic gaps in Sprint 12's `s12_conjecture_verifier.py`:
1. Model-written `check_instance()` predicates ran unchecked without independent semantic confirmation (a tautological `return True` predicate would survive 400 checks).
2. The Z3 proof hook accepted arbitrary model-written constraint lists (latent `z3.BoolVal(False)` spoof vulnerability; never triggered in Sprint 12, now permanently eliminated as `SPOOF_REJECTED`).

Every Sprint 12 hypothesis was therefore re-implemented **from scratch** as a canonical verifier-owned mathematical claim, tested with strict non-vacuity witness minimums (`>= 20` non-trivial precondition-satisfying instances), and — where tractable — checked with verifier-owned Z3 universal or bounded formal certificates.

---

## 2. Independent Re-Audit Classification Table (Sprint 13 Promotion Ladder)

| Hypothesis | Canonical Claim Kind | Independent Verifier-Owned Checks | Non-Vacuous Witnesses | Verifier-Owned Z3 Formal Certificate | Sprint 13 Promotion Tier |
|---|---|---|---:|---|---|
| **`s12_hyp_01`** | `s12_hyp_01_bucket_degree` | `EMPIRICALLY_SUPPORTED` | `600` (`0` violations) | None *(elementary counting)* | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_02`** | `s12_hyp_02_span_injectivity` | `EMPIRICALLY_SUPPORTED` | `600` (`0` violations) | None | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_03`** | `s12_hyp_03_flattening_sandwich` | `EMPIRICALLY_SUPPORTED` | `600` (`0` violations) | None | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_04`** | `s12_hyp_04_flip_merge_locality` | `EMPIRICALLY_SUPPORTED` | `539` (`0` violations) | None | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_05`** | `s12_hyp_05_bucket_transport` | `EMPIRICALLY_SUPPORTED` | `529` (`0` violations) | None | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_06`** | `s12_hyp_06_gallai_triangles` | `EMPIRICALLY_SUPPORTED` | `599` (`0` violations) | **`PROVEN`** *(universal Z3 UNSAT over uninterpreted factor sort, all dims)* | **`FORMALLY_VERIFIED`** |
| **`s12_hyp_07`** | `s12_hyp_07_slice_contraction_lb` | `EMPIRICALLY_SUPPORTED` | `350` (`0` violations) | None *(selected for P2 compiler)* | `STRUCTURAL_INFERENCE` |
| **`s12_hyp_08`** | `s12_hyp_08_bucket_slice_packing` | `EMPIRICALLY_SUPPORTED` | `581` (`0` violations) | **Bounded Z3:** `k=3,4,5 (n=4)` → **`FINITE_DOMAIN_EXHAUSTIVE`** (no zero-sum bucket); `k=6 (n=3)` → **Z3 SAT explicit 6-bucket zero-sum witness** *(confirms exact sharp threshold `k >= 6`!)* | `STRUCTURAL_INFERENCE` *(with bounded Z3 threshold certificate; selected for P2 compiler)* |

---

## 3. P0 Adversarial Verifier Gate Results (`test_s13_p0_and_offline.py`)

All six adversarial attack vectors are deterministically blocked:
1. External `z3.BoolVal(False)` UNSAT spoof → **`SPOOF_REJECTED`**
2. Tautological `return True` predicate → **`SPOOF_REJECTED`**
3. Unreachable precondition (`rank < 0`) → **`VACUOUS_UNRESOLVED`**
4. Malformed / empty domain or missing `bound_spec` on explicit finite domain → **`UNRESOLVED`**
5. Source-to-claim mismatch (`adv_false_deg_ge_1` paired with `return rank >= 1`) → **`FALSIFIED`** (concrete `flip_degree == 0` counterexample returned by verifier-owned evaluator)
6. Untrusted infinite-loop predicate → **hard-killed in isolated child worker subprocess (`hard_killed = True`, `UNRESOLVED`)**
