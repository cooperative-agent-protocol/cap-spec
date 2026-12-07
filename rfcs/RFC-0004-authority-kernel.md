<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# RFC-0004: Authority kernel — leased, custodial authority over cells of space

| Field | Value |
|---|---|
| RFC | 0004 |
| Title | Authority kernel: leased, custodial authority over cells of space |
| Author(s) | R-Okauchi (`@R-Okauchi`) |
| Status | Proposed |
| Created | 2026-12-07 |
| Last Updated | 2026-12-07 |
| Related ADR | ADR-003 (independent safety channel), ADR-007 (formal verification), ADR-008 (versioning: v0 is additive-only) |
| Related RFC | RFC-0003 (occupancy-gated reservation; see "Relationship to RFC-0003" below) |
| Related Discussion | (TBD) |
| Reference Implementation | `proto/cap/v0/core/authority.proto` (`CapFrame.authority`); formal models `formal/smt/authority_inductive.py`, `formal/smt/authority_explore.py`, `formal/smt/authority_timed.py`, and Lean 4 mechanization `formal/lean/`; `cap-reference` `python/cap_sdk/authority/` (`kernel.py`, `node.py`, `cells.py`, `clock.py`, `journal.py`, `codec.py`, `sieve.py`, `witness.py`) and `python/tests/authority/` |

## Summary

This RFC specifies the rules that decide which machine may occupy which part of a shared site when each machine's planner may be an untrusted language model. One **arbiter** runs at the site, and one **gate** sits on each machine between its planner and its drive actuators. The ground of the site is partitioned into **cells** numbered identically by all participants. Three rules govern spatial authority:

1. The arbiter keeps a single relation, `bound(m, c)`, meaning: *"machine `m` may currently touch cell `c`, or may still exercise a grant for `c`."*
2. **Tighten before loosen.** The arbiter records `(m, c)` in `bound`—and persists it to its journal—before any timed **grant** for `c` leaves the arbiter for `m`'s gate, and only while no machine incompatible with `m` in `c` is in `bound`. A gate lets its machine's stopping envelope enter only cells for which it holds a currently usable grant.
3. `(m, c)` is removed from `bound` **only on evidence** of two kinds: an **attestation** from `m`'s own gate (*"my stopping envelope is outside `c` and I hold no authority for `c`"*) or a **witness** from any observer (*"after `m` had come to rest with respect to `c`, `m`'s physical body was absent from `c`"*).

Together these three rules guarantee **S1**: no two incompatible machines' stopping envelopes ever touch the same cell simultaneously. `formal/smt/authority_inductive.py` proves S1 as an inductive invariant (252 obligations in the decidable Bernays–Schönfinkel fragment) for **unbounded** numbers of machines, cells, and grants—across arbitrary planner requests, message loss, duplication, delay, reordering, silent machines, and process restarts with or without durable journals. Every step of the reference kernel is checked directly against the proved transition relation.

Who receives cells first, who yields, and what peers promise one another in dialogue belong to the **policy layer** above this kernel. Policy governs liveness and throughput; nothing it says or does can violate S1.

## Motivation

- **Planners are untrusted.** An LLM planner may request any cell at any time, forget a prior instruction after context compaction, stall for tens of seconds, or falsely claim in natural language that it has cleared a zone. Safety must hold without trusting planner utterances. Under this RFC, natural-language dialogue carries zero spatial authority; an attestation is a statement by the trusted gate that it has dropped its grants and stands outside the cell.
- **Ownership records alone do not guard physical space.** Mutual exclusion and fencing tokens protect the arbiter's state from stale clients; they do not remove a halted machine's steel body from the ground. When a lease expires while a machine is stopped inside a zone, no second machine may enter until absence is established (RFC-0003's custody principle).
- **Pre-registered zones are not enough.** RFC-0003 guarded named conflict zones (such as loading bays). On an open work site, machines meet on haul roads, turnouts, and grading pads anywhere on the ground. Partitioning the site into a shared cell configuration applies one uniform rule everywhere without distributing mutable zone tables at runtime.
- **Silent machines must be recoverable without human intervention.** When a machine's computer crashes or loses radio connectivity, its gate cannot send an attestation. Under this RFC, a single post-freeze sight (`AuthorityWitness`) from a peer machine's sensor, a site sensor, or a human operator suffices to unbind the cleared cells—even if delivered late, duplicated, or out of order.
- **Wall clocks cannot be trusted not to jump.** Field computers synchronized over NTP may step forward or backward mid-operation. This RFC never relies on synchronized time-of-day clocks (Section 5).

## Background

Terminology matches `formal/smt/authority_inductive.py`:

- **Cell**: One element of the site's ground partition. The proof assumes no particular geometry (regular grid, polygons, or atomic intersections of regions). The reference implementation uses a square grid (`cells.Grid`: origin, cell pitch, width, height) numbered identically by the arbiter and all gates.
- **Stopping envelope** `occ(m, c)`: Cell `c` is touched by machine `m` between now and full rest if full braking were commanded now (including actuation delay). This is a physical fact about the machine, not an estimate; the gate inflates its envelope by its localization uncertainty bound so the true stopping envelope stays inside held cells.
- **Body** `body(m, c)`: Cell `c` is currently touched by `m`'s physical structure (the quantity observable by external sensors).
- **Planner**: The component choosing motions (LLM, human operator, or script). Untrusted by the kernel.
- **Gate**: The trusted component on machine `m` interposed on the command path to the drives so the planner cannot bypass it.
- **Roster**: The closed set of machines permitted on the site.
- **Incompatibility**: Any two distinct machines are incompatible in every cell unless explicitly joined there by the site (Section 7).
- **Safety property S1**: For every cell `c` and every pair of machines incompatible in `c`, their stopping envelopes never touch `c` at the same instant.

Assumptions relied upon by the kernel (checked or enforced outside the state machine):

| ID | Assumption |
|---|---|
| A1 | Drive actuators obey their gate, and the gate bounds the cells touched by its true stopping envelope (including localization margin). |
| A2 | Every accepted witness report is sound with respect to `body` (including sensor and geometric margins: if it reports `m` absent from `c`, `m`'s body was not in `c` at measurement time). |
| A3 | Once `m`'s last usable authority for `c` ends, `m` comes to rest with respect to `c` within `brake` milliseconds (and is not moved outside the gate). |
| A4 | A gate uses a grant only while that grant is valid in true time (enforced via Section 5). |
| A5 | Sender identity is authentic (`m`'s gate vs. arbiter), and `(epoch, grant_number)` pairs are never reused. |
| A6 | Across a normal gate restart, the gate preserves its `epoch` and per-cell attestation numbers on durable storage (loss of durable state is handled explicitly in Section 6). |

This RFC complements—and never replaces—ADR-003's independent safety channel (hardware emergency stop, local obstacle/person detection, watchdog stop arbiter).

## Detailed Design

All timestamps are integers in milliseconds. Deployment configuration fixes the roster, cell grid, and timing constants `eps`, `brake`, `max_life`, and `register_wait`, identified on the wire by `AuthorityFrame.config`.

### 1. Arbiter: `bound` table and grants

- The arbiter's sole safety table is `bound[(m, c)]`, storing the latest `expiry` among all grants issued for `(m, c)` (the time after which nothing issued to `m` for `c` remains valid).
- On request, the arbiter issues a grant only when the site is `"open"` (Section 6) and no machine incompatible with `m` in `c` is currently in `bound`.
- Before any grant message leaves, `(m, c)` is updated in `bound` and fsynced to the arbiter's journal (both file contents and directory entry). If journaling fails, no message is sent and the arbiter reloads its state from disk before taking any further step.
- Each grant carries `id = (epoch, number)`, `expiry`, and per-cell `seen[c]` (the last attestation number from `m` for `c` that the arbiter had processed). Lifetimes must be integers strictly greater than `2 * eps` and are capped at `max_life`.
- There is only one grant kind: renewal is simply a new grant, and revocation is never unilateral (authority ends only by expiry or gate attestation).

### 2. Gate

- A gate permits its stopping envelope to expand into cell `c` only while it holds a grant for `c` and its own clock reads less than that grant's `expiry - eps` (the expiry converted to the gate's clock, Section 5). Exiting a cell is always permitted; if a grant expires while halted, the machine remains at rest where it stands.
- A gate accepts a grant for cell `c` only if the grant's epoch is not older than the latest epoch the gate has heard of and `grant.seen[c]` equals the gate's own latest attestation number for `c`.
- Hearing a strictly larger `epoch` (in a grant, a register call, a bound summary, or a renewal) causes the gate to drop all held grants and reset its per-cell attestation numbers to `0` for the new epoch.
- When a gate process stops, all held grants are dropped (halting the drives), while `epoch` and attestation counters remain on disk.

### 3. Attestation

- When `m`'s stopping envelope is outside `c`, `m`'s gate may drop all grants for `c`, increment its attestation counter `said[c]` by `1`, fsync the counter to disk, and send `AuthorityAttestation(epoch, said)`. If disk persistence fails, the new number is uttered in no message (the gate says nothing until the write has succeeded).
- When the arbiter receives an attestation in its current `epoch` with `number > seen[(m, c)]`, it sets `seen[(m, c)] = number` and deletes `(m, c)` from `bound`. Duplicate or stale numbers are idempotent no-ops.
- Because every grant echoes `seen[c]` and the gate requires equality with its own counter, **any grant issued before the arbiter processed the gate's latest attestation is rejected at the gate regardless of network reordering**.
- Unacknowledged attestation numbers are carried again in `AuthorityRequest.said`, recovering automatically from lost attestation packets.

### 4. Witness (post-freeze sight inheritance)

- `AuthorityWitness(machine_id=k, cells, since_ms)` states that measurements taken entirely at or after `since_ms` showed no physical body of `k` in `cells`. Any observer (a peer gate's LiDAR, a site sensor, or an operator) may emit it.
- The arbiter unbinds `(k, c)` if and only if `since_ms <= now` and `since_ms >= bound[(k, c)] + brake + eps` (the **freeze horizon**). After that horizon, `k` had already come to rest for `c` (A3) and cannot re-enter `c` without a new grant—which would have advanced `bound[(k, c)]` past `since_ms`.
- Consequently, post-freeze absence is a **monotonic (stable) property**: witnesses may arrive late, twice, out of order, or be combined across multiple observers. What is compared against the freeze horizon is the **oldest measurement time** `since_ms`, never arrival time.
- An observer reads its local clock, together with that clock's `timeline`, *before* acquiring the sensor frame, and hands that reading on with what it saw. A gate converts the reading to the arbiter's timeline (Section 5); if the reading is not of the gate's current timeline (the host was suspended after the observation), or it lies too far in the past to be converted within `eps`, no witness is sent.
- A machine still braking in front of an apparently empty cell proves nothing: the `brake` term in the freeze horizon is essential (removing it yields a collision in five steps of the model).

#### 4.1 Discharging A2 via shape-pose sieve certificates and active witness planning

Assumption A2 requires that an accepted `AuthorityWitness` report a machine absent from cell `c` only when no feasible physical pose of that machine can touch `c`. The reference SDK provides two purely geometric/planning modules above the kernel to discharge A2 from post-freeze free-space ray segments without trusting object detectors or planner assertions:

- **Shape-pose sieve certificate** (`cap_sdk.authority.sieve`): Given a discretized rigid or multi-part machine shape inflated for discretization pitch, yaw-bin width, attitude tilt, and ground tolerance into conservative inner solid slabs (`Inner`) and outer/sweep envelopes (`Outer`), plus a state-based grow-only CRDT counter of free-ray voxel traversals measured at or after the peer's freeze horizon (`Evidence`), 2D/3D FFT cross-correlations eliminate every discretized pose whose inner solid is pierced by at least `thr` distinct free rays and mark cell `c` certified iff no surviving pose's outer/sweep envelope intersects `c` (including all sub-voxels when the sieve runs on a finer sub-grid of the authority grid). Under bounded independent per-ray false-free rate $p_{\mathrm{err}}$, `required_distinct_rays` selects the multi-ray threshold bounding mission-wide false-clearance probability below a specified risk budget $\delta$.
- **Refusal-driven active witness planning** (`cap_sdk.authority.witness`): When requested goal cells remain uncertified because terrain or obstacles occlude a silent peer's frozen region, adjoint 2D FFT correlations over the blocked goal cells identify the surviving culprit poses and produce a 3D/2D witness-importance field ranking which unobserved voxels eliminate the most culprit poses when pierced by a free ray. Monotone submodular greedy selection (`plan_active_witness`) then chooses safe observer viewpoints—inside the requesting machine's or a cooperating peer's currently held authority cells—to acquire the missing post-freeze sight and unbind the blocked cells via `AuthorityWitness`.

### 5. Monotonic timelines and clock-offset measurement

- Every process reads only a local clock that runs and is never set (the reference implementation reads `CLOCK_MONOTONIC_RAW`). Each continuous run of such a clock is named by a `timeline`: one boot of one host, ending early when the host is suspended (the counter stands still during a suspension, so readings before and after it are not on one line; the reference implementation gives the line a new name whenever the accumulated suspend time has grown by 1 ms or more).
- All wire timestamps are expressed on the arbiter's `timeline` (`AuthorityFrame.timeline`).
- A gate measures its offset to the arbiter's clock with `AuthorityClockProbe(probe, t1)` and `AuthorityClockReply(probe, t1, t2, t3)` received at `t4`. Whatever the two network delays were, the estimate $((t_2 - t_1) + (t_3 - t_4))/2$ is within $((t_4 - t_1) - (t_3 - t_2))/2$ of the true offset at `t4`, plus what the two clocks can drift apart between `t1` and `t4` (a reply that was long in the making measures little, however well its readings fit). The bound then grows by the drift over the age of the sample. The reference implementation allows each clock a rate error of 200 ppm and counts elapsed time on the slower clock. An arbiter that answers at once may put one reading into both `t2` and `t3`.
- Probe numbers start from a fresh 62-bit random number whenever a gate starts measuring (at start, and on a new timeline of its own). After a reboot a host's clock passes through the same readings again; the random start keeps a reply to a probe of the previous boot from being taken for a reply to the current one.
- A gate converts a time only while its error bound is within `eps`, and only if the time lies within `max_life + 2 * eps` of the present (a fresh grant's expiry, a recent observation): the measured offset is the offset *now*, and a time farther away is off by the drift in between. The bound includes the drift over that window in advance. A message carrying a time that cannot be converted is treated as lost, which can only stop a machine.
- The instant a site starts is read off a clock, so "nothing was authorized before it" is taken `eps` late.
- When a host resumes on a different `timeline`, the times it kept mean nothing on the new clock. The arbiter replaces every kept time by the latest it can have been, `now + max_life + 2 * eps`, and continues. A gate treats the grants it held as gone, measures the arbiter's clock anew, and waits as after a restart (Section 6).

### 6. Crash recovery and epochs

Arbiter:

- **Journal intact, same `timeline`**: Resume directly.
- **Journal intact, new `timeline`**: Replace the kept times as in Section 5 and continue. Nothing was forgotten, so no machine has to be asked where it stands.
- **Journal lost**: Start a new **epoch**. An epoch number must be larger than every earlier one and equal to none. The reference implementation builds every epoch number the same way: the time of day in seconds (32 bits) above 31 random bits, and, where that second is not past the second of the latest epoch it knows of (its own, or one named by a gate), the second after that one. If the time of day was set back and a gate names a larger epoch than the arbiter's own, the arbiter starts over with a number built this way. It never takes a known number plus one: every later arbiter without a journal that hears the same message would arrive at that same number, and reusing an epoch lets attestations and registrations of the earlier one take effect in the later. Two epochs can coincide only if their seconds coincide (two starts in one second, or a time of day that was set back) and their 31 random bits are equal.
  In the new epoch the site is closed and nothing is granted. After `max_life + 3 * eps` every earlier grant has ended. The arbiter then asks every gate where its machine stands (`AuthorityRegisterCall`) and binds the cells of each answer (`AuthorityRegister`; a machine standing in no cell answers with none, and that it answered is journaled). A machine that does not answer within `register_wait` is bound in **every** cell. When every machine of the roster is accounted for, the site opens. No machine has to move.
- **Journal content unreadable**: Treated as a lost journal. Only a last record that was being written when the process stopped may be left unread (nothing based on it has left the arbiter; if all of it reached the disk it may also be replayed, which is the same as losing every message of that step). Continuing from the readable part when an earlier record is unreadable would lose the `bound` entries of grants already issued. A journal that exists but cannot be opened now (a transient fault) is not a lost journal: the arbiter does not start on it.
- A machine bound in every cell is unbound by its gate's attestations if the gate is alive, and by witnesses if it stays silent.

Gate:

- **Durable counters intact**: The held grants are gone; `epoch` and the attestation numbers continue. The cells the drive was last admitted into (Section 9) are not on disk. A gate that stops leaves its drive without an answer, so the machine brakes, and no command is admitted that needs longer than `brake` to come to rest from (Section 9). The gate therefore says nothing about where its machine stands (no attestation, no registration) and requests nothing until `brake + 2 * eps` has passed since its start. After that it takes the stopping envelope its planner has **observed**: the planner reads the gate's clock (with its `timeline`) before it reads the machine's pose and hands that reading to the gate with the envelope, and the gate uses only envelopes whose reading is of the current timeline and not earlier than the end of the wait. The same wait applies after the gate's host resumes on a different `timeline`.
- **Durable counters lost** (including the first start of a site): The predecessor's attestations may still be in flight and its grants may still be valid; the new gate knows neither. It acts on nothing and says so with `AuthorityLost(nonce)` (a 62-bit random number naming this start). The arbiter begins a new epoch exactly as after losing its own journal and answers `AuthorityRenewed(nonce, epoch)`; the gate enters that epoch and accepts nothing of an earlier one.

Across epochs: attestation numbers are counted within an epoch; the arbiter ignores attestations and registrations of any other epoch; a gate accepts no grant of an older epoch. Witnesses need no epoch (a later arbiter binds nothing before its wait is over, so every earlier witness is too old to count).

### 7. Cooperating machine pairs (`Join` / `Part`)

- Certain tasks require two machines to share cells intentionally (e.g., an excavator and the carrier it is loading at a loading slot, where relative motion is governed by their skill handshake). `Arbiter.join(m, n, cells)` marks `(m, n)` compatible in `cells`.
- `Join` is always safe to add. `Arbiter.part(m, n, cells)` restores incompatibility in each cell `c` **only while the site is open and at most one of `m`, `n` is currently in `bound` for `c`** (returning any remaining cells as still joined until one machine vacates and attests).
- A journal-less restart clears `joint` (failing conservative by refusing more).

### 8. Request and release policy (non-safety, interoperability)

- On each planner beat, the gate sends `AuthorityRequest(cells, ahead, life_ms, epoch, said)` where `cells` covers the current stopping envelope and `ahead` orders upcoming path cells nearest-first.
- The arbiter grants all unblocked cells of `cells` plus the longest unblocked prefix of `ahead` (preventing a waiting machine from hoarding cells past a blockage), returning `AuthorityRefusal` with per-cell `AuthorityBlockers` for the rest.
- Gates release unneeded cells via `AuthorityAttestation` after a short holdback, renew grants below half remaining life, and answer periodic `AuthorityBound` summaries by attesting any bound cells they neither occupy nor hold grants for. A release that was lost is thereby made again, and a machine that was bound in every cell says where it is not.
- A gate keeps, for people and planners to read, why its machine cannot move (waiting for a new epoch; waiting for the machine to have come to rest after a start; the arbiter's clock not measured; which machines block how many cells). Nothing is decided by it.

### 9. Gate-to-drive doorway (`GateNode.admit`)

Requirements on a gate implementation. The drive asks its gate before writing each command.

- The question is: *"If this command is written now and a stop is written at the next question, are all cells that the stopping envelope can touch until the machine is at rest mine until then?"* (including actuation delay, acceleration limits, and the longest interval between questions). The gate answers without waiting for its journal or for any message.
- If they all are, that set of cells becomes the drive's last-admitted set. Otherwise the drive stops (it may ask again for a slower command; a stop is never refused). A drive at rest asks only for the cells it stands in, so that the rest of what it was admitted into can be given back.
- An admitted command is valid only for the longest interval between questions: without a next answer in that time the drive stops. No command is admitted whose time to rest exceeds `brake`. Hence a machine is at rest within `brake` of the last command it was admitted, whatever becomes of its gate (Section 6 relies on this).
- **Where the machine stands** is the union of the stopping envelope its planner last observed and the cells the drive was last admitted into. The planner's observation can be older than the drive's latest command, so the former alone is not enough.
- Before a gate says where its machine is not (an attestation) or where it is (a registration), it withdraws the cells it gives up from the drive's view and reads where the machine stands, as one step with respect to the drive's questions: a command admitted before that step is included in what the gate says, and a question after it is refused.

### 10. Ground outside the cell grid

- While every machine's circular footprint center remains on the convex cell grid, two overlapping footprints always share at least one grid cell along the segment joining their centers; drive commands that would carry a center off the grid are refused.

### Proto schema changes

Additive extension (`proto/cap/v0/core/authority.proto` + field `AuthorityFrame authority = 60` in `CapFrame.body`, compliant with ADR-008):

| Message | Direction | Purpose |
|---|---|---|
| `AuthorityRequest` | Gate → Arbiter | Request `cells` + ordered `ahead` for `life_ms`, re-sending unacknowledged `said` counters |
| `AuthorityGrant` | Arbiter → Gate | Timed grant `(epoch, number)`, `expiry_ms`, per-cell `seen` |
| `AuthorityRefusal` | Arbiter → Gate | Structured refusal reason and per-cell blocking `machine_ids` |
| `AuthorityAttestation` | Gate → Arbiter | Numbered release `(epoch, said)` |
| `AuthorityWitness` | Gate → Arbiter | Post-freeze absence observation `(machine_id, cells, since_ms)` |
| `AuthorityBound` | Arbiter → Gate | Periodic summary of cells in which the recipient is `bound` |
| `AuthorityRegisterCall` / `AuthorityRegister` | Arbiter ↔ Gate | Post-loss standing-cell query and response |
| `AuthorityLost` / `AuthorityRenewed` | Gate ↔ Arbiter | Gate durable-state loss notice and fresh epoch assignment |
| `AuthorityClockProbe` / `AuthorityClockReply` | Gate ↔ Arbiter | Monotonic clock offset and RTT bound measurement |

### Wire compatibility

- Receivers unaware of `CapFrame.authority` ignore field `60`; deployments with authority disabled are unaffected.
- Mismatched `config` fingerprints, unknown machines, or unconvertible timestamps are dropped (equivalent to packet loss, which can only stall motion).

## Formal verification

`formal/smt/authority_inductive.py` models machines, cells, and grant IDs as uninterpreted sorts over 11 relations (`occ`, `body`, `rest`, `usable`, `inflight`, `att`, `wit`, `valid`, `bound`, `newer`, `inc`) plus site open/closed state and 21 transitions:

- **Unbounded SMT proof**: `Init => Inv` and all $21 \times 12 = 252$ step obligations `Inv & Action => Inv'` are proved UNSAT (negation) in Z3 within the decidable Bernays–Schönfinkel class. Dropping each of the 15 core guard clauses individually breaks inductiveness.
- **Exhaustive small-instance exploration** (`formal/smt/authority_explore.py`): Executing the exact same transition table on 2 machines, 1 cell, and 2 grant IDs explores 467,048 reachable states with all 21 actions firing and 0 invariant violations; dropping any of the 15 guards yields a concrete S1 collision trace in 1–14 steps.
- **Lean 4 kernel mechanization** (`formal/lean/`): Zero-dependency, `sorry`-free Lean 4 (`CapAuthority`) proofs of (i) unbounded-fleet safety `reachable_safe` across all 21 transitions and Impossibility Theorem T2 (`CapAuthority/Kernel.lean`), (ii) Shape-Pose Sieve soundness, CRDT monotonicity, and tightness discharging A2 (`CapAuthority/Sieve.lean`), and (iii) symmetric RTT probe offset bounds, gate `expiry - eps` cutoff (A4), witness freeze horizon `bound + brake + eps`, and post-restart waits (`CapAuthority/Timed.lean`).
- **Real-time clock-drift & small-fleet progress verification** (`formal/smt/authority_timed.py`): Proves continuous/integer clock-drift obligations in Z3 (catching all 6 margin-removal mutations) and exhaustively model-checks prefix-ordered corridor contention and occluded silent-peer active-witness recovery for deadlock freedom and 100% finite-step progress.

## Reference implementation and conformance

Implemented in `cap-reference` under `python/cap_sdk/authority/`:

- **Step-by-step model refinement** (`python/tests/authority/check_refinement.py`): Across 3,000 adversarial schedules of 2,500 events each (packet loss, duplication, reordering, clock error up to `eps`, gate/host restarts, out-of-roster peers, journal loss, `join`/`part`, stale witnesses), every concrete kernel step maps to a guard-enabled step of the proved formal model with 0 discrepancies and all 21 formal actions exercised; all 31 single-rule mutations are caught.
- **Fault-injected site simulation** (`python/tests/authority/site_sim.py`): 2, 3, 5, and 8 machines drive between goals under independently drifting clocks, a network with delay, loss and duplication, host crashes, link cuts, and restarts of the arbiter and of gates (with their journal, on a new timeline, and without a journal). S1 is judged on the simulated world's own stopping envelopes. In 896 runs of 700 s (96 of them with every message passed through its wire bytes) S1 was never violated.
- **Process rules** (`test_node.py`, `test_journal.py`, `test_clock.py`, `test_codec.py`): grants along the way in order, lost releases made again, epochs after a lost journal, machines bound in every cell, the doorway of Section 9, the waits after a restart and on a new timeline, write failures at the arbiter and at a gate, unreadable journals, a file name that did not reach the disk, the clock-offset error bound and its conversion window, replies to probes of an earlier boot, observations made before a wait or on another timeline. `test_rules_needed.py` removes each of 45 such rules in turn from a copy of the package and checks that the test written for it then fails.
- A node reports the model actions of each step to a recorder. The recorder is called in the middle of a step and must not make the node begin another; such a call is refused.

Proposed additions to `cap-conformance`: refusing a request for a cell in which an incompatible machine is bound; `bound` journaled before the grant; a gate rejecting a grant whose `seen` does not match; duplicate attestations and attestations of another epoch ignored; witnesses older than the freeze horizon ignored; the wait and registration after a lost journal; a gate without durable state staying still until a new epoch; a restarted gate neither attesting nor registering for `brake + 2 * eps`, and not using an envelope observed before the end of that wait; an arbiter whose time of day was set back not taking the epoch after the one a gate names. A run's record (its sequence of model actions) can be checked by replaying it on the model, as the refinement check above does.

## Relationship to RFC-0003

| Aspect | RFC-0003 | RFC-0004 (this document) |
|---|---|---|
| Spatial unit | Pre-registered named conflict zones (distributed table) | Site-wide cell partition fixed in deployment config |
| Grant model | Resource grant + one-shot entry permit | Single timed cell grant |
| Custody tracking | Separate holder vs. custody states | Unified `bound(m, c)` relation |
| Vacancy evidence | Reported pose envelope | Gate numbered attestation or any observer's post-freeze witness |
| Clock model | Relative rate bound $\rho$, request-relative permit window | Offset bound `eps` on monotonic timelines measured via RTT probes |
| Crash recovery | Boot IDs and generations | Unified `epoch` scoping both grants and attestation counters |
| Designated succession (G1/G2) | Built into handover primitive | Delegated to the policy layer above the kernel |

## Alternatives considered

- **Unbinding on lease expiry alone**: Unsafe whenever a machine halts inside the cell.
- **Unbinding on self-reported localization**: Fails open under localization bias + packet loss; here position/sight is used only in `Witness` after `brake`.
- **Peer-only token passing without an arbiter**: Loses the single `bound` table and unbounded proof simplicity; peer negotiation works cleanly as a policy layer above the arbiter.
- **Relying on ordered streams instead of numbered attestations**: Breaks across reconnects and restarts.
- **Relying on NTP wall-clock sync**: Vulnerable to clock steps mid-grant.

## Unresolved questions

- **Liveness and peer-commitment policy RFC**: Fair ordering, deadlock resolution, and registering peer commitments above the safety kernel.
- **Continuous-kinematic 3D arm envelopes**, **unbounded-tail localization distributions**, and **replicated arbiters** (beyond the conservative multi-part slab sieve in `cap_sdk.authority.sieve`).
