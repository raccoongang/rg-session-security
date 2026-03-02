"""
SessionSecurityMiddleware tracks user activity and logs out inactive users.

Install after AuthenticationMiddleware in settings.MIDDLEWARE::

    MIDDLEWARE = [
        ...
        'django.contrib.auth.middleware.AuthenticationMiddleware',
        'rg_session_security.middleware.SessionSecurityMiddleware',
    ]

Behaviour is controlled via SESSION_SECURITY_* settings (see conf.py).
Set SESSION_SECURITY_ENABLED = False to disable entirely.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from django.urls import Resolver404, resolve, reverse

from .conf import get_setting
from .utils import SESSION_KEY, get_last_activity, set_last_activity

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest, HttpResponse


class SessionSecurityMiddleware:
    """
    Middleware that tracks user activity and enforces inactivity logout.

    - Only applies to authenticated users. When SESSION_SECURITY_STAFF_ONLY=True
      (the default), non-staff users are skipped entirely.
    - Logs out users inactive for SESSION_SECURITY_EXPIRE_AFTER seconds.
    - Synchronises activity across browser tabs via a JS ping-pong mechanism.
    - Can be disabled entirely with SESSION_SECURITY_ENABLED=False.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        self._process_request(request)
        return self.get_response(request)

    def _process_request(self, request: HttpRequest) -> None:
        if not get_setting("ENABLED"):
            return

        if not self._is_applicable(request):
            return

        now = datetime.now(tz=UTC)

        if SESSION_KEY not in request.session:
            set_last_activity(request.session, now)
            return

        last_activity = get_last_activity(request.session)
        delta = now - last_activity
        expire_after: int = get_setting("EXPIRE_AFTER")

        if delta >= timedelta(seconds=expire_after):
            self._do_logout(request)
        elif self._is_ping_request(request):
            self._update_last_activity(request, now)
        elif not self._is_passive_request(request):
            set_last_activity(request.session, now)

    def _is_applicable(self, request: HttpRequest) -> bool:
        """Return True if this middleware should apply to the current request."""
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return False
        if get_setting("STAFF_ONLY") and not user.is_staff:
            return False
        return True

    def _is_passive_request(self, request: HttpRequest) -> bool:
        """Return True if this request should not update the last-activity timestamp."""
        passive_urls: list[str] = get_setting("PASSIVE_URLS")
        passive_url_names: list[str] = get_setting("PASSIVE_URL_NAMES")

        if request.path in passive_urls:
            return True

        try:
            match = resolve(request.path)
            if match.url_name in passive_url_names:
                return True
        except Resolver404:
            pass

        return False

    def _is_ping_request(self, request: HttpRequest) -> bool:
        """Return True if this is an rg-session-security ping request."""
        try:
            return request.path == reverse("rg_session_security:ping") and "idleFor" in request.GET
        except Exception:
            return False

    def _update_last_activity(self, request: HttpRequest, now: datetime) -> None:
        """Synchronise last activity using the client-reported idle time.

        The server takes the *more recent* of its own record and the client's
        report, so that activity in any tab prevents premature logout.
        """
        last_activity = get_last_activity(request.session)
        server_idle_for = int((now - last_activity).total_seconds())

        try:
            client_idle_for = int(request.GET["idleFor"])
        except (ValueError, KeyError):
            return

        client_idle_for = max(0, client_idle_for)

        if client_idle_for < server_idle_for:
            # Client has more recent activity — use it
            last_activity = now - timedelta(seconds=client_idle_for)

        set_last_activity(request.session, last_activity)

    def _do_logout(self, request: HttpRequest) -> None:
        from django.contrib.auth import logout

        from .signals import session_expired

        session_expired.send(sender=self.__class__, user=request.user, request=request)
        logout(request)
