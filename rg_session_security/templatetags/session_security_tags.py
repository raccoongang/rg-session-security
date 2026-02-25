"""Template tags and filters for rg-session-security."""

from __future__ import annotations

from typing import Any

from django.template import Library

from rg_session_security.conf import get_setting

register = Library()


@register.filter
def warn_after(request: Any) -> int:
    """Return SESSION_SECURITY_WARN_AFTER for use in JS initialisation."""
    return int(get_setting("WARN_AFTER"))


@register.filter
def expire_after(request: Any) -> int:
    """Return SESSION_SECURITY_EXPIRE_AFTER for use in JS initialisation."""
    return int(get_setting("EXPIRE_AFTER"))


@register.filter
def session_security_active(request: Any) -> bool:
    """Return True if session security is active for the current user.

    Use this to conditionally include the session security dialog and script::

        {% if request|session_security_active %}
            {% include "rg_session_security/all.html" %}
        {% endif %}
    """
    if not get_setting("ENABLED"):
        return False
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return False
    if get_setting("STAFF_ONLY") and not user.is_staff:
        return False
    return True
