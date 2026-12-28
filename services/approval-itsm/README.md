# Approval Service and ITSM Bridge

Central approval decision point for **OpenBotEnterpriseStack**, kept outside the chat channel.

Planned responsibilities:

- Classify requests (T0–T3) and query the Policy Engine for allow, deny, or additional approval.
- For T3, issue a single-use, opaque operation reference bound to the human, session, agent, action, target, parameters, scope, and TTL; validate the linked ITSM change record and its sequential reviewers outside chat.
- Check the maintenance window, consume the approval atomically to prevent replay, and link the initial block and the re-trigger with a shared `t3_audit_ref`.

The ITSM side is a simulator or bridge; the ITSM product is interchangeable.

**Series part:** Part 5 — External Approval Service and ITSM Change Management.

**Status:** Placeholder. No service implementation yet.
