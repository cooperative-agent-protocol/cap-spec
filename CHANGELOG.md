<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# Changelog — `cap-spec`

All notable changes to the CAP (Cooperative Agent Protocol) specification will
be documented in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
the project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
per [ADR-008](docs/adr/008-versioning.md).

## [Unreleased]

### Added
- RFC-0004 (proposed): the authority kernel - an arbiter at the site that binds cells of the ground to machines before
  any authority leaves it and unbinds them only on evidence (the gate's own numbered attestation, or anybody's timed
  sight of the machine's absence after it has come to rest), a gate at each machine between its planner and its
  drives, epochs for a lost journal, and clocks that are measured, not set. `proto/cap/v0/core/authority.proto`
  (`CapFrame.authority`, additive); formal model `formal/smt/authority_inductive.py` (an inductive invariant for any
  number of machines, cells and grants: 252 obligations) and `formal/smt/authority_explore.py`.
- RFC-0003 (proposed): occupancy-gated reservation - entry permits timed from the request's send, custody of a
  former holder until its vacancy is confirmed, expiry only when no permit is counted, the restart rule for a lost
  journal, the notice of a grant ended by another's act, and the requirements on a machine's entry gate. No proto
  change (the encoding on existing fields is given in the RFC); formal model `formal/tla/OccupancyHandover.tla`.
- RFC-0002: `FleetMemberState.position_sigma_xy_m` (optional, the reporting machine's horizontal 1-sigma) and
  `FleetMemberState.heading_reference` (`enum HeadingReference`: whether `pose.yaw` is the travelling body's or a
  slewing upper structure's) - additive; unset means not reported.
- ADR-012: Rationale for keeping `mean_field.proto` in CAP-Core rather than
  the Construction Domain Pack.
- ADR-011: Domain Pack Architecture — formal Core / Domain Pack boundary.
- ADR-010: Observability — OpenTelemetry semantic conventions for CAP.
- ADR-009: Relationship to OPC UA and OPC UA Companion Specification for
  Construction.
- ADR-008: Versioning and deprecation policy.
- `rfcs/` directory with RFC-0000 template and Domain Pack proposal
  template.
- `SECURITY.md` with vulnerability disclosure process + CNA registration
  roadmap.
- `proto/cap/v0/domains/construction/{skills,zones,equipment}.proto` —
  Construction Domain Pack v0 schemas.
- `proto/cap/v0/domains/construction/intent.proto` — Construction
  Domain Pack intent payloads carried by `Intent.domain_intent`.
- RFC-0001 typed action path: `Intent.domain_intent`,
  `SkillExecution.invocation`, and `SkillInvocation`-based typed payloads.
- SPDX-License-Identifier headers across all source files (Apache-2.0).
- buf.yaml `name: buf.build/cap-protocol/cap-core` for BSR module
  reservation.

### Changed
- **Rebrand**: "Construction Agent Protocol" → "Cooperative Agent Protocol"
  across all docs, READMEs, and package descriptions. CAP is now positioned
  as domain-agnostic with Construction as the v0 reference Domain Pack.
- **Proto namespace reorganization**: `cap.v0.*` → `cap.v0.core.*`. All 16
  proto files relocated from `proto/cap/v0/` to `proto/cap/v0/core/`.
  Python imports `from cap.v0 import ...` updated to `from cap.v0.core import ...`.
- `skill.proto` enum values renamed: `SKILL_EXECUTION_*` →
  `SKILL_EXECUTION_STATUS_*` (resolves pre-existing buf lint
  ENUM_VALUE_PREFIX violation; wire-format unchanged because value
  numbers remain stable).
- Core construction-specific intent messages / oneof fields are deprecated
  in favor of `cap.v0.domains.construction.*Intent` carried by
  `Intent.domain_intent`; removal is deferred to the `cap.v1.core` boundary
  per ADR-008.
- `WorkOrder.parameters` and `SkillExecution.parameters` are deprecated in
  favor of typed `SkillInvocation` payloads while remaining available for v0
  dual-write compatibility.
- `CONTRIBUTING.md` extended with DCO requirement + Domain Pack
  contribution workflow.

### Removed
- (none at this version — pre-release)

### Migration notes
- This is a **pre-public** release. No external consumers exist; the
  namespace reorganization is a single coordinated change without a
  deprecation window.

---

## [0.1.0] — Unreleased (Planned)

First public tag. To be cut once the autonomous backlog (A1-A10) lands and
user-action items (B1-B7) are complete. Will include:

- CAP-Core proto v0 (15 + mean_field message types)
- Construction Domain Pack v0
- Apache 2.0 LICENSE + NOTICE + SECURITY + CODE_OF_CONDUCT + GOVERNANCE
- mkdocs-material documentation site (EN + JA)
- PyPI / npm / Conan / BSR distribution
- Sigstore-signed wheels + CycloneDX SBOM + SLSA Build L3 attestation
- TLA+ formal models (TaskState / ReservationState / MachineMode /
  CAPCoordination) verified via TLC
