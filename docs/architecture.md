# Architecture

This document details how **OpenBotEnterpriseStack** maps the [Enterprise Agentic AI Reference Architecture](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture) onto a runnable stack centered on [OpenBot](https://github.com/CopilotKit/OpenBot). It is a blueprint: later series parts add the working configuration.

**Core invariant:** No agent reaches a model, knowledge base, or target system without traversing a central policy decision point.

The architecture is anchored on three goals:

- **Manageability** — central inventory, ownership, and lifecycle.
- **Security** — least privilege, risk-tiered approvals, and technical enforcement.
- **Auditability** — tamper-resistant traceability across humans, agents, models, and tools.

Prompt guardrails are useful filters, not security boundaries. Any event log, runbook, or ticket can carry indirect prompt injection.

## 1. The 4+1 Planes

### 1.1 Human & Client Plane

The Enterprise AI Client is where authenticated operators submit requests, read responses, and view approval status.

- The client **displays** approval status. It **never grants** high-risk approvals.
- In this stack: the OpenBot client, reached only after enterprise SSO (SAML or OIDC).

### 1.2 Agent Plane

The Agent Runtime and the individual agents. The runtime manages prompts, guardrails, deterministic workflows, MCP bindings, and context retrieval (session history, agent memory, corporate knowledge bases, allowlisted web retrieval) through its own ACL-enforced data layer.

- In this stack: the OpenBot runtime, with its built-in agent or custom AG-UI agents (for example LangGraph, CrewAI, Pydantic AI, Google ADK, OpenAI or Claude Agent SDK, Mastra).
- Isolation: container per user / isolated bot, with optional gVisor sandboxes.
- Agents are treated as untrusted, bounded workloads. Identities are bound by the runtime from verified authentication, never taken from LLM text.

### 1.3 Gateway, Decision & Policy Plane

- **LLM Gateway** for model calls and **MCP Gateway** for tool calls.
- Neither gateway authorizes calls alone. Both route decisions to a **central Approval Service**.
- The Approval Service classifies risk (T0–T3), queries the **Policy Engine** (allow, deny, or additional approval), and — for T3 actions — validates centralized ITSM / Change Management approval records before any tool call is forwarded.
- In this stack: OpenBot's server gateway and its fail-closed Cedar (and CEL) policy engine provide the in-runtime enforcement point. The dedicated federated MCP Gateway and the externalized Approval Service + ITSM bridge are added around OpenBot (Parts 4 and 5).

### 1.4 Endpoints & Target Systems Plane

Approved enterprise LLM services, isolated MCP servers, and downstream targets (compute, directory, network, mail, management platforms) enforcing their native ACLs.

Hosting guidance from the reference architecture:

| Hosting option | Assessment |
| --- | --- |
| A. Central MCP platform | Recommended baseline: single audit choke point; unified identity, logging, and secrets. |
| B. Per-team self-hosted | Prototypes only: fragmented audit and inconsistent controls. |
| C. Hybrid | Mature evolution of A: read MCPs centralized; T2+ write MCPs in isolated zones sharing gateway, policy, and catalog. |

Windows-heavy targets using WinRM, LDAPS, or PowerCLI belong in a dedicated, segmented Windows execution zone.

### 1.5 Cross-Cutting Audit & Security Plane

Tamper-evident central logging and tracing (correlation IDs plus T3 audit references), SIEM/SOC anomaly detection, vault-backed service identities, and a kill switch to halt an agent, tool, or model route on risk.

- In this stack: OpenBot's OpenTelemetry audit export, extended with end-to-end `traceparent` correlation, SIEM shipping, and a cross-plane kill switch (Part 6).
- The central audit store runs under credentials isolated from the Agent Runtime and agents. No agent can alter or delete its own logs. Passwords, tokens, and raw T3 codes/MACs are never logged.

### Two enforcement paths

- **Context / knowledge retrieval** traverses the Agent Runtime data layer.
- **Operational tools** traverse the MCP Gateway.
- Both enforce Approval Service + Policy Engine + target (or source) ACLs.

## 2. Three Identities and the Permission Intersection

Three separate identities participate in every call. Collapsing them into one shared service account — or letting an agent impersonate a human — breaks least privilege and attribution.

| Identity | Represents | Example |
| --- | --- | --- |
| Human principal | Authenticated requester or ITSM stage approver (SSO + MFA). | `user-123` |
| Non-human agent identity | Logical / workload identity of the agent, scoped to specific tasks and tools. | `act.incident-triage` |
| Service identity | Least-privilege backend credential used by the Agent Runtime data layer or an MCP server (gMSA / vault-rotated). | `svc.runtime-context`, `svc.mcp-eventlog` |

### Permission intersection (no privilege inheritance)

An agent never inherits a user's admin rights, and a user cannot use an agent to exceed their own permissions. Every call evaluates the intersection of the human, the agent, and the service path:

```text
Allow ⟺ Human Permitted
        ∧ Agent Scope Permitted
        ∧ Policy Engine Allow
        ∧ Target ACL Allow
        ∧ (T3 ITSM Valid, for T3 only)
```

Identity rules carried over from the reference architecture:

- **No token passthrough.** User session tokens are never forwarded raw to MCP servers or targets. Each MCP uses a short-lived, target-scoped service credential (an event-log credential cannot call a hypervisor API).
- **Scheduled jobs** never fabricate a human principal. They run under a registered job identity with an accountable owner and bounded scope.
- **Directory prefixes vs. OAuth claims.** IdP/AD prefixes (`act.*`, `svc.*`) are distinct from RFC 8693 `sub` / `act` claims, which must be configured explicitly in the IdP.
- **No interactive logon and live revocation.** Service and agent accounts block interactive login; permission changes are re-evaluated on subsequent calls.

### Multi-hop delegation with RFC 8693 Token Exchange

When the user talks to Agent A and Agent A delegates to Agent B, which then calls an MCP server, authority must travel as a **scoped delegation**, not as the user's raw session token. Each hop exchanges the incoming token for a new, narrower token ([RFC 8693](https://datatracker.ietf.org/doc/html/rfc8693)) that records the subject (`sub`) and the acting party (`act`). Scope can only shrink along the chain.

```mermaid
sequenceDiagram
  autonumber
  actor U as User (user-123)
  participant C as OpenBot Client
  participant IdP as Identity Provider (Keycloak / AD)
  participant A as Agent A
  participant B as Agent B (delegated)
  participant G as MCP Gateway
  participant AS as Approval Service
  participant PE as Policy Engine
  participant M as MCP Server
  participant T as Target System

  U->>C: Sign in (SSO + MFA)
  C->>IdP: Authenticate
  IdP-->>C: User session (short-lived)
  U->>C: Request
  C->>A: Request + verified user and agent binding
  A->>IdP: Token Exchange (RFC 8693): subject = user, actor = Agent A, narrowed scope
  IdP-->>A: Delegated token for Agent A
  A->>B: Delegate sub-task + Agent A delegated token
  B->>IdP: Token Exchange: subject = user, actor chain = Agent A -> Agent B, narrower scope
  IdP-->>B: Delegated token for Agent B
  B->>G: Tool call + delegated token (never the raw user session token)
  G->>AS: Classify tier, bind operation context
  AS->>PE: Evaluate Human ∩ Agent ∩ Service scope
  PE-->>AS: allow / deny / additional approval
  alt T3 and ITSM approval missing or mismatched
    AS-->>G: hard stop (no policy decision issued)
    G-->>B: not executed, complete ITSM approval
  else Allowed
    AS-->>G: allow
    G->>M: Forward call
    M->>T: Short-lived, target-scoped service credential
    T-->>M: Result under native target ACL
    M-->>G: Result
    G-->>B: Result
  end
```

The delegated token proves *who is acting for whom*. It does not by itself authorize the tool call: the MCP Gateway, Approval Service, Policy Engine, and target ACL still decide.

## 3. T0–T3 Risk Tiers and Routing

Every tool and workflow is classified into one of four risk tiers. Target criticality or bulk blast radius can dynamically elevate the tier at runtime.

| Tier | Definition | Example tools | Baseline controls | Routing in this stack |
| --- | --- | --- | --- | --- |
| **T0** | Read-only internal knowledge base search. | `search_kb` | Authenticated user, user + agent permission check, source scope, access log. | Runtime data layer → Approval Service → Policy Engine → source ACL. |
| **T1** | Scoped read-only telemetry from systems the user is authorized to inspect. | `get_vm_health`, `event_summary`, `directory_user_lookup` | T0 controls + host/OU scope boundary, sensitive field masking, target ACL check. | MCP Gateway → Approval Service → Policy Engine → MCP server ACL. |
| **T2** | Bounded write or low-blast-radius change. | `create_ticket`, `snapshot_create`, `service_restart` | Policy check, risk-appropriate role or staged approvals, strict parameter bounds, idempotent execution, full audit log, independent pentest. | MCP Gateway → Approval Service (human approval where policy requires) → Policy Engine → idempotent execution. |
| **T3** | High-impact, wide-scope, or hard-to-reverse critical action. | `vm_delete`, `directory_user_delete`, `bulk_endpoint_deploy` | No direct execution. Central validation of a bound ITSM approval + positive Policy Engine decision. Missing or mismatched approvals hard-stop at the gateway. Maintenance-window check and dedicated deterministic execution service. | MCP Gateway → Approval Service → ITSM validation → atomic consumption → fresh Policy Engine decision → deterministic execution service. |

### Central T3 binding: approvals live outside chat

Asking "Reply YES to confirm" inside an AI chat window is vulnerable to UI spoofing, prompt manipulation, and replay. For T3 actions, the Approval Service generates a **single-use, opaque, unpredictable operation reference**, centrally bound to:

- the verified human principal and session context,
- the agent identity and version,
- the exact action, target resource, validated parameters, scope, and TTL.

Flow:

1. The user (or an agent drafting for the user) opens an ITSM change ticket linked to that reference. Opening the ticket grants no execution authority.
2. The required sequential reviewers (for example operations lead, security, target owner) approve in ITSM.
3. The user re-triggers the action.
4. The Approval Service verifies the active ITSM approval, confirms an exact context match, atomically marks the approval as consumed in a central store, and requests a fresh Policy Engine decision.
5. Only then does the MCP Gateway forward the call.

The reference itself grants zero privilege, and ITSM verification is never duplicated inside individual MCP servers.

### Audit correlation for T3

Each call carries its own `correlation_id`. The initial block and the post-approval re-trigger share a `t3_audit_ref`, so the two-step flow (`approval_missing` → re-trigger → `consumed`) can be reconstructed as one operation.

## 4. Federated MCP Governance

Federated development, centralized runtime control:

| Role | Owns |
| --- | --- |
| Platform Engineering | AI Client, Agent Runtime, gateways, standards, approved MCP catalog. |
| MCP Engineering | Evaluation of catalog entries, vendor and open-source candidates; packaging, testing, versioning. |
| Target System Owners | Permitted operations, least-privilege scopes, acceptance tests. |
| Security Architecture | T0–T3 classification rules, policy baselines, pentest gates. |
| Change Management | ITSM workflows and central Approval Service integration. |
| Infrastructure & SRE | Isolated hosting zones, egress allowlists, monitoring, incident response. |

Mandatory release gates:

- **Catalog-only, default-deny.** Only registered tools with recorded owner, version, target scope, and risk tier are callable.
- **Zero raw command strings.** Tools never accept raw PowerShell, Bash, SQL, or LDAP filters — only strictly typed, fixed-schema parameters.
- **Read-only by default.** Write actions live in separate tools or servers with explicit T2/T3 tiers.
- **SSRF and egress controls.** Allowlisted targets, restricted redirects, blocked unrestricted egress.
- **Release verification.** Unit tests, negative auth tests, prompt-injection tests, T3 replay/mismatch tests, dependency scans, signed container images, and version pinning. T2+ tools require an independent pentest.
- **Schema drift and shadow mode.** Tool descriptions and schemas are version-pinned and require re-approval on change. Lifecycle: Request → Evaluate/Build → Security Review → Shadow Mode (recommends only) → Catalog & Production → Monitor, Update & Retire.

## 5. Failure and Fail-Closed Invariants

The stack is designed so that every uncertainty resolves to **deny**.

| Condition | Required behavior |
| --- | --- |
| No matching policy, or policy engine unavailable | Deny. In OpenBot's Cedar engine, `forbid` beats `permit` and a missing policy denies. |
| Tool not in the approved catalog, or schema/version drift | Deny and alert; re-approval required. |
| Identity missing, unverifiable, or taken from model output | Deny. Identities come only from verified authentication and runtime binding. |
| Raw user session token presented to an MCP server or target | Reject. Only scoped delegated tokens and short-lived target-scoped service credentials are accepted. |
| Delegated scope wider than the previous hop | Reject the exchange. Scope only narrows along the chain. |
| T2 approval required but absent | Hold; do not execute. |
| T3 ITSM approval missing, expired, mismatched, or already consumed | Hard-stop at the gateway; no Policy Engine decision is issued for a missing approval. |
| Outside the approved maintenance window (T3) | Deny. |
| Replayed T3 operation reference | Deny. Consumption is atomic and single-use. |
| Direct path from an agent to a model, MCP server, or target that bypasses a gateway | Block at the network layer. |
| Audit sink unavailable for a governed action | Fail closed for T2/T3 writes; alert. |
| Kill switch engaged for an agent, tool, or model route | Reject new calls on that route and revoke its credentials. |

### Hard boundaries (never allowed)

- Executing raw LLM output as shell, SQL, or API calls.
- Self-modifying agent policies.
- Bypassing gateways.
- Treating chat replies as T3 approvals.
- Embedding secrets in system prompts.
- Letting agents write or delete audit logs.
- Unrestricted internet egress.

## 6. Related Documents

- [README](../README.md) — vision, gap analysis, and roadmap.
- [ADR 0001: Composition over Forking](./adr/0001-composition-over-forking.md)
- [L1–L8 Defense-in-Depth Checklist](./l1-l8-checklist.md)
