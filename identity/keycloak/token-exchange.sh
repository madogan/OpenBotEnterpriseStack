#!/usr/bin/env bash
# Supported Keycloak Standard Token Exchange V2 chain.
# Required environment variables:
#   USER_ACCESS_TOKEN, OPENBOT_CLIENT_SECRET, AGENT_A_CLIENT_SECRET, AGENT_B_CLIENT_SECRET
#   TOKEN_DIR: an existing private directory; tokens are written there and never printed.
set -euo pipefail
umask 077

: "${USER_ACCESS_TOKEN:?Set USER_ACCESS_TOKEN to an access token issued to openbot by authorization code + PKCE}"
: "${OPENBOT_CLIENT_SECRET:?Set OPENBOT_CLIENT_SECRET}"
: "${AGENT_A_CLIENT_SECRET:?Set AGENT_A_CLIENT_SECRET}"
: "${AGENT_B_CLIENT_SECRET:?Set AGENT_B_CLIENT_SECRET}"
: "${TOKEN_DIR:?Set TOKEN_DIR to a private directory}"
[[ -d "$TOKEN_DIR" ]] || { echo "TOKEN_DIR does not exist" >&2; exit 1; }

KEYCLOAK_URL="${KEYCLOAK_URL:-http://localhost:8080}"
TOKEN_URL="${KEYCLOAK_URL%/}/realms/openbot-enterprise/protocol/openid-connect/token"
MCP="https://mcp.example.com/mcp"

auth_file="$(mktemp "$TOKEN_DIR/curl-auth.XXXXXX")"
response="$TOKEN_DIR/.response.$$"
trap 'rm -f "$auth_file" "$response"' EXIT

exchange() {
  local requester="$1" secret="$2" subject="$3" audience="$4" scope="$5" output="$6"
  # Supply client credentials through a private file instead of the process argument list.
  REQUESTER="$requester" CLIENT_SECRET="$secret" python3 - "$auth_file" <<'PY'
import json, os, sys
with open(sys.argv[1], "w") as f:
    credentials = os.environ["REQUESTER"] + ":" + os.environ["CLIENT_SECRET"]
    f.write("user = " + json.dumps(credentials) + chr(10))
PY
  if ! curl --silent --show-error --fail-with-body --config "$auth_file" \
      --request POST "$TOKEN_URL" \
      --header 'Accept: application/json' \
      --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:token-exchange' \
      --data-urlencode "subject_token=$subject" \
      --data-urlencode 'subject_token_type=urn:ietf:params:oauth:token-type:access_token' \
      --data-urlencode 'requested_token_type=urn:ietf:params:oauth:token-type:access_token' \
      --data-urlencode "audience=$audience" \
      --data-urlencode "scope=$scope" \
      --output "$response"; then
    jq -r '{error, error_description}' "$response" >&2 2>/dev/null || true
    echo "Exchange by $requester failed; stopping the chain." >&2
    return 1
  fi
  jq -er '.access_token' "$response" > "$output"
  jq -c --arg requester "$requester" '{requester:$requester,token_type,issued_token_type,expires_in,scope}' "$response"
}

# In a deployment each service runs only its own exchange and keeps its own secret.
# This lab script runs all three in one process to demonstrate the sequence.
exchange openbot "$OPENBOT_CLIENT_SECRET" "$USER_ACCESS_TOKEN" \
  agent-a "documents.read inventory.read" "$TOKEN_DIR/agent-a.jwt"

exchange agent-a "$AGENT_A_CLIENT_SECRET" "$(cat "$TOKEN_DIR/agent-a.jwt")" \
  agent-b "documents.read" "$TOKEN_DIR/agent-b.jwt"

exchange agent-b "$AGENT_B_CLIENT_SECRET" "$(cat "$TOKEN_DIR/agent-b.jwt")" \
  "$MCP" "documents.read" "$TOKEN_DIR/mcp.jwt"
