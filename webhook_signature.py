"""Verify Unlimited Messaging webhook signatures (Standard Webhooks).

Every delivery carries three headers:

- webhook-id: the delivery id, equal to the body's eventId, stable across retries
- webhook-timestamp: Unix seconds when this attempt was sent
- webhook-signature: "v1,<base64 HMAC-SHA256>" (several space-separated entries
  during a secret rotation: accept the request if one matches)

The HMAC is computed over "{webhook-id}.{webhook-timestamp}.{raw body}" with the
base64-decoded part of the secret that follows "whsec_".
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Mapping, Optional

# Reject deliveries whose timestamp is too far from now (replay protection).
TOLERANCE_SECONDS = 5 * 60


class InvalidSignature(Exception):
    pass


def _secret_bytes(secret: str) -> bytes:
    return base64.b64decode(secret.removeprefix("whsec_"))


def sign(secret: str, msg_id: str, timestamp: str, body: bytes) -> str:
    """Return the "v1,<base64>" signature of a payload (used by the tests)."""
    to_sign = f"{msg_id}.{timestamp}.".encode() + body
    digest = hmac.new(_secret_bytes(secret), to_sign, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def verify(secret: str, headers: Mapping[str, str], body: bytes, now: Optional[float] = None) -> None:
    """Raise InvalidSignature unless the request was signed with `secret`."""
    lowered = {k.lower(): v for k, v in headers.items()}
    msg_id = lowered.get("webhook-id")
    timestamp = lowered.get("webhook-timestamp")
    signatures = lowered.get("webhook-signature")
    if not msg_id or not timestamp or not signatures:
        raise InvalidSignature("missing webhook-id, webhook-timestamp or webhook-signature header")

    try:
        sent_at = int(timestamp)
    except ValueError as exc:
        raise InvalidSignature("webhook-timestamp is not a number") from exc
    current = time.time() if now is None else now
    if abs(current - sent_at) > TOLERANCE_SECONDS:
        raise InvalidSignature("webhook-timestamp is too old or in the future")

    expected = sign(secret, msg_id, timestamp, body)
    for candidate in signatures.split(" "):
        if hmac.compare_digest(candidate.strip(), expected):
            return
    raise InvalidSignature("no signature matches")
