<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-013: Domain-Agnostic `MachineSpec` Core Boundary and Provider-Neutral `cap_harness`

**Status:** Accepted
**Date:** 2026-12-12
**Context:** CAP v2/v3 Core vs. Domain Pack isolation and offline-resilient cognitive harness

## Decision

1. **Construction Equipment Isolation (`cap.v0.domains.construction.equipment`)**:
   - Construction-specific actuator geometry messages (`ExcavatorEnvelope`, `DumpBedGeometry`, `BladeGeometry`) belong canonically in `proto/cap/v0/domains/construction/equipment.proto` under package `cap.v0.domains.construction`, per [ADR-011](011-domain-pack-architecture.md).
   - `cap.v0.core.MachineSpec` adds a domain-agnostic `google.protobuf.Any domain_equipment` extension payload and generic `map<string, double> attachment_parameters` so non-construction domains (intralogistics AMRs, agricultural tractors, cranes, aerial vehicles) never depend on earthmoving message definitions.
   - Existing construction fields on `cap.v0.core.MachineSpec` remain at their assigned proto3 field numbers marked `[deprecated = true]` throughout `cap.v0` to guarantee zero wire-format or gencode breakage (`buf breaking`).

2. **Provider-Neutral, Offline-Resilient Cognitive Harness (`cap_harness.llm`)**:
   - `cap_harness` decouples its turn loop (`Turns`), append-only durable `SessionLog`, crash recovery (`close_dangling`), and context compaction (`Compactor`) from any single commercial LLM vendor.
   - Alongside `AnthropicMessagesClient`, `cap_harness.llm` provides a zero-extra-dependency `OpenAICompatibleMessagesClient` (supporting OpenAI, Google Gemini OpenAI-compatible endpoints, and local on-premise inference servers such as vLLM, Ollama, and SGLang) and a `FailoverMessagesClient` that transparently fails over from a cloud provider to a local edge model when field WAN connectivity degrades or drops.

3. **Tactical Tool Boundary Invariant**:
   - Whether `cap_harness` drives a Site Supervisor or a Machine Operator session with typed skill tools (`FunctionTool`), every physical skill invocation remains strictly untrusted: it must pass through the runtime's deterministic preview/approval digest lock and the RFC-0004 Spatial Authority Kernel (`GateNode`) before reaching any hardware abstraction layer.

## Context

An independent architectural audit of CAP v2 (`cap-spec`, `cap-reference`, and field runtime deployments) identified two structural couplings that restricted cross-domain reuse and field resilience:

- While `RFC-0004` (Spatial Authority Kernel) and `mean_field.proto` ([ADR-012](012-mean-field-core-rationale.md)) are mathematically domain-agnostic, `proto/cap/v0/core/machine_spec.proto` still defined `ExcavatorEnvelope` (`boom_length_m`, `bucket_capacity_m3`), `DumpBedGeometry`, and `BladeGeometry` directly in `cap.v0.core`.
- `cap_harness` was extracted into `cap-reference` as a universal durable agent harness, yet `cap_harness/llm.py` coupled request assembly and streaming exclusively to the Anthropic Python SDK, creating a single point of failure in outdoor field sites with intermittent WAN links and preventing evaluation across heterogeneous foundation models.

## Consequences

### Positive

- **True Domain-Pack Orthogonality**: Warehouse robotics, agriculture, and crane deployments can adopt `cap.v0.core` and `cap_sdk.authority` cleanly via `domain_equipment` without importing construction terminology.
- **Zero Wire Breakage**: Keeping deprecated field tags in `cap.v0.core.MachineSpec` preserves 100% binary and JSON compatibility with existing `cap.v0` clients and conformance suites.
- **Field WAN Resilience & Scientific Reproducibility**: Multi-provider support and automatic cloud-to-local failover allow continuous multi-turn tactical reasoning during field WAN outages and enable controlled cross-model ablation studies.

### Negative / Trade-offs

- Dual maintenance of deprecated `MachineSpec` fields and `cap.v0.domains.construction.equipment` until `cap.v1` removes deprecated tags.
- Prompt-cache telemetry fields remain optional across providers that do not expose ephemeral cache-creation split counters.

## Implementation Verification (2026-12-12)

- **`cap-spec`**: `proto/cap/v0/domains/construction/equipment.proto` added; `cap.v0.core.MachineSpec` extended with `domain_equipment` (`google.protobuf.Any`) and `attachment_parameters` (`map<string, double>`); `.pyi` type stubs added to `buf.gen.yaml`. Verified with `buf lint`, `buf breaking --against '.git#branch=main'`, Lean 4 `lake build` (0 `sorry`), and Z3 inductive verification (`formal/smt/authority_inductive.py`, 252/252 obligations proved).
- **`cap-reference`**: `OpenAICompatibleMessagesClient`, `FailoverMessagesClient`, and `create_messages_client` implemented in `cap_harness/llm.py`. Verified with `ruff check .` (0 errors), `pyright cap_harness` (0 errors), and `pytest` (340/340 passed).
- **`cap-conformance`**: `tests/test_domain_agnostic_machine_spec.py` added; verified with `ruff check .` (0 errors) and `pytest` (84/84 passed).

## References

- [ADR-001: Untrusted LLM Boundary](001-llm-site-agent-only.md)
- [ADR-008: Versioning and Wire Compatibility](008-versioning.md)
- [ADR-011: Domain Pack Architecture](011-domain-pack-architecture.md)
- [RFC-0004: Spatial Authority Kernel](../rfcs/RFC-0004-authority-kernel.md)
