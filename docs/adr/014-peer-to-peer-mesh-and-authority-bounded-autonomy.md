<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-014: Direct Peer-to-Peer `CapFrame` Mesh and Authority-Bounded Local Autonomy

**Status:** Accepted
**Date:** 2026-12-12
**Context:** Eliminating Site-hub single point of failure for machine-to-machine coordination while preserving RFC-0004 S1 spatial safety

## Decision

1. **Direct Peer-to-Peer `CapFrame` Mesh (`cap_sdk.transport.peer_mesh`)**:
   - Machine Agents MAY exchange `CapFrame` envelopes directly over a lightweight peer-to-peer mesh (`PeerMeshNode`, framed as 4-byte big-endian length-prefixed `CapFrame` protobuf payloads over TCP, alongside existing gRPC star and MQTT transports).
   - Every `CapFrame` carries `MessageHeader.message_id`, `sender_id`, and `receiver_id`. Receivers deduplicate incoming frames across star (Site-relayed) and peer-mesh paths using a bounded `message_id` LRU window so dual-path delivery (`PeerMesh` + `Site` mirror for audit/UI) is strictly idempotent.
   - Peer endpoints are discovered dynamically via `Heartbeat.health["peer_endpoint"]` / `WorldDelta.fleet` or statically via deployment configuration, enabling direct peer-to-peer delivery of `AgentDialogue` (`tell`, `here`, `full`, `landed`, `risk_notice`), peer `Heartbeat` pose/joint updates, and `HandoverEvent` notifications even when the Site Agent is unreachable.

2. **Authority-Bounded Local Continuation During Site Disconnection**:
   - Under [RFC-0004](../rfcs/RFC-0004-authority-kernel.md), only the Site `ArbiterNode` issues new `AuthorityGrant` leases (`S1` invariant: no two incompatible stopping envelopes share a cell). A disconnected Machine Agent NEVER mints ungranted spatial cells.
   - However, while a Machine Agent holds an unexpired `AuthorityGrant` covering its active stopping and working footprint and operates within an already-authorized assignment scope (under automatic approval policy), it MAY continue local tactical actions, peer handshakes (`here` / `full`), residual load discharge, arm clear recovery, and peer dialogue directly over `PeerMeshNode`.
   - Any motion requiring cells outside currently held `AuthorityGrant`s, or continuing past `AuthorityGrant.expiry_ms`, is deterministically halted at the `GateNode` boundary until the Site `ArbiterNode` reconnects.

3. **Canonical Logical Resource & Atomic Handover Unification**:
   - Logical shared resources (such as loading slots and dump pads) unify onto CAP's `ReservationRequest` / `ReservationRelease` / `ReservationStatus` / `HandoverEvent` state machine (`ReservationManager` + atomic `HandoverManager`), cross-checked against `ArbiterNode` spatial occupancy so logical turn-taking and physical spatial authority never diverge.

## Context

In earlier CAP v2 runtime deployments, all machine-to-machine `AgentDialogue` messages and peer pose streams (`FleetRelay`) traversed the Site Agent's gRPC hub (`Machine A -> Site -> Machine B`), and logical turn locks (`take_slot`, `take_pad`) were maintained in ad-hoc Site toolbox dictionaries separate from both CAP's `ReservationRequest`/`HandoverEvent` protocol primitives and RFC-0004's Spatial Authority Kernel. Furthermore, routine machine cycle coroutines consulted the machine's cognitive `cap_harness` session without exposing gated tactical execution tools during `stuck` / `failed` recovery moments.

When the Site PC experienced a transient WAN/Wi-Fi dropout or process restart, peer machines lost direct dialogue and fresh peer-pose awareness even when standing side-by-side on the same local mesh within valid `AuthorityGrant` leases.

## Consequences

### Positive

- **Zero Single Point of Failure for Local Peer Coordination**: Co-located machines maintain sub-millisecond direct `AgentDialogue` and 10 Hz peer pose visibility during Site outages and complete active local handshakes safely within held `AuthorityGrant` cells.
- **Unconditional Preservation of Formal Safety Proofs**: Because `GateNode` never self-grants cells and enforces `expiry_ms` off the synchronized arbiter timeline, Lean 4 and Z3 `S1` proofs remain 100% valid without modification.
- **Protocol-Native Resource & Handover Auditability**: Logical resource queues and atomic receiver-ownership handovers emit standard `ReservationStatus` and `HandoverEvent` frames rather than opaque out-of-band dictionary mutations.

### Negative / Trade-offs

- Machine containers on segmented networks must expose or route their `PeerMeshNode` port across the local machine mesh (falling back transparently to Site relay whenever direct TCP connectivity is blocked by firewalls).

## References

- [ADR-002: Transport-Neutral Semantics](002-transport-neutral-semantics.md)
- [ADR-005: Agent Dialogue Protocol](005-agent-dialogue-protocol.md)
- [ADR-013: Domain-Agnostic Core & Provider-Neutral Harness](013-domain-agnostic-core-and-provider-neutral-harness.md)
- [RFC-0004: Spatial Authority Kernel](../rfcs/RFC-0004-authority-kernel.md)
