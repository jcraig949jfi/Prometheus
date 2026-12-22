# Sprint 0 dispatch record (Hades[m1-7c3a384f], reset 2026-12-15)

Currency: 2026-12-22T21:06Z. Times are from `date -u` on SKULLPORT.

Instruction: roles/Hades/prompts/2026-12-15_reset_sprint_0/01_RESET_SPRINT_0.md
(sha256 over LF bytes 0b104679..., equal to its MANIFEST and to the blob on
origin/main). Built from 63f647aab in the worktree hades-reset-2026-12-21,
branch hades/reset-2026-12-21, clean at boot.

Evidence pointers resolved before use:
- chiasma/REPORT_E1.md, chiasma/e1b/DEV_NOTES.md s11-s16, PREREG_D.md (DRAFT),
  verdict_d.py: read at 63f647aab.
- roles/Hestia/reviews/2026-10-10_HADES_G3_CHIASMA_E1.md and g3_counter_world/
  (counter_world.py, rows.jsonl): present at 63f647aab. Delivered as comms
  #2109 on 2026-10-10 23:02 local, after this seat parked. The item "HADES-09
  G3 ... unanswered" in the old TODO is therefore CLOSED (see journal).
- comp_sprint29_abstraction/s29_p6_chronological_utility.py and its receipt:
  read at 4891c563c169095999a511e6667417c93c57ff56.

One packet for all three (EVIDENCE_PACKET.md). Nothing in it is a credential,
private runtime data or a sealed challenge. No evaluation seed for PREREG_D
exists, so none could be exposed.

| study | route | requested model | status | started (UTC) | spend |
|---|---|---|---|---|---|
| Fable 5.2 | Claude Code Agent tool, model alias `fable`, fresh context, repository read access, web search | claude-fable-5-2 | COMPLETE 17:36Z (REPORT_fable-5.2.md, VERIFICATION_fable-5.2.md) | 2026-12-21T17:14Z | not reported by the runtime |
| Astra 6.3 | operator relay: REQUEST_astra-6.3.txt pasted into the operator's Astra deep research session; reply relayed back | Astra 6.3, deep research | BLOCKED ON BUDGET: operator reports Astra ran out of tokens (2026-12-22T21:14:11Z); no complete reply received. Missing action: when the allowance returns, continue the same chat or resend REQUEST_astra-6.3.txt | - | operator subscription |
| Gemini Neon | operator relay: REQUEST_gemini-neon.txt pasted into Gemini by the operator; reply pasted into this session 2026-12-22T21:04Z | Gemini Neon; Deep Research requested, "Deeper Analysis" used (operator) | COMPLETE (REPORT_gemini-neon.md, VERIFICATION_gemini-neon.md) | 2026-12-22T20:15Z by the report | operator subscription |

Why two studies go through the operator:
- This seat has no programmatic route to Astra.
- The Gemini Deep Research API dispatcher (aporia/scripts/
  gemini_deep_research_dispatch.py) uses an AI Studio key on the free tier,
  which returned "limit: 0 requests per day" on 2026-11-27. Enabling billing is
  the operator's spending decision. Its agent id is also not "Neon".
- Aphrodite's Sprint 0 (roles/Aphrodite/research/reset_2026-12-15/sprint0/)
  used the same three routes.

Independence: the three requests carry the same packet and brief and differ
only in the emphasis paragraph. Unlike Aphrodite's Sprint 0, no study is shown
another study's output. The requesting seat is Fable 5.2 itself, so the Fable
study shares a model with the seat that will write the synthesis; the synthesis
must not count agreement between the two as corroboration.

Precise missing action for the two relayed studies: the operator pastes each
request into the named model's deep research mode and returns the full reply
(text or PDF). The seat then saves it verbatim as REPORT_<model>.<ext> with the
identity line the model gives, and writes VERIFICATION_<model>.md.

Deferred until all three return: SYNTHESIS.md, DECISION.md, and every Sprint 1
design choice, implementation and run (instruction, Sprint 0 first paragraph).
