<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-003: Independent Safety Channel

## Status

Accepted

## Context

In autonomous and semi-autonomous heavy equipment operation, safety functions—emergency stop (E-stop), geofencing, human proximity detection, and motion inhibit—are life-critical. Making these functions depend on the CAP communication channel introduces unacceptable hazards:

- Safety functions could stall if the CAP runtime crashes or hangs.
- Network latency or link loss could delay safety actuation beyond safe stopping distances.
- Application-level software defects could propagate into safety interlocks.

## Decision

**All safety interlocks MUST be implemented on an independent channel outside the CAP runtime.**

Specifically:

1. The **Safety Supervisor** runs in a separate process (or dedicated controller) isolated from the CAP runtime.
2. **E-stop** is guaranteed at the physical wiring / hardware relay level (independent of application software).
3. **Motion inhibit** acts through a direct Safety Supervisor → Safety PLC/MCU path without traversing CAP.
4. CAP's `SafetyEvent` and `HandoverEvent` messages are **informational notifications** only—never triggers required to initiate a safety stop.

## Architecture

```text
  CAP Runtime        Safety Supervisor       Safety PLC/MCU
  ┌──────────┐       ┌──────────────┐       ┌──────────────┐
  │WorkOrder │       │ Geofence     │       │ Physical     │
  │Progress  │←info──│ Human Detect │──act──│ E-stop       │
  │Handover  │       │ Localization │       │ Hydraulic    │
  │SafetyEvt │       │ Mode Control │       │ Cutoff       │
  └──────────┘       └──────────────┘       └──────────────┘
       ↑ info only         ↑ control auth     ↑ hardware
```

- **info**: Notification from Safety Supervisor → CAP Runtime (`SafetyEvent`). By the time CAP receives the event, the protective safety action has already been executed.
- **act**: Direct actuation path from Safety Supervisor → Safety PLC/MCU, bypassing CAP completely.

## Consequences

### Benefits

- **Fail-safe operation**: Safety interlocks remain active even if the CAP runtime terminates or loses network connectivity.
- **Standards alignment**: Conforms to the safety architecture separation required by ISO 17757 and ISO 19014.
- **Certification isolation**: Only the dedicated safety subsystem requires functional safety certification (SIL / PL); the CAP coordination stack remains outside the certified TCB.
- **Reliability**: Keeps the safety-critical codebase minimal, deterministic, and auditable.

### Constraints

- Requires a clean read/notification boundary between the Safety Supervisor and the CAP Runtime.
- Safety Supervisor verification and lifecycle management are conducted independently of CAP protocol releases.
- Each machine platform requires machine-specific Safety PLC/MCU hardware integration.

## Related

- [safety-boundary.md](../safety-boundary.md) — System-wide safety boundary principles
- [ADR-001](001-llm-site-agent-only.md) — 3-Layer LLM Placement Architecture
- [RFC-0004](../../rfcs/RFC-0004-authority-kernel.md) — Custodial Spatial Authority Kernel (complements ADR-003 at the multi-machine cell-authority gate boundary)
