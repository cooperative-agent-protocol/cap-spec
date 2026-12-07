<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-002: CAP Has Transport-Neutral Semantics

## Status

Accepted

## Context

Industrial and construction sites operate across heterogeneous communication environments:

- **Site Agent ↔ Machine Agent**: gRPC over Wi-Fi / 5G / LTE
- **Intra-machine communication**: ROS 2 (DDS) topics, services, and actions
- **Constrained field networks**: MQTT (low-bandwidth, high-latency links)
- **External integration**: REST / WebSocket APIs (cloud dashboards and monitoring)

Coupling protocol semantics to a single transport stack would prevent deployment across diverse field networks and legacy robotics middleware.

## Decision

**CAP message semantics are independent of the underlying transport protocol.**

- CAP messages are normatively defined in Protocol Buffers; `.proto` definitions are the single source of truth for message structure and semantics.
- The reference implementation uses gRPC bidirectional streaming, but gRPC is not the sole conformant transport.
- Identical CAP messages (`CapFrame`) may be carried over any of the following transports:
  - gRPC (reference implementation)
  - ROS 2 DDS (e.g., via a ROS 2 / ROS2-TMS bridge)
  - MQTT (constrained or intermittent field links)
  - REST / WebSocket (operator dashboards and external integrations)

## Consequences

### Benefits

- **Ecosystem integration**: Bridges cleanly to existing open robotics and earthwork middleware platforms (such as ROS 2 / ROS2-TMS).
- **Environmental adaptability**: Deployments can select the transport profile suited to link quality and topology.
- **Vendor neutrality**: Protocol semantics remain independent of any single vendor's communication stack.

### Constraints

- Requires transport adapter (bridge) implementations for each supported profile.
- Differences in transport QoS (ordering, delivery guarantees, latency) must be accounted for at the framing/session layer.
- Documentation must clearly distinguish gRPC as *recommended* for the reference stack rather than *mandatory* for conformance.

## Compatibility Rules

Every conformant transport adapter MUST guarantee:

1. **Message integrity**: All fields of `CapFrame` are preserved losslessly across serialization boundaries.
2. **Ordering**: Per-sender → receiver FIFO ordering is preserved within a session.
3. **Correlation**: Request–response linkage via `correlation_id` is preserved intact.
4. **Timestamps**: Header `sent_at` timestamps are not mutated when crossing transport bridges.

## Related

- `proto/cap/v0/core/runtime.proto` — `CapFrame` envelope and `CapRuntimeService` gRPC definition
- [ADR-001](001-llm-site-agent-only.md) — 3-Layer LLM Placement Architecture
