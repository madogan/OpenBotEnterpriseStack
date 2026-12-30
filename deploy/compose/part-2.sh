#!/usr/bin/env bash
# EXAMPLE launcher. Usage: OPENBOT_DIR=/path/to/OpenBot ./deploy/compose/part-2.sh gateway|up|config|ps|down
set -euo pipefail

STACK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export STACK_ROOT
OPENBOT_DIR="${OPENBOT_DIR:?set OPENBOT_DIR to an OpenBot checkout at v1.4.3}"
OPENBOT_DIR="$(cd "$OPENBOT_DIR" && pwd)"
ENV_FILE="$STACK_ROOT/deploy/compose/.env"

[[ -f "$OPENBOT_DIR/.env" ]] || { echo "Missing $OPENBOT_DIR/.env; configure upstream OpenBot first." >&2; exit 1; }
[[ -f "$ENV_FILE" ]] || { echo "Run python3 deploy/compose/init-env.py first." >&2; exit 1; }

version="$(git -C "$OPENBOT_DIR" describe --tags --exact-match HEAD 2>/dev/null || true)"
if [[ "$version" != "v1.4.3" ]]; then
  echo "OpenBot checkout must be at v1.4.3." >&2
  exit 1
fi

compose() {
  docker compose --project-name openbot-enterprise \
    --project-directory "$OPENBOT_DIR" \
    --env-file "$OPENBOT_DIR/backend-images.env" \
    --env-file "$OPENBOT_DIR/.env" \
    --env-file "$ENV_FILE" \
    -f "$OPENBOT_DIR/docker-compose.yml" \
    -f "$STACK_ROOT/deploy/compose/part-2.overlay.yaml" \
    --profile openbot --profile gateway "$@"
}

case "${1:-}" in
  gateway) compose up -d --no-build gateway-db presidio-analyzer presidio-anonymizer llm-gateway egress-proxy ;;
  up)
    if ! grep -Eq '^OPENBOT_LLM_KEY=sk-.+' "$ENV_FILE"; then
      echo "Create a virtual key first: python3 services/llm-gateway/create-virtual-key.py" >&2
      exit 1
    fi
    compose up -d --no-build gateway-db presidio-analyzer presidio-anonymizer llm-gateway egress-proxy \
      postgres object-storage object-storage-init supervisor agent-langgraph-ts server
    ;;
  config) compose config --quiet && echo "Compose configuration is valid." ;;
  ps) compose ps ;;
  down) compose down ;;  # Keeps volumes. Remove supervisor-created computers separately; see README.
  *) echo "Usage: $0 gateway|up|config|ps|down" >&2; exit 2 ;;
esac
