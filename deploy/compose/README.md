# Local Deployment (Docker Compose)

Local, step-by-step Docker Compose profiles for **OpenBotEnterpriseStack**.

**Series part:** Part 2 — Core Self-Hosting (extended by Parts 3–6).

**Status:** Tested locally on 1 January 2027 with Docker 29.9.2 and Docker Compose v5.6.1, using OpenBot v1.4.3. The gateway services (LiteLLM, its database, Presidio and the Squid egress proxy), the supervisor, the LangGraph engine, PostgreSQL and object storage started. The OpenBot server did not start, because OpenBot v1.4.3 refuses to start without `CPK_INTELLIGENCE_API_KEY` or `COPILOTKIT_LICENSE_TOKEN`, and neither was available for this test. Use this profile only for local evaluation.

## Part 2: OpenBot with an LLM Gateway

[part-2.overlay.yaml](./part-2.overlay.yaml) extends the unmodified Compose file of [OpenBot v1.4.3](https://github.com/CopilotKit/OpenBot/tree/v1.4.3). It pins the server, supervisor, computer and engine images by digest and adds LiteLLM, a separate gateway database, Presidio and a Squid egress proxy.

1. Check out OpenBot v1.4.3 next to this repository and create its `.env` from `.env.example`, as described in the upstream README. Connect an Intelligence deployment that is reachable **from containers**; for a self-hosted Intelligence, put its container-reachable addresses in `INTELLIGENCE_CONTAINER_API_URL` and `INTELLIGENCE_CONTAINER_GATEWAY_WS_URL`. Set a fresh `KEY_ENCRYPTION_KEY` and `POSTGRES_PASSWORD`. Leave direct provider keys out of that file.
2. Edit [services/llm-gateway/config.yaml](../../services/llm-gateway/config.yaml) for your model servers and [deploy/egress/squid.conf](../egress/squid.conf) for approved browsing domains.
3. From this repository:

```sh
export OPENBOT_DIR=../OpenBot
python3 deploy/compose/init-env.py
# Optionally set MODEL_SERVER_API_KEY in deploy/compose/.env
./deploy/compose/part-2.sh config
./deploy/compose/part-2.sh gateway
# Wait until LiteLLM has finished its database migrations, then:
python3 services/llm-gateway/create-virtual-key.py
./deploy/compose/part-2.sh up
```

The published OpenBot image serves the web client itself on container port 3001, published on the host's loopback address at port 3001.

Requires Docker Compose v2.24 or later for `!reset`. Stop the Compose services with `./deploy/compose/part-2.sh down`; volumes remain. The supervisor creates computers outside Compose. Remove those separately by the label `openbot.namespace=openbot-enterprise`, remembering that their volumes contain browser sessions.

## Network layout

| Network | Members | Purpose |
| --- | --- | --- |
| `data` (upstream) | OpenBot server, PostgreSQL, object storage | OpenBot persistence |
| `control` (upstream) | OpenBot server, supervisor | Creating per-user computers |
| `default` (upstream) | OpenBot server, computers, egress proxy | Computer access; browsers chain to the proxy |
| `engine` | OpenBot server, LangGraph engine | Internal engine traffic only |
| `model-access` | OpenBot server, LLM Gateway | Model requests with a virtual key |
| `gateway-data` | LLM Gateway, gateway database, Presidio | Gateway state and redaction |
| `gateway-egress`, `browser-egress` | LLM Gateway; egress proxy | Separate outbound paths |

## Limitations

- The server remains attached to the upstream `default` network, which allows outbound traffic. The overlay also does not restrict the host itself. Use Kubernetes and a perimeter firewall for team deployments.
- Docker's published ports and internal networks are not a substitute for a firewall. The gateway's loopback port is for local administration.
- Computers still use a local proxy setting. A process that ignores proxy environment variables can open its own connection unless the host or network blocks it.
- The supervisor mounts the Docker socket, which is effectively host-level control. Keep this profile on a dedicated development machine.
- Set `COMPUTER_RUNTIME=runsc` in `deploy/compose/.env` if gVisor is installed. Without it, computers use ordinary containers.
- Do not add an administrator Model credential in OpenBot's Admin → Vault unless it is also a gateway virtual key: that credential takes precedence over the configured one. Keep personal AI connections disabled and avoid adding direct model keys.
- PostgreSQL 16, Presidio and Squid use evaluation tags. Pin reviewed digests before any shared use.
- The OpenBot server, the per-user computers created by the supervisor, and a model call from OpenBot through the gateway were not exercised, because the server needs an Intelligence key or license.

## Local verification (1 January 2027)

Tested locally with Docker 29.9.2 and Docker Compose v5.6.1 on Windows with Docker Desktop. No paid model key was used: `services/llm-gateway/config.yaml` was pointed at a local OpenAI-compatible mock server attached to the `gateway-egress` network under the alias `mock-llm`, with a dummy `MODEL_SERVER_API_KEY`.

| Check | Result |
| --- | --- |
| `part-2.sh config` | Compose configuration valid |
| LiteLLM `/health/liveliness` | 200 |
| `/v1/models` and chat without a key, or with an invalid key | 401 |
| Chat with the virtual key from `create-virtual-key.py` | 200, answered by the mock model |
| Chat with a model outside the key's allowlist (`gpt-4o`) | 403 `key_model_access_denied` |
| Presidio: `EMAIL_ADDRESS`, `PHONE_NUMBER`, `PERSON` | Masked before the request reached the model, including tool-call arguments and tool results |
| Presidio: `CREDIT_CARD`, `US_SSN` | Request blocked with 400 |
| Virtual key `rpm_limit` and `tpm_limit` | Exceeding requests rejected with 429 |
| Virtual key `max_budget` | Exceeded budget rejected with 422 once spend was recorded |
| Squid: `CONNECT` to the allowed domain `example.com` | Tunneled (200) |
| Squid: other domains, plain HTTP, private addresses | 403 |
| `engine`, `model-access`, `gateway-data` networks | No outbound internet access; the LangGraph engine could not resolve the gateway or the internet directly |
| `default` network without the proxy | Outbound access possible (see Limitations) |

Two problems were found and fixed during this test:

- The Squid container exited at startup because the `proxy` user cannot write to `/dev/stdout` or `/dev/stderr`. Its logs now go to `/var/log/squid/`.
- Budget enforcement depends on LiteLLM knowing a price for the upstream model. With an unpriced mock model name, spend stayed at 0 and the budget was never reached.

LiteLLM reads `config.yaml` only at startup. After editing it, recreate or restart the `llm-gateway` container.
