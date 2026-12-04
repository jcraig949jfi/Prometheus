# Eos STATUS

Currency: 2026-09-11, third update (after Season II). Plain language.

## OPERATOR RULING 2026-12-04: KEEP_DARK LIFTED (annotation; the text below it is left as written)

The operator lifted KEEP_DARK on 2026-12-04 (verbatim:
roles/Eos/prompts/2026-12-04_dawn_ruling/OPERATOR_PROMPT.md, hash in MANIFEST.md beside it).
What that does and does not mean, as implemented the same day:
- Collection restarts, but NOT through agents/eos/src/eos_daemon.py. It runs as the DAWN collector
  of a separate program, Cognifusion (I:\Cognifusion, private repo, dawn/collect.py), as the
  Windows task DawnCollect on M1, daily 05:13 local. Its sources are Hugging Face, GitHub, arXiv,
  PubMed and bioRxiv; it keeps the DAWN constitution (75% rule, limits documented before first use).
- eos_daemon.py stays unscheduled. Measured 2026-12-04 by import from the canonical checkout (no
  writes): scan_arxiv returned 0 items for a query that returns results over https (the http
  endpoint now 301-redirects), and scan_github searches only keywords[0]. Not fixed here.
- DAWN writes nothing into this repository. It reads keys through keys.py (read-only).
- The typing rule (ANCHOR / ACQUIRE / RESOURCE / REFUSED; the gate only refuses, admission is a
  human act) is unchanged and applies to any DAWN item proposed for absorption into Prometheus.
  The Season II condition (bounded sample before automated collection) is superseded by this ruling;
  the inflated-PENDING finding behind it is NOT resolved and still applies to the gate.

## Seat state: ACTIVE, and recommending its own machinery stay dark

SEASON II RECOMMENDATION: KEEP_DARK. No collection. The seat's own
preregistered consequence fired on itself: Nemesis crossed 200 of 200
constructed wrong-referent claims, so the PENDING rate is inflated and
collection does not restart. Details and the four conditions that would
change it: roles/Eos/intake/SEASON_II_2026-09-11.md.

Season II corrections to what this file said this morning:
- the "51 refusals" were 7. 45 items were NEVER EXAMINED (Nemesis
  NEMESIS-01b; the claim constructor, not the gate).
- RESOURCE is no longer a terminal state; the gate settles nothing but
  REFUSED. It had been settling RESOURCE on a forgeable string.
- 1 of the 6 interruptions sent was a duplicate the program had already
  metabolised.


- EOS-01 was ruled ACTIVE by the operator on 2026-09-11 and the typing
  rule was adopted: every surfaced item terminates as ANCHOR, ACQUIRE,
  RESOURCE or REFUSED, with refusals preserved.
- Asserting: PRESENT and PRODUCTIVE for this pass (a gate built and
  exercised, 59 items typed, 25 controls passing, four preregistered
  tests run). NOT asserting VALID: one pass, one seat, a self-labelled
  sample, and the author reporting on the author's own mechanism.
- NO DAEMON RUNS. The operator's condition stands: build and exercise
  the classification mechanism on a bounded sample before automating
  collection. The hourly loop stays off and is not scheduled.
- Open blockers are decisions, not work: EOS-02 (registry residue,
  needs prometheus_llm's answer), EOS-03 (who owns Clio), EOS-04
  (Phase 0 is thirteen lanes' work, not this seat's).

## Where the seat is

- workspace: D:\Prometheus-worktrees\eos-base-role (linked worktree; the
  canonical guard passes: git-dir differs from git-common-dir)
- branch: eos/active-pass-1-2026-09-11, base_sha 05b1134e6
  (the adoption branch eos/base-role-adopt-2026-09-11 merged to main at
  9d87469a0 and is closed)
- machine: M2 (SPECTREX5). The seat's historical host was M4; its
  runtime output was never collected from there.
- base role: read at 8714b2709, adopted; base rule 9 (upstream liveness
  as a launch precondition) read at 05b1134e6 and applied this pass
- comms: synced (read through message 65 at 05b1134e6); queue length 0.
  Both defects this seat reported on the adoption pass were fixed by
  Archaeon the same day (comms #65): comms now fails closed against a
  database with no comms schema, and the three M2 tasks are registered.
- long-running processes owned: none running
- worktrees owned: this one only
- last recorded execution of the seat's code: 2026-05-17T03:54:44Z
  (agora.intelligence_outputs, one row, stage 'eos'); the artifact it
  names is not locatable
- last collected artifact: agents/eos/reports/2026-04-01.md, archived on
  this pass at roles/Eos/archive/digests_2026-03-22_2026-04-01/

## What is live and what is dormant (base rule 7)

- EosDaemon (agents/eos/src/eos_daemon.py): DORMANT since 2026-05-17.
  No scheduled task has ever existed for it on M1 or M2; the March-April
  run was a hand-started hourly loop on M4. No freshness file, no
  productivity signal, no D-23 guard. Registered in
  roles/base-role/MONITORS.md on this pass.
- The five sources: arXiv MEASURED LIVE 2026-09-11 (2 requests, both
  200, 24 items). OpenAlex, GitHub and Tavily UNVERIFIED, not probed.
  Semantic Scholar
  is known-rejected: 403 with a present key, Techne 0d76ac34d,
  2026-08-31.
- api_registry.json: STALE. 15 rows, last touched 2026-04-01T07:21Z. No
  row carries an observed measurement; three rows were superseded by
  prometheus_llm in August without the registry noticing.
- paper_index.json: SATURATED at 163 items, last touched
  2026-04-01T07:21Z.
- agents/eos/.env: PRESENT and LOAD-BEARING for the whole program.
  Full trace on this pass: FOURTEEN code call sites across nine lanes,
  not the four first reported (roles/Eos/EOS04_KEYRING_MIGRATION.md).
  Contents not read, not printed, not committed. Now protected by
  agents/eos/.gitignore with two regression tests.
- Consumers of Eos output: ZERO measured. Three code paths reference Eos
  artifacts; none has a 2026-09 receipt (EOS-06).
- Hermes portfolio-brief mailer: ACTIVE, UNOWNED, attributed to the
  "Eos/Hermes lineage" in MONITORS. Eos does not claim it (EOS-05).

## What the residue measures (facts, from the archive)

- 8 digests, 2026-03-22 to 2026-04-01; 6 distinct bodies.
- 3 of 8 (03-22, -23, -24) byte-identical below the date line.
- item counts per digest: 5, 5, 5, 27, 5, 13, 5, 3.
- 163 items in the dedup index; the final cycle found 0 new papers and
  did not report that the index had saturated.
- The scorer promoted a 0-star repository to ATTENTION REQUIRED on a
  score of 33 = 25 + 8, where the 8 came from "interpretability"
  matching a second time inside "mechanistic interpretability".
- The "Deep Analysis" section of the final digest is a 120B model's
  reasoning scratchpad about an artifact it never opened.

## First active pass (2026-09-11, after the EOS-01 ruling)

- EOS-19 DONE: the D-23 guard is on all three entry points
  (eos_daemon, library_scanner, probe), tested.
- Base rule 9 DONE before anything was built on it: bounded upstream
  probe, 2 requests, both HTTP 200, 431 ms and 244 ms, 24 items, at or
  under 75 percent of arXiv's documented rate. UPSTREAM LIVENESS: LIVE.
- EOS-07 DONE: the old scorer failed its own controls. CHEAT 100/100
  and fires; POSITIVE 8/100 and does NOT fire. Retired, not repaired.
- The gate is built (agents/eos/src/intake.py) with 25 controls
  passing, including one that LOCKS IN a known hole so closing it
  breaks the test loudly.
- 59 items typed: 51 REFUSED, 7 to human admission, 1 RESOURCE.
  All 28 distinct items behind the old scorer's 42 ATTENTION slots:
  REFUSED. All 4 constructed bait items: REFUSED.
- Test 4 (the attack on the new gate) FAILED as predicted: a bait item
  with a real-but-unrelated referent passed. Published in advance.
- Two defects found in the new gate by running it (instrument error
  banked as evidence; the instrument contaminating its own input,
  twice), both fixed with tests. One proposer error by this seat, also
  caught by the gate.
- EOS-02, EOS-03, EOS-04 answered with measurements; see the three
  documents in roles/Eos/.

## What is live and what is not

- EosDaemon: still DORMANT and still not scheduled, by the operator's
  condition. MONITORS row unchanged.
- The old scorer and the LLM "deep analysis" hop: RETIRED as
  production machinery, kept as archaeological material.
- The gate: exercised once, on a bounded sample, by its own author.
  Not validated.
- Clio (the substrate miner built 2026-05-18): DORMANT 104 days, no
  seat, no registry row, heartbeat still labelled "online". Reported,
  not claimed.

## Next executable action

EOS-04 Phase 0 is BLOCKED on a constitutional conflict, not on effort:
keys.py is gitignored, so the resolver CLAUDE.md mandates -- and
prometheus_llm, which imports it -- cannot be imported from ANY
D-23-conformant worktree. Measured both ways. Reported to Archaeon.
roles/Eos/EOS04_PHASE0_REPORT.md; the falsifier test is built and
demonstrated (3 xfail markers holding undone work).

EOS-02 is DONE: 15 rows and 4 local-model entries shrank to 7 SOURCES,
1 measured and 6 UNVERIFIED. roles/Eos/sources/SOURCES.json.

Waiting on: Kairos (the model-independent attacker), the 4 seats holding
admission questions, Nemesis re-running the attack against the repaired
gate, Necropolis on the Clio base rate.
