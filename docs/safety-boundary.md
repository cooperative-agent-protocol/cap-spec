<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# CAP Safety Boundary

> This document defines the safety boundary design principles of the Cooperative Agent Protocol (CAP).

## 1. CAP Is Outside Functional Safety Certification Scope

The CAP protocol itself is **outside the scope of functional safety certification (SIL, PL, ASIL, etc.)**. CAP specifies task-level coordination and communication semantics; hardware emergency stop and low-level local collision/person-avoidance interlocks are never delegated to CAP messages.

**Life-critical safety interlocks MUST be placed outside the CAP runtime.**

## 2. Independent Safety Channel

Safety interlocks (physical E-stop, hardware geofencing, human-detection motion inhibit, etc.) operate over **communication paths and processes completely independent** of the CAP runtime ([ADR-003](adr/003-independent-safety-channel.md)):

- Even if the CAP runtime crashes, stalls, or suffers network delays, the safety channel remains unaffected.
- The safety channel is implemented on dedicated hardware (Safety PLC / MCU) and/or an isolated deterministic process.
- Emergency stop (E-stop) is guaranteed at the physical wiring / relay level rather than relying solely on software.

```text
┌─────────────────────────────────────────┐
│           CAP Runtime (gRPC)            │
│  WorkOrder / Ack / Progress / Handover  │
└─────────────────────────────────────────┘
           ↕ informational only (no safety-override authority)
┌─────────────────────────────────────────┐
│    Safety Supervisor (Independent)      │
│  Geofence / Human Detection / E-stop    │
│  Motion Inhibit / Safe Stop             │
└─────────────────────────────────────────┘
           ↕ hardware interlock
┌─────────────────────────────────────────┐
│       Safety PLC / MCU / Relay          │
│  Physical E-stop / Hydraulic Cutoff     │
└─────────────────────────────────────────┘
```

*(Note: For multi-machine spatial exclusion against untrusted LLM planners, the Custodial Spatial Authority Kernel in [RFC-0004](../rfcs/RFC-0004-authority-kernel.md) interposes a trusted deterministic gate on the command path above the drives while preserving this independent hardware safety channel underneath.)*

## 3. LLMs Operate Strictly at the Task / Advisory Level

LLMs and VLMs are restricted to:

- Interpreting natural-language objectives into structured `GoalSpec` definitions
- Generating candidate `TaskGraph` / Behavior Tree plans and advisory situation assessments
- Replanning and generating human-auditable explanations

LLMs NEVER directly control:

- Hydraulic valves, joint angles, or drive motor torques
- High-rate motion control loops (100 Hz-class actuator loops)
- Triggering or clearing hardware safety interlocks

## 4. Safety Kernel Separation

The Safety Supervisor runs in a **separate process / controller** isolated from both the CAP runtime and any LLM planner.

| Function | Responsible Component | LLM Involvement |
|----------|-----------------------|-----------------|
| Geofence breach detection | Safety Supervisor | None |
| Human detection → motion inhibit | Safety Supervisor | None |
| Localization degradation → safe stop | Safety Supervisor | None |
| E-stop circuit monitoring | Safety PLC / MCU | None |
| `WorkOrder` generation | Site Agent (LLM) | Yes |
| Task-level replanning | Site Agent (LLM) | Yes |

## 5. Operating Mode Transitions

Machine operating modes are governed by the deterministic Safety Supervisor:

```text
MANUAL ←→ TELEOP ←→ SUPERVISED_AUTONOMY ←→ AUTONOMY
                          ↓
                      SAFE_STOP
```

- `MANUAL → TELEOP`: Initiated by direct operator action
- `TELEOP → SUPERVISED_AUTONOMY`: Permitted only after the Safety Supervisor verifies all entry preconditions
- `SUPERVISED_AUTONOMY → AUTONOMY`: Reserved for future expansion (unused in v0)
- `Any → SAFE_STOP`: May be triggered unilaterally at any instant by the Safety Supervisor
- `SAFE_STOP → MANUAL`: Permitted only after physical operator reset and clearance verification

A CAP `ModeCommand` message is strictly a **request**; the Safety Supervisor retains unconditional authority to reject any mode transition that violates local safety invariants.

## 6. Related Standards

- **ISO 17757**: Earth-moving machinery and mining — Autonomous and semi-autonomous machine system safety
- **ISO 15817**: Earth-moving machinery — Safety requirements for remote operator control systems
- **ISO 19014**: Earth-moving machinery — Functional safety

While CAP does not itself constitute compliance with these standards, its separation of coordination from independent deterministic safety channels is designed to align cleanly with the system architectures required by ISO 17757, ISO 15817, and ISO 19014.
