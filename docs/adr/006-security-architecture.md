<!--
SPDX-License-Identifier: Apache-2.0
Copyright 2026 CAP Authors
-->

# ADR-006: Security Architecture

## Status

Accepted

## Context

Early CAP prototypes communicated over plaintext channels (`grpc.insecure_channel`) without authentication, authorization, or transport encryption. While acceptable for isolated laboratory simulation, the normative CAP specification must define concrete security requirements so independent implementers can deploy hardened multi-machine coordination systems in real industrial environments.

Field networks face the following STRIDE threat categories:

- **Spoofing**: An unauthorized device impersonates a Machine Agent and injects fabricated `ProgressEvent` or telemetry frames.
- **Tampering**: `WorkOrder` parameters (e.g., target excavation coordinates or dump destinations) are modified in transit.
- **Repudiation**: A Machine Agent executes a `LocalDecision` and later denies having acted without authorization.
- **Information Disclosure**: Eavesdropping exposes `Heartbeat` telemetry (coordinates, fuel levels) or site work plans (`GoalSpec`).
- **Denial of Service (DoS)**: Floods of forged `Heartbeat` frames exhaust Site Agent resources.
- **Elevation of Privilege**: A read-only `observer` client issues `WorkOrder` or `ModeCommand` messages.

## Decision

### 1. Transport Encryption: TLS 1.3 Mandatory

All production CAP communication channels MUST be encrypted using TLS 1.3 or higher. Plaintext channels MAY be permitted strictly in isolated local development and test environments.

### 2. Authentication: mTLS for Machine-to-Site, JWT for Human-to-Platform

| Communication Path | Authentication Mechanism | Rationale |
|--------------------|--------------------------|-----------|
| Machine Agent ↔ Site Agent (gRPC) | mTLS | Issues a unique X.509 client certificate per machine; machine-to-machine links favor hardware-backed certificates over bearer tokens |
| Machine Agent ↔ Site Agent (MQTT) | TLS + client certificate (or broker credentials) | Leverages standard MQTT broker TLS client authentication and topic ACLs |
| Operator Console ↔ Dashboard (WebSocket) | JWT (Bearer token) | Authenticates human operators via standard OAuth 2.0 / OIDC identity providers |
| External API | JWT (Bearer token) | Authenticates third-party fleet or enterprise integrations |

### 3. Authorization: Role-Based Access Control (RBAC)

| Role | Permitted Operations |
|------|----------------------|
| `site_admin` | Full administrative access: issue `WorkOrder`, issue `ModeCommand` (including transitions into `AUTONOMY`), manage roles and users |
| `operator` | Issue `WorkOrder`, issue `ModeCommand` (excluding transitions into full `AUTONOMY`), respond to `HandoverEvent`, view dashboards |
| `machine_agent` | Send `CapabilityManifest`, `Heartbeat`, `WorkOrderAck`, `ProgressEvent`, `FaultEvent`, `HandoverEvent`, `SafetyEvent`, `AgentDialogue`, `EntityStateUpdate`, and `AuthorityFrame` gate messages |
| `observer` | Read-only access: view dashboards and inspect audit logs |

Permitted sender roles are enforced per `CapFrame` payload type; any unauthorized request MUST be rejected with `CapError(3006, AUTHORIZATION_DENIED)`.

### 4. Certificate Management

- A dedicated Site CA (Certificate Authority) is provisioned when deploying the Site Agent.
- Each Machine Agent receives a unique client certificate bound to its `machine_id`.
- Certificate validity period: implementation-defined (recommended: 1 year or aligned with site deployment duration).
- Certificate revocation: enforced via CRL or OCSP stapling/checks.

### 5. Audit Trail Integration

- Every authorization decision (grant or denial) MUST be recorded as an `AuditEvent`.
- `DialogueProvenance.agent_id` MUST match the authenticated mTLS certificate Common Name (CN) / SAN identity.
- End-to-end operational traceability reuses the `plan_hash` digest chain across `MessageHeader` frames.

## Consequences

- Production reference deployments must enable TLS 1.3 / mTLS transport credentials.
- This ADR establishes the normative specification; local automated test harnesses may continue using `insecure_channel` when explicitly configured for testing.
- MQTT deployments require corresponding broker ACL rules (e.g., Mosquitto ACLs binding client CNs to machine topics).
- JWT issuer / OIDC identity provider deployment belongs to the operator platform layer hosting the operator console.
