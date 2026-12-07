<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# RFC-NNNN: <Short Title>

| Field | Value |
|---|---|
| RFC | NNNN |
| Title | <Short Title> |
| Author(s) | <Your Name> (`@github-handle`) |
| Status | Draft \| Proposed \| Accepted \| Final \| Rejected \| Withdrawn \| Superseded |
| Created | YYYY-MM-DD |
| Last Updated | YYYY-MM-DD |
| Related ADR | (optional, link to `docs/adr/NNN-*.md` if applicable) |
| Related Discussion | (link to GitHub Discussion thread) |
| Reference Implementation | (link to PR in `cap-reference` / other repo) |
| Supersedes | (optional, list RFC numbers this replaces) |
| Superseded by | (optional, link to successor RFC if `Status = Superseded`) |

## Summary

One-paragraph summary (3–5 sentences). Aim for: "A reader should be able to predict the rest of the RFC after reading this paragraph alone."

## Motivation

Why is this change necessary? What concrete problem does it solve?

- What is impossible, awkward, or inconsistent in the current specification?
- Which users, machine roles, or deployment scenarios are affected?
- What failure mode or technical debt persists if this RFC is not approved?

## Background

(Optional) Concise background concepts needed to read this RFC. Link to existing specifications or ADRs rather than duplicating lengthy exposition.

## Detailed Design

Normative technical specification of the proposed change. **This is the core of the RFC.** Include the applicable subsections below:

### Proto schema changes

```protobuf
// Before
message Foo {
  string bar = 1;
}

// After
message Foo {
  string bar = 1;
  string baz = 2;  // NEW
}
```

### State machine changes

(If applicable) Provide state transition diagrams or transition matrices using Mermaid (and link any accompanying TLA+ / Z3 / Lean 4 formal models):

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Active: WorkOrder received
    Active --> Done: SUCCEEDED
```

### Wire compatibility

- Can existing implementations (`cap-reference` v0.x) parse messages produced under the updated proto schema?
- Forward compatibility (older sender → newer receiver)
- Backward compatibility (newer sender → older receiver)
- If introducing a breaking change: specify the mandatory package/version migration path (see ADR-008)

### Conformance impact

- Are existing conformance tests (Levels 1 / 2 / 3) affected?
- What new conformance test cases are required?

### Security impact

- Does the proposal introduce new attack surfaces or trust assumptions?
- How does it interact with mTLS, RBAC, and spatial authority / safety boundaries?

### Performance impact

- Wire payload size delta
- CPU, memory, or latency impact on constrained field hardware

## Alternatives Considered

Other designs evaluated and why each was rejected. Always include **"Do nothing (maintain the status quo)"** as an explicit baseline alternative.

## Open Questions

Unresolved issues that must be settled before merging or promoting the RFC, along with specific questions for community review.

## Migration Plan

(Required for deprecations or breaking changes) Step-by-step migration procedure for existing implementations, including deprecation windows (typically at least two minor releases) and wire-compatibility guarantees.

## Rollout Plan

- Expected timeline for landing the reference implementation
- Conformance suite update schedule
- Specification and documentation updates

## References

- Related CAP ADRs and RFCs
- External standards (ISO, VDA, OPC UA, etc.)
- Academic papers and formal verification artifacts
- Comparable designs in other open protocols
