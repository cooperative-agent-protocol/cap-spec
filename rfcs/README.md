<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# CAP RFCs — Request for Comments

> Process for proposing, discussing, and recording substantive changes to the Cooperative Agent Protocol (CAP).

## Active & Historical RFCs

| RFC | Title | Status |
|-----|-------|--------|
| [RFC-0001](./RFC-0001-domain-extensible-action-contract.md) | Domain-extensible action contract (typed skill params via `Any`) | Draft |
| [RFC-0002](./RFC-0002-fleet-member-pose-uncertainty.md) | Fleet member pose uncertainty and heading reference | Proposed |
| [RFC-0003](./RFC-0003-occupancy-gated-reservation.md) | Occupancy-gated reservation: entry permits, custody and vacancy | Superseded by [RFC-0004](./RFC-0004-authority-kernel.md) |
| [RFC-0004](./RFC-0004-authority-kernel.md) | Authority kernel: leased, custodial authority over cells of space | Proposed |

## When to Write an RFC

Routine bug fixes, documentation improvements, and non-semantic cleanups only require a GitHub Pull Request. Write an RFC for **changes with semantic or ecosystem-wide impact**, including:

- Adding new message types, fields, or enum values with non-trivial protocol semantics
- Deprecating or removing existing fields
- Adding or modifying normative state-machine transitions
- Adding a new transport profile (beyond gRPC / MQTT / WebSocket)
- Modifying the security or spatial authority model
- Adding or changing a conformance level
- Proposing a new **Domain Pack** (Agriculture, Mining, Forestry, Intralogistics, etc.)
- Modifying the project governance model
- Breaking changes (wire-format-incompatible package revisions)
- Establishing a formal liaison relationship with an external standards body

## RFC Lifecycle

```text
                ┌────────────────────┐
                │  Draft (in PR)     │  ← author opens PR with rfcs/RFC-NNNN-*.md
                └─────────┬──────────┘
                          │
                  community discussion
                  (GitHub Discussions linked from PR)
                          │
                          ▼
                ┌────────────────────┐
                │  Proposed (merged) │  ← maintainer merges with `Status: Proposed`
                └─────────┬──────────┘
                          │
                  reference implementation lands
                          │
                          ▼
                ┌────────────────────┐
                │  Accepted          │  ← maintainer updates `Status: Accepted`
                └─────────┬──────────┘
                          │
                shipped in a release tag
                          │
                          ▼
                ┌────────────────────┐
                │  Final / Shipped   │
                └────────────────────┘

Other terminal statuses:
  Rejected   — community / maintainer consensus against
  Withdrawn  — author withdraws
  Superseded — replaced by a later RFC (link to the successor)
```

## How to Write an RFC

1. Check the highest assigned RFC number (`ls cap-spec/rfcs/`) and increment by `1`.
2. Copy [`RFC-0000-template.md`](./RFC-0000-template.md) to `cap-spec/rfcs/RFC-NNNN-short-title.md`.
3. Open a GitHub Discussion thread and cross-link it with your RFC Pull Request.
4. Gather community review and iterate on the PR.
5. Maintainers merge the RFC with `Status: Proposed`.
6. Once the reference implementation lands (in `cap-reference`), update the status to `Status: Accepted`.
7. Once shipped in a tagged release, update the status to `Status: Final`.

## Domain Pack RFCs

Proposals that introduce a new industrial Domain Pack (e.g., Agriculture, Mining, Forestry, Intralogistics) use the dedicated **Domain Pack Proposal Template** in [`domain-pack-template.md`](./domain-pack-template.md).

Every Domain Pack RFC MUST explicitly specify:

- Domain scope and relationship to existing industry standards (e.g., ISO TC23, ISO TC82, VDA 5050)
- Skill namespace prefix (`agriculture.*`, `mining.*`, etc.)
- Required domain message definitions (`skills.proto`, `intent.proto`, `zones.proto`, `equipment.proto`)
- Compatibility verification against the existing CAP-Core API
- Domain conformance test coverage (`cap-conformance/domains/<name>/`)
- Reference implementation commitment and maintainer resourcing
- Candidate standards-body outreach and liaison targets

## Naming Convention

```text
RFC-0000-template.md            (template, never assigned)
RFC-0001-<kebab-case-title>.md  (first assigned RFC)
RFC-0002-<kebab-case-title>.md
...
```

Domain Pack RFCs share the same sequential numbering and state `"domain-pack-<name>"` in the filename:

```text
RFC-0042-domain-pack-agriculture.md
```

## Relationship to ADRs

| RFC | ADR |
|-----|-----|
| Process for **proposing and debating** a change | Record of a **settled architectural decision** |
| Discussion-oriented | Decision-oriented |
| A single RFC may yield multiple ADRs | An ADR may be authored independently for focused decisions |
| Lives under `cap-spec/rfcs/` | Lives under `cap-spec/docs/adr/` |

Rule of thumb: **use RFCs to deliberate proposals, and ADRs to record enduring architectural decisions**. Accepted RFCs that reshape CAP's foundational architecture are promoted into ADRs.
