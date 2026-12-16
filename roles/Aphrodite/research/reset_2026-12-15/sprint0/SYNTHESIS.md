# Synthesis of the three Sprint 0 studies (Aphrodite, 2026-12-15)

Reports: [Fable 5.2](REPORT_fable-5.2.md), [Astra 6.3](REPORT_astra-6.3.pdf) (calls itself GPT-6 in Codex),
[Gemini Neon](REPORT_gemini-neon.md) (snippets only). Checks: VERIFICATION_*.md.
**Not independent.** Astra saw Fable's findings; Neon saw both. Agreement below is not corroboration. Decisions rest on
the "evidence we checked" column. "-" means the report did not address it.

| # | Disputed claim | Fable | Astra | Neon | Evidence we checked | Against / uncertain | Decision | Test that decides |
|---|---|---|---|---|---|---|---|---|
| 1 | Teaching tasks, not labels, carry the decomposition | Yes, main claim | Structure is supplied; dominance unknown | Partly; retry and routing matter too | 51/51 R1 programs have one cuttable function | No arm ever removed the teachers | Working description, not a result | Boundary-cue test plus a no-teacher arm |
| 2 | Yoked arm measures the teacher effect | Yes | No | No | It removes the mechanisms as well | - | Drop as primary; keep as transfer control | - |
| 3 | "Drop R1, keep R2 and R3" is the right test (seat) | (asked after) | Stress test only | Cleaner, but hits the wall | Intended R3 size 12 to 34, median 17; OE search completes size 8 | One-off cuts from R2 still possible | Suspended | Screen S1a: STARVED, 0 of 3 worlds |
| 4 | Libraries win by displacing WRONG early answers | - | Yes, leading idea | No | 295 of 312 composites: nothing found; 0 wrong hits on the 15 | Own versus sham not run | Not supported; keep logging it | Astra's sign test, inside the main run |
| 5 | The barrier is reach, and all-or-nothing scoring throws signal away | Partly (size arithmetic) | - | Yes, leading idea | Reach: yes (row 3). Discarded signal: yes, outputs are never scored in part | Whether that signal identifies a mechanism is unknown | Adopt as the chosen hypothesis | Deduction and partial-signal yield, S1b |
| 6 | Generic search at equal compute ties any learner | Strongest rival | Matching would remove the economic gain, not acquisition | Cannot tell | Same-library tie, other substrate | Never run here | Strongest rival | Refunded rival arms |
| 7 | Deduction needs no teacher | Yes, as a side idea | As a rival solver, must pay its cost | Yes, rank 1, but acquires nothing alone | 17 of 144 R3 are pure map / filter lists; 34 more look like scans | Author-written inverse rules are supplied knowledge | Use it both ways: as a rival, and as a source of components | S1b, then the memory contrast |
| 8 | Functions can be found from many UNSOLVED tasks at once | - | - | Yes, rank 2 | OE tables already hold the functions | No evidence yet; as proposed it peeks at test tasks | Keep as a minority idea, earlier-batch only | S1b second arm |
| 9 | Acquisition can be scored without the sealed function | Behavioural, with false-discovery control | Independent probe bank, before targets | Behavioural equivalence | x*x versus x*x+2 really do differ | Bank must pass its own controls | Adopt Astra's | Author stones >= 90%, null < 5% |
| 10 | Unit and size | 7 worlds | World; 20 worlds; 7 is a pilot | Tasks | Families share stones | Variance unknown | World is the unit | Pilot variance first |
| 11 | Change the world, not the learner | - | - | Yes, more wrappers per mechanism | R2 hits recur in 1 of 12 worlds (no OE) | Can smuggle the curriculum back | Defer | Only if S1b fails |

**Minority findings kept:** Astra's wrong-answer idea (4) and price experiment; Neon's cross-task scoring (8) and residual
tasks; Fable's point that choosing a curriculum cost more than it saved.

**What changes from the starting proposal.** (a) The autonomous arm cannot simply search composites; it needs a signal from
unsolved tasks. (b) The scratch control becomes a solver with the same deduction rules and a full compute refund.
(c) "Matched random segmentation" becomes a matched sham library. (d) Acquisition is scored before any later task.

**Second round?** Not now. Astra's question is answered by existing records and Neon's by the code. A short round
after S1a and S1b, with real numbers to attack, would be worth more.
