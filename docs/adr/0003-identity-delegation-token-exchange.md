# ADR 0003: Enterprise Identity and Multi-Agent Token Exchange

- **Status:** Proposed (Part 3 draft)
- **Date:** 2027-01-01
- **Applies to:** OpenBotEnterpriseStack

## Context

[Part 2](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-2-self-hosting-llm-gateway) routed model traffic through a central LLM Gateway, whose virtual key identifies a deployment or an agent rather than necessarily the person behind a request. Tool calls need to preserve the human principal while restricting what each agent can do.

OpenBot v1.4.3 supports runtime-registered SAML and OpenID Connect providers routed by email domain. Its documentation also describes a provider-specific Microsoft Entra on-behalf-of exchange for company MCP servers. It does not document a general RFC 8693 chain from the user through Agent A and Agent B to an MCP server.

Keycloak 26.8.4 provides supported Standard Token Exchange V2. Its delegation feature, which adds the `act` claim, is preview and disabled by default.

## Options considered

| Option | Deployment consideration |
| --- | --- |
| Forward the user's original token | Downstream services receive the user's broader permissions and cannot distinguish the agent from the user. Rejected. |
| Use one shared service account | Simple for backend calls, but loses the human principal. Reserved for scheduled jobs under registered job identities and for narrowly defined service credentials. |
| Keycloak Standard Token Exchange V2 | Supported internal exchange within one realm. Restricts audience and, with a client policy, scopes. The requesting client is identified by `azp`; the full chain must be reconstructed from audit logs. |
| Keycloak Token Exchange Delegation | Adds `may_act` and `act`. Preview feature; the documented flow covers a delegated exchange and does not establish the complete multi-hop chain. |
| External security token service | Can implement nested RFC 8693 actors across every hop, at the cost of operating and trusting another issuer. |
| Legacy Keycloak Token Exchange V1 | Preview and deprecated; relies on FGAP V1 permissions. Not selected. |

## Decision

1. Use Keycloak as the reference identity broker and token issuer. Federate Active Directory over LDAPS in read-only mode, or broker an upstream SAML or OIDC provider. Connecting OpenBot directly to an existing corporate identity provider remains supported.
2. Keep human, agent and service identities separate. Give every agent its own confidential client. Disable password grants and implicit flows.
3. Use supported Standard Token Exchange V2 as the baseline. Perform a new exchange for each hop: OpenBot to Agent A, Agent A to Agent B, and Agent B to the MCP server.
4. Issue each token for exactly one audience. Map the MCP resource's canonical URI to the Keycloak audience. Use scopes that only shrink along the chain and enable the downscoping client policy.
5. Keep access tokens short-lived, preserve the expiration cap of the subject token, and do not issue refresh tokens from exchanges. Fail closed if an exchange fails.
6. Treat nested `act` claims as the target representation. Evaluate Keycloak's preview delegation or another token service before requiring that claim on every production hop. Do not add unsigned actor information through request headers and treat it as identity.
7. Log the subject, current requester, audience, scopes, token identifier, expiration, decision and correlation identifier at every hop. Never log tokens or client secrets.
8. Require every receiver to validate the token. A valid token does not replace the human, agent, policy and target ACL checks.

## Consequences

- Users authenticate through one enterprise identity path, and downstream services receive narrower credentials.
- The baseline relies on correlated audit records to recover earlier actors. Part 6 will connect those records to the cross-cutting audit rail.
- Keycloak documents that revoking an exchanged access token does not revoke access tokens derived from it. Short lifetimes and disabling clients or users at receivers limit exposure.
- Keycloak token exchange does not support the RFC 8693 `resource` parameter. The MCP adapter must map the discovered MCP resource URI to a fixed Keycloak audience and still send the MCP-required parameters where applicable. Full MCP conformance needs a separate integration test.
- Adding multi-hop delegation to OpenBot itself requires an upstream extension point. Deployment-specific realm configuration stays in this repository.

## References

- [RFC 8693: OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html)
- [Keycloak token exchange](https://www.keycloak.org/securing-apps/token-exchange)
- [MCP authorization, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- [OpenBot configuration](https://github.com/CopilotKit/OpenBot/blob/v1.4.3/docs/configuration.md)
