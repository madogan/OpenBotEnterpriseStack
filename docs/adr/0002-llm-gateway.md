# ADR 0002: Central Self-Hosted LLM Gateway

- **Status:** Proposed (Part 2 draft)
- **Date:** 2026-12-30
- **Applies to:** OpenBotEnterpriseStack

## Context

[Part 1](https://muhammedalidogan.com/blog/openbot-enterprise-stack-part-1-intro) and [ADR 0001](./0001-composition-over-forking.md) chose composition around a pinned OpenBot release. The [reference architecture](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture) places an LLM Gateway in the Gateway, Decision & Policy Plane.

OpenBot v1.4.3 can send OpenAI-compatible requests to a configured `OPENAI_BASE_URL` (`openbot.config.model.openaiBaseUrl` on the bundle chart), and its provider picker lists LiteLLM. Its LangGraph engine calls an internal model gateway in the OpenBot server, and that server holds the outbound model credential.

Configuring one address does not cover every path. Personal AI connections, custom AG-UI agents, Intelligence Learning, dictation and live voice need separate review. The upstream Kubernetes network policy limits access to private networks but still permits public web traffic.

## Options considered

| Option | Deployment consideration |
| --- | --- |
| LiteLLM | Self-hosted proxy with virtual keys, model restrictions, budgets, Presidio guardrails and fallbacks. Named by OpenBot's documentation. Some features require an Enterprise license. |
| Envoy AI Gateway (documentation now titled Agent Router) | Kubernetes-oriented gateway. A candidate when the platform team already operates Envoy and Gateway API. |
| Kong AI Gateway | Fits an organization already using Kong. Its PII sanitizer plugin is part of AI Gateway Enterprise. |
| Cloudflare AI Gateway | Managed service outside the enterprise perimeter; suitable only if that data path is approved. |
| Portkey AI Gateway | Open-source gateway with routing, retries, fallbacks and guardrails; hosted and custom deployments exist. |

## Decision

1. Use **LiteLLM as the reference implementation**, deployed inside the enterprise perimeter. Keep OpenBot connected through the OpenAI-compatible interface so another gateway can replace it.
2. Give OpenBot a scoped virtual key. Keep model-server or provider credentials only at the gateway.
3. Expose stable aliases (`enterprise-default`, `enterprise-fallback`) for approved models that support tool calling.
4. Mask personal data before requests reach a model. The reference configuration uses Presidio as a default guardrail.
5. Log metadata by default. Do not store prompts and responses in gateway spend logs. Any later content logging needs a documented purpose, access control and retention period.
6. Allow fallback only to a model approved for the same data classification. Do not configure content-policy fallbacks.
7. Enforce the route with network controls in addition to application settings. Set up per-person or per-agent model credentials only when OpenBot can carry those identities; until then, a shared virtual key identifies the deployment, not the end user.

## Consequences

- Provider credentials and model policy are managed in one place.
- The gateway becomes a dependency: if it is unavailable, model calls fail rather than going directly to a provider, provided the perimeter blocks direct access.
- Automated redaction is incomplete. It does not replace data minimization, and detection must be tested for the organization's languages.
- The example gateway enforces its own authentication, model allowlist and limits. It is **not yet integrated** with the central Approval Service and Policy Engine from the reference architecture. That integration, and per-user identity propagation, remain for later parts.
- Any proposal to change OpenBot itself goes upstream as a targeted pull request. Deployment configuration, gateway policy and egress rules stay in this repository.

## References

- [OpenBot configuration](https://github.com/CopilotKit/OpenBot/blob/v1.4.3/docs/configuration.md#openai-compatible-endpoints)
- [LiteLLM virtual keys](https://docs.litellm.ai/docs/proxy/virtual_keys)
- [LiteLLM Presidio masking](https://docs.litellm.ai/docs/tutorials/presidio_pii_masking)
- [LiteLLM logging](https://docs.litellm.ai/docs/proxy/logging)
- [Agent Router, formerly Envoy AI Gateway](https://aigateway.envoyproxy.io/docs/capabilities/)
- [Kong AI Gateway](https://developer.konghq.com/ai-gateway/)
- [Cloudflare AI Gateway](https://developers.cloudflare.com/ai-gateway/)
- [Portkey AI Gateway](https://github.com/Portkey-AI/gateway)
