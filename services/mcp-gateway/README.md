# Federated MCP Gateway

The single entry point through which OpenBot reaches MCP servers in **OpenBotEnterpriseStack**.

Planned responsibilities:

- Route every tool call to the central Approval Service; the gateway does not authorize calls alone.
- Apply central T0–T3 classification, including dynamic elevation by target criticality or blast radius.
- Enforce a catalog-only, default-deny, version-pinned tool catalog to resist tool poisoning and shadowing.
- Accept only typed parameters and scoped delegated credentials; reject raw command strings and raw user tokens.
- Hard-stop T3 calls until the Approval Service confirms a valid, bound ITSM approval.

**Series part:** Part 4 — Federated MCP Gateway and Tool Governance.

**Status:** Placeholder. No gateway implementation yet.
