# Project Prometheus — Sprint 25 Prior-Art & Mechanism Attribution Ledger

> **Scientific Discipline Note:** Strictly separates **rediscovery of known mathematics**, **automated implementation of existing algorithms**, **combinations within a supplied grammar**, **autonomous construction of reusable abstractions**, and **genuinely novel mathematical/algorithmic results**. Nothing rediscovered in Sprint 25 is claimed as new mathematics.

---

## 1. Verified Primary Literature References

| Mechanism Family | Verified Primary Source | Established Core Result / Guarantee | Role in Sprint 25 |
|---|---|---|---|
| **Wake-Sleep Library Learning & Program Synthesis** | Ellis, Wong, Nye, Sablé-Meyer, Morales, Hewitt, Cary, Solar-Lezama, & Tenenbaum (2021), *DreamCoder: Bootstrapping Inductive Program Synthesis with Wake-Sleep Library Learning*, PLDI 2021 (`doi:10.1145/3453483.3454080`) | Alternates wake (search with current library) and sleep (refactoring/compressing solutions into reusable library abstractions) to accelerate later program synthesis tasks across 8 domains. | Direct conceptual precedent for P2 schema abstraction and P5 Knowledge-Assisted Discovery (`KADA(n)`). |
| **Proof-Producing CDCL + Gauss-Jordan Elimination** | Soos & Bryant (2023), *Proof Generation for CDCL Solvers Using Gauss-Jordan Elimination*, `arXiv:2304.04292` | Integrates proof-generating BDDs (`TBUDDY`) into CryptoMiniSat to emit independently checkable clausal proofs for XOR/Gauss-Jordan elimination steps. | Establishes proof-carrying verification standard for parity reasoning and frames strong conventional solver baseline (`F14`). |
| **Native XOR Extraction & SAT Inprocessing** | Soos (2009–present), *CryptoMiniSat* (`github.com/msoos/cryptominisat`) | Detects CNF-encoded XOR clauses, maintains GF(2) matrices alongside CDCL, and applies Gauss-Jordan elimination and preprocessing/inprocessing. | Motivates our Family C hidden-parity substrate and serves as the literature reference for hand-authored positive control `CONV_PREPROC_GF2_ORACLE`. |
| **Bounded Variable Elimination & SAT Preprocessing** | Eén & Biere (2005), *Effective Preprocessing in SAT Through Variable and Clause Elimination*, SAT 2005 (SatELite) | Introduces Bounded Variable Elimination (BVE), fast subsumption, self-subsuming resolution, and exact witness reconstruction ("back-interpretation") for eliminated variables. | Direct literature reference for mandatory conventional baseline `CONV_PREPROC_BVE` (`C`) and witness-reconstruction invariant (`F6`). |
| **Equality Saturation & Rewrite Systems** | Willsey, Nandi, Wang, Flatt, Tatlock, & Panchekha (2021), *egg: Fast and Extensible Equality Saturation*, POPL 2021 (`doi:10.1145/3434304`) | E-graphs with amortized rebuilding and e-class analyses for non-destructive equational rewriting and automated rewrite discovery. | Informs canonicalization up to symmetry and rewrite-rule verification discipline in P2/P3. |
| **DPLL / Unit Propagation / Component Decomposition** | Davis, Logemann, & Loveland (1962); Bayardo & Pehoushek (2000) | Exact backtracking SAT/UNSAT decision procedure with Boolean Constraint Propagation (BCP) and connected-component decomposition. | Exact base solver (`CONV_SOLVER_PLAIN`) and component independence verifier. |

---

## 2. Explicit Discovery Taxonomy (No Conflation Permitted)

1. **Rediscovery of Known Mathematical Structure (`VERIFIED_AUTONOMOUS_REDISCOVERY`):**
   - E.g., discovering forced-literal elimination, Boolean equivalence substitution (`v0 = v1`), AND/OR gate elimination, and 3-variable parity elimination (`v0 = v1 XOR v2`) purely from raw CNF clauses via general local truth-table functional determinacy — WITHOUT supplying parity, equivalence, or gate templates as primitives.
   - **Explicitly NOT claimed as new mathematics!**
2. **Automated Implementation / Execution of Existing Algorithms (`VERIFIED_CONVENTIONAL_BASELINE`):**
   - Hand-authored `CONV_PREPROC_BVE` (SatELite-style BVE + subsumption) and `CONV_PREPROC_GF2_ORACLE` (explicit XOR extraction + GF(2) Gaussian elimination) are conventional positive controls and strong baselines, NEVER classified as autonomous discovery.
3. **Autonomous Construction of Reusable Proof-Carrying Abstractions (`VERIFIED_EXECUTABLE_ABSTRACTION`, `VERIFIED_STRUCTURAL_TRANSFER`):**
   - Compiling an autonomously rediscovered local functional relation into a canonical, isomorphism-invariant, witness-preserving executable rewrite pass (zero `exec`/`eval`) that transfers with exact verification to strictly unseen, relabeled, scaled, and mixed problems.
4. **Knowledge-Assisted Discovery (`VERIFIED_KNOWLEDGE_ASSISTED_DISCOVERY`, `KADA(n)`):**
   - Testing empirically whether retaining verified Stage-1 abstractions with bounded composition causally reduces the computational cost of discovering genuinely NEW Stage-2 mathematical abstractions (strictly absent from the Stage-1 library, e.g., 4-variable chained parity or multi-clause parity-cycle UNSAT refutations) relative to primitive-only and library-reset discovery at matched expressivity.
