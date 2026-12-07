<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# Contributing to CAP (Cooperative Agent Protocol)

Thank you for contributing to CAP. This project is governed under Apache License 2.0 and the DCO (Developer Certificate of Origin). Every commit requires a `Signed-off-by:` trailer (see [Developer Certificate of Origin (DCO)](#developer-certificate-of-origin-dco) below).

## How to Contribute

### Small Proto Changes

For non-breaking additions that do not alter existing wire-format semantics (such as additive fields, comment fixes, or new enum values):

1. Create a `feature/*` branch.
2. Edit files under `proto/cap/v0/core/` or `proto/cap/v0/domains/<domain>/`.
3. Run `make lint` and ensure all lint checks pass.
4. Run `make breaking` to verify that no breaking changes were introduced.
5. Open a pull request with `Signed-off-by:` commits for review.

### Changes Requiring an RFC (Major)

Write an RFC before implementation for any of the following changes (see [`rfcs/README.md`](rfcs/README.md) for details):

- Adding a new message type or field with **significant semantic impact**
- Field deprecation or removal
- Adding or modifying state-machine transitions
- Adding a transport profile
- Modifying the security model
- Adding or modifying a conformance level
- **Proposing a new Domain Pack** (use [`rfcs/domain-pack-template.md`](rfcs/domain-pack-template.md))
- Breaking changes (`cap.vN` -> `cap.vN+1`)

### Adding an ADR

1. Create a new ADR file in `docs/adr/` using the next sequential number (continuing from existing ADR-001..012).
2. Follow the template structure: Status / Context / Decision / Consequences / References.
3. Substantial protocol ADRs typically follow an accepted RFC.
4. Open a pull request.

### Contributing a New Domain Pack

CAP follows a two-tier architecture consisting of universal Core (`cap.v0.core`) and domain-specific Domain Packs ([ADR-011](docs/adr/011-domain-pack-architecture.md)). To propose a new Domain Pack (Agriculture, Mining, Forestry, Intralogistics, or another industrial domain):

1. Copy [`rfcs/domain-pack-template.md`](rfcs/domain-pack-template.md) to `rfcs/RFC-NNNN-domain-pack-<name>.md`.
2. Gather community feedback in GitHub Discussions.
3. Submit and merge the RFC pull request (`Status: Proposed`).
4. Implement `skills.proto`, `zones.proto`, and `equipment.proto` under `proto/cap/v0/domains/<name>/`.
5. Add conformance tests under `cap-conformance/domains/<name>/`.
6. Provide a reference implementation in `cap-reference` (or a dedicated repository).

### Adding Sample Payloads

1. Create or choose an appropriate directory under `examples/`.
2. Ensure every JSON file conforms to the corresponding Protobuf definition.
3. Use `camelCase` field names (standard Protobuf JSON mapping).

## Development Setup

### Prerequisites

- [buf CLI](https://buf.build/docs/installation)
- Protocol Buffers compiler (`protoc`) — managed automatically via `buf`

### Commands

```bash
cd cap-spec/
make lint      # Lint proto files
make gen       # Generate code (Python, C++, TypeScript)
make breaking  # Detect breaking wire/API changes
make clean     # Remove generated artifacts
```

## Style Guide

### Proto

- Core package name: `cap.v0.core` (e.g. `cap.v0.core.machine_agent`)
- Domain Pack package name: `cap.v0.domains.<domain>` (e.g. `cap.v0.domains.construction.skills`)
- Enum values: `ENUM_NAME_VALUE` format (e.g. `MACHINE_TYPE_EXCAVATOR`)
- First enum value: `*_UNSPECIFIED = 0`
- Message names: `PascalCase`
- Field names: `snake_case`
- Comments: Document the semantics of each message and field using `//`
- Skill names: `<domain>.<skill_name>` (e.g. `construction.excavate_batch`)

### JSON Examples

- Field names: `camelCase` (standard Protobuf JSON mapping)
- Timestamps: RFC 3339 format (e.g. `2026-03-19T09:00:00Z`)

### SPDX Headers

Every source file must begin with an `SPDX-License-Identifier` header:

```text
// SPDX-License-Identifier: Apache-2.0
// Copyright YYYY CAP Authors
```

CI runs `reuse lint` to enforce license header compliance.

## Developer Certificate of Origin (DCO)

CAP operates under the [Developer Certificate of Origin](https://developercertificate.org/). Every commit must include a `Signed-off-by:` trailer:

```bash
git commit -s -m "Your commit message"
```

This automatically appends the following trailer to your commit message:

```text
Signed-off-by: Your Name <your.email@example.com>
```

By adding `Signed-off-by:`, contributors certify all clauses of DCO 1.1:

- (a) The contribution was created in whole or in part by the contributor, who has the right to submit it under Apache License 2.0; or
- (b) The contribution is based upon previous work covered by an appropriate open-source license, and the contributor has the right under that license to submit the work under Apache License 2.0; or
- (c) The contribution was provided directly to the contributor by another person who certified (a), (b), or (c), and the contributor has not modified it; and
- (d) The contributor understands and agrees that this project and the contribution are public and that a record of the contribution (including all personal information submitted with it, including the sign-off) is maintained indefinitely and may be redistributed consistent with this project or the open-source license(s) involved.

CAP **does not require a CLA (Contributor License Agreement)**. The DCO is legally sufficient, keeps contributor friction low, and remains compatible with future foundation hosting.

Pull requests containing commits without `Signed-off-by:` must be amended before merging. To add sign-offs to prior commits on your branch:

```bash
git rebase --signoff main
git push --force-with-lease
```

## License

All contributions are licensed under Apache License 2.0.
