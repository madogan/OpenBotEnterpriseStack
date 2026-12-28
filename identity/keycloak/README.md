# Identity (Keycloak Reference Realm)

Reference identity configuration for **OpenBotEnterpriseStack**, using Keycloak as an example identity provider. Active Directory with ADFS, or another SAML/OIDC provider, is an equivalent option.

Planned contents:

- A realm with OIDC and SAML clients for OpenBot SSO.
- Roles that keep the human principal, agent identity, and service identity distinct.
- RFC 8693 Token Exchange configuration for scoped delegation along `User -> Agent A -> Agent B -> MCP`, without raw token passthrough.

Directory prefixes such as `act.*` and `svc.*` are distinct from RFC 8693 `sub` / `act` claims and are configured explicitly.

**Series part:** Part 3 — Enterprise Identity and Multi-Agent Delegation.

**Status:** Placeholder. No realm export yet.
