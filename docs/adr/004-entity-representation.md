<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-004: Entity Descriptor as Unified Representation for Site Objects

## Status

Accepted

## Context

In the CAP architecture, both the Site Agent (LLM) and Machine Agents (LLM/SLM + deterministic skill executors) need a shared representation of heterogeneous site entities—work zones, machines, materials, loading points, and haul routes.

Conventional approaches exhibit sharp trade-offs:

1. **Dedicated Protobuf message per object category**: Leads to message explosion and rigid schemas that are costly to extend across domains.
2. **Untyped key-value bags**: Sacrifices type safety and makes structured machine queries and schema validation fragile.

The **Entity Descriptor** model—derived from the abstract-language-object formalism of Ochiai et al. (arXiv:2304.04498)—bridges linguistic objects and machine-queryable typed objects through four core elements:

- **`canonical_name`**: Human-natural identifier (e.g., `"Zone B3"`, `"Excavator #1"`).
- **`properties` (typed properties)**: Structured, unit-annotated attributes queryable by deterministic code (`EntityProperty`).
- **`state_description`**: Natural-language state summary directly consumable by LLMs.
- **`manager`**: Declared skills, interaction rules, state-transition rules, and inter-entity relations (`EntityManager`).

## Decision

**Adopt `EntityDescriptor` as the unified foundational representation for all domain objects in CAP.**

Specifically:

1. **Embed `EntityDescriptor` in `CapabilityManifest`** (field 8):
   - Upon connection, each machine self-describes its capabilities and physical properties as an `EntityDescriptor`.
   - The Site Agent can pass the manifest's `EntityDescriptor` directly into LLM context for grounded reasoning.
   - Declared machine skills align with `manager.available_skills`.

2. **Synchronize dynamic state via `EntityStateUpdate`** (`CapFrame` field 40):
   - Machine Agents notify the Site Agent of entity state changes.
   - `state_description` is generated either by an advisory LLM/SLM or deterministically from templates.

3. **Record inter-object events via `EntityInteraction`** (`CapFrame` field 41):
   - Captures structured interactions such as an excavator cutting a zone or loading a dump truck.

4. **Model `SiteState` (Digital Twin) as a collection of `EntityDescriptor` instances**:
   - Implementation world models maintain active site state as an indexed set of `EntityDescriptor` records that can be projected both into typed queries and into LLM prompt context (e.g., `to_llm_context()`).

## Consequences

### Benefits

- **Unified schema**: Zones, machines, and materials share a single extensible wire representation without requiring new core message types for every object class.
- **LLM-friendly**: `canonical_name` + `state_description` provide natural grounding alongside machine-verifiable typed properties.
- **Auditability**: `EntityStateUpdate` and `EntityInteraction` events appear directly in the Protobuf-level audit trail.
- **Theoretical grounding**: Builds directly on the formal abstract-language-object model of Ochiai et al. (arXiv:2304.04498).

### Constraints

- `EntityDescriptor` fields remain optional for Level 1 baseline machines that only implement core lifecycle messages.
- Natural-language `state_description` quality depends on the onboard template or SLM/LLM implementation.
- Schema evolution of `entity.proto` must preserve backward wire compatibility under [ADR-008](008-versioning.md).

## Related

- [ADR-001](001-llm-site-agent-only.md) — 3-Layer LLM Architecture
- [ADR-005](005-agent-dialogue-protocol.md) — Agent Dialogue Protocol (uses Entity Descriptors as shared grounding context)
- [entity.proto](../../proto/cap/v0/core/entity.proto) — Entity Descriptor Protobuf schema
- Ochiai et al. (arXiv:2304.04498) — Abstract Language Object theoretical foundation

## Naming History

This structure was initially referred to as "ALO (Abstract Language Object)" during early prototyping, and was renamed to **`EntityDescriptor`** to avoid acronym collision with *at-least-once* delivery semantics and to make its role—a language-grounded, typed entity descriptor—self-explanatory. All Protobuf field numbers remain unchanged, preserving wire compatibility.
