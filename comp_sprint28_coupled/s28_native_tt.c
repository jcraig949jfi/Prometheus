/* Sprint 28 P5 — Minimal Bounded Native C99 Structural Truth-Table & Relational-Join Kernel.
 *
 * Strictly typed, zero-allocation, deterministic C99 reference-verified kernel implementing:
 *   1. s28_eval_clauses_bitmask_u64: exact 2^k truth-table bitmask evaluation (2 <= k <= 7)
 *   2. s28_verify_total_functional_u64: exact total-functional & full-dependence verifier (2 <= k <= 6)
 *   3. s28_relational_join_project_u64: exact 128-bit relational join + existential projection
 *   4. s28_batch_verify_candidates: batched verification of flat-packed clause candidates
 *
 * Error codes (never silent UB):
 *   0  : OK
 *  -1  : Null pointer argument
 *  -2  : Arity k out of bounds (must satisfy 2 <= k <= 7; or 2 <= k <= 6 for functional)
 *  -3  : Clause count or batch count out of bounds
 *  -4  : Invalid bitmask / drop position / clause length
 */

#include <stdint.h>
#include <stddef.h>

#ifdef _WIN32
#define S28_API __declspec(dllexport)
#else
#define S28_API __attribute__((visibility("default")))
#endif

static inline int popcount_u64(uint64_t x) {
    int c = 0;
    while (x) {
        x &= (x - 1ULL);
        c++;
    }
    return c;
}

static inline int bit_test_128(uint64_t lo, uint64_t hi, int idx) {
    if (idx < 64) {
        return (int)((lo >> idx) & 1ULL);
    }
    return (int)((hi >> (idx - 64)) & 1ULL);
}

static inline void bit_clear_128(uint64_t *lo, uint64_t *hi, int idx) {
    if (idx < 64) {
        *lo &= ~(1ULL << idx);
    } else {
        *hi &= ~(1ULL << (idx - 64));
    }
}

S28_API int32_t s28_eval_clauses_bitmask_u64(
    int32_t k,
    int32_t n_clauses,
    const int32_t *req_mask,
    const int32_t *req_val,
    const int32_t *cl_lens,
    uint64_t *out_sat_lo,
    uint64_t *out_sat_hi,
    int64_t *out_ops
) {
    if (!out_sat_lo || !out_sat_hi || !out_ops) {
        return -1;
    }
    if (k < 2 || k > 7) {
        return -2;
    }
    if (n_clauses < 0 || n_clauses > 512) {
        return -3;
    }
    if (n_clauses > 0 && (!req_mask || !req_val || !cl_lens)) {
        return -1;
    }

    const int32_t n_rows = 1 << k;
    const int32_t valid_mask = n_rows - 1;
    uint64_t sat_lo = (k <= 6) ? ((k == 6) ? ~0ULL : ((1ULL << n_rows) - 1ULL)) : ~0ULL;
    uint64_t sat_hi = (k == 7) ? ~0ULL : 0ULL;
    int64_t ops = 0;

    for (int32_t ci = 0; ci < n_clauses; ++ci) {
        const int32_t rm = req_mask[ci];
        const int32_t rv = req_val[ci];
        const int32_t clen = cl_lens[ci];
        if (clen <= 0 || clen > 16 || (rm & ~valid_mask) != 0 || (rv & ~rm) != 0) {
            return -4;
        }
        ops += (int64_t)n_rows * (int64_t)clen;
        for (int32_t m = 0; m < n_rows; ++m) {
            if (bit_test_128(sat_lo, sat_hi, m) && ((m & rm) == rv)) {
                bit_clear_128(&sat_lo, &sat_hi, m);
            }
        }
    }

    *out_sat_lo = sat_lo;
    *out_sat_hi = sat_hi;
    *out_ops = ops;
    return 0;
}

S28_API int32_t s28_verify_total_functional_u64(
    int32_t k,
    uint64_t sat_lo,
    uint64_t sat_hi,
    int32_t *out_elim_mask
) {
    if (!out_elim_mask) {
        return -1;
    }
    if (k < 2 || k > 6) {
        return -2;
    }
    if (sat_hi != 0ULL) {
        return -4;
    }
    const int32_t n_rows = 1 << k;
    if (k < 6 && (sat_lo & ~((1ULL << n_rows) - 1ULL)) != 0ULL) {
        return -4;
    }
    const int32_t target_rows = 1 << (k - 1);
    *out_elim_mask = 0;
    if (popcount_u64(sat_lo) != target_rows) {
        return 0;
    }

    int32_t elim_mask = 0;
    for (int32_t e = 0; e < k; ++e) {
        /* Variable e (0-based left-to-right) lives at bit position (k - 1 - e). */
        const int32_t e_bit = k - 1 - e;
        const int32_t e_flag = 1 << e_bit;
        int ok = 1;
        for (int32_t m = 0; m < n_rows; ++m) {
            if (m & e_flag) {
                continue;
            }
            const int b0 = (int)((sat_lo >> m) & 1ULL);
            const int b1 = (int)((sat_lo >> (m | e_flag)) & 1ULL);
            if ((b0 ^ b1) != 1) {
                ok = 0;
                break;
            }
        }
        if (!ok) {
            continue;
        }
        /* Check strict non-degenerate dependence on EVERY other variable pos != e. */
        int all_dep = 1;
        for (int32_t p = 0; p < k; ++p) {
            if (p == e) {
                continue;
            }
            const int32_t p_flag = 1 << (k - 1 - p);
            int dep = 0;
            for (int32_t m = 0; m < n_rows; ++m) {
                if ((m & e_flag) || (m & p_flag)) {
                    continue;
                }
                const int val_a = (int)((sat_lo >> (m | e_flag)) & 1ULL);
                const int val_b = (int)((sat_lo >> (m | p_flag | e_flag)) & 1ULL);
                if (val_a != val_b) {
                    dep = 1;
                    break;
                }
            }
            if (!dep) {
                all_dep = 0;
                break;
            }
        }
        if (all_dep) {
            elim_mask |= (1 << e);
        }
    }

    *out_elim_mask = elim_mask;
    return 0;
}

S28_API int32_t s28_relational_join_project_u64(
    int32_t k_union,
    uint64_t mask_a_lo,
    uint64_t mask_a_hi,
    uint64_t mask_b_lo,
    uint64_t mask_b_hi,
    int32_t drop_idx_0based,
    uint64_t *out_proj_lo,
    int32_t *out_proj_count
) {
    if (!out_proj_lo || !out_proj_count) {
        return -1;
    }
    if (k_union < 3 || k_union > 7) {
        return -2;
    }
    if (drop_idx_0based < 0 || drop_idx_0based >= k_union) {
        return -4;
    }

    const uint64_t j_lo = mask_a_lo & mask_b_lo;
    const uint64_t j_hi = (k_union == 7) ? (mask_a_hi & mask_b_hi) : 0ULL;
    const int32_t n_rows = 1 << k_union;
    const int32_t drop_bit = k_union - 1 - drop_idx_0based;
    const int32_t low_mask = (1 << drop_bit) - 1;
    uint64_t proj_lo = 0ULL;

    for (int32_t m = 0; m < n_rows; ++m) {
        if (!bit_test_128(j_lo, j_hi, m)) {
            continue;
        }
        const int32_t low = m & low_mask;
        const int32_t high = (m >> (drop_bit + 1)) << drop_bit;
        const int32_t pm = high | low;
        proj_lo |= (1ULL << pm);
    }

    *out_proj_lo = proj_lo;
    *out_proj_count = popcount_u64(proj_lo);
    return 0;
}

S28_API int32_t s28_batch_verify_candidates(
    int32_t n_cands,
    const int32_t *k_arr,
    const int32_t *cl_starts,
    const int32_t *cl_counts,
    const int32_t *req_mask,
    const int32_t *req_val,
    const int32_t *cl_lens,
    int64_t op_budget,
    int32_t *out_status,      /* 0=NONE, 1=LOCAL_UNSAT, 2=TOTAL_FUNCTIONAL, 3=SKIPPED_BUDGET */
    int32_t *out_elim_masks,
    uint64_t *out_sat_lo,
    int64_t *out_cand_ops,
    int32_t *out_first_hit_idx
) {
    if (!k_arr || !cl_starts || !cl_counts || !out_status || !out_elim_masks || !out_sat_lo || !out_cand_ops || !out_first_hit_idx) {
        return -1;
    }
    if (n_cands < 0 || n_cands > 4096) {
        return -3;
    }
    int64_t cum_ops = 0;
    int32_t first_hit = -1;

    for (int32_t i = 0; i < n_cands; ++i) {
        if (first_hit >= 0 || (op_budget > 0 && cum_ops >= op_budget)) {
            out_status[i] = 3;
            out_elim_masks[i] = 0;
            out_sat_lo[i] = 0ULL;
            out_cand_ops[i] = 0;
            continue;
        }
        const int32_t k = k_arr[i];
        const int32_t st = cl_starts[i];
        const int32_t cnt = cl_counts[i];
        if (k < 2 || k > 6) {
            return -2;
        }
        uint64_t slo = 0ULL, shi = 0ULL;
        int64_t cops = 0;
        int32_t rc = s28_eval_clauses_bitmask_u64(
            k, cnt, req_mask + st, req_val + st, cl_lens + st, &slo, &shi, &cops
        );
        if (rc != 0) {
            return rc;
        }
        cum_ops += cops;
        out_sat_lo[i] = slo;
        out_cand_ops[i] = cops;

        if (slo == 0ULL) {
            out_status[i] = 1; /* LOCAL_UNSAT */
            out_elim_masks[i] = 0;
            first_hit = i;
        } else {
            int32_t em = 0;
            rc = s28_verify_total_functional_u64(k, slo, 0ULL, &em);
            if (rc != 0) {
                return rc;
            }
            if (em != 0) {
                out_status[i] = 2; /* TOTAL_FUNCTIONAL */
                out_elim_masks[i] = em;
                first_hit = i;
            } else {
                out_status[i] = 0;
                out_elim_masks[i] = 0;
            }
        }
    }

    *out_first_hit_idx = first_hit;
    return 0;
}

S28_API int32_t s28_batch_scan_raw_with_projection(
    int32_t n_cands,
    const int32_t *k_arr,
    const int32_t *cl_starts,
    const int32_t *cl_counts,
    const int32_t *req_mask,
    const int32_t *req_val,
    const int32_t *cl_lens,
    int32_t allow_projection,
    int64_t op_budget,
    int32_t *out_hit_type,    /* 0=NONE, 1=UNSAT, 2=DIRECT_FUNC, 3=PROJ_FUNC */
    int32_t *out_drop_z,      /* drop index z if PROJ_FUNC, else -1 */
    uint64_t *out_sat_lo,
    int64_t *out_cand_ops,
    int32_t *out_first_hit_idx
) {
    if (!k_arr || !cl_starts || !cl_counts || !out_hit_type || !out_drop_z || !out_sat_lo || !out_cand_ops || !out_first_hit_idx) {
        return -1;
    }
    if (n_cands < 0 || n_cands > 4096) {
        return -3;
    }
    int64_t cum_ops = 0;
    int32_t first_hit = -1;

    for (int32_t i = 0; i < n_cands; ++i) {
        out_hit_type[i] = 0;
        out_drop_z[i] = -1;
        out_sat_lo[i] = 0ULL;
        out_cand_ops[i] = 0;
        if (first_hit >= 0 || (op_budget > 0 && cum_ops >= op_budget)) {
            continue;
        }
        const int32_t k = k_arr[i];
        const int32_t st = cl_starts[i];
        const int32_t cnt = cl_counts[i];
        if (k < 2 || k > 6) {
            return -2;
        }
        uint64_t slo = 0ULL, shi = 0ULL;
        int64_t cops = 0;
        int32_t rc = s28_eval_clauses_bitmask_u64(
            k, cnt, req_mask + st, req_val + st, cl_lens + st, &slo, &shi, &cops
        );
        if (rc != 0) {
            return rc;
        }
        out_sat_lo[i] = slo;
        if (slo == 0ULL) {
            out_hit_type[i] = 1;
            out_cand_ops[i] = cops;
            cum_ops += cops;
            first_hit = i;
            continue;
        }
        const int32_t n_sat = popcount_u64(slo);
        if (k <= 4 && n_sat == (1 << (k - 1))) {
            int32_t em = 0;
            rc = s28_verify_total_functional_u64(k, slo, 0ULL, &em);
            if (rc != 0) {
                return rc;
            }
            if (em != 0) {
                out_hit_type[i] = 2;
                out_cand_ops[i] = cops;
                cum_ops += cops;
                first_hit = i;
                continue;
            }
        }
        if (allow_projection && k >= 4 && k <= 6) {
            const int32_t kp = k - 1;
            const int32_t target_rows = 1 << (kp - 1);
            int found_p = 0;
            for (int32_t z = 0; z < k; ++z) {
                uint64_t plo = 0ULL;
                int32_t pcnt = 0;
                rc = s28_relational_join_project_u64(k, slo, 0ULL, slo, 0ULL, z, &plo, &pcnt);
                if (rc != 0) {
                    return rc;
                }
                cops += (int64_t)n_sat;
                if (pcnt != target_rows) {
                    continue;
                }
                int32_t pem = 0;
                rc = s28_verify_total_functional_u64(kp, plo, 0ULL, &pem);
                if (rc != 0) {
                    return rc;
                }
                if (pem != 0) {
                    out_hit_type[i] = 3;
                    out_drop_z[i] = z;
                    out_cand_ops[i] = cops;
                    cum_ops += cops;
                    first_hit = i;
                    found_p = 1;
                    break;
                }
            }
            if (found_p) {
                continue;
            }
        }
        out_cand_ops[i] = cops;
        cum_ops += cops;
    }

    *out_first_hit_idx = first_hit;
    return 0;
}
