# Kubernetes Deployment (Helm)

Helm values and templates for running **OpenBotEnterpriseStack** on Kubernetes inside an enterprise network.

OpenBot is installed from its upstream chart, pinned to an exact version, and is not forked. This directory adds the surrounding values for isolation, egress allowlists, the LLM Gateway connection, and the governance components introduced in later parts.

**Series part:** Part 2 — Core Self-Hosting (extended by Parts 3–6).

**Status:** Example. The values were rendered offline with the `openbot-bundle` 1.4.3 chart. Nothing was installed into a cluster.

## Files

| File | Purpose |
| --- | --- |
| [part-2-values.yaml](./part-2-values.yaml) | Upstream `openbot-bundle` 1.4.3 overlay: sandbox computers, model routing, local organization, outbound telemetry settings, network policy |
| [part-2-gvisor-values.yaml](./part-2-gvisor-values.yaml) | Optional gVisor runtime and Chromium sandbox |
| [../k8s/part-2-gateway.yaml](../k8s/part-2-gateway.yaml) | LLM Gateway, Presidio and browser egress proxy in `ai-gateway` |
| [../k8s/part-2-networkpolicies.yaml](../k8s/part-2-networkpolicies.yaml) | Traffic rules for `ai-gateway` |

## Prerequisites

- A cluster whose CNI enforces NetworkPolicy, and a default StorageClass.
- The `kubernetes-sigs/agent-sandbox` controller. The 1.4.3 chart documents version v0.5.6.
- A self-hosted Intelligence license. The bundle installs CopilotKit Intelligence beside OpenBot.
- A PostgreSQL database for LiteLLM and two approved model servers, matching [services/llm-gateway/config.yaml](../../services/llm-gateway/config.yaml).
- For the gVisor overlay, a RuntimeClass named `gvisor` and nodes configured as the upstream chart requires.

## Install example

Replace all example domains, identity settings and addresses first. The example disables CopilotKit management, which a trial license does not allow. Record your license decision before installing.

```sh
# Create the namespace and workloads, then add the Secret and ConfigMaps.
kubectl apply -f deploy/k8s/part-2-gateway.yaml   # pods wait until the objects below exist

# Create a Secret from files kept outside this repository, one file per key.
kubectl -n ai-gateway create secret generic llm-gateway \
  --from-file=LITELLM_MASTER_KEY="$HOME/openbot-private/LITELLM_MASTER_KEY" \
  --from-file=LITELLM_SALT_KEY="$HOME/openbot-private/LITELLM_SALT_KEY" \
  --from-file=DATABASE_URL="$HOME/openbot-private/DATABASE_URL" \
  --from-file=MODEL_SERVER_API_KEY="$HOME/openbot-private/MODEL_SERVER_API_KEY"

kubectl -n ai-gateway create configmap llm-gateway-config \
  --from-file=config.yaml=services/llm-gateway/config.yaml
kubectl -n ai-gateway create configmap egress-proxy-config \
  --from-file=squid.conf=deploy/egress/squid.conf

kubectl apply -f deploy/k8s/part-2-networkpolicies.yaml
kubectl -n ai-gateway delete pods -l app.kubernetes.io/name=llm-gateway
```

The egress proxy and gateway wait for their ConfigMaps or Secret; kubelet retries once those objects exist. You can also provision the same Secret with your existing secret-management system.

Forward the gateway locally and create a virtual key through LiteLLM's `/key/generate` API, using the body printed by `python3 services/llm-gateway/create-virtual-key.py --dry-run`. Do not give OpenBot the LiteLLM master key.

```sh
kubectl -n ai-gateway port-forward svc/llm-gateway 4000:4000
```

Create `~/openbot-private/openbot.yaml` outside the repository:

```yaml
openbot:
  secrets:
    licenseToken: "<self-hosted Intelligence license>"
    modelApiKey: "<LiteLLM virtual key>"
    betterAuthSecret: "<random secret>"
    oktaClientSecret: "<identity provider client secret>"
```

The chart also supports `openbot.secrets.existingSecret` for a pre-created Secret. Verify the chart signature using the procedure in the upstream chart README, then install:

```sh
helm pull oci://ghcr.io/copilotkit/charts/openbot-bundle --version 1.4.3 --destination /tmp
helm install openbot /tmp/openbot-bundle-1.4.3.tgz \
  --namespace openbot --create-namespace \
  --values deploy/helm/part-2-values.yaml \
  --values "$HOME/openbot-private/openbot.yaml" \
  --timeout 15m
# Optional: add --values deploy/helm/part-2-gvisor-values.yaml
```

Put the application behind an internal TLS ingress or VPN. Part 3 covers Keycloak and Active Directory sign-in.

Offline rendering check:

```sh
helm template openbot /tmp/openbot-bundle-1.4.3.tgz --namespace openbot \
  --api-versions agents.x-k8s.io/v1beta1/Sandbox \
  --values deploy/helm/part-2-values.yaml \
  --values "$HOME/openbot-private/openbot.yaml"
```

## Perimeter egress

Enabling the upstream chart's `networkPolicy.enabled` does **not** produce a hostname allowlist. The chart still allows the server and computers to reach public HTTP and HTTPS addresses. Standard Kubernetes NetworkPolicies add permissions together, so another NetworkPolicy cannot subtract that access.

Enforce the following at an enterprise firewall or with a CNI that supports explicit deny rules:

| Source | Allowed destinations |
| --- | --- |
| LLM Gateway | Its database, Presidio, approved model servers |
| Browser egress proxy | Approved HTTPS domains, defined in [squid.conf](../egress/squid.conf) |
| OpenBot computers | Cluster DNS and the browser egress proxy only |
| OpenBot server and Intelligence | Required internal services, DNS, and specifically approved identity-provider or integration endpoints |

Test both allowed and denied connections from the server and from a computer before admitting users. Block cloud metadata access at the node as well.

## Production notes

- The bundle's PostgreSQL and object storage are not production-grade. Use databases and object stores with backups, encryption and restore tests.
- Use a separate OpenBot release, namespace and set of data stores for organizations or environments that need a hard tenant boundary.
- Back up `KEY_ENCRYPTION_KEY` (the chart keeps generated keys in `openbot-generated-secrets`) and LiteLLM's salt key separately from the databases.
- The Intelligence Learning agent is pointed at the gateway with `LEARNING_AGENT_MODEL_BASE_URL`, a variable present in the bundled Intelligence chart's tests. Verify a Learning run before enabling it for users.
- Live voice calls send browser audio directly to the voice provider. Leave `VOICE_*` and, unless separately routed, `TRANSCRIPTION_*` unset.
- HTTP between services in this example is internal cluster traffic. Add TLS or a service mesh where the cluster network is not trusted.
- Presidio and Squid use evaluation tags; pin reviewed digests.
