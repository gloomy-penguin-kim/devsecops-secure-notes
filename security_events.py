"""Structured, privacy-conscious security events for CloudWatch and local logs."""

import json
import logging
import sys
from datetime import datetime, timezone


security_logger = logging.getLogger("securenotes.security")
security_logger.setLevel(logging.INFO)
security_logger.propagate = False

if not security_logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    security_logger.addHandler(handler)


def emit_security_event(event: str, reason: str) -> None:
    """Write a single-line JSON security event without credentials or identifiers."""
    security_logger.warning(json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "reason": reason,
        "service": "securenotes",
    }, separators=(",", ":")))
