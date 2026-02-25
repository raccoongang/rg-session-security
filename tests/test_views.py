"""Tests for PingView."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.auth.models import User
from django.test import RequestFactory, override_settings

from rg_session_security.utils import set_last_activity
from rg_session_security.views import PingView

pytestmark = pytest.mark.django_db


@pytest.fixture()
def staff_user() -> User:
    return User.objects.create_user(username="staff", password="pw", is_staff=True)


def make_ping_request(session: dict, idle_for: int | None = None) -> object:
    factory = RequestFactory()
    params = {"idleFor": str(idle_for)} if idle_for is not None else {}
    request = factory.get("/session-security/ping/", params)
    request.session = session  # type: ignore[attr-defined]
    return request


class TestPingView:
    def test_returns_logout_when_no_session_key(self, staff_user: User) -> None:
        request = make_ping_request({})
        response = PingView.as_view()(request)  # type: ignore[call-arg]
        assert response.status_code == 200
        assert json.loads(response.content) == "logout"

    @override_settings(SESSION_SECURITY_EXPIRE_AFTER=3600)
    def test_returns_inactive_seconds(self, staff_user: User) -> None:
        session: dict = {}
        set_last_activity(session, datetime.now(tz=UTC) - timedelta(seconds=30))
        request = make_ping_request(session)
        response = PingView.as_view()(request)  # type: ignore[call-arg]
        assert response.status_code == 200
        inactive_for = json.loads(response.content)
        assert isinstance(inactive_for, int)
        assert 29 <= inactive_for <= 32  # allow 2 s tolerance

    def test_content_type_is_json(self, staff_user: User) -> None:
        session: dict = {}
        set_last_activity(session, datetime.now(tz=UTC))
        request = make_ping_request(session)
        response = PingView.as_view()(request)  # type: ignore[call-arg]
        assert "application/json" in response.get("Content-Type", "")
