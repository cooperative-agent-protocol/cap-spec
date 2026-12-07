<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# Governance

## Versioning Policy

CAP follows Semantic Versioning (SemVer) — see [ADR-008](docs/adr/008-versioning.md) for full details:

- **v0.x.y**: Incubation stage. Within `cap.v0`, wire changes remain additive-only; breaking package revisions require advancing the proto major package.
- **v1.0.0**: Stable release. No breaking changes are permitted until the next major version.

### Proto Versioning

- Include the major version in the package path: `cap.v0`, `cap.v1`.
- Introduce breaking major versions as new packages while retaining the previous package through its deprecation window before removal.
- CI enforces breaking-change detection via `buf breaking`.

## Branch Policy

| Branch | Purpose |
|--------|---------|
| `main` | Latest verified baseline. Direct pushes are prohibited. |
| `dev` | Integration branch receiving pull requests from feature branches. |
| `feature/*` | Feature development. Branched from `dev` and merged back via pull request. |
| `release/v*` | Release preparation. Branched from `dev` and merged into `main` after verification. |

## Decision Process

- Record significant architectural decisions as **ADRs (Architecture Decision Records)** in `docs/adr/`.
- All ADR additions and updates undergo pull request review.
- Substantial protocol additions, Domain Packs, and breaking changes follow the [RFC process](rfcs/README.md).

## Code of Conduct

All contributors are expected to engage respectfully and constructively in accordance with the project's [Code of Conduct](CODE_OF_CONDUCT.md).
