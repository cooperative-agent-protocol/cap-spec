<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# CAP Spec — Cooperative Agent Protocol

> An open protocol specification for cooperative multi-machine orchestration in industrial environments — developed with Construction Domain Pack v0 as the reference domain and extensible to Agriculture, Mining, Forestry, and Intralogistics.

## Overview

CAP (Cooperative Agent Protocol) is a domain-agnostic protocol defining communication and spatial coordination semantics between LLM-driven Site Agents, Machine Agents on industrial equipment, and deterministic safety/authority components. Core (`cap.v0.core`: Manifest, WorkOrder, Heartbeat, Dialogue, Entity Descriptor, Spatial Authority Kernel, Mean-Field Layer, and Safety Supervisor interfaces) applies across heavy construction machinery, agricultural equipment, mining fleets, and warehouse vehicles, while domain-specific skills, zones, and equipment schemas are packaged as **Domain Packs** ([ADR-011](docs/adr/011-domain-pack-architecture.md)). The v0.x reference Domain Pack is **Construction**.

**Design Principles:**

- **Transport-Neutral**: Identical message semantics over gRPC, MQTT, or WebSocket ([ADR-002](docs/adr/002-transport-neutral-semantics.md))
- **Machine-Agnostic**: Unified typed skill and intent contracts across OEMs ([RFC-0001](rfcs/RFC-0001-domain-extensible-action-contract.md))
- **Safety-Independent & Custodial Spatial Authority**: Hardware safety interlocks run on an independent deterministic channel ([ADR-003](docs/adr/003-independent-safety-channel.md)), while cell-level physical exclusion against untrusted LLM planners is enforced by the Custodial Spatial Authority Kernel ([RFC-0004](rfcs/RFC-0004-authority-kernel.md))
- **3-Layer LLM Architecture** ([ADR-001](docs/adr/001-llm-site-agent-only.md)):
  - Layer [A] Site Agent — Large LLM (strategic planning, task decomposition, shadow pricing)
  - Layer [B] Machine Agent — LLM/SLM (tactical situation assessment, advisory only)
  - Layer [C] Safety Supervisor & Authority Gate — Deterministic execution and spatial envelope gating (zero LLM involvement)

## Custodial Spatial Authority Kernel (RFC-0004) & Mechanized Proofs

[**RFC-0004: Authority Kernel**](rfcs/RFC-0004-authority-kernel.md) (`proto/cap/v0/core/authority.proto`, superseding [RFC-0003](rfcs/RFC-0003-occupancy-gated-reservation.md)) enforces leased, custodial authority over a shared cell partition of the site ground when machine planners may be untrusted language models:

- **Trusted Arbiter & Per-Machine Gates**: A single site **arbiter** maintains the custodial relation `bound(m, c)` and persists updates to durable storage (*tighten before loosen*) before issuing any timed cell grant. Each machine's trusted **gate** sits between its planner and drive actuators, restricting the machine's physical stopping envelope (`occ(m, c)`, inflated for localization uncertainty) to cells covered by a currently valid grant (`now_gate < expiry_local - eps`).
- **Evidence-Gated Release (Attestation & Post-Freeze Witness)**: Lease expiry never unbinds physical space on its own. `(m, c)` leaves `bound` only upon (1) an epoch-scoped numbered **attestation** from `m`'s gate after retreating outside `c`, or (2) a post-freeze **witness** (`AuthorityWitness`, `since_ms >= bound[(m, c)] + brake + eps`) from a peer sensor, site sensor, or operator—discharged geometrically via **Shape-Pose Sieve certificates** and **refusal-driven active witness planning** (RFC-0004 Section 4.1).
- **Monotonic-Timeline Clock Offset Bounds**: Never relies on synchronized wall-clock/NTP time; gates bound offset and drift against the arbiter's `CLOCK_MONOTONIC_RAW` timeline via symmetric RTT probes (`AuthorityClockProbe` / `AuthorityClockReply`).

RFC-0004 is backed by machine-checked formal proofs in both **Lean 4** and **Z3**:

- **Lean 4 Kernel Mechanization ([`formal/lean/`](formal/lean/))**: Zero-dependency, `sorry`-free Lean 4 (`CapAuthority`) proofs:
  - [`CapAuthority/Kernel.lean`](formal/lean/CapAuthority/Kernel.lean): Unbounded-fleet inductive proof of **Safety Property S1** (`reachable_safe`: no two incompatible machines' stopping envelopes ever touch the same cell simultaneously) across all 21 protocol transitions for arbitrary types of machines, cells, and grant IDs, plus a constructive proof of **Impossibility Theorem T2** (`impossibility_timeout_unbind_without_witness`).
  - [`CapAuthority/Sieve.lean`](formal/lean/CapAuthority/Sieve.lean): Soundness (`sieve_soundness`), CRDT merge monotonicity (`sieve_monotone_merge`), and tightness (`sieve_optimal_tight`) of the Shape-Pose Sieve certificate discharging Assumption A2.
  - [`CapAuthority/Timed.lean`](formal/lean/CapAuthority/Timed.lean): Symmetric RTT clock-offset error bound (`rtt_probe_offset_bound`), gate cutoff validity discharging Assumption A4 (`gate_cutoff_implies_real_validity`), witness freeze-horizon soundness (`freeze_horizon_implies_post_rest_scan`), and post-loss / gate-restart wait bounds.
- **Z3 Unbounded SMT & Timed/Progress Verification ([`formal/smt/`](formal/smt/))**:
  - [`formal/smt/authority_inductive.py`](formal/smt/authority_inductive.py): Decidable Bernays–Schönfinkel unbounded inductive proof of S1 across all $21 \times 12 = 252$ step obligations in Z3, plus single-guard removal necessity checks across all 15 core guards.
  - [`formal/smt/authority_explore.py`](formal/smt/authority_explore.py): Exhaustive small-instance exploration (467,048 reachable states across all 21 transitions with 0 invariant violations).
  - [`formal/smt/authority_timed.py`](formal/smt/authority_timed.py): Z3 verification of continuous/integer clock-drift obligations (catching all 6 margin-removal mutations) and exhaustive small-fleet model checking of corridor contention and occluded silent-peer active-witness deadlock freedom and finite-step progress.

```bash
# Run Z3 unbounded inductive safety and timed/progress proofs
python3 formal/smt/authority_inductive.py
python3 formal/smt/authority_timed.py

# Build Lean 4 mechanized proofs (zero sorry)
cd formal/lean && lake build
```

## Proto Structure

```text
proto/cap/v0/
├── core/
│   ├── authority.proto      # Custodial spatial authority kernel (RFC-0004: grants, attestations, witnesses, clock probes)
│   ├── common.proto         # Shared types (enums, MessageHeader, Pose3D, GeoZoneRef, PoseUncertainty)
│   ├── control.proto        # Deterministic control & actuator boundary contracts
│   ├── dialogue.proto       # Inter-agent dialogue (SituationReport, LocalDecision, PlanProposal)
│   ├── entity.proto         # Entity Descriptors (EntityDescriptor, EntityProperty, EntityManager)
│   ├── error.proto          # Structured errors (CapError, ErrorDomain, 15+ error codes)
│   ├── events.proto         # Lifecycle & coordination events (Progress, Fault, Handover, Safety, Reservation, Audit)
│   ├── intent.proto         # Declarative machine intents & PlanContractWire
│   ├── lifecycle.proto      # CommandHandle & CommandLifecycleEvent state reporting
│   ├── machine_agent.proto  # Machine → Site (CapabilityManifest, Heartbeat, WorkOrderAck)
│   ├── mean_field.proto     # Mean-field snapshots, shadow prices, forecasts, and best-response records (ADR-012)
│   ├── runtime.proto        # CapFrame envelope + CapRuntimeService gRPC binding
│   ├── site_agent.proto     # Site → Machine (WorkOrder, CancelWorkOrder, ModeCommand, ReservationRequest)
│   ├── skill.proto          # Typed domain-extensible skill contracts & SkillInvocation (RFC-0001)
│   └── world_model.proto    # Fleet member pose & uncertainty world-model state (RFC-0002)
└── domains/
    └── construction/        # Construction Domain Pack v0 (skills, zones, equipment, intents)
```

## Core Messages

| Message | Direction | Purpose |
|---------|-----------|---------|
| `CapabilityManifest` | Machine → Site | Declares machine skills, schemas, and Entity Descriptor metadata on connection |
| `Heartbeat` | Machine → Site | Periodic liveness, mode, pose, and health telemetry |
| `WorkOrder` | Site → Machine | Assigns a typed skill-level task with constraints and success criteria |
| `WorkOrderAck` | Machine → Site | Accepts, rejects, or defers an assigned `WorkOrder` |
| `ProgressEvent` | Machine → Site | Reports incremental task execution progress and metrics |
| `HandoverEvent` | Machine → Site | Requests mode handover to a remote human teleoperator |
| `ModeCommand` | Site → Machine | Commands an operating mode transition (fenced by `mode_epoch`) |
| `ReservationRequest/Status` | Both | Requests and arbitrates exclusive access to named shared resources |
| `AuthorityFrame` | Both | Spatial authority kernel frames ([RFC-0004](rfcs/RFC-0004-authority-kernel.md)): cell grants, refusals, attestations, witnesses, recovery, and clock probes |
| `AgentDialogue` | Both | Structured inter-agent dialogue (situation reports, local decisions, plan proposals) |
| `EntityStateUpdate` | Machine → Site | Synchronizes dynamic Entity Descriptor properties and relations |
| `CapError` | Both | Structured protocol error reporting with machine-actionable recovery codes |

## Formal Specification

11-chapter normative specification: [docs/specification/](docs/specification/)

| Chapter | Contents |
|---------|----------|
| Ch01 | Scope — applicability and boundaries |
| Ch02 | Terms and Definitions |
| Ch03 | Architecture Overview — 3-layer architecture |
| Ch04 | Communication Model — transport profiles and QoS |
| Ch05 | Protocol Flows — end-to-end sequence diagrams |
| Ch06 | State Machines — TaskState, MachineMode, ReservationState, Handover, Dialogue |
| Ch07 | Message Reference — normative field-by-field message definitions |
| Ch08 | Error Handling — error code taxonomy and retry semantics |
| Ch09 | Security — mTLS, JWT, RBAC, and STRIDE threat model |
| Ch10 | Conformance — Level 1 (Core) / Level 2 (Coordination) / Level 3 (Intelligence) |
| Ch11 | Implementation Guidelines |

## Formal Verification of Protocol State Machines (TLA+)

All Chapter 6 coordination state machines are formally modeled in TLA+ and verified with the TLC model checker: [formal/tla/](formal/tla/)

- **TaskState**: terminal states absorbing, at most one active task, eventual termination
- **ReservationState**: no double-grant, holder consistency, eventual decision
- **MachineMode + Handover**: `SAFE_STOP` reachability, handover timeout → `SAFE_STOP`
- **CAPCoordination**: multi-machine deadlock freedom and no double-grant

Verification report: [formal/tla/RESULTS.md](formal/tla/RESULTS.md)

## Architecture Decision Records & RFCs

| Document | Topic |
|----------|-------|
| [ADR-001](docs/adr/001-llm-site-agent-only.md) | 3-Layer LLM Architecture (revised: advisory LLM on Machine Agent) |
| [ADR-002](docs/adr/002-transport-neutral-semantics.md) | Transport-Neutral Semantics |
| [ADR-003](docs/adr/003-independent-safety-channel.md) | Independent Safety Channel |
| [ADR-004](docs/adr/004-entity-representation.md) | Entity Descriptor Representation |
| [ADR-005](docs/adr/005-agent-dialogue-protocol.md) | Agent Dialogue Protocol |
| [ADR-006](docs/adr/006-security-architecture.md) | Security Architecture (mTLS, RBAC, STRIDE) |
| [ADR-007](docs/adr/007-formal-verification.md) | Formal Verification of State Machines |
| [ADR-008](docs/adr/008-versioning.md) | Versioning and Compatibility Policy |
| [ADR-009](docs/adr/009-opcua-relation.md) | Relationship to OPC UA |
| [ADR-010](docs/adr/010-observability.md) | Observability and Telemetry |
| [ADR-011](docs/adr/011-domain-pack-architecture.md) | Domain Pack Architecture |
| [ADR-012](docs/adr/012-mean-field-core-rationale.md) | Mean-Field Layer in Core |
| [RFC-0001](rfcs/RFC-0001-domain-extensible-action-contract.md) | Domain-Extensible Typed Action Contract |
| [RFC-0002](rfcs/RFC-0002-fleet-member-pose-uncertainty.md) | Fleet-Member Pose Uncertainty |
| [RFC-0003](rfcs/RFC-0003-occupancy-gated-reservation.md) | Occupancy-Gated Reservation (superseded by RFC-0004) |
| [RFC-0004](rfcs/RFC-0004-authority-kernel.md) | Custodial Spatial Authority Kernel |

## Quick Start

```bash
make lint       # Lint proto definitions (requires buf CLI)
make gen        # Generate language bindings (Python, C++, TypeScript)
make breaking   # Check for breaking proto changes
make verify     # Run TLA+ formal verification (requires Java + tla2tools.jar)
```

## Other Documents

- [RFC Index & Process](rfcs/README.md) — RFC workflow and Domain Pack proposal guide
- [Safety Boundary](docs/safety-boundary.md) — Safety boundary design principles
- [CAP vs MCP](docs/cap-vs-mcp.md) — Comparison and architectural relationship with MCP
- [ISO 15143-3 Mapping](docs/iso-15143-3-mapping.md) — Standards alignment for worksite data exchange
- [Examples](examples/v0/excavator_dump/) — Sample JSON payloads

## License

Apache License 2.0 — see [LICENSE](LICENSE).
