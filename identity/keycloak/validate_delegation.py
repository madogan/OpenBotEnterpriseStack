#!/usr/bin/env python3
"""Validate a delegated access token and emit a metadata-only audit event.

The offline demo uses synthetic decoded claims. For real tokens, pass --token-file
and --public-key (a PEM public key obtained from the trusted issuer's JWKS).
"""
import argparse
import base64
import copy
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICY = json.loads((HERE / "delegation-policy.json").read_text())


class Denied(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Denied(message)


def scopes(claims):
    value = claims.get("scope", "")
    require(isinstance(value, str), "scope must be a space-delimited string")
    return set(value.split())


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def actors(claims):
    """Return current actor followed by prior actors (current actor is outermost)."""
    chain = []
    node = claims
    while "act" in node:
        node = node["act"]
        require(isinstance(node, dict), "act must be a JSON object")
        require(len(chain) < 8, "actor chain is too long")
        identity = node.get("client_id") or node.get("sub")
        require(isinstance(identity, str) and identity, "actor has no identity")
        if "iss" in node:
            require(node["iss"] == POLICY["issuer"], "untrusted actor issuer")
        chain.append(identity)
    return chain


def validate(claims, hop, mode="delegated", previous=None, now=None, correlation_id=""):
    require(isinstance(claims, dict), "claims must be a JSON object")
    require(hop in POLICY["hops"], "unknown hop")
    require(mode in ("delegated", "standard"), "unknown validation mode")
    rule = POLICY["hops"][hop]
    now = time.time() if now is None else now

    require(claims.get("iss") == POLICY["issuer"], "unexpected issuer")
    require(isinstance(claims.get("sub"), str) and claims["sub"], "missing subject")
    require(claims.get("typ", "Bearer") == "Bearer", "not an access token")
    aud = claims.get("aud")
    require(aud in (rule["audience"], [rule["audience"]]), "audience must be exactly this receiver")

    exp, iat = claims.get("exp"), claims.get("iat")
    require(number(exp) and number(iat), "missing or invalid exp or iat")
    require(exp > now, "token expired")
    require(iat <= now, "token issued in the future")
    require(0 < exp - iat <= POLICY["max_lifetime_seconds"], "token lifetime exceeds policy")
    if "nbf" in claims:
        require(number(claims["nbf"]) and claims["nbf"] <= now, "token not yet valid")

    require(claims.get("azp") == rule["authorized_party"], "unexpected authorized party")
    granted = scopes(claims)
    require(granted <= set(rule["allowed_scopes"]), "scope exceeds receiver policy")
    require(rule["required_scope"] in granted, "required scope missing")

    chain = actors(claims)
    if mode == "delegated":
        require(chain, "delegated mode requires an act claim")
        # RFC 8693 section 4.1: only the current actor participates in access control.
        require(chain[0] == rule["current_actor"], "unexpected current actor")
    else:
        # Supported Keycloak standard exchange identifies the requester through azp.
        require(not chain, "unexpected act claim in standard mode")

    if previous is not None:
        require(isinstance(previous, dict), "previous claims must be a JSON object")
        require(previous.get("iss") == claims["iss"] and previous.get("sub") == claims["sub"],
                "subject or issuer changed between hops")
        require(granted <= scopes(previous), "scope increased between hops")
        require(number(previous.get("exp")) and exp <= previous["exp"], "expiration extended between hops")

    # Correlation IDs are caller-supplied audit metadata, never authorization input.
    require(isinstance(correlation_id, str) and len(correlation_id) <= 128
            and all(c.isascii() and (c.isalnum() or c in "-_.") for c in correlation_id),
            "invalid correlation identifier")
    return {
        "event": "delegation.validated",
        "decision": "allow",
        "time": int(now),
        "correlation_id": correlation_id,
        "hop": hop,
        "mode": mode,
        "sub": claims["sub"],
        "azp": claims["azp"],
        "aud": rule["audience"],
        "current_actor": chain[0] if chain else claims["azp"],
        "actor_history_current_first": chain,
        "scope": sorted(granted),
        "jti": claims.get("jti"),
        "exp": exp,
    }


def b64decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def verify_jwt(token, public_key_path):
    """Verify an RS256 JWT. Requires the optional 'cryptography' package."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    try:
        h, p, s = token.strip().split(".")
        header = json.loads(b64decode(h))
        require(isinstance(header, dict) and header.get("alg") == "RS256", "only RS256 is accepted")
        key = serialization.load_pem_public_key(Path(public_key_path).read_bytes())
        require(isinstance(key, rsa.RSAPublicKey), "expected an RSA public key")
        key.verify(b64decode(s), (h + "." + p).encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
        return json.loads(b64decode(p))
    except Denied:
        raise
    except Exception as exc:
        raise Denied("token signature or encoding is invalid") from exc


def demo():
    now = int(time.time())
    previous = {
        "iss": POLICY["issuer"], "sub": "user-123", "azp": "openbot",
        "scope": "documents.read inventory.read tickets.write",
        "iat": now, "exp": now + 300,
    }
    history = None
    for hop, rule in POLICY["hops"].items():
        history = {"sub": "workload-" + rule["current_actor"],
                   "client_id": rule["current_actor"],
                   **({"act": history} if history else {})}
        current = {
            "iss": POLICY["issuer"], "sub": "user-123",
            "aud": rule["audience"], "azp": rule["authorized_party"],
            "scope": " ".join(rule["allowed_scopes"]),
            "iat": now, "exp": previous["exp"] - 30,
            "jti": "demo-" + hop, "act": history,
        }
        print(json.dumps(validate(current, hop, previous=previous, now=now,
                                  correlation_id="demo-request-1")))
        previous = current

    mutations = {
        "wrong audience": {"aud": "agent-a"},
        "expanded scope": {"scope": "documents.read tickets.write"},
        "expired": {"exp": now - 1, "iat": now - 60},
        "missing actor": {"act": None},
        "wrong current actor": {"act": {"sub": "workload-agent-a", "client_id": "agent-a"}},
    }
    for name, change in mutations.items():
        bad = copy.deepcopy(previous)
        bad.update(change)
        if name == "missing actor":
            bad.pop("act", None)
        try:
            validate(bad, "mcp", now=now, correlation_id="demo-request-1")
        except Denied as exc:
            print(json.dumps({"event": "delegation.validated", "decision": "deny",
                              "case": name, "reason": str(exc)}))
        else:
            raise RuntimeError("demo case was unexpectedly accepted: " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="run an offline demo with synthetic claims")
    parser.add_argument("--hop", choices=list(POLICY["hops"]))
    parser.add_argument("--mode", choices=["delegated", "standard"], default="delegated")
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--public-key", type=Path)
    parser.add_argument("--previous-token-file", type=Path,
                        help="previous hop's signed token, verified with the same public key")
    parser.add_argument("--correlation-id", default="")
    args = parser.parse_args()
    if args.demo:
        demo()
        return 0
    if not (args.hop and args.token_file and args.public_key):
        parser.error("provide --demo, or --hop, --token-file and --public-key")
    try:
        claims = verify_jwt(args.token_file.read_text(), args.public_key)
        previous = (verify_jwt(args.previous_token_file.read_text(), args.public_key)
                    if args.previous_token_file else None)
        event = validate(claims, args.hop, args.mode, previous,
                         correlation_id=args.correlation_id)
    except (Denied, OSError, ImportError) as exc:
        print(json.dumps({"event": "delegation.validated", "decision": "deny",
                          "hop": args.hop, "reason": str(exc)}))
        return 1
    print(json.dumps(event))
    return 0


if __name__ == "__main__":
    sys.exit(main())
