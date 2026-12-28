# L1–L8 Defense-in-Depth Checklist

Verification checklist for **OpenBotEnterpriseStack**, mapped to the defense-in-depth layers in the [Enterprise Agentic AI Reference Architecture](https://muhammedalidogan.com/blog/enterprise-agentic-ai-reference-architecture) and to the [OWASP Top 10 for Agentic Applications (2026)](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/).

Use it at the end of each series part, and in full for the Part 6 end-to-end scenario. An item is complete only when there is evidence (configuration, test result, or audit record).

## L1 — Channel & Identity

SSO, MFA, session controls; human / agent / service separation; gateway network controls.

- [ ] Operators reach the client only through enterprise SSO (SAML or OIDC) with MFA.
- [ ] Sessions are short-lived; session IDs are unpredictable and bound server-side to verified identities.
- [ ] Human principal, agent identity, and service identity are distinct and recorded separately.
- [ ] Service and agent accounts cannot log on interactively.
- [ ] Gateways are reachable only from allowed networks and clients.

OWASP: Identity & Privilege Abuse; Insecure Inter-Agent Communication.

## L2 — Input & Context Hygiene

Prompt-injection screening; retrieved logs, documents, and memory treated as untrusted data.

- [ ] User input and retrieved content are screened for prompt injection and sensitive-data leakage.
- [ ] Retrieved logs, tickets, runbooks, and memory are handled as untrusted data, never as instructions.
- [ ] Knowledge sources carry trust labels; memory writes are limited and context has a TTL.

OWASP: Agent Goal Hijack; Memory & Context Poisoning.

## L3 — Runtime Agent Controls

Guardrails, deterministic workflows, output schemas — never a substitute for the Policy Engine or ACLs.

- [ ] Intent maps to predefined deterministic workflows; the model does not invent freeform steps.
- [ ] Agent outputs conform to declared schemas.
- [ ] Guardrails are documented as filters, and authorization is enforced outside the model.
- [ ] Agents cannot modify their own policies.

OWASP: Agent Goal Hijack; Cascading Failures.

## L4 — Controlled Call Paths

Models via the LLM Gateway, tools via the MCP Gateway, context via Runtime → Approval Service → Policy Engine; direct bypasses blocked.

- [ ] All model calls traverse the LLM Gateway.
- [ ] All tool calls traverse the MCP Gateway.
- [ ] Context retrieval traverses the runtime data layer and its Approval Service and Policy Engine checks.
- [ ] Network policy blocks any direct path from an agent to a model, MCP server, or target.
- [ ] User session tokens are never passed through raw; delegation uses scoped RFC 8693 token exchange.

OWASP: Tool Misuse; Identity & Privilege Abuse. MCP risks: Token Passthrough, Confused Deputy.

## L5 — Classification, Policy & Human Approval

Central T0–T3 classification, Policy Engine decisions, and ITSM-bound approvals.

- [ ] Every cataloged tool has a recorded risk tier (T0–T3), and runtime elevation by target criticality or blast radius is tested.
- [ ] The Policy Engine fails closed: missing policy denies, and `forbid` beats `permit`.
- [ ] The permission intersection is enforced: human permitted ∧ agent scope permitted ∧ policy allow ∧ target ACL allow (∧ valid T3 ITSM approval).
- [ ] T3 approvals happen outside chat, through ITSM, with sequential reviewers.
- [ ] The T3 operation reference is single-use, opaque, and bound to human, session, agent identity and version, action, target, parameters, scope, and TTL.
- [ ] T3 re-trigger verifies the ITSM record and exact context, checks the maintenance window, consumes the approval atomically, and requests a fresh policy decision.
- [ ] Approval screens show verified, masked raw operation details, not only the agent's summary.
- [ ] Replay and context-mismatch tests for T3 fail closed.

OWASP: Tool Misuse; Human-Agent Trust Exploitation. MCP risk: T3 Approval Replay.

## L6 — Data Protection

Source ACLs, user + agent scoping, field masking, retention policies.

- [ ] Knowledge and telemetry reads are scoped to the intersection of user and agent permissions.
- [ ] Sensitive fields are masked in T1 telemetry results.
- [ ] Retention policies are defined for context, memory, and audit data.
- [ ] Secrets are never embedded in system prompts.

OWASP: Identity & Privilege Abuse; Memory & Context Poisoning.

## L7 — Execution & Network Isolation

Segmented runtimes, egress allowlists, sandboxing / read-only filesystems, vault-managed least-privilege secrets.

- [ ] Each user / bot runs in an isolated container or sandbox.
- [ ] Egress is allowlisted; unrestricted internet egress is blocked.
- [ ] MCP servers run in isolated hosting zones; write-capable (T2+) servers are segmented.
- [ ] Tools accept only typed, fixed-schema parameters — no raw PowerShell, Bash, SQL, or LDAP filters.
- [ ] Each MCP server uses a short-lived, target-scoped service credential from a vault.
- [ ] MCP images are signed, version-pinned, dependency-scanned, and accompanied by an SBOM; T2+ tools have an independent pentest.
- [ ] Tool descriptions and schemas are version-pinned; changes require re-approval. Tool IDs are server-prefixed and immutable.

OWASP: Unexpected Code Execution; Agentic Supply Chain. MCP risks: Tool Poisoning & Shadowing, SSRF, Service-Account Privilege Escalation.

## L8 — Audit, Monitoring & Kill Switch

Correlated tamper-evident logs, SIEM anomaly alerts, and kill-switch runbooks.

- [ ] Every hop records a `correlation_id`; T3 block and re-trigger share a `t3_audit_ref`.
- [ ] Trace context (`traceparent`) propagates from the user request through agents to the MCP call.
- [ ] Allowed and denied actions are logged with the deciding rule and shipped to the SIEM.
- [ ] The audit store uses credentials isolated from the runtime and agents; agents cannot alter or delete logs.
- [ ] Passwords, tokens, and raw T3 codes/MACs are never logged.
- [ ] SIEM alerts fire on uncataloged or denied calls and anomalous agent behavior.
- [ ] Kill-switch runbooks halt an agent, tool, or model route, revoke credentials, or isolate a runtime, and are tested.

OWASP: Rogue Agent; Cascading Failures.

## Hard Boundaries

Confirm that none of the following is possible:

- [ ] Executing raw LLM output as shell, SQL, or API calls.
- [ ] Self-modifying agent policies.
- [ ] Bypassing gateways.
- [ ] Treating chat replies as T3 approvals.
- [ ] Embedding secrets in system prompts.
- [ ] Agents writing or deleting audit logs.
- [ ] Unrestricted internet egress.
