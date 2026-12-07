<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# RFC-0002: Fleet member pose uncertainty and heading reference

| Field | Value |
|---|---|
| RFC | 0002 |
| Title | Fleet member pose uncertainty and heading reference |
| Author(s) | R-Okauchi (`@R-Okauchi`) |
| Status | Proposed |
| Created | 2026-10-14 |
| Last Updated | 2026-10-14 |
| Related ADR | ADR-008 (versioning: v0 is additive-only) |
| Related Discussion | (TBD) |
| Reference Implementation | `proto/cap/v0/core/world_model.proto` (`FleetMemberState.position_sigma_xy_m`, `FleetMemberState.heading_reference`, `enum HeadingReference`); Core conformance `cap-conformance/tests/test_fleet_member_state.py`. Reference construction implementation relaying both fields and sizing peer hazard envelopes from them: in progress. |

## Summary

`FleetMemberState` inside `WorldDelta.fleet` conveys each peer machine's `pose`, but conveys neither how uncertain that position estimate is nor which rigid body `pose.yaw` describes (the travelling undercarriage/base vs. an independently slewing upper structure). Receivers are therefore forced to inflate peer footprints by a conservative worst-case uncertainty bound and treat travel heading as unknown. This RFC makes two **strictly additive** (ADR-008) extensions to `FleetMemberState`: (1) `optional double position_sigma_xy_m` (the sender's reported 1-sigma horizontal position uncertainty) and (2) `HeadingReference heading_reference` (`BASE` = travelling undercarriage/chassis vs. `UPPER` = independently slewing upper structure). When omitted, receivers fall back to their existing conservative upper bound and unknown-travel-heading behavior.

## Motivation

- Path planners and collision monitors that inflate peer footprints by localization uncertainty must assume a conservative upper bound whenever $\sigma$ is unreported. In the reference construction implementation, a worst-case bound of `0.30 m` inflated at $3\sigma$ adds roughly `0.9–1.3 m` of combined two-machine clearance margin, whereas actual RTK-GNSS localization achieves `0.02–0.05 m` (requiring only `~0.2 m` combined margin). Excessive inflation artificially blocks valid close-proximity cooperative staging—such as excavator-to-dump-truck loading, where the feasible staging window narrowed to `8.5–9.2 m`, exhausting candidate poses and stalling operations.
- Machines with an independently slewing upper structure (hydraulic excavators, rotating-bed crawler carriers, turreted equipment) often measure heading purely on the upper structure (e.g., dual-antenna GNSS compass mounted on the cab/house). In that configuration, `pose.yaw` is **not** the undercarriage travel heading. When a receiver does not know which body `pose.yaw` references, it must bound the undercarriage with an isotropic bounding circle; when `pose.yaw` is known to reference the `BASE`, the receiver can use a tighter oriented bounding rectangle.
- Senders already know both quantities locally (their estimator covariance and which body frame their heading sensor is mounted on); the protocol simply lacked wire fields to carry them.

## Background

- `FleetMemberState` (`proto/cap/v0/core/world_model.proto`) is assembled by the Site Agent from per-machine telemetry and broadcast to peer machines via `WorldDelta.fleet`. How individual machines report telemetry upstream (e.g., in `Heartbeat` or dedicated pose streams) remains implementation-defined; this RFC specifies only the fleet-broadcast fields in `FleetMemberState`.
- Per ADR-008, `cap.v0` is additive-only: existing field numbers and semantics remain unchanged.

## Detailed Design

### Proto schema changes

```protobuf
// Before
message FleetMemberState {
  string machine_id = 1;
  MachineType machine_type = 2;
  Pose3D pose = 3;
  double speed_mps = 4;
  double heading_rate_rad_s = 5;
  string active_command_id = 6;
  MachinePhase phase = 7;
  google.protobuf.Timestamp pose_at = 8;
}

// After
enum HeadingReference {
  HEADING_REFERENCE_UNSPECIFIED = 0;  // not reported: travel direction cannot be inferred from pose.yaw
  HEADING_REFERENCE_BASE = 1;         // heading of the travelling body (tracks or wheels)
  HEADING_REFERENCE_UPPER = 2;        // heading of an upper structure slewing independently of the travelling body
}

message FleetMemberState {
  // ... 1-8 unchanged ...
  optional double position_sigma_xy_m = 9;   // NEW: 1-sigma horizontal uncertainty of pose [m], sqrt(var_x + var_y)
  HeadingReference heading_reference = 10;    // NEW
}
```

Normative semantics:

- `position_sigma_xy_m`: Horizontal 1-sigma position uncertainty (`sqrt(var_x + var_y)`) in meters as estimated by the sender. **Absence (unset `optional` presence) means "unreported", NOT `0.0`:** receivers MUST fall back to their local conservative upper bound when unset. Receivers MAY clamp reported values to a configured minimum floor (refusing to trust `0.0` or unrealistically tiny self-reports). Non-finite (`NaN`, `Inf`) or negative values MUST be treated identically to "unreported". A Site Agent MAY omit or refuse to relay peer reports whose uncertainty exceeds the site's maximum acceptable relay threshold.
- `heading_reference`: Identifies which rigid body `pose.yaw` describes. `HEADING_REFERENCE_UNSPECIFIED` (default, and all legacy senders) preserves existing semantics ("travel heading unknown"). `HEADING_REFERENCE_BASE` means `pose.yaw` gives the travelling undercarriage/chassis heading (permitting an oriented bounding footprint). `HEADING_REFERENCE_UPPER` means `pose.yaw` gives the slewing upper-structure heading while undercarriage orientation remains unknown (permitting an oriented upper-structure envelope paired with a circular base envelope).
- Position reference point (`pose.x`, `pose.y`, `pose.z`) retains its existing implementation-defined reference origin regardless of `heading_reference`.

### State machine changes

None.

### Wire compatibility

Strictly additive (tags `9` and `10` were previously unused). Legacy receivers skip unknown fields safely. Legacy senders omit both fields; new receivers detect absence via `!HasField("position_sigma_xy_m")` and `HEADING_REFERENCE_UNSPECIFIED`, preserving identical fallback behavior. `buf breaking` (`FILE` level) passes with zero violations.

### Conformance impact

Added to Core conformance (`cap-conformance/tests/test_fleet_member_state.py`):

- A `FleetMemberState` without the new fields reports `HasField("position_sigma_xy_m") == False` and `heading_reference == HEADING_REFERENCE_UNSPECIFIED` (never misinterpreted as `0.0 m` uncertainty).
- An explicitly populated `position_sigma_xy_m = 0.0` round-trips with field presence preserved (distinguishable from "unreported").
- Messages carrying the new fields deserialize cleanly under legacy descriptors (unknown fields) and retain their values when re-serialized back to updated descriptors.

### Security impact

A faulty or compromised peer reporting an artificially small $\sigma$ could shrink another machine's planner clearance margin if trusted blindly. Receivers therefore enforce a minimum $\sigma$ floor, Site Agents cap or drop excessive uncertainty reports, and `position_sigma_xy_m` is treated strictly as an untrusted peer self-report rather than a sole safety guarantee (see also RFC-0004 for trusted gate stopping-envelope authority).

### Performance impact

At most 11 bytes per fleet member (`double` + varint `enum`). Negligible.

## Alternatives Considered

- **Carry full covariance matrices ($6 \times 6$ or $2 \times 2$)**: Current planners and collision monitors consume scalar horizontal radial uncertainty rather than oriented covariance ellipses. A full covariance field can be added orthogonally later if needed without conflicting with `position_sigma_xy_m`.
- **Infer heading reference implicitly from `MachinePhase` or `machine_type`**: Even for the exact same machine type (e.g., an excavator), whether `pose.yaw` reflects the cab or the tracks depends on sensor mounting and estimator fusion (cab GNSS compass vs. track odometry/IMU fusion), so `machine_type` cannot determine it uniquely.
- **Add uncertainty directly to `Pose3D`**: `Pose3D` is a geometric primitive reused across waypoints, dig targets, and static geometry where sensor uncertainty and base/upper body semantics do not apply. Placing these fields on `FleetMemberState` scopes them properly to observed fleet-member state.

## Open Questions

- Whether to add angular yaw uncertainty (`yaw_sigma_rad`) in a future extension (current consumers only require horizontal position $\sigma$).
- Whether to add velocity uncertainty (`speed_sigma_mps`).

## Migration Plan

No migration required (strictly additive). Senders populate the new fields when available; receivers consume them when present and fall back to conservative defaults otherwise.

## Rollout Plan

1. Land `.proto` updates, generated bindings, and Core conformance tests (this RFC).
2. Update reference implementation: Site Agent relays both fields in `WorldDelta.fleet`, and Machine Agents size peer collision/planning envelopes from `position_sigma_xy_m` and `heading_reference`.
3. Ship in the next `cap.v0` release tag.

## References

- ADR-008: Versioning and deprecation policy (`docs/adr/008-versioning.md`)
- `proto/cap/v0/core/world_model.proto` (`FleetMemberState`, `WorldDelta.fleet`)
