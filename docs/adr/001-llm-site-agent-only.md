<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-001: LLM Placement Architecture

## Status

**Revised** — Initial decision: Site Agent only → Revised: 3-Layer Architecture (adopted jointly with ADR-004 and ADR-005)

## Context

In the CAP architecture, deciding which layers host LLMs/VLMs directly affects safety, latency, and hardware cost. Three architectural options were evaluated:

1. **LLM on Machine Agents**: Each machine independently performs natural-language reasoning and planning.
2. **LLM on Site Agent only**: A central Site Agent handles natural-language interpretation and planning, sending skill-level instructions to Machine Agents.
3. **Two-tier LLM placement**: A large LLM on the Site Agent paired with smaller LLMs/SLMs on Machine Agents.

## Initial Decision

**Place LLMs/VLMs on the Site Agent only.**

Under the initial design, each Machine Agent operated strictly as a deterministic skill execution engine with no onboard LLM.

## Consequences (Initial Decision)

### Benefits

- **Safety**: Non-deterministic LLM behavior never enters the Machine Agent's real-time control loop.
- **Auditability**: Every LLM output is explicitly materialized and logged as a `TaskGraph` or `WorkOrder` for post-hoc inspection.
- **Cost efficiency**: High-performance GPUs are centralized on the Site Server; ruggedized onboard PCs require no GPU acceleration.
- **Latency**: The Machine Agent's 100 Hz control loop is never blocked by LLM inference latencies (hundreds of milliseconds to seconds).
- **Accountability**: Plan generation originates from a single component with clear operational responsibility.

### Constraints

- Machine Agents cannot directly interpret or generate natural-language context (receiving instructions solely through `WorkOrder` `skill` and `parameters` fields).
- During communication loss, a Machine Agent cannot locally replan and must transition to `safe_wait` or `SAFE_STOP`.
- As edge LLMs/SLMs mature, this restriction may limit tactical responsiveness.

## Decision (Revised)

The initial "Site Agent only" placement is revised to the following **3-Layer Architecture**:

| Layer | Host | Model | Responsibility | Control Authority |
|-------|------|-------|----------------|-------------------|
| **[A] Strategic Layer** | Site Agent | Large LLM (e.g., GPT-4 / Gemini Pro) | Site-wide planning, scheduling, dialogue interpretation | `TaskGraph` / `WorkOrder` |
| **[B] Tactical Layer** | Machine Agent | LLM/SLM (e.g., Gemini Flash / GPT-4o-mini / Phi-3) | Situation assessment, state summarization, recommendations | **Advisory only** |
| **[C] Execution Layer** | Safety Supervisor | None (deterministic) | 100 Hz control, motion inhibit, safe stop | Direct actuator gating |

**Core invariant of the revision**: Machine Agents may host an LLM/SLM, while **all safety principles remain unchanged**:
- Layer [B] models NEVER issue direct actuator commands (advisory role only).
- Cloud LLMs (e.g., Gemini Flash) are supported by default, while local SLMs (e.g., Ollama / Phi-3) serve low-latency or offline environments.
- Layer [C] preserves strictly deterministic control with zero LLM/SLM involvement.
- Independence of the safety channel ([ADR-003](003-independent-safety-channel.md)) remains invariant.

**Autonomy Scope Management** (`LocalDecisionScope`):
- `MICRO`: May execute autonomously (minor parameter tuning within active task bounds).
- `TASK` / `CROSS_TASK`: Requires explicit Site Agent approval prior to execution.

**Entity Descriptor Integration** ([ADR-004](004-entity-representation.md)): Adopts Entity Descriptors (Ochiai et al., arXiv:2304.04498) as the unified machine self-representation model, embedding `EntityDescriptor` in `CapabilityManifest` and `entity_state_summary` in `Heartbeat`.

**Agent Dialogue Protocol** ([ADR-005](005-agent-dialogue-protocol.md)): Supports structured inter-agent communication via `SituationReport`, `LocalDecision`, and `PlanProposal`.

## Related

- [safety-boundary.md](../safety-boundary.md) — LLMs operate strictly at the task/advisory level
- [ADR-003](003-independent-safety-channel.md) — Independent safety channel
- [ADR-004](004-entity-representation.md) — Entity Descriptor as unified representation of site objects
- [ADR-005](005-agent-dialogue-protocol.md) — Agent Dialogue Protocol
