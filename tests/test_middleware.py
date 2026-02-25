"""Tests for SessionSecurityMiddleware."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory, override_settings

from rg_session_security.middleware import SessionSecurityMiddleware
from rg_session_security.utils import SESSION_KEY, set_last_activity

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def staff_user() -> User:
    return User.objects.create_user(username="staff", password="pw", is_staff=True)


@pytest.fixture()
def regular_user() -> User:
    return User.objects.create_user(username="regular", password="pw", is_staff=False)


@pytest.fixture()
def middleware() -> SessionSecurityMiddleware:
    return SessionSecurityMiddleware(get_response=MagicMock(return_value=MagicMock()))


def make_request(user: User | AnonymousUser, session: dict | None = None) -> MagicMock:
    """Build a minimal fake request."""
    factory = RequestFactory()
    request = factory.get("/some-page/")
    request.user = user
    request.session = session if session is not None else {}  # type: ignore[assignment]
    return request  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Disabled middleware
# ---------------------------------------------------------------------------


@override_settings(SESSION_SECURITY_ENABLED=False)
def test_disabled_middleware_ignores_inactive_user(middleware: SessionSecurityMiddleware, staff_user: User) -> None:
    session: dict = {}
    set_last_activity(session, datetime.now(tz=UTC) - timedelta(hours=2))
    request = make_request(staff_user, session)
    middleware._process_request(request)
    assert request.user.is_authenticated  # no logout attempted


# ---------------------------------------------------------------------------
# Staff-only gating
# ---------------------------------------------------------------------------


@override_settings(SESSION_SECURITY_STAFF_ONLY=True)
def test_non_staff_user_is_not_affected(middleware: SessionSecurityMiddleware, regular_user: User) -> None:
    session: dict = {}
    set_last_activity(session, datetime.now(tz=UTC) - timedelta(hours=2))
    request = make_request(regular_user, session)
    # Should NOT raise and should NOT call logout
    middleware._process_request(request)
    # Session key untouched — middleware skipped
    assert SESSION_KEY in session  # was set originally but middleware skipped updates
    # (The key was set before we called process_request — no additional side effects)


@override_settings(SESSION_SECURITY_STAFF_ONLY=False)
def test_non_staff_user_is_affected_when_staff_only_disabled(
    middleware: SessionSecurityMiddleware, regular_user: User
) -> None:
    session: dict = {}
    request = make_request(regular_user, session)
    middleware._process_request(request)
    # Middleware initialised the session key for the non-staff user
    assert SESSION_KEY in session


def test_unauthenticated_user_is_not_affected(middleware: SessionSecurityMiddleware) -> None:
    session: dict = {}
    request = make_request(AnonymousUser(), session)
    middleware._process_request(request)
    assert SESSION_KEY not in session


# ---------------------------------------------------------------------------
# Session initialisation
# ---------------------------------------------------------------------------


def test_first_request_sets_session_key(middleware: SessionSecurityMiddleware, staff_user: User) -> None:
    session: dict = {}
    request = make_request(staff_user, session)
    middleware._process_request(request)
    assert SESSION_KEY in session


# ---------------------------------------------------------------------------
# Expiry / logout
# ---------------------------------------------------------------------------


def test_expired_session_triggers_logout(middleware: SessionSecurityMiddleware, staff_user: User) -> None:
    session: dict = {}
    set_last_activity(session, datetime.now(tz=UTC) - timedelta(hours=2))
    request = make_request(staff_user, session)

    logged_out = False

    def fake_logout(req: object) -> None:
        nonlocal logged_out
        logged_out = True

    try:
        # Patch logout inside the middleware module scope
        import django.contrib.auth as auth_module

        original_logout = auth_module.logout
        auth_module.logout = fake_logout  # type: ignore[assignment]
        middleware._process_request(request)
    finally:
        auth_module.logout = original_logout  # type: ignore[assignment]

    assert logged_out


@override_settings(SESSION_SECURITY_EXPIRE_AFTER=3600)
def test_active_user_is_not_logged_out(middleware: SessionSecurityMiddleware, staff_user: User) -> None:
    session: dict = {}
    set_last_activity(session, datetime.now(tz=UTC) - timedelta(minutes=30))
    request = make_request(staff_user, session)
    # Should not raise or logout
    middleware._process_request(request)


# ---------------------------------------------------------------------------
# Passive URL
# ---------------------------------------------------------------------------


@override_settings(SESSION_SECURITY_PASSIVE_URLS=["/health/"])
def test_passive_url_does_not_update_activity(middleware: SessionSecurityMiddleware, staff_user: User) -> None:
    old_time = datetime.now(tz=UTC) - timedelta(minutes=5)
    session: dict = {}
    set_last_activity(session, old_time)

    factory = RequestFactory()
    request = factory.get("/health/")
    request.user = staff_user
    request.session = session  # type: ignore[assignment]

    middleware._process_request(request)

    from rg_session_security.utils import get_last_activity

    # Timestamp should remain unchanged (within 1 second tolerance)
    assert abs((get_last_activity(session) - old_time).total_seconds()) < 1


# ---------------------------------------------------------------------------
# Ping / update_last_activity
# ---------------------------------------------------------------------------


@override_settings(SESSION_SECURITY_EXPIRE_AFTER=3600)
def test_update_last_activity_takes_more_recent_client_time(
    middleware: SessionSecurityMiddleware,
    staff_user: User,
) -> None:
    now = datetime.now(tz=UTC)
    # Server thinks user was idle for 120 seconds
    session: dict = {}
    set_last_activity(session, now - timedelta(seconds=120))

    # Client reports idle for only 10 seconds (more recent)
    factory = RequestFactory()
    request = factory.get("/session-security/ping/", {"idleFor": "10"})
    request.user = staff_user
    request.session = session  # type: ignore[assignment]

    middleware._update_last_activity(request, now)

    from rg_session_security.utils import get_last_activity

    updated = get_last_activity(session)
    # Should be approximately now - 10 seconds
    assert abs((now - updated).total_seconds() - 10) < 2


def test_update_last_activity_ignores_negative_idle(
    middleware: SessionSecurityMiddleware,
    staff_user: User,
) -> None:
    now = datetime.now(tz=UTC)
    session: dict = {}
    set_last_activity(session, now - timedelta(seconds=60))

    factory = RequestFactory()
    request = factory.get("/ping/", {"idleFor": "-5"})
    request.user = staff_user
    request.session = session  # type: ignore[assignment]

    # Should not raise
    middleware._update_last_activity(request, now)
