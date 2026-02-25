"""Helpers for reading and writing session activity timestamps."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

SESSION_KEY = "_session_security"
_DT_FORMAT = "%Y-%m-%dT%H:%M:%S.%f%z"


def set_last_activity(session: Any, dt: datetime) -> None:
    """Store the last activity timestamp as an ISO 8601 string in the session."""
    session[SESSION_KEY] = dt.strftime(_DT_FORMAT)


def get_last_activity(session: Any) -> datetime:
    """Return the last activity datetime from the session.

    Returns the current time if the value is missing or unparseable, which
    prevents false logouts due to session corruption or format mismatch.
    """
    try:
        return datetime.strptime(session[SESSION_KEY], _DT_FORMAT)
    except (AttributeError, KeyError, TypeError, ValueError):
        return datetime.now(tz=UTC)
