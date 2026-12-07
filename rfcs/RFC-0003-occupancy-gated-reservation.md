<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# RFC-0003: Occupancy-gated reservation — entry permits, custody and vacancy

> **Superseded by [RFC-0004: Authority kernel — leased, custodial authority over cells of space](./RFC-0004-authority-kernel.md).**
> RFC-0003 established the custody principle and occupancy-gated entry permits over pre-registered named conflict zones. [RFC-0004](./RFC-0004-authority-kernel.md) supersedes RFC-0003 by generalizing custodial spatial authority to a site-wide cell partition with a unified `bound(m, c)` relation, epoch-scoped numbered gate attestations, post-freeze witnesses (`AuthorityWitness`), and monotonic-timeline RTT clock-offset bounds, mechanized in Lean 4 (`formal/lean/`) and Z3 (`formal/smt/`). This document is retained as the historical specification accompanying `formal/tla/OccupancyHandover.tla`, `formal/tla/PermitTiming.tla`, `formal/tla/ZoneTable.tla`, and `formal/smt/occupancy_inductive.py`.

| Field | Value |
|---|---|
| RFC | 0003 |
| Title | Occupancy-gated reservation: entry permits, custody and vacancy |
| Author(s) | R-Okauchi (`@R-Okauchi`) |
| Status | Superseded |
| Superseded by | [RFC-0004](./RFC-0004-authority-kernel.md) (`Authority kernel: leased, custodial authority over cells of space`) |
| Created | 2026-11-11 |
| Last Updated | 2026-12-07 |
| Related ADR | ADR-008 (versioning: v0 is additive-only) |
| Related Discussion | (TBD) |
| Reference Implementation | `cap-coordination-kit` v0.2.0 (`occupancy.py`, `entry_gate.py`, `occupancy_conformance.py`, `scheme_trial.py`); formal models `formal/tla/OccupancyHandover.tla`, `formal/tla/PermitTiming.tla`, `formal/tla/ZoneTable.tla`, `formal/smt/occupancy_inductive.py`, results in `formal/tla/family/` |

## Summary

Logical reservation ownership (who holds a resource record) and physical spatial occupancy (whose machine body stands inside that space) are distinct facts. Baseline `v0` `Reservation` and `Handover` govern logical ownership alone and do not prevent a second machine from entering when a previous holder has released its reservation or had its lease expire while still physically standing inside the zone. This RFC specifies reservation semantics whenever a resource is bound to a physical **conflict zone**: (1) a one-shot **entry permit** obtained immediately before crossing the zone boundary; (2) placing the outgoing holder into **custody** upon release, expiration, or handover until physical vacancy is confirmed; (3) monotonic-clock permit lifetime measurement; (4) arbiter crash-recovery and restart waits; (5) grant-end notifications when a grant is terminated by another party's action; and (6) an onboard **entry gate** required on the machine command path. Wire extensions are strictly additive under ADR-008, and the v0.2.0 reference kit encodes all fields over existing `v0` wire messages (see "Wire encoding" below).

## Motivation

- Fencing tokens (`grant_epoch`) protect the arbiter's logical state against stale client requests, **not** against where a halted or disconnected machine's steel body is physically standing. Both release-on-finish mutexes and leases without vacancy confirmation admit a second machine into an occupied zone. Across the 90 protocol design variants evaluated in `formal/tla/family/`, all 8 variants satisfying safety properties S1–S3 when a site coordinator may reclaim or transfer a zone on a holder's behalf share three essential mechanisms: **centralized arbitration, a timed entry-permit gate, and custody release only after confirmed physical vacancy** (proved for unbounded numbers of machines in `formal/smt/occupancy_inductive.py`).
- Empirical evaluation of earlier coordination implementations demonstrated concrete physical overlaps caused by three design flaws: machine-side vacancy checks failing open on timeout, lease expiration governed purely by wall/time windows, and the absence of an actuator-path gate checking authority at the instant of boundary crossing.
- Because callers (the Site Agent planner or onboard tactical agent) may be untrusted language models, safety invariants must hold under arbitrary caller requests by fixing deterministic rules at the arbiter and the onboard entry gate.

## Background

Terminology matches `formal/tla/OccupancyHandover.tla`:

- **Conflict zone**: A physical region bound to a `resource_id` that incompatible machines must never occupy simultaneously. Equipped with a symmetric **compatibility relation** (e.g., in a loading bay, two haul trucks are mutually incompatible, whereas the loading excavator is compatible with the haul truck currently holding the bay).
- **Safety properties**:
  - **S1**: No two incompatible machines physically occupy the same conflict zone simultaneously.
  - **S2**: Every machine physically inside a conflict zone is tracked by the arbiter as either the current holder or in custody.
  - **S3**: No machine enters a conflict zone using authority superseded by a subsequent grant.
- **Liveness and succession guarantees**:
  - **G1**: While a designated succession is pending, zone ownership never becomes empty.
  - **G2**: A designated succession transfers ownership exclusively to the designated successor.
  - **G3**: Every waiting machine eventually enters under weak fairness.
  - **G4**: A halted holder eventually either recovers or loses its reservation.

## Detailed Design

The rules below are normative for every resource bound to a conflict zone. Resources without an associated conflict zone retain baseline `v0` reservation behavior.

### 1. Entry permit

- Before crossing into a conflict zone, a machine MUST obtain an **entry permit** from the arbiter. Each permit authorizes **at most a single entry**.
- The arbiter issues an entry permit if and only if: (a) the requesting machine is the current holder of the resource, (b) the arbiter's post-restart guard window (Section 4) is open, and (c) no machine incompatible with the requester is currently in custody. *(Checking that no incompatible machine has a currently counted permit is also valid, though derivable from the custody invariant in Section 2; removing that redundant conjunct preserves inductiveness in the unbounded Z3 proof.)*
- Permit lifetime (nominal validity `T` and relative monotonic clock-rate error bound `ρ`, both fixed in deployment configuration):
  - The machine treats a permit as usable for at most `T(1 − ρ)` on its own monotonic clock **measured from the instant it sent the permit request** (never from the instant it received the reply). Crossing initiation is permitted only while at least `δ_entry(1 + ρ)` of usable time remains (`δ_entry` being the upper bound from gate decision to boundary crossing).
  - The arbiter counts an issued permit as "potentially usable" for `T(1 + ρ)` on its own monotonic clock measured from the instant of grant.
  - Together, these two bounds guarantee that the real-time interval during which the machine may exercise the permit is strictly contained within the real-time interval during which the arbiter counts it (`formal/tla/PermitTiming.tla`: request-send-anchored timing holds; reply-receipt-anchored timing and `ρ`-unadjusted timing both admit counterexamples).
  - Wall-clock time MUST NEVER be used to measure permit lifetimes. Upon any machine process restart, all locally held permits are discarded.

### 2. Custody and vacancy confirmation

- Whenever a holder releases a reservation, has its reservation expired, or transfers ownership via handover, the outgoing holder enters **custody**.
- A machine leaves custody if and only if **both** conditions hold (**the custody rule**):
  - **(a)** the arbiter confirms physical vacancy of that machine outside the conflict zone, and
  - **(b)** zero entry permits previously issued to that machine for that zone are still counted as potentially usable by the arbiter.
  *(Omitting condition (b) creates a 7-step safety counterexample found during unbounded proof construction: if the Site coordinator releases, hands over, or expires a reservation while the outgoing machine is temporarily disconnected outside the zone, the arbiter confirms vacancy while an unexercised permit is still live, allowing the disconnected machine to enter afterward untracked.)*
- Physical vacancy is confirmed against a conservative deterministic envelope: the machine's reported pose inflated by
  `ε + v_max · (pose_age + comm_delay) + d_brake`
  must lie completely outside the conflict zone. Missing poses or pose ages exceeding the staleness bound MUST be treated as *not vacant*. Here `ε` is fixed from the localization subsystem's specified error bound (never estimated optimistically from recent sample residuals).
- Deployments MAY require `k` consecutive observations—each derived from a strictly fresher pose report—all lying outside the zone before confirming vacancy (`k` configurable, default `1`). For unbounded-tail localization errors this reduces false-vacancy probability, though temporal error correlation limits the gain (at autocorrelation `0.9`, `k = 3` reduces required spatial margin by only ~10%). Confirmation audit records log both observation count and pose age.
- While any incompatible machine remains in custody, the arbiter issues neither a new reservation grant nor an entry permit.
- Logical release requests themselves are always accepted immediately: even if an untrusted caller releases prematurely while still inside the zone, custody blocks any incompatible machine from entering until physical exit is confirmed.

### 3. Expiration

- When a holder falls silent, the arbiter MAY expire its grant **only after** zero entry permits issued to that holder remain counted.
- An expired holder transitions into **custody** (Section 2). Expiring a lease without placing the holder into custody violates both S1 and S2.
- The clock-rate assumption (`ρ` in Section 1) is required via custody condition (b) across **every** scheme in which the Site coordinator may reclaim or transfer a zone on a holder's behalf—even when timeout expiration is disabled. In deployments unable to bound `ρ`, the Site coordinator MUST NOT unilaterally release or transfer a holder's zone; release must await explicit holder confirmation or manual operator clearance.

### 4. Arbiter crash recovery and restart

- Every grant, handover, and entry permit MUST be written and `fsync`ed to a durable journal before taking effect or leaving the arbiter. If journaling fails, the request is refused.
- `grant_epoch` is structured as a `(boot_id, generation)` pair, where `boot_id` is a fresh random identifier per arbiter boot and `generation` increments monotonically within each boot.
- When restarting **with an intact journal**, the arbiter restores holders, custody sets, generation counters, and counted permits (resetting each restored permit's remaining arbiter count window conservatively to a full `T(1 + ρ)` from recovery time).
- When restarting **without a journal (journal loss)**, the arbiter closes all conflict zones, waits `T(1 + ρ)` on its monotonic clock so all pre-crash permits expire, and then confirms physical vacancy of every known machine before reopening. This `T(1 + ρ)` wait is mandatory even with random `boot_id`s because disconnected machines unaware of the restart continue honoring unexpired pre-crash permits.
- The durable journal MUST also record whether zones are currently closed in a post-loss recovery wait. If the arbiter restarts *again* while closed in a recovery wait—regardless of whether the intermediate journal survived—it MUST remain closed and restart both the `T(1 + ρ)` wait and vacancy confirmation from scratch. *(Discovered on 2026-11-13 in the two-restart mixed-journal TLC model: an intermediate journal written during the wait lacks pre-loss occupancy records, so trusting it on a second restart prematurely reopens the zone while a pre-loss holder still stands inside.)*

### 5. Designated succession and grant-end notification

- When a work plan designates the next successor machine, release or expiration executes atomically as a single-step handover to that designated successor (ownership never becomes empty, satisfying G1, while the outgoing holder enters custody). Requests from non-designated machines are refused (satisfying G2).
- Whenever a grant ends due to an action by someone other than the holder itself (coordinator release, handover, or expiration), the arbiter sends an unsolicited grant-end notification carrying the terminated `grant_epoch`. Upon receipt, the former holder discards cached grant state and permits for that epoch. Because notifications may be lost on the network, the onboard gate MUST rely on bounded-lifetime entry permits rather than cached grant state alone.

### 6. Onboard machine entry gate

Normative requirements on the machine implementation. The entry gate MUST sit directly on the drive-command execution path so no caller (including any onboard or remote LLM) can bypass it:

- Evaluates **every** drive command cycle (not merely once upon initial zone entry), enforcing an upper bound `τ_check` between consecutive gate evaluations.
- Evaluates the **full stopping envelope**: all points reachable before full rest if the current command executes for one `τ_check` cycle and maximum braking is commanded at the next check (accounting for actuation latency, acceleration/braking bounds, and `τ_check`). Any command whose stopping envelope intersects an unauthorized conflict zone MUST be scaled down in speed or blocked; straight-line point lookahead is insufficient.
- Each approved command is valid for a single control cycle only; if the next gate check does not arrive within `τ_check`, the gate autonomously commands braking to rest.
- A machine standing inside a conflict zone without active authority—or whose link to the Site has been disconnected longer than its operational lease—permits **strictly outbound motion** exiting the zone.
- Logs the exercised `grant_epoch` on every boundary entry for conformance auditing.

### 7. Zone table — no grants or permits until gates acknowledge current zones

An onboard gate can keep a machine outside a conflict zone only if the gate knows that zone's geometry. To discharge the formal model's shared-zone assumption (`OccupancyHandover`), implementations enforce the **zone-table synchronization protocol** verified in `formal/tla/ZoneTable.tla`:

- Gates accept conflict-zone definitions **exclusively** from the arbiter's authoritative zone table—never from planner-writable channels such as `WorkOrder` parameters (non-interference auditing of an early prototype uncovered a path where planner work-order arguments shifted the gate's guarded region). Free-text `AgentDialogue` is strictly relayed and logged without mutating arbiter or gate state.
- The arbiter maintains a versioned zone table identified by `(boot_id, version)`, incrementing `version` whenever a zone is added or modified.
- The arbiter broadcasts the zone table to all heard machines, and each machine reports the `(boot_id, version)` currently enforced by its gate in every `Heartbeat` (state-based reporting heals packet loss automatically). A gate holding no table reports unset.
- A gate holding no zone table—or lacking valid localization—blocks **all** drive commands (failing closed rather than driving blindly through unknown zones).
- The arbiter issues neither a reservation grant nor an entry permit for a zone until **every** other known machine incompatible with entering that zone has acknowledged a zone table from the **current `boot_id`** containing the zone's current geometry.
- Gates discard zone tables from superseded `boot_id`s or older `version`s within the same `boot_id`.
- **Restart interaction**: When recovering with an intact journal, zones are restored into the initial table of the new boot. When recovering from **journal loss**, the arbiter MUST NOT broadcast a new (potentially empty) zone table until the `T(1 + ρ)` wait completes—otherwise a gate receiving an empty table under the new `boot_id` would drop pre-crash zone boundaries while another machine's pre-crash permit is still live (counterexample found by TLC).
- **Immutability while active & jitter hysteresis**: The arbiter refuses re-registration mutations to any zone that currently has a holder, a machine in custody, or a counted entry permit. Re-registrations within `0.1 m` (center and radius) of an existing zone are treated as idempotent no-ops without bumping `version`, preventing centimeter-level stationary GNSS jitter on a loading excavator from triggering continuous fleet-wide table re-acknowledgement stalls.
- Transport assumption: per-session streams preserve FIFO order (a machine restart opens a fresh stream).
- Residual deployment assumption: when a conflict zone is registered for the very first time, no incompatible machine is already standing inside it.

### 8. Identity

- Each transport session is bound to the authenticated identity of the connecting machine (e.g., mTLS certificate CN per ADR-006); requests, releases, or handovers naming a different `machine_id` are refused.
- Remarkably, **safety properties S1–S3 do not depend on sender identity for release/handover**: an unauthorized release or handover behaves identically to a coordinator-initiated release, placing the former holder into custody until physical vacancy and permit expiry are satisfied (Section 2). Identity is required for **availability** (preventing peers from grieving reservations) and **permit delivery authenticity** (ensuring permits cannot be forged or delivered to the wrong machine).

### Wire encoding (`v0`, zero schema changes)

The `v0.2.0` reference kit encodes the protocol purely over existing `cap.v0` fields:

| Semantic operation | `v0` wire encoding |
|---|---|
| Entry permit request | `ReservationRequest` with `reason = "entry_permit"`, `holder_id` = requesting machine |
| Entry permit grant | `ReservationStatus` with `state = GRANTED`, `reason = "entry_permit"`, `grant_epoch` = permit epoch |
| Entry permit denial | `ReservationStatus` with `state = DENIED`, `reason` = refusal explanation |
| Boot + generation epoch | `grant_epoch` (`uint64`): upper 32 bits = `boot_id`, lower 32 bits = monotonic `generation` |
| Zone table broadcast | Unsolicited `ReservationStatus` (empty `reservation_id` and `resource_id`), `reason = "cap.zone-table:" + JSON {boot, version, zones: [{resource_id, x, y, radius_m, compatible}]}` |
| Gate table acknowledgement | `Heartbeat.health` entry `"cap.zone_table" = "<boot>:<version>"` (omitted when gate holds no table) |
| Grant-end notification | Unsolicited `ReservationStatus` (empty `reservation_id`), `state = RELEASED` or `EXPIRED`, `holder_id` = outgoing holder, `grant_epoch` = terminated epoch |

### Proto schema changes (proposed, superseded before application)

To avoid overloading `reason` strings, the following strictly additive `v0.x` fields were proposed (superseded in practice by `proto/cap/v0/core/authority.proto` in [RFC-0004](./RFC-0004-authority-kernel.md)):

```protobuf
message ReservationRequest {
  // ...
  enum Kind { KIND_UNSPECIFIED = 0; KIND_RESERVATION = 1; KIND_ENTRY_PERMIT = 2; }
  Kind kind = N;                       // NEW
}

message ReservationStatus {
  // ...
  google.protobuf.Duration permit_valid_for = N;   // NEW: T, when this status is an entry permit
  repeated string custody = N+1;                    // NEW: machines not yet confirmed out (informational)
  bool grant_ended = N+2;                           // NEW: this status reports the end of a grant by another's act
}
```

### State machine changes

Adds the `Custody` and `HeldByNext` states to the resource ownership state machine:

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Held: Grant (no incompatible custody, no counted permit, guard open)
    Held --> Held: IssuePermit (holder only)
    Held --> HeldByNext: Transfer to the planned successor (sender into custody)
    Held --> Custody: Release / Expire (holder into custody)
    Custody --> Free: ConfirmVacant (envelope out of the zone, and no counted permit of the machine)
    HeldByNext --> Held: ConfirmVacant (sender out, and no counted permit of the sender)
```

### Wire compatibility

- Deployments without registered conflict zones are completely unaffected.
- Legacy machines unaware of entry permits never request permits; the arbiter falls back to grant-only behavior (providing only the weaker guarantees of the un-gated rows in the verification table below).
- Legacy receivers that treat `grant_epoch` as a flat `uint64` still observe monotonically increasing values within a single arbiter boot.

## Formal verification

Modeled in `formal/tla/OccupancyHandover.tla` (parameterized family of 90 protocol schemes) with full results recorded in `formal/tla/family/` and `formal/tla/RESULTS.md` across 2 machines, 3 generations, and 1 restart (all safe schemes additionally re-verified for 3 machines):

| Scheme | S1–S3 (Coordinator release, durable journal) | S1–S3 (Coordinator release, journal loss) | S1–S3 (Holder-only release, durable journal) | G1 & G2 | G4 |
|---|---|---|---|---|---|
| Mutex, release on finish | × | × | × | – | – |
| Mutex group, release on physical exit | × | × | ✓ | × | – |
| Lease with renewal and fencing token | × | × | × | – | – |
| Lease + physical vacancy confirmation | ✓ | ✓ | ✓ | × | ✓ |
| **Full RFC-0003** (queue, timed entry permit, custody until vacant, expiry into custody, designated successor) | ✓ | ✓ | ✓ | ✓ | ✓ |

- **Liveness G4** was verified in failure-injected runs without arbiter restarts (under weak fairness, a halted holder is eventually cleared).
- **Double-restart mixed-journal verification** (`--setting mixedSmall`, up to 2 arbiter restarts choosing non-deterministically between intact journal and journal loss on each restart, 2 machines, 2 generations): All 8 safe schemes satisfy S1–S3 (and the 4 designated-successor schemes also satisfy G1 and G2). Under the pre-2026-11-13 rule (reopening immediately whenever a readable journal file existed without checking whether it was written mid-wait), both Full RFC-0003 and Lease + Vacancy violated S1–S3 (`formal/tla/RESULTS.md`).
- **Necessity of assumptions** (across all 8 safe schemes under coordinator release): Dropping sound vacancy confirmation (A2), dropping the monotonic clock-rate bound (A4, even with an intact journal), dropping custody condition (b), or dropping the post-journal-loss wait (even with random `boot_id`s) renders **all 8 schemes unsafe**. Dropping sender identity on release/handover (A5) leaves **all 8 schemes safe** (and preserves G1/G2 on the 4 designated-successor schemes).
- **Unbounded-fleet SMT proof** (`formal/smt/occupancy_inductive.py`): Proves S1–S3 as an inductive invariant (10 invariant conjuncts, 15 actions, 150 proof obligations verified UNSAT in Z3) for arbitrary numbers of machines, conflict zones, and permits.
- **Zone-table synchronization model** (`formal/tla/ZoneTable.tla`, 2 machines, 1 restart, 2 table versions, 2 zone geometries — **50,712,315 states** explored): Proves that while any machine holds a usable permit for a zone, no incompatible peer's gate permits unguarded entry into that zone. Issuing permits before peer table acknowledgement, failing open when a gate holds no table, or broadcasting an empty table immediately after journal loss each produce concrete TLC counterexamples.

## Conformance

Proposed `cap-conformance` test cases: denying entry permits while an incompatible peer is in custody; denying grants while an incompatible permit remains counted; retaining custody while a machine's permit remains counted; deferring expiration until counted permits lapse; placing the outgoing holder into custody on handover; enforcing the post-journal-loss wait; rejecting cross-machine impersonated requests; and emitting grant-end notifications. Offline trace replay auditing is implemented in `occupancy_conformance.py` (`cap-coordination-kit`), checking recorded arbiter logs, gate logs, and ground-truth trajectories against the formal transition relation.

## Alternatives considered

- **Machine-side vacancy checks with timeout fail-open** (legacy prototype): Relied on peer self-reported poses and opened on timeout—failing open into collisions under packet loss or stalls.
- **Fencing tokens alone**: Protects arbiter records against stale writes but fails to guard physical space (row 3 of the verification table).
- **Random `boot_id`s without a post-loss wait**: Insufficient because disconnected machines continue exercising unexpired pre-crash permits until `T(1 + ρ)` elapses (Section 4).

## Unresolved questions

*(Note: All three items below motivated and are addressed by [RFC-0004](./RFC-0004-authority-kernel.md).)*

- Normative tables mapping unbounded-tail localization distributions and temporal error autocorrelation to spatial margin `ε` and confirmation count `k`, as well as external-sensor vacancy witnesses independent of the exiting machine's self-reports (resolved via post-freeze `AuthorityWitness` and Shape-Pose Sieve certificates in RFC-0004 Section 4).
- Non-circular conflict geometry—swept arm volumes, haul corridors, and arbitrary intersections (resolved via site-wide cell partitions in RFC-0004).
- Replicated fault-tolerant arbiters.
