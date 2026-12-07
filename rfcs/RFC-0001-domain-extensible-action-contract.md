<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# RFC-0001: Domain-extensible action contract (typed skill params via `Any`)

| Field | Value |
|---|---|
| RFC | 0001 |
| Title | Domain-extensible action contract (typed skill params via `Any`) |
| Author(s) | R-Okauchi (`@R-Okauchi`) |
| Status | Draft |
| Created | 2026-06-04 |
| Last Updated | 2026-06-04 |
| Related ADR | ADR-008 (versioning: v0 is additive-only), ADR-011 (Domain Pack architecture) |
| Related Discussion | (TBD) |
| Reference Implementation | **Phase 1 landed (additive, non-breaking)**: `SkillInvocation` (`core/skill.proto`), `WorkOrder.invocation` (`core/site_agent.proto`), deprecation of `WorkOrder.parameters`, Core conformance (`cap-conformance/tests/test_skill_invocation.py`). **Phase 2 landed (additive, non-breaking)**: `Intent.domain_intent` (`google.protobuf.Any`), new `domains/construction/intent.proto`, deprecation of legacy construction intent messages/oneof fields in Core, `SkillExecution.invocation` + deprecation of `SkillExecution.parameters`. No field deletion or tag reservation occurs within `cap.v0`; removal is deferred to the `cap.v1.core` boundary. |

## Summary

CAP is designed as a multi-domain, multi-vendor cooperative agent protocol, yet its representation of **"which action a machine should execute, with what typed arguments"** previously fragmented across three to four inconsistent mechanisms—including **construction/excavator-specific types hardcoded directly into Core**. This RFC: (1) introduces a **domain-agnostic action envelope**, `SkillInvocation`, in Core where Domain Packs attach strongly typed parameter messages via `google.protobuf.Any`; (2) adds `Intent.domain_intent` (`google.protobuf.Any`) so domain-specific fine-grained intents travel without modifying Core; (3) establishes `domains/construction/intent.proto` as the canonical home for construction intents while marking legacy construction intents in Core `deprecated`; and (4) deprecates untyped `map<string, string> parameters` blobs on `WorkOrder` and `SkillExecution`. Because `cap.v0` is strictly additive-only under ADR-008, legacy Core messages and fields remain on the wire alongside the new typed fields throughout `v0`. New Domain Packs (Agriculture, Mining, Intralogistics, etc.) can therefore define strongly typed skill parameters and intents **with zero modifications to CAP-Core**.

## Motivation

Auditing the `v0` proto schemas exposed four concrete layering and type-safety defects in how actions and parameters were represented:

1. **Domain leakage into Core**: `Intent.payload` (`core/intent.proto`) mixed genuinely universal mobility primitives (`drive`, `stop`) with **excavator/earthwork-specific** oneof arms: `dig` (`DigIntent`), `swing` (`SwingIntent`), `load_truck` (`LoadTruckIntent`), `stabilize_arm` (`StabilizeArmIntent`), `dump` (`DumpIntent`), and `wait_for_load` (`WaitForLoadIntent`). Hardcoding domain arms in `cap.v0.core` violates Core's domain-agnostic layering, pollutes Agriculture or Intralogistics deployments with irrelevant earthwork types, and fails to scale as additional Domain Packs are introduced.
2. **Dangling extension reference**: A design comment in `domains/construction/skills.proto:54` explicitly stated that each skill carries a strongly typed parameter message *"carried via `google.protobuf.Any` inside CAP-Core's `SkillInvocation` (avoiding untyped string blobs)"*—yet **`SkillInvocation` was not defined in any `.proto` file**.
3. **`google.protobuf.Any` unused across CAP**: No wire mechanism existed for a Domain Pack to plug typed payloads into Core envelopes without editing Core `.proto` files.
4. **Persistence of untyped string-map blobs**: Both `WorkOrder.parameters` and `SkillExecution.parameters` used `map<string, string>`. Implementations smuggled structured numeric and geometric parameters (`dig_reach`, `swing_to_rad`, serialized waypoint JSON, etc.) inside string values, forfeiting schema validation, type safety, and cross-vendor interoperability.

Without this RFC, every new Domain Pack would face pressure to edit `cap.v0.core` (compounding layering violations), implementations would continue smuggling untyped strings inside `map<string, string>`, and `SkillInvocation` would remain an unimplemented design note.

## Background

- CAP separates `core/` (domain-agnostic coordination, framing, authority, and lifecycle) from `domains/<name>/` (Domain Packs), as established in ADR-011 and `rfcs/domain-pack-template.md` for Construction, Agriculture, Mining, Forestry, and Intralogistics.
- `domains/construction/skills.proto` already places `enum SkillName` and strongly typed parameter messages (`ExcavateBatchParams`, `HaulRouteParams`, `DumpParams`) in the proper layer; what was missing was the Core envelope to carry them.
- In `core/intent.proto`, `DriveIntent` (carrying `PlanContractWire` / trajectory contract + `abort_policy`) and `StopIntent` apply universally to any mobile cooperative machine; only `Dig`, `Swing`, `LoadTruck`, `StabilizeArm`, `Dump`, and `WaitForLoad` are construction-specific.

## Detailed Design

### Proto schema changes

**(1) Introduce the domain-agnostic action envelope in Core** (`core/skill.proto`):

```protobuf
import "google/protobuf/any.proto";

// SkillInvocation: domain-agnostic envelope for "invoke skill X with typed params".
// The domain-specific parameters travel as a google.protobuf.Any so a new Domain
// Pack can plug in its own typed message WITHOUT any core change.
message SkillInvocation {
  string skill_id                  = 1;  // stable id; domain-namespaced (e.g. "construction.excavate_batch")
  string skill_name                = 2;  // human-facing label
  google.protobuf.Any typed_params = 3;  // domain param message (e.g. construction.ExcavateBatchParams)
  map<string, string> metadata     = 4;  // free-form metadata only (NOT typed action arguments)
}
```

**(2) Make `Intent` domain-extensible** (`core/intent.proto`): Retain universal arms (`drive`, `stop`) in Core, mark legacy construction arms `deprecated` without removing them in `v0`, and add `domain_intent` (`google.protobuf.Any`) for all domain-specific intents:

```protobuf
// Before (core leaks construction specifics)
message Intent {
  // ...
  oneof payload {
    DriveIntent drive = 10;
    DigIntent dig = 11;                   // construction-specific — leaks into core
    SwingIntent swing = 12;               // "
    LoadTruckIntent load_truck = 13;      // "
    StabilizeArmIntent stabilize_arm = 14;// "
    DumpIntent dump = 15;                 // "
    WaitForLoadIntent wait_for_load = 16; // "
    StopIntent stop = 30;
  }
}

// After in cap.v0 (additive-only: legacy arms remain, deprecated)
message Intent {
  // ...
  oneof payload {
    DriveIntent drive = 10;               // generic: any mobile agent
    DigIntent dig = 11 [deprecated = true];
    SwingIntent swing = 12 [deprecated = true];
    LoadTruckIntent load_truck = 13 [deprecated = true];
    StabilizeArmIntent stabilize_arm = 14 [deprecated = true];
    DumpIntent dump = 15 [deprecated = true];
    WaitForLoadIntent wait_for_load = 16 [deprecated = true];
    StopIntent stop = 30;                 // generic
    google.protobuf.Any domain_intent = 40;  // NEW: e.g. construction.DigIntent
  }
}

// At the cap.v1.core boundary only, the deprecated construction arms may be
// removed and their field tags reserved. ADR-008 forbids doing that inside v0.
```

**(3) Relocate canonical construction intents into the Construction Domain Pack** (`domains/construction/intent.proto`, NEW): Define `DigIntent`, `SwingIntent`, `LoadTruckIntent`, `StabilizeArmIntent`, `DumpIntent`, and `WaitForLoadIntent` under `cap.v0.domains.construction` with identical field shapes as the canonical definitions going forward. Annotate the legacy Core messages with `option deprecated = true`, the legacy oneof fields with `[deprecated = true]`, and comments noting `[DEPRECATED] Removed in cap.v1.core`.

**(4) Deprecate untyped string-map parameter blobs** (`core/site_agent.proto`, `core/skill.proto`):

```protobuf
message WorkOrder {
  // ...
  map<string, string> parameters = 8 [deprecated = true];  // untyped string blob -> deprecated
  SkillInvocation invocation = 15;                          // NEW: typed action contract
}

message SkillExecution {
  // ...
  map<string, string> parameters = 5 [deprecated = true];  // untyped string blob -> deprecated
  SkillInvocation invocation = 9;                           // NEW: typed execution record
}
```

### State machine changes

None. `WorkOrder` and `Intent` lifecycles and state transitions remain completely unchanged; this RFC modifies **payload representation only**.

### Wire compatibility

- **Strictly additive**: `WorkOrder.invocation`, `SkillExecution.invocation`, and `Intent.domain_intent` use fresh field tags. Older receivers safely ignore unknown fields and continue operating via `parameters` maps or legacy Core intent arms (dual-writing both typed and legacy fields is recommended throughout the deprecation window).
- **Zero `v0` removals**: Migrating `DigIntent` and sibling messages from Core to `domains/construction` adds canonical domain messages while keeping Core counterparts `deprecated`. Field-tag reservation (`reserved`) occurs strictly when removing deprecated fields in `cap.v1.core`, preserving ADR-008's additive-only invariant within `v0`.
- Both forward (old → new) and backward (new → old) interoperability hold across the deprecation window via dual-write / string-map fallback.

### Conformance impact

- **Core conformance (Levels 1 / 2)** remains strictly domain-agnostic: new tests (`cap-conformance/tests/test_skill_invocation.py`) verify that `SkillInvocation.typed_params` and `Intent.domain_intent` **round-trip opaque `google.protobuf.Any` payloads** losslessly (`type_url` and serialized bytes preserved) without coupling Core tests to any domain schema.
- **Construction Domain Pack conformance** validates typed construction payloads such as `ExcavateBatchParams` and `cap.v0.domains.construction.DigIntent`.
- **Future Domain Packs** ship their own typed payload conformance tests under `cap-conformance/domains/<name>/` while Core conformance remains invariant.

### Security impact

- `google.protobuf.Any` carries an arbitrary `type_url` plus raw bytes. Conformant receivers **MUST unpack only allowlisted domain message types** and reject unknown `type_url` values deterministically without reflective instantiation of arbitrary classes, preventing type-confusion vulnerabilities. Orthogonal to mTLS and RBAC.

### Performance impact

- `google.protobuf.Any` adds a compact `type_url` string (~40–60 bytes) around compact binary-encoded Protobuf fields, which is frequently smaller on the wire than stringified JSON/float key-value maps. Overhead is negligible.

## Alternatives Considered

- **A. Maintain the status quo**: Keep `map<string, string>` and hardcoded construction intents in Core. Rejected: forces Core edits for every new Domain Pack, forfeits schema validation, and leaves `SkillInvocation` dangling.
- **B. Keep expanding `Intent.payload` oneof in Core for every domain**: Add Mining, Agriculture, and Intralogistics intents directly to `core/intent.proto`. Rejected: turns Core into a monolithic union coupled to every Domain Pack at compile time.
- **C. Proto2-style `extensions` ranges**: Deprecated/restricted in `proto3`. `google.protobuf.Any` is native, explicit, and standard across `proto3` ecosystems. Rejected.
- **D. This RFC (`google.protobuf.Any` envelopes + Core / Domain Pack separation)**: Selected. Native `proto3`, zero Core churn when adding new domains, strongly typed schemas, and fulfills the original `SkillInvocation` architecture.

## Open Questions

Current design resolutions proposed by the author (`@R-Okauchi`) for reviewer confirmation:

- **Relationship between `Intent` and `SkillInvocation`** → **Keep both with distinct architectural roles**. `SkillInvocation` is the Site → Machine **`WorkOrder`-layer** high-level typed task contract, whereas `Intent` (`intent.proto` / `control.proto`) is the intra-machine **planner → executor control-layer** declarative primitive. Because their granularities and lifecycles differ, they remain separate envelopes using the same `Any` extension pattern.
- **`skill_id` namespacing** → **Standardize on `"<domain>.<skill>"`** in this RFC (e.g., `construction.excavate_batch`), matching the Domain Pack namespace `cap.v0.domains.<domain>`.
- **Advertising `type_url` allowlists on connection** → **Deferred to a follow-up RFC**, to be unified with `CapabilityManifest` skill parameter schema advertisement. Implementations maintain static per-pack allowlists in the interim.
- **Placement of `PlanContractWire` / `TrajectoryRequest`** → **Retain in Core**, as path/trajectory contracts apply universally to any mobile cooperative agent (`DriveIntent.plan`).

None of these resolutions introduce breaking wire changes.

## Migration Plan

Non-breaking (additive fields + deprecations, compliant with ADR-008):

1. **v0.(n)**: Land `SkillInvocation`, `Intent.domain_intent`, and `domains/construction/intent.proto` (coexisting with `deprecated` Core construction intents and `deprecated` `parameters` maps). Reference implementations dual-write both paths.
2. **v0.(n+1)**: Migrate reference implementations and active Domain Packs primarily to the typed `Any` path; require typed path support in Domain Pack conformance.
3. **`cap.v1.core` boundary**: After a deprecation window of at least two minor releases, remove deprecated construction intents and `parameters` string maps exclusively in the next major package (`cap.v1.core`) and mark their legacy field tags `reserved`. Never remove them in `cap.v0.core`.

## Rollout Plan

- **Reference implementation**: Implement `SkillInvocation` / `Any` round-tripping in `cap-reference` and migrate construction parameters (e.g., `parameters["dig_reach"]` → `construction.ExcavateBatchParams` inside `Any`).
- **Conformance**: Add opaque `Any` round-trip tests to Core conformance and typed parameter/intent tests to Construction Domain Pack conformance.
- **Documentation**: Update `rfcs/domain-pack-template.md` to specify carrying typed skill parameters in `SkillInvocation.typed_params` (`Any`) and fine-grained domain intents in `Intent.domain_intent` (`Any`).

## References

- `proto/cap/v0/domains/construction/skills.proto` (existing typed parameter pattern and original `SkillInvocation` design note)
- `proto/cap/v0/core/intent.proto` & `proto/cap/v0/core/skill.proto`
- `docs/adr/008-versioning.md` (v0 additive-only compatibility policy)
- `docs/adr/011-domain-pack-architecture.md` & `rfcs/domain-pack-template.md`
- `google.protobuf.Any` (`proto3` standard type-erased extension envelope)
- Comparable industry patterns: ROS 2 `action`/`msg` package separation, OPC UA Companion Specifications (Core + industry companions), AUTOSAR generic vs. domain profiles
