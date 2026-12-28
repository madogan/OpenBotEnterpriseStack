# Observability, SIEM, and Kill Switch

Cross-cutting audit and security plane for **OpenBotEnterpriseStack**.

Planned contents:

- OpenTelemetry Collector configuration that receives OpenBot audit export and telemetry from the stack components.
- End-to-end correlation with `traceparent`, `correlation_id`, and `t3_audit_ref`.
- Shipping of allowed and denied actions, with the deciding rule, to a SIEM.
- Audit storage isolated from the Agent Runtime, with secrets and raw T3 references never logged.
- A cross-plane kill switch to halt an agent, tool, or model route and revoke its credentials.

**Series part:** Part 6 — Observability, SIEM, Kill Switch, and the End-to-End Scenario.

**Status:** Placeholder. No collector or dashboard configuration yet.
