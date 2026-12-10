# Sprint 29 AI Research Provenance Ledger

- **Execution Environment:** Local Windows 11 deterministic single-worker Python 3.12 + local GCC C99 compiler (`s28_native_tt.c`).
- **Paid LLM Spend During Sprint 29 Experiments:** `$0.0000`.
- **Runtime LLM Inference / Adjudication Calls:** `0` (strictly prohibited by contract; verified by AST scan `F16`).
- **Frozen Prior Code & Custody:** `0` bytes modified in `rso/` or `comp_sprint16..28`. All `31` prior untouched confirmation reserves preserved untouched.
- **Verification Authority:** Independent exact raw-CNF entailment verification (`verify_raw_cnf_entailment_independent`), verifier-owned exhaustive symbolic associativity/closure induction checks (`2^3 = 8` & `2^4 = 16` exact truth-table proofs), and exact end-to-end witness assignment reconstruction (`verify_cnf_assignment`).
- **Honest Attribution:** Rediscovery of transitive equivalence closure (`EQUIV_n`) and associative monoid folding (`XOR_n`, `AND_n`, `OR_n`) is classified explicitly as `VERIFIED_PARAMETERIZED_REDISCOVERY` of known algebraic structures, and compared head-to-head against explicit supplied conventional baselines (`2-SAT SCC`, `GF(2)`, `DP`, and supplied parameterized controls).
