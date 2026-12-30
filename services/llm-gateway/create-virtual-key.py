#!/usr/bin/env python3
"""EXAMPLE: create a scoped LiteLLM virtual key for the local OpenBot stack.

Limits below are illustrative. The key is written to deploy/compose/.env and
is not printed.
"""
import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[2]
env_path = root / "deploy" / "compose" / ".env"

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:4000")
parser.add_argument("--dry-run", action="store_true", help="print the request body only")
args = parser.parse_args()

body = {
    "key_alias": "openbot",
    "key_type": "llm_api",
    "models": ["enterprise-default", "enterprise-fallback"],
    "max_budget": 20,
    "budget_duration": "30d",
    "rpm_limit": 60,
    "tpm_limit": 100000,
    "duration": "30d",
    "metadata": {"allow_client_message_redaction_opt_out": False},
}
if args.dry_run:
    print(json.dumps(body, indent=2))
    raise SystemExit(0)

lines = env_path.read_text().splitlines()
env = dict(line.split("=", 1) for line in lines if line and not line.startswith("#") and "=" in line)
if env.get("OPENBOT_LLM_KEY"):
    raise SystemExit("OPENBOT_LLM_KEY is already set; revoke the old key before replacing it.")

request = urllib.request.Request(
    args.url.rstrip("/") + "/key/generate",
    data=json.dumps(body).encode(),
    headers={
        "Authorization": "Bearer " + env["LITELLM_MASTER_KEY"],
        "Content-Type": "application/json",
    },
    method="POST",
)
try:
    with urllib.request.urlopen(request, timeout=30) as response:
        key = json.load(response)["key"]
except urllib.error.HTTPError as error:
    raise SystemExit(f"Gateway refused key creation: HTTP {error.code}")

updated = [f"OPENBOT_LLM_KEY={key}" if line.startswith("OPENBOT_LLM_KEY=") else line for line in lines]
if not any(line.startswith("OPENBOT_LLM_KEY=") for line in lines):
    updated.append(f"OPENBOT_LLM_KEY={key}")
tmp = env_path.with_name(".env.tmp")
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(chr(10).join(updated) + chr(10))
os.replace(tmp, env_path)
print(f"Saved the virtual key to {env_path}")
