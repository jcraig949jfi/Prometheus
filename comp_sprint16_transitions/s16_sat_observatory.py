"""Sprint 16 P0A/P5 — Hardened Exact-Verified 3-SAT Transition Observatory & Diverse Phase-Transition Suites.

P0A Hardening Applied:
  1. Full canonical problem-content manifest hashing (ALL clauses, dimensions, family, generator
     version, and planted-witness SHA-256 commitment — any single clause mutation invalidates digest).
  2. Strict binary assignment verification (`type(v) is int and v in (0, 1)`) rejecting non-binary spoofs.
  3. Diverse satisfiable 3-SAT generator families (`planted_uniform`, `planted_community`, `planted_backbone`)
     at harder Stage 1 regimes (`n = 75..100` ID, `n = 100..125` OOD, `m / n ≈ 4.18–4.20`).
  4. Composite SHA-256 seal covering verifier, state representation, feature extractor, and base solver.
  5. Per-episode randomized opaque feature permutation (`OpaqueFeatureCodec`: 8 real features + 2
     neutral distractors -> randomized `f0..f9`, plus candidate-order permutation) preventing semantic leaks.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

SAT_GENERATOR_VERSION = "s16_sat_v3_barthel_zerobias"

SAT_CONTROL_COVARIATES = frozenset({"n_vars", "n_clauses", "unsat_count"})

SAT_MOVE_VARS = frozenset({
    "pos_occ",
    "neg_occ",
    "break_cnt",
    "make_cnt",
    "net_gain",
    "flip_age",
    "flip_count",
    "clause_weight_gain",
})

SAT_DISTRACTOR_VARS = frozenset({"distractor_a", "distractor_b"})
SAT_TRANSITION_VARS = SAT_CONTROL_COVARIATES | SAT_MOVE_VARS


@dataclass(frozen=True)
class SATInstance:
    task_id: str
    split: str
    family: str
    n_vars: int
    clauses: Tuple[Tuple[int, int, int], ...]  # 1-indexed signed literals
    planted_assignment: Tuple[int, ...]  # strictly 0/1 ints of length n_vars + 1 (index 0 unused)


def verify_sat_assignment(inst: SATInstance, assign: Sequence[Any]) -> bool:
    """Independent exact O(m) 3-SAT verifier with strict binary-value enforcement."""
    if len(assign) != inst.n_vars + 1:
        return False
    # P0A Fix B: explicitly reject ANY non-binary value (e.g. 2, -1, True, float) before clause checks!
    for idx in range(1, inst.n_vars + 1):
        val = assign[idx]
        if type(val) is not int or (val != 0 and val != 1):
            return False
    for a, b, c in inst.clauses:
        va = assign[abs(a)] if a > 0 else (1 - assign[abs(a)])
        vb = assign[abs(b)] if b > 0 else (1 - assign[abs(b)])
        vc = assign[abs(c)] if c > 0 else (1 - assign[abs(c)])
        if not (va or vb or vc):
            return False
    return True


def sat_suite_manifest_sha256(instances: Sequence[SATInstance]) -> str:
    """P0A Fix A: Full-content canonical SHA-256 digest over ALL clauses, dims, family, version & witness hash."""
    payload = {
        "generator_version": SAT_GENERATOR_VERSION,
        "count": len(instances),
        "instances": [
            {
                "id": x.task_id,
                "split": x.split,
                "family": x.family,
                "n_vars": x.n_vars,
                "n_clauses": len(x.clauses),
                "clauses": [list(c) for c in x.clauses],
                "witness_sha256": hashlib.sha256(
                    ",".join(str(b) for b in x.planted_assignment[1:]).encode("ascii")
                ).hexdigest(),
            }
            for x in instances
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _generate_planted_3sat(
    nv: int,
    nc: int,
    family: str,
    rng: random.Random,
) -> Tuple[Tuple[Tuple[int, int, int], ...], Tuple[int, ...]]:
    """Generate a Barthel (2002) zero-bias guaranteed-satisfiable 3-SAT instance across three diverse families.

    Zero-bias literal distribution (`p1=0.625, p2=0.250, p3=0.125` => E[true lits]=1.500) removes
    trivial planted-polarity drift so WalkSAT / probSAT genuinely experience hard local-search stalls!
    """
    assign = [0] + [rng.randrange(2) for _ in range(nv)]
    clauses: List[Tuple[int, int, int]] = []
    seen = set()
    half = nv // 2

    while len(clauses) < nc:
        if family == "barthel_community" and rng.random() < 0.80:
            lo, hi = (1, half) if rng.randrange(2) == 0 else (half + 1, nv)
            vs = rng.sample(range(lo, hi + 1), 3)
        else:
            vs = rng.sample(range(1, nv + 1), 3)

        # Pick target number of satisfied literals under planted assignment (Barthel zero-bias!)
        u = rng.random()
        if family == "barthel_hard_backbone":
            # Slightly higher 1-sat concentration (harder frozen backbone frustration!)
            k_sat = 1 if u < 0.68 else (2 if u < 0.90 else 3)
        else:
            # Exact Barthel zero-bias: 1*0.625 + 2*0.250 + 3*0.125 = 1.500
            k_sat = 1 if u < 0.625 else (2 if u < 0.875 else 3)

        sat_idxs = set(rng.sample([0, 1, 2], k_sat))
        lits = []
        for idx_l, v in enumerate(vs):
            want_true = idx_l in sat_idxs
            if want_true:
                lit = v if assign[v] == 1 else -v
            else:
                lit = -v if assign[v] == 1 else v
            lits.append(lit)

        key = tuple(sorted(lits))
        if key in seen:
            continue
        seen.add(key)
        clauses.append((lits[0], lits[1], lits[2]))

    return tuple(clauses), tuple(assign)


def build_s16_sat_suites() -> Tuple[Dict[str, List[SATInstance]], Dict[str, str]]:
    """Build diverse, genuinely hard Barthel zero-bias 3-SAT suites (n=100..140 ID, n=145..175 OOD, m/n=4.26)."""
    specs = {
        "SAT_DEV": (20261130_611, [(100, 426), (115, 490), (130, 554)] * 6),
        "SAT_VAL": (20261130_621, [(100, 426), (115, 490), (130, 554)] * 8),
        "SAT_SEALED_ID": (20261130_631, [(105, 447), (120, 511), (135, 575)] * 12),
        "SAT_SEALED_OOD": (20261130_641, [(145, 618), (160, 682), (175, 746)] * 8),
    }
    families = ("barthel_uniform", "barthel_community", "barthel_hard_backbone")
    suites: Dict[str, List[SATInstance]] = {}
    for sp, (seed_base, dims) in specs.items():
        rng = random.Random(seed_base)
        lst: List[SATInstance] = []
        for idx, (nv, nc) in enumerate(dims):
            fam = families[idx % len(families)]
            clauses, assign = _generate_planted_3sat(nv, nc, fam, rng)
            inst = SATInstance(
                task_id=f"{sp.lower()}_{idx:02d}_n{nv}_{fam[8:12]}",
                split=sp,
                family=fam,
                n_vars=nv,
                clauses=clauses,
                planted_assignment=assign,
            )
            assert verify_sat_assignment(inst, inst.planted_assignment)
            lst.append(inst)
        suites[sp] = lst

    manifests = {sp: sat_suite_manifest_sha256(lst) for sp, lst in suites.items()}
    return suites, manifests


class _SATState:
    def __init__(self, inst: SATInstance, assign: List[int]) -> None:
        self.inst = inst
        self.assign = list(assign)
        self.n_vars = inst.n_vars
        self.n_clauses = len(inst.clauses)
        self.pos_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.neg_occ: List[List[int]] = [[] for _ in range(self.n_vars + 1)]
        self.sat_cnt: List[int] = [0] * self.n_clauses
        self.clause_weight: List[int] = [1] * self.n_clauses
        self.unsat_set: set[int] = set()
        self.last_flip_step: List[int] = [0] * (self.n_vars + 1)
        self.flip_count: List[int] = [0] * (self.n_vars + 1)
        self.step: int = 0

        for ci, (a, b, c) in enumerate(inst.clauses):
            cnt = 0
            for lit in (a, b, c):
                v = abs(lit)
                if lit > 0:
                    self.pos_occ[v].append(ci)
                    if self.assign[v] == 1:
                        cnt += 1
                else:
                    self.neg_occ[v].append(ci)
                    if self.assign[v] == 0:
                        cnt += 1
            self.sat_cnt[ci] = cnt
            if cnt == 0:
                self.unsat_set.add(ci)

    def clone(self) -> "_SATState":
        c = _SATState.__new__(_SATState)
        c.inst = self.inst
        c.assign = list(self.assign)
        c.n_vars = self.n_vars
        c.n_clauses = self.n_clauses
        c.pos_occ = self.pos_occ
        c.neg_occ = self.neg_occ
        c.sat_cnt = list(self.sat_cnt)
        c.clause_weight = list(self.clause_weight)
        c.unsat_set = set(self.unsat_set)
        c.last_flip_step = list(self.last_flip_step)
        c.flip_count = list(self.flip_count)
        c.step = self.step
        return c

    def bump_unsat_weights(self) -> None:
        for ci in self.unsat_set:
            self.clause_weight[ci] += 1

    def candidate_features(self, var: int, noise_rng: Optional[random.Random] = None) -> Dict[str, int]:
        cur = self.assign[var]
        cur_sat = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        cur_unsat = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        brk = 0
        mk = 0
        w_brk = 0
        w_mk = 0
        for ci in cur_sat:
            if self.sat_cnt[ci] == 1:
                brk += 1
                w_brk += self.clause_weight[ci]
        for ci in cur_unsat:
            if self.sat_cnt[ci] == 0:
                mk += 1
                w_mk += self.clause_weight[ci]
        feats = {
            "n_vars": self.n_vars,
            "n_clauses": self.n_clauses,
            "unsat_count": len(self.unsat_set),
            "pos_occ": len(self.pos_occ[var]),
            "neg_occ": len(self.neg_occ[var]),
            "break_cnt": brk,
            "make_cnt": mk,
            "net_gain": mk - brk,
            "flip_age": self.step - self.last_flip_step[var],
            "flip_count": self.flip_count[var],
            "clause_weight_gain": w_mk - w_brk,
        }
        if noise_rng is not None:
            feats["distractor_a"] = noise_rng.randint(0, 12)
            feats["distractor_b"] = noise_rng.randint(-4, 6)
        return feats

    def flip(self, var: int) -> None:
        self.step += 1
        cur = self.assign[var]
        dec_list = self.pos_occ[var] if cur == 1 else self.neg_occ[var]
        inc_list = self.neg_occ[var] if cur == 1 else self.pos_occ[var]
        for ci in dec_list:
            self.sat_cnt[ci] -= 1
            if self.sat_cnt[ci] == 0:
                self.unsat_set.add(ci)
        for ci in inc_list:
            if self.sat_cnt[ci] == 0:
                self.unsat_set.discard(ci)
            self.sat_cnt[ci] += 1
        self.assign[var] = 1 - cur
        self.last_flip_step[var] = self.step
        self.flip_count[var] += 1


class OpaqueFeatureCodec:
    """P0A Fix E: Per-episode randomized permutation + random per-column constant offsets (`f0..f9`).

    Eliminates BOTH feature-name leakage AND signedness/range leakage (e.g., negative values hinting at gains).
    """

    def __init__(self, episode_seed: int, *, shift_columns: bool = True) -> None:
        rng = random.Random(episode_seed * 2654435761 + 17)
        raw_names = sorted(SAT_MOVE_VARS) + sorted(SAT_DISTRACTOR_VARS)
        rng.shuffle(raw_names)
        self.opaque_to_raw: Dict[str, str] = {f"f{i}": name for i, name in enumerate(raw_names)}
        self.raw_to_opaque: Dict[str, str] = {name: f"f{i}" for i, name in enumerate(raw_names)}
        self.opaque_vars: Tuple[str, ...] = tuple(f"f{i}" for i in range(len(raw_names)))
        self.offsets: Dict[str, int] = {
            f"f{i}": (rng.randint(-6, 6) if shift_columns else 0)
            for i in range(len(raw_names))
        }

    def encode_features(self, raw_feats: Dict[str, int]) -> Dict[str, int]:
        return {op_k: int(raw_feats[raw_k]) + self.offsets[op_k] for op_k, raw_k in self.opaque_to_raw.items()}


def sat_naive_base_solver(
    inst: SATInstance,
    *,
    max_flips: int = 8000,
    wall_limit_sec: Optional[float] = None,
    seed: int = 0,
    select_var_fn: Optional[Callable[[Sequence[Dict[str, int]], random.Random], int]] = None,
    bump_weights_on_local_min: bool = True,
    codec: Optional[OpaqueFeatureCodec] = None,
) -> Tuple[bool, Dict[str, Any]]:
    """Composite-sealed naive local-search 3-SAT solver with verifier-owned `select_var_fn` injection."""
    t0 = time.perf_counter()
    c0 = time.process_time()
    deadline = (t0 + wall_limit_sec) if wall_limit_sec is not None else None
    rng = random.Random(seed * 1000003 + inst.n_vars * 97 + len(inst.clauses))
    noise_rng = random.Random(seed * 918273 + 55) if codec is not None else None
    init_a = [0] + [rng.randrange(2) for _ in range(inst.n_vars)]
    st = _SATState(inst, init_a)
    best_unsat = len(st.unsat_set)
    inspections = 0
    stag_steps = 0

    for step in range(max_flips):
        if not st.unsat_set:
            break
        if deadline is not None and (step & 31) == 0 and time.perf_counter() >= deadline:
            break
        ci = rng.choice(tuple(st.unsat_set))
        c_vars = [abs(l) for l in inst.clauses[ci]]
        if select_var_fn is not None:
            # P0A Fix E: permute candidate order per step when opaque codec active!
            if codec is not None:
                rng.shuffle(c_vars)
                feats = [codec.encode_features(st.candidate_features(v, noise_rng)) for v in c_vars]
            else:
                feats = [st.candidate_features(v) for v in c_vars]
            inspections += len(feats)
            pick = select_var_fn(feats, rng)
            var = c_vars[pick] if isinstance(pick, int) and 0 <= pick < 3 else rng.choice(c_vars)
        else:
            var = rng.choice(c_vars)
        st.flip(var)
        cur_u = len(st.unsat_set)
        if cur_u < best_unsat:
            best_unsat = cur_u
            stag_steps = 0
        else:
            stag_steps += 1
            if bump_weights_on_local_min and stag_steps >= 200:
                st.bump_unsat_weights()
                stag_steps = 0

    tv0 = time.perf_counter()
    solved = (len(st.unsat_set) == 0) and verify_sat_assignment(inst, st.assign)
    verify_sec = time.perf_counter() - tv0
    wall_sec = time.perf_counter() - t0
    cpu_sec = time.process_time() - c0
    return solved, {
        "sat_base_sha256": SAT_NAIVE_BASE_SHA256,
        "solved": solved,
        "best_unsat": best_unsat,
        "flips_used": st.step,
        "candidate_inspections": inspections,
        "wall_sec": round(wall_sec, 5),
        "cpu_sec": round(cpu_sec, 5),
        "verify_sec": round(verify_sec, 6),
    }


# P0A Fix 3: Composite seal covering verifier, state representation, feature extraction & base solver!
SAT_NAIVE_BASE_SHA256 = hashlib.sha256(
    (
        inspect.getsource(verify_sat_assignment)
        + inspect.getsource(_SATState)
        + inspect.getsource(OpaqueFeatureCodec)
        + inspect.getsource(sat_naive_base_solver)
    ).encode("utf-8")
).hexdigest()


def collect_sat_counterfactual_dataset(
    instances: Sequence[SATInstance],
    *,
    states_per_inst: int = 8,
    followup_flips: int = 40,
    seed_base: int = 20261130,
    policy_fn: Optional[Callable[[Sequence[Dict[str, int]], random.Random], int]] = None,
    include_distractors: bool = True,
) -> List[Dict[str, Any]]:
    """Verifier-owned counterfactual branching on 3-SAT (supports both naive & strong-saturated residual traces!)."""
    records: List[Dict[str, Any]] = []
    for idx_i, inst in enumerate(instances):
        rng = random.Random(seed_base + idx_i * 4099)
        noise_rng = random.Random(seed_base ^ (idx_i * 131 + 19)) if include_distractors else None
        init_a = [0] + [rng.randrange(2) for _ in range(inst.n_vars)]
        st = _SATState(inst, init_a)
        stag = 0
        best_u = len(st.unsat_set)

        for s_idx in range(states_per_inst):
            # Advance under either naive walk or saturated `policy_fn` to reach real residual failure states!
            for _ in range(40):
                if not st.unsat_set:
                    break
                ci = rng.choice(tuple(st.unsat_set))
                c_vars = [abs(l) for l in inst.clauses[ci]]
                if policy_fn is not None:
                    fs = [st.candidate_features(v) for v in c_vars]
                    pk = policy_fn(fs, rng)
                    v_pick = c_vars[pk] if isinstance(pk, int) and 0 <= pk < 3 else rng.choice(c_vars)
                else:
                    v_pick = rng.choice(c_vars)
                st.flip(v_pick)
                if len(st.unsat_set) < best_u:
                    best_u = len(st.unsat_set)
                    stag = 0
                else:
                    stag += 1
                    if stag >= 120:
                        st.bump_unsat_weights()
                        stag = 0

            if not st.unsat_set:
                break
            ci = rng.choice(tuple(st.unsat_set))
            c_vars = [abs(l) for l in inst.clauses[ci]]
            rng.shuffle(c_vars)  # Permute candidate order!
            base_unsat = len(st.unsat_set)
            gid = f"{inst.task_id}_s{s_idx}"
            shared_seed = seed_base ^ (idx_i * 7919 + s_idx * 97)

            for var in c_vars:
                feats = st.candidate_features(var, noise_rng)
                child = st.clone()
                child.flip(var)
                crng = random.Random(shared_seed)
                min_u = len(child.unsat_set)
                for _ in range(followup_flips):
                    if not child.unsat_set:
                        min_u = 0
                        break
                    c2 = crng.choice(tuple(child.unsat_set))
                    cv2 = [abs(l) for l in inst.clauses[c2]]
                    if policy_fn is not None:
                        fs2 = [child.candidate_features(v) for v in cv2]
                        pk2 = policy_fn(fs2, crng)
                        child.flip(cv2[pk2] if isinstance(pk2, int) and 0 <= pk2 < 3 else crng.choice(cv2))
                    else:
                        child.flip(crng.choice(cv2))
                    if len(child.unsat_set) < min_u:
                        min_u = len(child.unsat_set)

                records.append({
                    "task_id": inst.task_id,
                    "family": inst.family,
                    "branch_group_id": gid,
                    "base_unsat": base_unsat,
                    "min_unsat_after": min_u,
                    "improved_unsat": 1 if min_u < base_unsat else 0,
                    "features": feats,
                })
    return records
