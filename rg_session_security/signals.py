"""Signal handlers for session enforcement and logout logging."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.contrib.sessions.models import Session
from django.dispatch import Signal
from django.utils.module_loading import import_string

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.http import HttpRequest

from .models import UserSession

logger = logging.getLogger(__name__)

session_expired = Signal()
self_logout = Signal()


class LogoutReason:
    SELF = "SELF"
    ARCHIVAL = "ARCHIVAL"
    INACTIVITY = "INACTIVITY"


def _log_logout(user: AbstractBaseUser, action: str, reason: str) -> None:
    """Record the logout reason.

    Uses django-auditlog when available.  Falls back to the standard logger
    so the package works without django-auditlog installed.
    """
    try:
        from auditlog.models import LogEntry  # type: ignore[import-untyped]

        LogEntry.objects.log_create(
            user,
            action=LogEntry.Action.UPDATE,
            changes={"logout_reason": [action, reason]},
            force_log=True,
            actor=user,
        )
    except ImportError:
        logger.info("User %s: action=%s reason=%s", user, action, reason)


def remove_other_sessions(sender: Any, user: AbstractBaseUser, request: HttpRequest, **kwargs: Any) -> None:
    """Signal handler for ``user_logged_in``.

    Creates a ``UserSession`` linking the user to the new session. When
    ``SINGLE_USER_SESSION`` is enabled (the default), deletes all previous
    sessions for that user and writes an ``ARCHIVAL`` logout reason to the log.

    ``SINGLE_USER_SESSION`` accepts:

    - ``True`` (default) — always enforce single session
    - ``False`` — disable enforcement entirely
    - A dotted import path string to a callable ``(user) -> bool``
    """

    session_setting: bool | str = getattr(settings, "SINGLE_USER_SESSION", True)
    session_validate_function = None

    if isinstance(session_setting, str):
        session_validate_function = import_string(session_setting)

    should_enforce = (
        session_validate_function is not None and session_validate_function(user)
    ) or session_setting is True

    if should_enforce:
        Session.objects.filter(usersession__user=user).exclude(session_key=request.session.session_key).delete()
        _log_logout(user, "new login", LogoutReason.ARCHIVAL)

    UserSession.objects.get_or_create(
        session_id=request.session.session_key,
        defaults={"user": user},
    )


def remove_all_sessions(sender: Any, user: AbstractBaseUser | None, request: HttpRequest | None, **kwargs: Any) -> None:
    """Signal handler for ``user_logged_out``.

    Removes all sessions associated with the user from the database when
    ``LOGOUT_ALL_SESSIONS`` is True (the default).
    """
    if not getattr(settings, "LOGOUT_ALL_SESSIONS", True):
        return

    if user is not None:
        Session.objects.filter(usersession__user=user).delete()


def log_inactivity_logout(
    sender: Any,
    user: AbstractBaseUser | None,
    request: HttpRequest | None,
    **kwargs: Any,
) -> None:
    """Write an ``INACTIVITY`` logout reason without removing sessions.

    Connected to ``session_expired`` in apps.py. Fires before
    ``django.contrib.auth.logout`` so the user object is still available.
    """
    if user is not None and user.is_authenticated:
        _log_logout(user, "inactivity", LogoutReason.INACTIVITY)


def log_self_logout(
    sender: Any,
    user: AbstractBaseUser | None,
    request: HttpRequest | None,
    **kwargs: Any,
) -> None:
    """Write a ``SELF`` logout reason without removing sessions.

    Connected to ``self_logout`` in apps.py. Fires before
    ``django.contrib.auth.logout`` so the user object is still available.
    """
    if user is not None and user.is_authenticated:
        _log_logout(user, "logout", LogoutReason.SELF)
