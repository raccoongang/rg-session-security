"""AJAX ping endpoint consumed by the client-side SessionSecurity JS object."""
from __future__ import annotations

from datetime import UTC, datetime

from django import http
from django.views import generic

from .utils import SESSION_KEY, get_last_activity

__all__ = ["PingView"]


class PingView(generic.View):
    """Return seconds since the last recorded activity, or ``"logout"`` if expired.

    The client sends ``GET /session_security/ping/?idleFor=<seconds>`` and the
    middleware updates the server-side timestamp before this view runs.  The
    view then reports how long (in seconds) the session has been idle so the
    client can keep its own clock in sync across tabs.
    """

    def get(self, request: http.HttpRequest, *args: object, **kwargs: object) -> http.HttpResponse:
        if SESSION_KEY not in request.session:
            # Session has already expired or was never initialised
            return http.HttpResponse('"logout"', content_type="application/json")

        last_activity = get_last_activity(request.session)
        inactive_for = int((datetime.now(tz=UTC) - last_activity).total_seconds())
        return http.HttpResponse(inactive_for, content_type="application/json")
