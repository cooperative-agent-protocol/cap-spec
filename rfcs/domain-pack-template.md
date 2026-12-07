<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# Domain Pack Proposal Template

> Required sections when proposing a new Domain Pack for CAP. Complete every section in this template in addition to the standard RFC header.

CAP is structured into a domain-agnostic Core specification (`Manifest`, `WorkOrder`, `Heartbeat`, `AgentDialogue`, `EntityDescriptor`, `AuthorityFrame`, `MeanFieldSnapshot`, and `SafetySupervisor` boundaries) plus domain-specific **Domain Packs** (`skills`, `intents`, `zones`, and `equipment`). The `v0.x` reference Domain Pack is **Construction**; proposals for **Agriculture**, **Mining**, **Forestry**, **Intralogistics**, and other industrial domains follow this template.

## RFC header

Include the standard header table from [`RFC-0000-template.md`](./RFC-0000-template.md), using the title format `Domain Pack: <Name>` (for example, `Domain Pack: Agriculture`).

## Domain Pack metadata

| Field | Value |
|---|---|
| Pack name | `agriculture` (lowercase ASCII; `kebab-case` permitted) |
| Skill namespace prefix | `agriculture.*` (e.g. `agriculture.plow`) |
| Proto namespace | `cap.v0.domains.agriculture.*` |
| Maintainer(s) | Name, GitHub handle, contact email, and affiliation |
| License | `Apache-2.0` (must match CAP-Core) |
| Reference implementation | Repository URL or path |
| Target conformance level | Core L1 + Pack L1 / Core L2 + Pack L2 / etc. |

## Domain definition

### Scope

Clearly define what CAP coordinates within this industrial domain:

- Target machine classes (e.g., tractor, combine harvester, sprayer, seeder)
- Target operations (e.g., tillage, planting, crop application, harvesting, field transport)
- Target operating environments (e.g., open-field row crops, orchards, paddy fields)
- Explicit non-goals (out of scope)

### Related standards

Document how the Domain Pack aligns with established standards in the target industry:

| Standard | Relationship |
|---|---|
| ISO TC23 (Tractors and machinery for agriculture and forestry) | Primary standards alignment target |
| ISO 11783 (ISOBUS) | Intended wire-level interoperability and field mapping |
| AEF (Agricultural Industry Electronics Foundation) | Candidate for future interoperability/certification alignment |
| (other) | ... |

### Relationship to existing ecosystem systems

Explain how CAP interacts with existing systems deployed in the domain (proprietary fleet management platforms, OEM telematics portals, onboard bus protocols): specify whether CAP acts as an orchestration layer above them or replaces ad-hoc integration layers.

## Proto definitions

### `skills.proto`

```protobuf
// cap-spec/proto/cap/v0/domains/agriculture/skills.proto
syntax = "proto3";
package cap.v0.domains.agriculture;

// Skill names and strongly typed parameter messages specific to agricultural operations.
message PlowParams { /* ... */ }
message PlantParams { /* ... */ }
// Carried inside cap.v0.core.SkillInvocation.typed_params (google.protobuf.Any).
```

### `intent.proto`

```protobuf
// cap-spec/proto/cap/v0/domains/agriculture/intent.proto
syntax = "proto3";
package cap.v0.domains.agriculture;

// Fine-grained domain intents carried inside
// cap.v0.core.Intent.domain_intent (google.protobuf.Any); CAP-Core never adds
// domain-specific oneof arms.
message PlowIntent { /* ... */ }
message PlantIntent { /* ... */ }
```

### `zones.proto`

```protobuf
// cap-spec/proto/cap/v0/domains/agriculture/zones.proto
syntax = "proto3";
package cap.v0.domains.agriculture;

// Domain-specific zone descriptors (field, headland, refill_point, ...).
```

### `equipment.proto`

```protobuf
// cap-spec/proto/cap/v0/domains/agriculture/equipment.proto
syntax = "proto3";
package cap.v0.domains.agriculture;

// Domain-specific equipment descriptors (tractor, harvester, sprayer, ...).
```

### Any requested Core additions (if applicable)

If designing a Domain Pack reveals a genuinely domain-agnostic capability missing from CAP-Core, propose that Core addition as a **separate Core RFC** rather than bundling Core wire changes into the Domain Pack RFC. By default, typed skill parameters travel in `SkillInvocation.typed_params` (`google.protobuf.Any`) and domain-specific intents travel in `Intent.domain_intent` (`google.protobuf.Any`) per [RFC-0001](./RFC-0001-domain-extensible-action-contract.md), requiring zero Core `.proto` changes.

## Conformance test suite

Provide an automated test suite under `cap-conformance/domains/<name>/` covering:

- Skill contract conformance tests (preconditions, typed parameter unpacking, postconditions, and reported metrics)
- Domain zone schema conformance tests
- Equipment manifest and `EntityDescriptor` conformance tests
- Domain-specific fault/error code validation (if applicable)

Core conformance Levels 1 / 2 / 3 apply unchanged, while Domain Pack conformance is **opt-in**:

```bash
pytest cap-conformance --target grpc://localhost:50051 --domain agriculture
```

## Reference implementation commitment

Every Domain Pack RFC MUST identify committed maintainers for its reference implementation:

- Maintainer names, affiliations, and contact handles
- Target initial release milestone
- Ongoing maintenance commitment (minimum 12 months)
- Security vulnerability and critical bug response SLA

Specify in the RFC whether the reference implementation will live inside `cap-reference` or in a dedicated repository (`cooperative-agent-protocol/cap-domain-<name>`).

## Adoption path

List candidate OEMs, system integrators, or research testbeds interested in adopting or piloting the Domain Pack:

| Organization | Status |
|---|---|
| Kubota | (e.g., technical brief shared / interest expressed / pilot committed) |
| Yanmar | ... |
| John Deere | ... |

Before promoting a Domain Pack RFC to `Accepted`, **at least one independent implementation commitment or pilot validation** (OEM interest, system integrator deployment, or university field testbed) is strongly recommended.

## Standards body outreach plan

| Standards Body | Approach | Target Timeline |
|---|---|---|
| ISO TC23 | National committee liaison inquiry (e.g., via JISC) | M+3 |
| AEF | Technical working group outreach | M+6 |
| (regional body) | ... | ... |

## Risks

- Semantic collisions with existing Domain Packs (e.g., reusing a generic skill name with incompatible physical semantics)
- Overlap or conflict with existing ISO / industry telematics standards
- Regulatory compliance constraints specific to the domain (e.g., agrochemical application rules, food safety traceability, environmental regulations)

## Naming guidelines

New Domain Pack names MUST follow these rules:

- Lowercase ASCII (`kebab-case` allowed where multi-word)
- Concise, industry-standard English noun
- Disjoint from existing or planned Domain Packs (`construction`, `agriculture`, `mining`, `forestry`, `intralogistics`)
- Sub-domains, if needed in the future, use dot notation (e.g., `agriculture.orchard`, `mining.surface`, `mining.underground`) and require a dedicated RFC

## Open questions

Address domain-specific operational considerations explicitly in the RFC:

- Regulatory requirements (functional safety, environmental reporting, data privacy)
- Network constraints (e.g., intermittent low-bandwidth rural/underground MQTT links)
- Regional operational variations (North America, Europe, Japan, Latin America, etc.)
- Dual-stack migration strategies alongside legacy onboard buses (e.g., operating ISOBUS and CAP side-by-side)
