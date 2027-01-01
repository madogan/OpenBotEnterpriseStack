# Identity (Keycloak Reference Realm)

Reference identity configuration for **OpenBotEnterpriseStack**, using Keycloak as an example identity provider. Active Directory with ADFS, or another SAML/OIDC provider, is an equivalent option. All domains, directory entries and identities are fictitious examples.

The configuration follows the documentation and source of **Keycloak 26.8.4**. Tested locally on 1 January 2027: the realm was imported into Keycloak 26.8.4, and the standard token exchange chain ran against it and was checked with the companion validator. See [ADR 0003](../../docs/adr/0003-identity-delegation-token-exchange.md).

## Files

| File | Purpose |
| --- | --- |
| [openbot-enterprise-realm.json](./openbot-enterprise-realm.json) | Realm import with read-only Active Directory federation, optional SAML and OIDC brokers, OpenBot, two agent clients, an MCP resource client and a downscoping client policy |
| [token-exchange.sh](./token-exchange.sh) | Lab script for the three supported standard exchanges; stores tokens in a private directory |
| [token-exchange.http](./token-exchange.http) | Equivalent HTTP requests and a separate preview delegation example |
| [delegation-policy.json](./delegation-policy.json) | Receiver-side policy. This is an application policy, not a Keycloak import |
| [validate_delegation.py](./validate_delegation.py) | Claims validation, signature verification for supplied RS256 tokens, and audit output |
| [protected-resource-metadata.json](./protected-resource-metadata.json) | RFC 9728 metadata for the MCP server to publish at `https://mcp.example.com/.well-known/oauth-protected-resource/mcp` |

## Identity sources

Choose the arrangement that matches the organization:

1. **Direct LDAP/AD federation.** `example-active-directory` connects over LDAPS to `dc1.example.com` and `dc2.example.com`, which must be replicas of the same directory. The provider and its group mapper are read-only. The directory group `ai-users` maps to `/ai-users`, which grants the human role and the MCP documents-reader role. The MSAD account mapper maps Active Directory account state. Configure Keycloak's truststore for the directory certificates and use a directory account that can only read.
2. **SAML broker.** The disabled `corporate-saml` provider points to an example ADFS service. Import the provider metadata and verify the signing certificate before enabling it.
3. **OIDC broker.** The disabled `corporate-oidc` provider verifies upstream signatures and uses PKCE. Enable it only for users who authenticate through that provider.

Both brokers have email trust and upstream token storage disabled. Review account linking through the first broker login flow. A brokered user does not receive the LDAP group's permissions automatically; configure identity-provider mappers or an explicit group assignment.

OpenBot v1.4.3 registers SAML and OpenID Connect providers at runtime under **Admin → Identity providers**. It can connect directly to a corporate provider or to this Keycloak realm. The realm also contains a disabled SAML client for OpenBot as an alternative to the OIDC login client.

## Import

The realm uses environment-variable placeholders for secrets, in the `${NAME}` syntax that Keycloak resolves during import. Set them in the Keycloak server process before importing:

- `LDAP_BIND_CREDENTIAL`
- `OPENBOT_CLIENT_SECRET`, `AGENT_A_CLIENT_SECRET`, `AGENT_B_CLIENT_SECRET`
- `UPSTREAM_OIDC_CLIENT_SECRET`

Place the realm file in Keycloak's `data/import` directory and start a development server with `bin/kc.sh start-dev --import-realm`. Startup import skips a realm that already exists. Use HTTPS outside local development.

Before connecting OpenBot, replace the example callback URI with the exact callback shown for the runtime-registered provider. Add the identity provider's origins to `TRUSTED_ORIGINS`. The example callback is only a placeholder for that registration.

The audience mappers on the `documents.read` scope apply to every access token that carries that scope, so the initial login token also contains `agent-a`, `agent-b` and the MCP server in `aud`. Keep the initial token on the OpenBot server and send Agent A only the token produced by the exchange. To enforce that separation independently, add a receiver-side check in the integration, for example a signed marker that distinguishes exchanged tokens, or a central gateway that rejects initial login tokens.

## Exchange permissions

Keycloak Standard Token Exchange V2 does not use fine-grained admin permissions. Each requesting client must be confidential and have `standard.token.exchange.enabled`. The subject token must include that client in its audience, unless the client is exchanging its own token.

| Requester | Standard exchange enabled | Next audience (selected with the `audience` parameter) | Optional scopes | Token lifespan |
| --- | --- | --- | --- | --- |
| `openbot` | Yes, for its own initial user token | `agent-a` | `documents.read`, `inventory.read`, `tickets.write` | 300 seconds |
| `agent-a` | Yes | `agent-b` | `documents.read`, `inventory.read` | 180 seconds |
| `agent-b` | Yes | `https://mcp.example.com/mcp` | `documents.read` | 120 seconds |
| MCP resource client | No | None | None | Not an exchanging client |

These lifespans are example values. Exchanged tokens also cannot expire later than their subject token by default. Do not enable refresh tokens for token exchange.

All business scopes are optional and are explicitly requested. The login request should request `openid documents.read inventory.read tickets.write`. The realm-wide client policy applies `downscope-assertion-grant-enforcer` to every token exchange, and each receiver applies [delegation-policy.json](./delegation-policy.json). Direct access grants, implicit flows and public-client access are disabled for the confidential clients.

Legacy Token Exchange V1 uses separate `token-exchange` permissions on target clients through FGAP V1. Those permissions are not included: V1 is deprecated and is not required here. No client is granted administrative or impersonation roles.

The MCP client's ID is its canonical URL, so the Keycloak `audience` parameter produces an `aud` value equal to the MCP resource identifier. If Part 4 introduces an MCP Gateway, change the final audience to that gateway; the gateway then performs its own exchange for the downstream MCP server.

## Run the examples

Offline demo, using synthetic claims:

```bash
python3 identity/keycloak/validate_delegation.py --demo
```

Against a disposable local Keycloak with the imported realm, obtain `USER_ACCESS_TOKEN` through the authorization code flow with PKCE. Then:

```bash
export TOKEN_DIR="$(mktemp -d)"
# Export the user token and client secrets from your local secret store first.
bash identity/keycloak/token-exchange.sh
python3 identity/keycloak/validate_delegation.py --mode standard --hop mcp \
  --token-file "$TOKEN_DIR/mcp.jwt" \
  --previous-token-file "$TOKEN_DIR/agent-b.jwt" \
  --public-key /path/to/keycloak-public-key.pub \
  --correlation-id example-request-1
```

The exchange script needs Bash, curl, jq and Python 3. Signed-token validation needs the Python `cryptography` package. Delete the temporary token directory after the lab. The lab script runs the whole sequence; in production, each service performs only its own exchange and holds only its own credential. Stop on any failed exchange and do not forward the incoming token as a fallback.

The validator requires one exact audience. Its default `delegated` mode requires an `act` claim. In `standard` mode it uses the signed `azp` claim to identify the requesting service. Only the top-level claims and current actor determine access; earlier nested actors are recorded for audit, as specified by RFC 8693 section 4.1. A successful validation is only an identity and token check. The tool call still needs the human, agent, policy and target ACL decisions.

## Local verification (1 January 2027)

Tested locally with Keycloak 26.8.4 in Docker (`quay.io/keycloak/keycloak:26.8.4 start-dev --import-realm`), Docker 29.9.2 and Docker Compose v5.6.1. The server was started with `KC_HOSTNAME=https://sso.example.com` so that the issuer matches [delegation-policy.json](./delegation-policy.json), and with test values for the secret environment variables. The realm contains no human user, because users are expected to come from the directory. For the test, a local user was created through the admin API, given a password and added to `/ai-users`. The user token was obtained with the authorization code flow and PKCE for the `openbot` client, and `token-exchange.sh` ran under Git Bash.

The first import attempts failed, and the fixes are in the realm file:

- The service-account users used `serviceAccountClientLink`, which Keycloak 26.8.4 rejects. They now use `serviceAccountClientId`.
- The LDAP component declared `providerType`, which the import rejects. The field was removed.
- The client policy used `executorProviderId` and `conditionProviderId`. Keycloak ignored both and silently imported the realm without the downscoping policy. They now use `executor` and `condition`.
- Secret placeholders used the `env.` prefix, which Keycloak does not resolve; the literal text became the secret. They now use the plain variable name.
- With the downscoping policy active, audience mappers attached directly to a client were dropped from exchanged tokens, so every exchange with an `audience` parameter failed with `Requested audience not available`. The audience mappers for `agent-a`, `agent-b` and the MCP server are now on the `documents.read` client scope, which every hop requests.

| Check | Result |
| --- | --- |
| Realm import | Succeeded without warnings after the fixes |
| Client secrets from environment variables | `agent-a` and `agent-b` authenticated with the environment values; the literal placeholder was rejected |
| Login with authorization code and PKCE | Access token for `openbot`, 300 s, scopes `openid documents.read inventory.read tickets.write` |
| `openbot` → `agent-a` | `aud: agent-a`, `azp: openbot`, scopes `documents.read inventory.read` |
| `agent-a` → `agent-b` | `aud: agent-b`, `azp: agent-a`, scope `documents.read`, 180 s |
| `agent-b` → MCP | `aud: https://mcp.example.com/mcp`, `azp: agent-b`, scope `documents.read`, 120 s |
| Expiration | No exchanged token expired later than its subject token |
| `act` claim | Absent from every standard-exchange token, as documented |
| `validate_delegation.py --mode standard` for all three hops, with the realm's RS256 public key and the previous hop | `allow` for each hop |
| Default `delegated` mode on the MCP token | Denied: `delegated mode requires an act claim` |
| MCP token presented as the `agent-b` hop, and the initial login token presented as the `agent-a` hop | Denied: audience is not exactly this receiver |
| Tampered signature | Denied |
| Requesting a scope absent from the subject token | 400 `invalid_scope` (downscoping policy) |
| Wrong client secret | 401 |
| `resource` parameter instead of `audience` | Accepted but ignored: the token kept all three audiences |

Observed limits, which receivers must handle:

- The `audience` parameter only filters. Because `documents.read` makes all three audiences available, a requester can ask for an audience other than its next receiver; in the test, `agent-b` obtained a token with `aud: agent-a`. Each receiver must reject tokens whose audience is not itself, as the validator does.
- The initial login token lists all three audiences, so a later client in the chain can exchange it directly if it obtains it. Keep the login token on the OpenBot server.
- Omitting the `audience` parameter returns a token with all three audiences, which the validator rejects.

Not verified: the LDAP/Active Directory federation (no directory was available; it points to the example domain controllers and stayed enabled, and local login still worked), the disabled SAML and OIDC brokers, the preview delegation flow with `act`, OpenBot's own sign-in against this realm, and production hardening such as HTTPS.

## Delegation with the act claim

Keycloak 26.8.4 documents **Token Exchange Delegation** as a preview feature, disabled by default. Enable it in a separate test environment with:

```bash
bin/kc.sh start-dev --features=token-exchange-delegation,parameterized-scopes --import-realm
```

Then enable **Consent required** on the OpenBot login client, request `delegation:client:agent-a` during login, and grant Agent A the FGAP V2 `delegate` permission for the intended users. The resulting user token contains `may_act`. Agent A obtains its service-account token with client credentials and sends it as `actor_token`, as shown in the last requests of `token-exchange.http`.

The documented delegated exchange requires `may_act` and returns an `act` claim. Standard exchange rejects tokens containing either delegation claim. Do not assume that the preview feature produces a nested actor chain across all three exchanges; the nested chain in the offline demo is the RFC 8693 target representation. Until a supported multi-hop implementation is available, reconstruct the chain from correlated audit events.

Directory naming prefixes such as `act.*` and `svc.*` are distinct from RFC 8693 `sub` / `act` claims and are configured explicitly.

**Series part:** Part 3 — Enterprise Identity and Multi-Agent Delegation.

**Status:** Published on 1 January 2027 — [Part 3](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-3-identity-delegation).
