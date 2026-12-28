# ADR 0001: Composition over Forking

- **Status:** Accepted
- **Date:** 2026-12-28
- **Applies to:** OpenBotEnterpriseStack

## Context

The series implements the [Enterprise Agentic AI Reference Architecture](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture) as a runnable stack centered on [OpenBot](https://github.com/CopilotKit/OpenBot) (MIT).

The OpenBot MIT core already provides several building blocks: runtime-registered SAML and OIDC SSO, container-per-user / isolated-bot sandboxes with optional gVisor, a server gateway with a fail-closed Cedar (and CEL) policy engine, remote MCP-by-URL with MCP OAuth 2.1 + PKCE and an admin MCP allowlist, and OpenTelemetry audit export.

The reference architecture also requires layers that belong outside the agent runtime: a federated MCP Gateway with T0–T3 classification and a version-pinned tool catalog, a central Approval Service bound to ITSM change management, scoped multi-hop delegation via RFC 8693 Token Exchange, and a cross-plane kill switch with end-to-end trace correlation.

Two ways to close that gap were considered: fork OpenBot and change its core, or keep OpenBot upstream and build the missing planes around it.

## Decision

1. **Pin upstream OpenBot.** Consume OpenBot as a released container image or Helm chart, pinned to an exact version. Do not modify the core by default.
2. **Build the governance planes externally.** Implement the MCP Gateway, Approval Service, ITSM bridge, identity delegation configuration, observability, and kill switch as separate components in this repository, wired to OpenBot through its existing integration points (SSO, MCP-by-URL, policy, audit export).
3. **Contribute missing hooks through upstream pull requests.** Where a small extension point in the core is genuinely required — for example an external approval webhook, or propagating correlation and delegation claims on MCP / AG-UI calls — propose it upstream first.
4. **Keep a thin fork only as a last resort.** If upstream does not accept a required hook, maintain the smallest possible patch set rebased on the pinned upstream version. Do not maintain a divergent vertical fork.

## Consequences

**Positive**

- Upstream fixes and releases can be adopted by moving the pinned version, without merging a large fork.
- The external planes match the reference architecture, where gateways, the Approval Service, and ITSM integration are separate from the Agent Runtime.
- Governance components can be tested, versioned, and replaced independently of OpenBot.
- Upstream contributions make the integration visible to the OpenBot community.

**Negative / trade-offs**

- More components to deploy and operate than a single modified runtime.
- Integration depends on OpenBot's public extension points; a missing hook may require an upstream PR or, failing that, a thin patch.
- Version pins must be reviewed deliberately when upgrading OpenBot.

**Rejected alternative**

- **Vertical fork with in-core changes.** Rejected as the default because it accumulates merge debt against a frequently released upstream and would date the series quickly.
