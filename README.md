# OpenBot Enterprise Stack

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Reference Architecture](https://img.shields.io/badge/Reference%20Architecture-Blog%20Post-blue.svg)](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture)
[![Status](https://img.shields.io/badge/Status-Part%203%20Published-brightgreen.svg)](#status)
[![OpenBot](https://img.shields.io/badge/Centered%20on-OpenBot%20(MIT)-green.svg)](https://github.com/CopilotKit/OpenBot)

> **From Chatbots to Digital Staff.** The [Enterprise Agentic AI Reference Architecture](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture), implemented as a runnable open-source stack centered on [OpenBot](https://open.bot) — composed around it, not forked from it.

**Currently at: Part 3 — Enterprise Identity and Multi-Agent Delegation (published 1 January 2027)**

---

## Vision

Enterprise AI is moving from chatbots that answer one question at a time to **digital staff**: persistent AI co-workers with their own workspace, memory, tools, and scheduled routines. The hard part of that transition is not model intelligence. It is the operating and governance model around the agent.

The reference architecture treats agents as **untrusted, bounded workloads**, governed by the same identity, change-management, and audit rigor as any production system. Its core invariant:

> **No agent reaches a model, knowledge base, or target system without traversing a central policy decision point.**

This repository turns that architecture into a stack you can run. [OpenBot](https://github.com/CopilotKit/OpenBot) (MIT, by CopilotKit) sits at the center as the agent runtime and client. The governance planes the architecture requires — federated MCP gateway, central approval service, ITSM change management, identity delegation, and cross-plane audit — are composed **around** a pinned upstream OpenBot release.

The stack is vendor-neutral. Identity providers, policy engines, ITSM systems, and model providers are shown as interchangeable examples (for example Keycloak or Active Directory for SSO), not as requirements.

## Architecture Overview

The reference architecture separates four functional planes, intersected by a cross-cutting audit and security rail (the **4+1** model). The diagram maps each plane to OpenBot and to the components this stack adds.

```mermaid
flowchart TB
  subgraph P1["1. Human &amp; Client Plane"]
    USER["Operator<br/>SSO + MFA"]
    CLIENT["Enterprise AI Client<br/>OpenBot client<br/>shows approval status, never grants T3 approval"]
    USER --> CLIENT
  end

  subgraph P2["2. Agent Plane"]
    RUNTIME["Agent Runtime<br/>OpenBot: built-in agent or custom AG-UI agents<br/>per-user / per-bot sandbox"]
    AGENTA["Agent A"]
    AGENTB["Agent B<br/>delegated sub-agent"]
    RUNTIME --> AGENTA
    AGENTA -->|"scoped delegation<br/>RFC 8693"| AGENTB
  end

  subgraph P3["3. Gateway, Decision &amp; Policy Plane"]
    LLMGW["LLM Gateway"]
    MCPGW["MCP Gateway<br/>added by this stack<br/>T0–T3 classification, version-pinned catalog"]
    APPROVAL["Approval Service<br/>added by this stack<br/>central risk decision"]
    POLICY["Policy Engine<br/>allow / deny / additional approval<br/>OpenBot Cedar/CEL + stack policies"]
    ITSM["ITSM / Change Management<br/>T3 approval records"]
    MCPGW --> APPROVAL
    LLMGW --> APPROVAL
    APPROVAL --> POLICY
    APPROVAL -->|"T3 only"| ITSM
  end

  subgraph P4["4. Endpoints &amp; Target Systems Plane"]
    MODELS["Approved LLM services"]
    MCPS["Isolated MCP servers"]
    TARGETS["Targets: compute, directory,<br/>network, mail, management<br/>native ACLs"]
    MCPS --> TARGETS
  end

  subgraph P5["+ Cross-Cutting Audit &amp; Security Plane"]
    AUDIT["Tamper-evident logs &amp; traces<br/>correlation_id + t3_audit_ref"]
    SIEM["SIEM / SOC anomaly detection"]
    VAULT["Vault-backed service identities"]
    KILL["Kill switch"]
    AUDIT --> SIEM
  end

  IDP["Identity Provider<br/>Keycloak / Active Directory<br/>SAML or OIDC"]
  IDP -.-> CLIENT
  IDP -.-> RUNTIME

  CLIENT --> RUNTIME
  RUNTIME -->|"model calls"| LLMGW
  AGENTA -->|"tool calls"| MCPGW
  AGENTB -->|"tool calls"| MCPGW
  LLMGW --> MODELS
  MCPGW -->|"only after central decision"| MCPS

  P1 -.-> AUDIT
  P2 -.-> AUDIT
  P3 -.-> AUDIT
  P4 -.-> AUDIT
```

| Plane | Responsibility in the reference architecture | In this stack |
| --- | --- | --- |
| 1. Human & Client | Authenticated operators submit requests, read responses, and view approval status. The client displays status; it never grants high-risk approvals. | OpenBot client, behind enterprise SSO. |
| 2. Agent | Agent Runtime manages prompts, guardrails, deterministic workflows, MCP bindings, and context retrieval through its own ACL-enforced data layer. | OpenBot runtime (built-in agent or custom AG-UI agents), isolated per user / per bot. |
| 3. Gateway, Decision & Policy | LLM Gateway and MCP Gateway route decisions to a central Approval Service, which classifies T0–T3, queries the Policy Engine, and validates ITSM approval for T3. Neither gateway authorizes calls alone. | OpenBot server gateway and Cedar/CEL policy engine, plus the MCP Gateway and Approval Service + ITSM bridge added by this stack. |
| 4. Endpoints & Target Systems | Approved LLM services, isolated MCP servers, and downstream targets enforcing native ACLs. | Model provider of choice; cataloged MCP servers in isolated hosting zones. |
| + Cross-Cutting Audit & Security | Tamper-evident central logging and tracing, SIEM/SOC anomaly detection, vault-backed service identities, and a kill switch. | OpenTelemetry export from OpenBot, extended with end-to-end correlation, SIEM shipping, and a cross-plane kill switch. |

## Gap Analysis

What the OpenBot MIT core provides natively, and what this stack builds around it.

| Capability | OpenBot (MIT core) | Added by this stack |
| --- | --- | --- |
| Enterprise SSO | Runtime-registered SAML and OIDC, routed by email domain (Keycloak, Entra ID, ADFS) | Prepared Keycloak realm as a reference IdP; AD/ADFS as an equivalent option |
| Workload isolation | Container per user / isolated bot; optional gVisor sandboxes | Segmented hosting zones and egress allowlists in the deployment profiles |
| Policy enforcement | Server gateway with fail-closed Cedar (and CEL) policy engine: `forbid` beats `permit`, missing policy denies | Central T0–T3 classification and Policy Engine decisions shared by the LLM and MCP paths |
| Remote MCP access | MCP-by-URL with MCP OAuth 2.1 + PKCE + RFC 8707 resource parameter; admin MCP allowlist | Dedicated **federated MCP Gateway**: T0–T3 dynamic risk elevation, version-pinned tool catalog against tool poisoning and shadowing |
| Audit | OpenTelemetry audit export | End-to-end `traceparent` / `correlation_id` correlation, `t3_audit_ref` linkage, SIEM shipping |
| Central approval & ITSM binding | Policy enforcement at the server gateway; no external ITSM-bound approval flow in the verified core | Externalized **central Approval Service + ITSM bridge**: single-use opaque operation reference, outside-chat sequential approval, maintenance-window check, atomic consumption |
| Multi-agent delegation | — | Scoped **RFC 8693 Token Exchange** across `User -> Agent A -> Agent B -> MCP`, with no raw token passthrough |
| Emergency stop | — | Cross-plane **kill switch** to halt an agent, tool, or model route |

"—" means the capability is not part of the verified MIT core and is treated here as an external layer.

## Engineering Philosophy

**Composition over forking, plus targeted upstream PRs.**

- **Pin upstream OpenBot.** OpenBot is consumed as a released image or chart, pinned to a specific version. The core is not modified by default, so upstream releases stay easy to adopt.
- **Externalize the governance planes.** In the reference architecture, the MCP Gateway, Approval Service, ITSM bridge, and LLM Gateway already sit outside the Agent Runtime. Placing them around OpenBot matches the architecture and keeps them independent of OpenBot release cadence.
- **Contribute missing hooks upstream.** Where the core needs a small extension point — for example an external approval webhook, or carrying correlation and delegation claims on MCP / AG-UI calls — the preferred path is an upstream pull request.
- **Thin fork only as a last resort.** If upstream declines a required hook, the change is kept as a minimal patch set on top of the pinned version, never as a divergent vertical fork.

See [ADR 0001](./docs/adr/0001-composition-over-forking.md).

## Blog & Implementation Roadmap

Six parts. Each blog post corresponds to one runnable stage of this repository.

| Part | Title | What it covers | Repository stage | Status |
| --- | --- | --- | --- | --- |
| **Part 1** | Series Introduction: From Chatbots to Digital Staff | The 4+1 planes, the OpenBot gap analysis, why composition over forking, and the roadmap for Parts 2–6. | Blueprint (this README and `docs/`) | Published — [Part 1](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-1-intro) |
| **Part 2** | Core Self-Hosting: Runtime, Isolation, and Model Path | OpenBot on Kubernetes (Helm) and locally (Compose), per-user / per-bot sandbox isolation, egress allowlist, connection to a central LLM Gateway. | `deploy/`, `services/llm-gateway/` | Published — [Part 2](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-2-self-hosting-llm-gateway) |
| **Part 3** | Enterprise Identity and Multi-Agent Delegation | Keycloak or Active Directory with SAML/OIDC SSO; the three identities (human, agent, service) and their permission intersection; scoped RFC 8693 delegation from the user through Agent A and Agent B to MCP. | `identity/keycloak/` | Published — [Part 3](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-3-identity-delegation) |
| **Part 4** | Federated MCP Gateway and Tool Governance | Routing all MCP traffic through one gateway; T0–T3 classification and dynamic elevation; fail-closed policy; version-pinned catalog; tool poisoning and shadowing defenses. | `services/mcp-gateway/` | Planned |
| **Part 5** | External Approval Service and ITSM Change Management | T2 approvals and T3 ITSM-bound approvals outside chat: single-use opaque operation reference, context binding, sequential reviewers, maintenance-window check, atomic consumption. | `services/approval-itsm/` | Planned |
| **Part 6** | Observability, SIEM, Kill Switch, and the End-to-End Scenario | Correlated traces and audit from the user request to the MCP call, SIEM export, kill switch, and a full T1 → T2 → T3 IT operations scenario verified against the L1–L8 checklist. | `observability/`, `scenarios/` | Planned |


## Repository Layout

```text
OpenBotEnterpriseStack/
├── README.md                      # This file: vision, architecture, gap analysis, roadmap
├── LICENSE                        # MIT
├── docs/
│   ├── architecture.md            # 4+1 planes, identity intersection, T0–T3 matrix, invariants
│   ├── l1-l8-checklist.md         # Defense-in-depth verification checklist
│   └── adr/
│       ├── 0001-composition-over-forking.md
│       ├── 0002-llm-gateway.md
│       └── 0003-identity-delegation-token-exchange.md
├── deploy/
│   ├── compose/                   # Local Docker Compose profiles (Part 2)
│   ├── helm/                      # Kubernetes Helm values and templates (Part 2)
│   ├── k8s/                       # Gateway workloads and NetworkPolicies (Part 2)
│   └── egress/                    # Browser egress proxy allowlist (Part 2)
├── identity/
│   └── keycloak/                  # Reference realm: OIDC/SAML, roles, token exchange (Part 3)
├── services/
│   ├── llm-gateway/               # LLM Gateway configuration and virtual keys (Part 2)
│   ├── mcp-gateway/               # Federated MCP Gateway (Part 4)
│   └── approval-itsm/             # Approval Service and ITSM bridge (Part 5)
├── observability/                 # OpenTelemetry, correlation, SIEM, kill switch (Part 6)
└── scenarios/                     # End-to-end T1 → T2 → T3 scenarios (Part 6)
```

## Status

**Currently at: Part 3 — Enterprise Identity and Multi-Agent Delegation (published 1 January 2027).**

The repository contains Part 2 example deployment profiles for Docker Compose and Kubernetes, an LLM Gateway configuration, and the Part 3 reference Keycloak realm with token exchange examples and a delegation validator. Tested locally on 1 January 2027 with Docker Compose v5.6.1 and Keycloak 26.8.4: the Part 2 gateway services (LiteLLM with Presidio, virtual keys, budgets and limits, and the Squid egress proxy) ran with a local mock model, and the Part 3 realm imported into Keycloak and completed the standard token exchange chain, checked with the delegation validator. The OpenBot server itself was not started, because it requires an Intelligence key or license, and the Kubernetes manifests were only validated statically. Later parts remain placeholders.

## Documentation

- [Architecture](./docs/architecture.md)
- [ADR 0001: Composition over Forking](./docs/adr/0001-composition-over-forking.md)
- [ADR 0002: Central Self-Hosted LLM Gateway](./docs/adr/0002-llm-gateway.md)
- [ADR 0003: Enterprise Identity and Multi-Agent Token Exchange](./docs/adr/0003-identity-delegation-token-exchange.md)
- [L1–L8 Defense-in-Depth Checklist](./docs/l1-l8-checklist.md)
- [Reference architecture post](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture)

## License

[MIT](./LICENSE) © 2026 Muhammed Ali Doğan. OpenBot is a separate MIT-licensed project by CopilotKit and is not vendored in this repository.
