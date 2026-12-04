# Sprint 19 External Review Return, Independent Judgement Call & Sprint 20 Adoption

**Received:** 2026-12-04  
**Base Commit:** `sprint19/structural-knowledge-translation @ b9a409208`  
**Target Branch:** `sprint20/composable-structural-intelligence`

---

## 1. Summary of External Review Verdict (Sprint 19)
- **Verdict:** Close Sprint 19 as a partial scientific success and advance to Sprint 20 at `$0.00` paid LLM spend.
- **Confirmed Passes:** Compiled DSL VM differential equivalence (`PASS`), scientific integrity & untouched SAT reserves (`PASS`), self-falsification of the Sprint 18 post-hoc restart hypothesis (`PASS`).
- **Partial / Held:** Structural knowledge translation (`PARTIAL` — beat literal/shuffled transfer and slashed OOD negative transfer `38% -> 6%`, small `+0.291%` OOD edge over `ARM_G_16` requiring multiplicity/equivalence audit), practical optimization improvement (`HELD` below `1.5%`), competitive native performance (`NOT MET` — domain-native ALNS superior), graceful unlearning (`PARTIAL` — mechanical success, statistical confirmation `HELD`).
- **Key Scientific Critiques Raised for Sprint 20 P0–P6:**
  1. Separate native C kernel speedup from compiled VM speedup (`28.94x` combines both).
  2. Audit `+0.291%` OOD `ARM_E vs ARM_G_16` multiplicity treatment, paired-instance breakdown, and search-space equivalence.
  3. Test bootstrap/resampling stability of the 3 P2 cross-domain polarity reversals.
  4. Eliminate the operator-access confound by giving ALL arms identical structural primitives (destroy-repair, bottleneck selection, critical reinsertion, SAT conflict-neighborhood reassignment).
  5. Test compositional emergence & incompatibilities via a complete `2^6 = 64` subset factorial ablation on bounded DEV tasks.
  6. Test multi-module (`>=6` SKO) selective unlearning across blinded `A -> B -> C -> A` partial shifts with zero oracle labels, distinguishing activation-state rollback from search-state rollback.
  7. Run `S20-CDE-01`: 5-generation sequential cumulative discovery experiment with frozen generation snapshots, censored-run accounting, and full amortized overhead accounting.
  8. Preserve confirmation reserves (`HELD`) for any claim family failing to show meaningful DEV/VAL effects rather than consuming reserves unnecessarily.

---

## 2. Independent Engineering & Scientific Judgement Call (Adopted for Sprint 20)

All core scientific requirements of the review (P0–P6, `$0.00` paid spend, matched-primitive controls, 64-subset interaction factorial, 6-SKO blinded `A -> B -> C -> A` plasticity, 5-generation `S20-CDE-01`, and 6 independent claim families) are **ADOPTED IN FULL**, with three disciplined execution calls:

1. **PSPLIB-Parameterized Generators (Zero External Network/File Dependencies):** Because Sprint 20 mandates zero external project dependencies and runs offline deterministically, we implement exact Kolisch & Sprecher (`NC` network complexity, `RF` resource factor, `RS` resource strength) PSPLIB-parameterized `J30`/`J60`/`J90` generators alongside our multi-topology suites — transparently documented as deterministic PSPLIB-parameterized benchmarks rather than raw `.sm` files.
2. **Tight Pilot Compute Sizing (~15–20 min CPU, Well Below the 2-Hour Cap):** Every DEV/VAL/64-subset/P4/P5/P6 experiment is sized for clean statistical power (`24–36` instances, `3–5` seeds, `2000` bootstrap / `3000–5000` permutation resamples) while staying fast, reproducible, and auditable on single-worker CPU.
3. **Strict Confirmation Reserve Discipline:** Every sequestered Sprint 20 confirmation split (`S20_RCPSP_CONFIRM_ID`, `S20_RCPSP_CONFIRM_OOD`, `S20_SHIFT_CONFIRM_ABCA`, `S20_CDE_CONFIRM`, plus untouched `S18_SAT_CONFIRM_ID` and `S18_SAT_CONFIRM_OOD`) is exposed ONCE only if its corresponding DEV/VAL experiment clears a concrete signal gate; otherwise its reserve is explicitly preserved untouched (`HELD_RESERVE_PRESERVED`).
