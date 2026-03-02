"""
Configuration helpers for rg-session-security.

All settings are namespaced under ``SESSION_SECURITY_`` in Django settings.

SESSION_SECURITY_ENABLED
    Master switch. Set to False to disable the inactivity timeout middleware entirely.
    Default: True.

SESSION_SECURITY_WARN_AFTER
    Seconds of inactivity before showing the warning dialog.
    Default: 3300 (55 minutes).

SESSION_SECURITY_EXPIRE_AFTER
    Seconds of inactivity before logging the user out.
    Default: 3600 (60 minutes).

SESSION_SECURITY_PASSIVE_URLS
    List of URL paths that should not reset the inactivity timer.
    Default: [].

SESSION_SECURITY_PASSIVE_URL_NAMES
    List of Django URL names that should not reset the inactivity timer.
    Default: [].

SESSION_SECURITY_STAFF_ONLY
    When True, only staff users (is_staff=True) are subject to inactivity timeout.
    Default: True.

SESSION_SECURITY_INSECURE
    Set to True to suppress the warning about SESSION_EXPIRE_AT_BROWSER_CLOSE.
    Default: False.

SINGLE_USER_SESSION (no prefix)
    Enforce a single active session per user. Accepts True, False, or a dotted
    import path to a callable ``(user) -> bool``. Default: True.

LOGOUT_ALL_SESSIONS (no prefix)
    When True, all sessions for the user are deleted on explicit logout.
    Default: True.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings

DEFAULTS: dict[str, Any] = {
    "ENABLED": True,
    "WARN_AFTER": 3300,  # 55 minutes
    "EXPIRE_AFTER": 3600,  # 60 minutes
    "PASSIVE_URLS": [],
    "PASSIVE_URL_NAMES": [],
    "STAFF_ONLY": True,
    "INSECURE": False,
    "SINGLE_USER_SESSION": True,
    "LOGOUT_ALL_SESSIONS": True,
}


def get_setting(name: str) -> Any:
    """Return a session security setting, falling back to the default value.

    Reads from Django settings each time to support override_settings in tests.
    """
    setting_name = f"SESSION_SECURITY_{name}"
    return getattr(settings, setting_name, DEFAULTS[name])
