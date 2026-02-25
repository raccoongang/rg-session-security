"""Tests for session enforcement signals."""
from __future__ import annotations

import pytest
from auditlog.models import LogEntry
from django.contrib.auth.models import User
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.test import RequestFactory, override_settings

from rg_session_security.models import UserSession
from rg_session_security.signals import LogoutReason, log_self_logout, remove_all_sessions, remove_other_sessions

pytestmark = pytest.mark.django_db

STRONG_PASSWORD = "X9$kL2!mNqR7"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def always_allow_single_session(user: User) -> bool:
    return True


def never_allow_single_session(user: User) -> bool:
    return False


@pytest.fixture()
def user() -> User:
    return User.objects.create_user(username="testuser", email="test@example.com", password=STRONG_PASSWORD)


@pytest.fixture()
def other_user() -> User:
    return User.objects.create_user(username="otheruser", email="other@example.com", password=STRONG_PASSWORD)


def create_session_for_user(user: User) -> Session:
    """Create a DB-backed session and link it to a user via UserSession."""
    store = SessionStore()
    store.create()
    session = Session.objects.get(session_key=store.session_key)
    UserSession.objects.create(session=session, user=user)
    return session


def make_request(user: User) -> object:
    """Return a fake request with a fresh DB-backed session."""
    factory = RequestFactory()
    request = factory.get("/")
    request.user = user  # type: ignore[attr-defined]
    store = SessionStore()
    store.create()
    request.session = store  # type: ignore[attr-defined]
    return request


def latest_logout_log(user: User) -> LogEntry | None:
    return (
        LogEntry.objects.filter(
            object_pk=str(user.pk),
            changes__has_key="logout_reason",
        )
        .order_by("-timestamp")
        .first()
    )


# ---------------------------------------------------------------------------
# UserSession model
# ---------------------------------------------------------------------------


class TestUserSessionModel:
    def test_str_includes_username_and_session_key(self, user: User) -> None:
        session = create_session_for_user(user)
        user_session = UserSession.objects.get(user=user)
        assert str(user_session) == f"{user.username} - {session.session_key}"

    def test_cascade_delete_when_session_deleted(self, user: User) -> None:
        session = create_session_for_user(user)
        assert UserSession.objects.filter(user=user).exists()
        session.delete()
        assert not UserSession.objects.filter(user=user).exists()

    def test_cascade_delete_when_user_deleted(self, user: User) -> None:
        create_session_for_user(user)
        assert UserSession.objects.filter(user=user).exists()
        user.delete()
        assert not UserSession.objects.exists()


# ---------------------------------------------------------------------------
# remove_other_sessions
# ---------------------------------------------------------------------------


class TestRemoveOtherSessions:
    @override_settings(SINGLE_USER_SESSION=True)
    def test_removes_existing_user_sessions_when_enabled(self, user: User) -> None:
        old_session = create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert not Session.objects.filter(session_key=old_session.session_key).exists()

    @override_settings(SINGLE_USER_SESSION=False)
    def test_keeps_existing_sessions_when_disabled(self, user: User) -> None:
        old_session = create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert Session.objects.filter(session_key=old_session.session_key).exists()

    @override_settings(SINGLE_USER_SESSION=True)
    def test_creates_user_session_for_current_request(self, user: User) -> None:
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert UserSession.objects.filter(user=user, session_id=request.session.session_key).exists()  # type: ignore[union-attr]

    @override_settings(SINGLE_USER_SESSION=True)
    def test_does_not_remove_other_users_sessions(self, user: User, other_user: User) -> None:
        other_session = create_session_for_user(other_user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert Session.objects.filter(session_key=other_session.session_key).exists()

    @override_settings(SINGLE_USER_SESSION="tests.test_signals.always_allow_single_session")
    def test_callable_returning_true_removes_sessions(self, user: User) -> None:
        old_session = create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert not Session.objects.filter(session_key=old_session.session_key).exists()

    @override_settings(SINGLE_USER_SESSION="tests.test_signals.never_allow_single_session")
    def test_callable_returning_false_keeps_sessions(self, user: User) -> None:
        old_session = create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert Session.objects.filter(session_key=old_session.session_key).exists()

    @override_settings(SINGLE_USER_SESSION=True)
    def test_logs_archival_reason_when_previous_sessions_exist(self, user: User) -> None:
        create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        entry = latest_logout_log(user)
        assert entry is not None
        assert entry.changes["logout_reason"] == ["new login", LogoutReason.ARCHIVAL]

    @override_settings(SINGLE_USER_SESSION=True)
    def test_does_not_log_archival_when_no_previous_sessions(self, user: User) -> None:
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert latest_logout_log(user) is None

    @override_settings(SINGLE_USER_SESSION=False)
    def test_does_not_log_archival_when_single_session_disabled(self, user: User) -> None:
        create_session_for_user(user)
        request = make_request(user)

        remove_other_sessions(sender=None, user=user, request=request)

        assert latest_logout_log(user) is None


# ---------------------------------------------------------------------------
# remove_all_sessions
# ---------------------------------------------------------------------------


class TestRemoveAllSessions:
    @override_settings(LOGOUT_ALL_SESSIONS=True)
    def test_removes_all_sessions_for_user(self, user: User) -> None:
        session1 = create_session_for_user(user)
        session2 = create_session_for_user(user)
        request = make_request(user)

        remove_all_sessions(sender=None, user=user, request=request)

        assert not Session.objects.filter(session_key=session1.session_key).exists()
        assert not Session.objects.filter(session_key=session2.session_key).exists()

    @override_settings(LOGOUT_ALL_SESSIONS=True)
    def test_logs_self_reason_on_logout(self, user: User) -> None:
        request = make_request(user)

        remove_all_sessions(sender=None, user=user, request=request)

        entry = latest_logout_log(user)
        assert entry is not None
        assert entry.changes["logout_reason"] == ["logout", LogoutReason.SELF]

    @override_settings(LOGOUT_ALL_SESSIONS=True)
    def test_does_nothing_when_user_is_none(self) -> None:
        remove_all_sessions(sender=None, user=None, request=None)

    @override_settings(LOGOUT_ALL_SESSIONS=True)
    def test_does_not_remove_other_users_sessions(self, user: User, other_user: User) -> None:
        create_session_for_user(user)
        other_session = create_session_for_user(other_user)
        request = make_request(user)

        remove_all_sessions(sender=None, user=user, request=request)

        assert Session.objects.filter(session_key=other_session.session_key).exists()

    @override_settings(LOGOUT_ALL_SESSIONS=True)
    def test_actor_is_the_logged_out_user(self, user: User) -> None:
        request = make_request(user)

        remove_all_sessions(sender=None, user=user, request=request)

        entry = latest_logout_log(user)
        assert entry is not None
        assert entry.actor_id == user.pk

    @override_settings(LOGOUT_ALL_SESSIONS=False)
    def test_skips_when_logout_all_sessions_disabled(self, user: User) -> None:
        session = create_session_for_user(user)
        request = make_request(user)

        remove_all_sessions(sender=None, user=user, request=request)

        assert Session.objects.filter(session_key=session.session_key).exists()


# ---------------------------------------------------------------------------
# log_self_logout
# ---------------------------------------------------------------------------


class TestLogSelfLogout:
    def test_logs_self_reason(self, user: User) -> None:
        request = make_request(user)

        log_self_logout(sender=None, user=user, request=request)

        entry = latest_logout_log(user)
        assert entry is not None
        assert entry.changes["logout_reason"] == ["logout", LogoutReason.SELF]

    def test_does_nothing_when_user_is_none(self) -> None:
        log_self_logout(sender=None, user=None, request=None)
