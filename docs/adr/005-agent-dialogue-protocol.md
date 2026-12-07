<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-005: Agent Dialogue Protocol

## Status

Accepted

## Context

Through Milestone M3, CAP supported strictly top-down command-and-report flows via `WorkOrder`, `ProgressEvent`, and `HandoverEvent`. Machine Agents acted purely as passive skill executors carrying out Site Agent directives and reporting completion ratios.

In real field operations, however:

- Machines detect local environmental changes (such as unexpected soil hardness or haul-road obstructions) and need to convey structured situational context to the Site Agent immediately.
- Machines should perform minor tactical adjustments autonomously (e.g., feed/digging rate micro-tuning) while escalating task-altering decisions for explicit approval.
- Machines should be able to propose plan modifications (e.g., recommending shallower cut depth upon hitting a clay stratum).

To enable bidirectional tactical coordination without compromising actuator safety, Machine Agents host an advisory LLM or SLM and communicate via a structured Agent Dialogue Protocol.

## Decision

**Adopt the 3-Layer LLM Architecture and the structured Agent Dialogue Protocol.**

### 3-Layer Architecture

| Layer | Host | Model | Responsibility | Control Authority |
|-------|------|-------|----------------|-------------------|
| [A] Strategic Layer | Site Agent | Large LLM (e.g., GPT-4 / Gemini Pro) | Site-wide planning, scheduling, dialogue interpretation | `TaskGraph` / `WorkOrder` |
| [B] Tactical Layer | Machine Agent | LLM/SLM (e.g., Gemini Flash / GPT-4o-mini / Phi-3) | Situation assessment, state description, proposals | **Advisory only** |
| [C] Execution Layer | Safety Supervisor | None (deterministic) | 100 Hz control, motion inhibit, safe stop | Direct actuator gating |

**Core safety constraint: Layer [B] models (LLM/SLM) NEVER command actuators directly.**
All physical motion and actuator control pass exclusively through deterministic Layer [C] supervision.

### Dialogue Protocol

Defined in `proto/cap/v0/core/dialogue.proto`:

**Message Types:**
- `SituationReport` — Machine → Site: Current tactical situation report (natural-language summary + structured `observed_facts`)
- `LocalDecision` — Machine → Site: Tactical adjustment executed (`MICRO`) or proposed for approval (`TASK` / `CROSS_TASK`)
- `PlanProposal` — Machine → Site: Proposed modification to the active task or work plan
- `DialogueMessage` — Individual turn carrying `intent`, typed content, and `DialogueProvenance`
- `AgentDialogue` — Conversation envelope (`dialogue_id`, `participant_ids`, `task_id`, ordered `messages`)

**`DialogueIntent` Values:**
- `SITUATION_REPORT`: Field situation report
- `LOCAL_DECISION`: Local tactical decision or approval request
- `PLAN_PROPOSAL`: Plan modification proposal
- `ACKNOWLEDGEMENT`: Receipt acknowledgement
- `INSTRUCTION`: Directive from the Site Agent
- `QUERY`: Clarification request

### `LocalDecisionScope` (Autonomy Scope Governance)

| Scope | Description | Approval Requirement |
|-------|-------------|----------------------|
| `MICRO` | Fine-grained parameter tuning (e.g., dig cycle speed, swing rate within envelope) | Not required — autonomous execution permitted |
| `TASK` | Decisions altering the active task (e.g., changing excavation method or pausing work) | **Site Agent approval required** |
| `CROSS_TASK` | Decisions affecting multiple tasks or peer machines (e.g., schedule or zone reassignment) | **Site Agent approval required** |

Approval flow:
1. Machine Agent sends `LocalDecision(scope=TASK, approval_required=true)`.
2. Site Agent evaluates the request and replies via `AgentDialogue` with `approved=true` or `approved=false`.
3. Machine Agent MUST NOT execute the proposed `TASK` or `CROSS_TASK` action until `approved=true` is received.

### `DialogueProvenance` (Origin and Auditability)

Every `DialogueMessage` carries a `DialogueProvenance` record:
- `agent_id`: Originating agent identifier
- `model_id`: Model identifier (e.g., `"gemini/gemini-2.0-flash"`, `"ollama/phi3:mini"`, `"fake-rule-based"`)
- `confidence`: Model confidence score (`0.0`–`1.0`)
- `reasoning_summary`: Concise summary of the generation rationale

This metadata enables deterministic auditing, replay, and post-incident attribution of all LLM-generated utterances.

## Consequences

### Benefits

- **Bidirectional intelligence**: Elevates Machine Agents from passive skill runners to grounded tactical collaborators.
- **Graduated autonomy**: `MICRO` decisions avoid round-trip latency while `TASK` and `CROSS_TASK` gates preserve centralized oversight.
- **Full auditability**: Provenance attaches model identity, confidence, and rationale to every dialogue turn.
- **Actuator safety preserved**: Strict advisory-only boundaries keep Layer [C] independent in accordance with [ADR-003](003-independent-safety-channel.md).
- **Grounded multi-agent coordination**: Combines Entity Descriptor state ([ADR-004](004-entity-representation.md)) with structured two-tier LLM dialogue.

### Constraints

- Reasoning quality depends on the configured model backend and prompting; deterministic rule-based fallbacks (`fake-rule-based`) ensure baseline functionality without an LLM.
- Dialogue round-trips can add latency on critical paths if overused; `MICRO` scope mitigates this for local parameter adjustments.
- Site Agent implementations must provide deterministic fallback handling when free-text dialogue fields fail validation or parsing.

## Related

- [ADR-001](001-llm-site-agent-only.md) — 3-Layer LLM Architecture
- [ADR-003](003-independent-safety-channel.md) — Independent Safety Channel (Layer [C] principle)
- [ADR-004](004-entity-representation.md) — Entity Descriptor Representation (shared dialogue context)
- [dialogue.proto](../../proto/cap/v0/core/dialogue.proto) — Dialogue message definitions
- [safety-boundary.md](../safety-boundary.md) — Boundaries on LLM scope
