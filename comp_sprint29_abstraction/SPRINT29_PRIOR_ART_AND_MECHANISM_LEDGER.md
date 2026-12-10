# Sprint 29 Prior Art & Mechanism Attribution Ledger

All mechanisms in Sprint 29 are attributed accurately to established literature and separated cleanly from novel autonomous discovery claims:

1. **2-SAT Implication Graph & Tarjan SCC** — Aspvall, Plass & Tarjan (1979): exact linear-time `O(V+E)` 2-SAT contradiction & equivalence component detection. Used strictly as a conventional baseline / hybrid component (`P7`), NEVER claimed as autonomous discovery.
2. **GF(2) Gaussian Elimination for Linear Parity (`XOR`)** — Standard linear algebra over `F_2` (and CryptoMiniSat Soos et al., 2009): exact polynomial-time `XOR_n` propagation/elimination. Used strictly as an explicit conventional baseline (`P4 Arm G`, `P5`, `P7`).
3. **Davis-Putnam Existential Variable Elimination (BVE)** — Davis & Putnam (1960); Eén & Biere (2005): exact local clause resolution/projection. Used as conventional baseline (`Arm I`) and hybrid component (`P7`).
4. **Algebraic Monoid / Semilattice Associativity & Structural Induction** — Classical universal algebra & structural induction (Burstall 1969): verifying `f(f(a,b),c) == f(a,f(b,c))` over finite Boolean inputs `2^3 = 8` provides a sound, complete symbolic proof of associativity for arbitrary-length chains/trees `L >= 1` when internal bridges are isolated. Rediscovering transitive `EQUIV` closure and associative `XOR`/`AND`/`OR` folding from raw verified base schemas is accurately attributed as **parameterized rediscovery of known algebraic operators**, not invention of unknown mathematics.
5. **Chronological Cache Replacement Policies (`FIFO`, `LFU`, `LRU`)** — Classic paging & cache governance (Belady 1966; Sleator & Tarjan 1985): used as matched conventional baselines in P6 against historical reuse and dependency-aware retention.
6. **Verified Native C99 Kernel (`s28_native_tt.c`)** — Retained unchanged from Sprint 28 (`sha256` verified); implementation gains are separated explicitly from algorithmic gains.
