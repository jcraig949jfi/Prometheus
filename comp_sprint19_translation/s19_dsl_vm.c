/*
 * Sprint 19 P1 — Verifier-Owned Bounded Compiled DSL Bytecode VM (Native C Backend)
 *
 * Security & Determinism Guarantees:
 *   - ZERO arbitrary code execution, ZERO dynamic JIT, ZERO system calls, ZERO I/O.
 *   - Pure fixed-opcode stack machine over statically validated bytecode arrays.
 *   - Strict per-invocation instruction budget (`instr_budget`) and stack bounds (`MAX_VM_STACK=32`).
 *   - Exact IEEE-754 double semantic parity with `comp_sprint17_composition/s17_expression_dsl.py`.
 *   - Includes a verifier-owned batch evaluator (`vm_eval_batch`) and an optional end-to-end
 *     bounded SAT local-search kernel (`sat_ab_vm_kernel`) that invokes the exact same
 *     `vm_eval_core` without Python per-step FFI overhead.
 */
#include <math.h>
#include <stdint.h>
#include <stddef.h>

#ifdef _WIN32
#define VM_EXPORT __declspec(dllexport)
#else
#define VM_EXPORT
#endif

#define MAX_VM_STACK 32
#define MAX_ABS_RESULT 1000000.0

/* Opcodes (must stay synchronized with s19_dsl_vm.py) */
enum {
    OP_PUSH_CONST_NUM  = 1,
    OP_PUSH_CONST_BOOL = 2,
    OP_LOAD_SLOT_NUM   = 3,
    OP_LOAD_SLOT_BOOL  = 4,
    OP_NEG             = 5,
    OP_NOT             = 6,
    OP_ADD             = 7,
    OP_SUB             = 8,
    OP_MUL             = 9,
    OP_LT              = 10,
    OP_LE              = 11,
    OP_GT              = 12,
    OP_GE              = 13,
    OP_EQ              = 14,
    OP_NE              = 15,
    OP_AND             = 16,
    OP_OR              = 17,
    OP_ABS             = 18,
    OP_MIN             = 19,
    OP_MAX             = 20,
    OP_SDIV            = 21,
    OP_CLAMP           = 22,
    OP_LOG1P_POS       = 23,
    OP_INV1P           = 24,
    OP_POW_POS         = 25,
    OP_ITE             = 26,
    OP_B2N             = 27
};

/* Error codes */
enum {
    VM_OK              = 0,
    VM_ERR_BUDGET      = 1,
    VM_ERR_STACK_OVER  = 2,
    VM_ERR_STACK_UNDER = 3,
    VM_ERR_BAD_OP      = 4,
    VM_ERR_BAD_INDEX   = 5,
    VM_ERR_STACK_FINAL = 6
};

static inline double safe_num(double v) {
    if (!isfinite(v)) return 0.0;
    if (v > MAX_ABS_RESULT) return MAX_ABS_RESULT;
    if (v < -MAX_ABS_RESULT) return -MAX_ABS_RESULT;
    return v;
}

static inline double vm_clamp(double x, double lo, double hi) {
    if (lo > hi) {
        double tmp = lo;
        lo = hi;
        hi = tmp;
    }
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}

static inline double vm_eval_core(
    const int32_t *ops,
    const int32_t *args,
    int32_t n_ops,
    const double *consts,
    int32_t n_consts,
    const double *slots,
    int32_t n_slots,
    int32_t instr_budget,
    int32_t *err_out
) {
    double st[MAX_VM_STACK];
    int32_t sp = 0;

    if (n_ops <= 0) {
        *err_out = VM_ERR_STACK_FINAL;
        return 0.0;
    }
    if (n_ops > instr_budget) {
        *err_out = VM_ERR_BUDGET;
        return 0.0;
    }

    for (int32_t pc = 0; pc < n_ops; ++pc) {
        int32_t op = ops[pc];
        int32_t arg = args[pc];
        switch (op) {
            case OP_PUSH_CONST_NUM:
            case OP_PUSH_CONST_BOOL:
                if (sp >= MAX_VM_STACK) { *err_out = VM_ERR_STACK_OVER; return 0.0; }
                if (arg < 0 || arg >= n_consts) { *err_out = VM_ERR_BAD_INDEX; return 0.0; }
                st[sp++] = consts[arg];
                break;

            case OP_LOAD_SLOT_NUM:
                if (sp >= MAX_VM_STACK) { *err_out = VM_ERR_STACK_OVER; return 0.0; }
                if (arg < 0 || arg >= n_slots) { *err_out = VM_ERR_BAD_INDEX; return 0.0; }
                st[sp++] = slots[arg];
                break;

            case OP_LOAD_SLOT_BOOL:
                if (sp >= MAX_VM_STACK) { *err_out = VM_ERR_STACK_OVER; return 0.0; }
                if (arg < 0 || arg >= n_slots) { *err_out = VM_ERR_BAD_INDEX; return 0.0; }
                st[sp++] = (slots[arg] != 0.0) ? 1.0 : 0.0;
                break;

            case OP_NEG:
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 1] = -st[sp - 1];
                break;

            case OP_NOT:
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 1] = (st[sp - 1] == 0.0) ? 1.0 : 0.0;
                break;

            case OP_ADD:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = safe_num(st[sp - 2] + st[sp - 1]);
                sp--;
                break;

            case OP_SUB:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = safe_num(st[sp - 2] - st[sp - 1]);
                sp--;
                break;

            case OP_MUL:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = safe_num(st[sp - 2] * st[sp - 1]);
                sp--;
                break;

            case OP_LT:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] < st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_LE:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] <= st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_GT:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] > st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_GE:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] >= st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_EQ:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] == st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_NE:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] != st[sp - 1]) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_AND:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] != 0.0 && st[sp - 1] != 0.0) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_OR:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] != 0.0 || st[sp - 1] != 0.0) ? 1.0 : 0.0;
                sp--;
                break;

            case OP_ABS:
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 1] = fabs(st[sp - 1]);
                break;

            case OP_MIN:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] < st[sp - 1]) ? st[sp - 2] : st[sp - 1];
                sp--;
                break;

            case OP_MAX:
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 2] = (st[sp - 2] > st[sp - 1]) ? st[sp - 2] : st[sp - 1];
                sp--;
                break;

            case OP_SDIV: {
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double a = st[sp - 2], b = st[sp - 1];
                st[sp - 2] = (fabs(b) < 1e-9) ? 0.0 : safe_num(a / b);
                sp--;
                break;
            }

            case OP_CLAMP: {
                if (sp < 3) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double x = st[sp - 3], lo = st[sp - 2], hi = st[sp - 1];
                st[sp - 3] = vm_clamp(x, lo, hi);
                sp -= 2;
                break;
            }

            case OP_LOG1P_POS: {
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double x = st[sp - 1];
                st[sp - 1] = (x > 0.0) ? log1p(x) : 0.0;
                break;
            }

            case OP_INV1P: {
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double x = st[sp - 1];
                st[sp - 1] = (x > 0.0) ? (1.0 / (1.0 + x)) : 1.0;
                break;
            }

            case OP_POW_POS: {
                if (sp < 2) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double base = (st[sp - 2] > 1e-4) ? st[sp - 2] : 1e-4;
                double ex = vm_clamp(st[sp - 1], -4.0, 4.0);
                st[sp - 2] = safe_num(pow(base, ex));
                sp--;
                break;
            }

            case OP_ITE: {
                if (sp < 3) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                double cond = st[sp - 3], tval = st[sp - 2], eval = st[sp - 1];
                st[sp - 3] = (cond != 0.0) ? tval : eval;
                sp -= 2;
                break;
            }

            case OP_B2N:
                if (sp < 1) { *err_out = VM_ERR_STACK_UNDER; return 0.0; }
                st[sp - 1] = (st[sp - 1] != 0.0) ? 1.0 : 0.0;
                break;

            default:
                *err_out = VM_ERR_BAD_OP;
                return 0.0;
        }
    }

    if (sp != 1) {
        *err_out = VM_ERR_STACK_FINAL;
        return 0.0;
    }
    *err_out = VM_OK;
    return st[0];
}

VM_EXPORT double vm_eval_single(
    const int32_t *ops,
    const int32_t *args,
    int32_t n_ops,
    const double *consts,
    int32_t n_consts,
    const double *slots,
    int32_t n_slots,
    int32_t instr_budget,
    int32_t *err_out
) {
    return vm_eval_core(ops, args, n_ops, consts, n_consts, slots, n_slots, instr_budget, err_out);
}

VM_EXPORT int32_t vm_eval_batch(
    const int32_t *ops,
    const int32_t *args,
    int32_t n_ops,
    const double *consts,
    int32_t n_consts,
    const double *slot_matrix,
    int32_t n_rows,
    int32_t n_slots,
    int32_t instr_budget,
    double *out_vals
) {
    int32_t err = VM_OK;
    for (int32_t r = 0; r < n_rows; ++r) {
        out_vals[r] = vm_eval_core(
            ops, args, n_ops, consts, n_consts,
            slot_matrix + (size_t)r * (size_t)n_slots,
            n_slots, instr_budget, &err
        );
        if (err != VM_OK) return err;
    }
    return VM_OK;
}

/*
 * Fast deterministic xorshift64* PRNG for native end-to-end SAT+VM benchmark.
 */
static inline uint64_t xorshift64(uint64_t *s) {
    uint64_t x = *s;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *s = x;
    return x * 2685821657736338717ULL;
}

static inline double rng_uniform(uint64_t *s) {
    return (double)(xorshift64(s) >> 11) * (1.0 / 9007199254740992.0);
}

/*
 * Native bounded 3-SAT WalkSAT (FROZEN_AB invariants preserved!) calling the compiled VM directly
 * with ZERO Python per-step dispatch overhead.
 *
 * Protected invariants (identical to s17_modular_solver.py):
 *   I1: Zero-break greedy move is ALWAYS checked before exploration.
 *   I2: Random exploration probability is clamped to [0.05, 0.70].
 *   I3: Tie-break hook operates ONLY among minimum-break variables.
 *
 * `tie_hook_active == 0` skips VM invocation completely (frozen reference).
 * `tie_hook_active == 1` invokes `vm_eval_core` on slots:
 *   [break_val, make_val, age, flip_count, unsat_count, stag_steps, lit_polarity_match]
 */
VM_EXPORT int32_t sat_ab_vm_run(
    int32_t n_vars,
    int32_t n_clauses,
    const int32_t *clause_lits,       /* length 3 * n_clauses, signed 1..n_vars */
    const int32_t *occ_offsets,       /* length n_vars + 2 (1-indexed var -> start in occ_clauses) */
    const int32_t *occ_clauses,       /* clause indices where var appears */
    const int32_t *occ_signs,         /* +1 if pos lit, -1 if neg lit */
    int32_t max_flips,
    uint64_t seed,
    double base_noise,
    int32_t tie_hook_active,
    const int32_t *tie_ops,
    const int32_t *tie_args,
    int32_t tie_n_ops,
    const double *tie_consts,
    int32_t tie_n_consts,
    int32_t tie_budget,
    int32_t noise_hook_active,
    const int32_t *noise_ops,
    const int32_t *noise_args,
    int32_t noise_n_ops,
    const double *noise_consts,
    int32_t noise_n_consts,
    int32_t noise_budget,
    int32_t *assign_out,              /* length n_vars + 1 (0/1) */
    int32_t *flips_out,
    int32_t *vm_calls_out
) {
    uint64_t rng = seed ? seed : 0x9e3779b97f4a7c15ULL;
    /* Stack-safe small buffers for <= 512 vars and <= 4096 clauses */
    if (n_vars <= 0 || n_vars > 512 || n_clauses <= 0 || n_clauses > 4096) {
        return -1;
    }

    int32_t sat_cnt[4096];
    int32_t unsat_list[4096];
    int32_t unsat_pos[4096];
    int32_t last_flip[513];
    int32_t flip_cnt[513];
    int32_t n_unsat = 0;

    for (int32_t v = 1; v <= n_vars; ++v) {
        assign_out[v] = (xorshift64(&rng) & 1ULL) ? 1 : 0;
        last_flip[v] = 0;
        flip_cnt[v] = 0;
    }
    for (int32_t c = 0; c < n_clauses; ++c) {
        int32_t sc = 0;
        for (int32_t j = 0; j < 3; ++j) {
            int32_t lit = clause_lits[3 * c + j];
            int32_t v = lit > 0 ? lit : -lit;
            int32_t want = lit > 0 ? 1 : 0;
            if (assign_out[v] == want) sc++;
        }
        sat_cnt[c] = sc;
        if (sc == 0) {
            unsat_pos[c] = n_unsat;
            unsat_list[n_unsat++] = c;
        } else {
            unsat_pos[c] = -1;
        }
    }

    int32_t best_unsat = n_unsat;
    int32_t stag_steps = 0;
    int32_t vm_calls = 0;
    int32_t err = VM_OK;

    for (int32_t step = 1; step <= max_flips; ++step) {
        if (n_unsat == 0) {
            *flips_out = step - 1;
            *vm_calls_out = vm_calls;
            return 1; /* SAT */
        }

        int32_t c_idx = unsat_list[xorshift64(&rng) % (uint64_t)n_unsat];
        int32_t cand_v[3];
        int32_t cand_brk[3];
        int32_t cand_mk[3];
        int32_t min_brk = 1000000;

        for (int32_t j = 0; j < 3; ++j) {
            int32_t lit = clause_lits[3 * c_idx + j];
            int32_t v = lit > 0 ? lit : -lit;
            cand_v[j] = v;
            int32_t cur_val = assign_out[v];
            int32_t brk = 0, mk = 0;
            int32_t o0 = occ_offsets[v], o1 = occ_offsets[v + 1];
            for (int32_t o = o0; o < o1; ++o) {
                int32_t cl = occ_clauses[o];
                int32_t sgn = occ_signs[o];
                int32_t cur_sat = (sgn > 0) ? cur_val : (1 - cur_val);
                if (cur_sat) {
                    if (sat_cnt[cl] == 1) brk++;
                } else {
                    if (sat_cnt[cl] == 0) mk++;
                }
            }
            cand_brk[j] = brk;
            cand_mk[j] = mk;
            if (brk < min_brk) min_brk = brk;
        }

        int32_t chosen_v = cand_v[0];
        /* Protected Invariant I1: Zero-break move ALWAYS precedes exploration */
        if (min_brk == 0) {
            int32_t best_j = -1;
            double best_score = -1e18;
            for (int32_t j = 0; j < 3; ++j) {
                if (cand_brk[j] == 0) {
                    double sc = (double)(step - last_flip[cand_v[j]]);
                    if (tie_hook_active) {
                        double sl[7] = {
                            (double)cand_brk[j],
                            (double)cand_mk[j],
                            (double)(step - last_flip[cand_v[j]]),
                            (double)flip_cnt[cand_v[j]],
                            (double)n_unsat,
                            (double)stag_steps,
                            1.0
                        };
                        sc = vm_eval_core(tie_ops, tie_args, tie_n_ops, tie_consts, tie_n_consts, sl, 7, tie_budget, &err);
                        vm_calls++;
                        if (err != VM_OK) sc = (double)(step - last_flip[cand_v[j]]);
                    }
                    if (sc > best_score) {
                        best_score = sc;
                        best_j = j;
                    }
                }
            }
            chosen_v = cand_v[best_j];
        } else {
            double p_noise = base_noise;
            if (noise_hook_active) {
                double nsl[5] = {
                    (double)n_unsat,
                    (double)stag_steps,
                    (double)min_brk,
                    (double)step,
                    base_noise
                };
                double delta = vm_eval_core(noise_ops, noise_args, noise_n_ops, noise_consts, noise_n_consts, nsl, 5, noise_budget, &err);
                vm_calls++;
                if (err == VM_OK) {
                    p_noise = vm_clamp(base_noise + vm_clamp(delta, -0.25, 0.25), 0.05, 0.70);
                }
            }
            if (rng_uniform(&rng) < p_noise) {
                chosen_v = cand_v[xorshift64(&rng) % 3ULL];
            } else {
                int32_t best_j = -1;
                double best_score = -1e18;
                for (int32_t j = 0; j < 3; ++j) {
                    if (cand_brk[j] == min_brk) {
                        double sc = (double)(step - last_flip[cand_v[j]]);
                        if (tie_hook_active) {
                            double sl[7] = {
                                (double)cand_brk[j],
                                (double)cand_mk[j],
                                (double)(step - last_flip[cand_v[j]]),
                                (double)flip_cnt[cand_v[j]],
                                (double)n_unsat,
                                (double)stag_steps,
                                1.0
                            };
                            sc = vm_eval_core(tie_ops, tie_args, tie_n_ops, tie_consts, tie_n_consts, sl, 7, tie_budget, &err);
                            vm_calls++;
                            if (err != VM_OK) sc = (double)(step - last_flip[cand_v[j]]);
                        }
                        if (sc > best_score) {
                            best_score = sc;
                            best_j = j;
                        }
                    }
                }
                chosen_v = cand_v[best_j];
            }
        }

        /* Flip chosen_v and update sat_cnt + unsat_list in O(deg) */
        int32_t old_val = assign_out[chosen_v];
        assign_out[chosen_v] = 1 - old_val;
        last_flip[chosen_v] = step;
        flip_cnt[chosen_v]++;

        int32_t o0 = occ_offsets[chosen_v], o1 = occ_offsets[chosen_v + 1];
        for (int32_t o = o0; o < o1; ++o) {
            int32_t cl = occ_clauses[o];
            int32_t sgn = occ_signs[o];
            int32_t was_sat = (sgn > 0) ? old_val : (1 - old_val);
            if (was_sat) {
                sat_cnt[cl]--;
                if (sat_cnt[cl] == 0) {
                    unsat_pos[cl] = n_unsat;
                    unsat_list[n_unsat++] = cl;
                }
            } else {
                if (sat_cnt[cl] == 0) {
                    int32_t p = unsat_pos[cl];
                    int32_t last_c = unsat_list[--n_unsat];
                    unsat_list[p] = last_c;
                    unsat_pos[last_c] = p;
                    unsat_pos[cl] = -1;
                }
                sat_cnt[cl]++;
            }
        }

        if (n_unsat < best_unsat) {
            best_unsat = n_unsat;
            stag_steps = 0;
        } else {
            stag_steps++;
        }
    }

    *flips_out = max_flips;
    *vm_calls_out = vm_calls;
    return (n_unsat == 0) ? 1 : 0;
}
