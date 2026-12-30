#!/usr/bin/env python3
"""Create the local gateway environment file with fresh random secrets."""
import os
import secrets
from pathlib import Path

path = Path(__file__).resolve().parent / ".env"
values = {
    "LITELLM_MASTER_KEY": "sk-" + secrets.token_hex(32),
    "LITELLM_SALT_KEY": "sk-" + secrets.token_hex(32),
    "GATEWAY_DB_PASSWORD": secrets.token_hex(24),
    "OPENBOT_LLM_KEY": "",
    "MODEL_SERVER_API_KEY": "",
    "COMPUTER_RUNTIME": "",
}
for name in ("MANAGED_AGENT_TOKEN", "MODEL_GATEWAY_TOKEN", "AGENT_TOOL_TOKEN",
             "SUPERVISOR_TOKEN", "COMPUTER_TOKEN"):
    values[name] = secrets.token_hex(32)

try:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit(f"{path} already exists; leaving it unchanged.")
with os.fdopen(fd, "w") as f:
    for key, value in values.items():
        f.write(f"{key}={value}\n")
print(f"Created {path}")
