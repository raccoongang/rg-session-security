"""Django system checks for rg-session-security configuration."""
from __future__ import annotations

from django.conf import settings
from django.core.checks import Error, Warning, register


@register()
def check_session_security(app_configs: object, **kwargs: object) -> list[Error | Warning]:
    """Validate session security configuration at startup."""
    from .conf import get_setting

    errors: list[Error | Warning] = []

    if not get_setting("ENABLED"):
        return errors

    # Warn if SESSION_EXPIRE_AT_BROWSER_CLOSE is not set (security best practice)
    if not get_setting("INSECURE") and not getattr(settings, "SESSION_EXPIRE_AT_BROWSER_CLOSE", False):
        errors.append(
            Warning(
                "SESSION_EXPIRE_AT_BROWSER_CLOSE is not set to True. "
                "Without it, sessions persist after the browser is closed, weakening inactivity protection. "
                "Set SESSION_SECURITY_INSECURE=True to suppress this warning.",
                id="rg_session_security.W001",
            )
        )

    single_session = getattr(settings, "SINGLE_USER_SESSION", True)
    if single_session is not False:
        engine = getattr(settings, "SESSION_ENGINE", "django.contrib.sessions.backends.db")
        if engine != "django.contrib.sessions.backends.db":
            errors.append(
                Error(
                    "SINGLE_USER_SESSION requires SESSION_ENGINE = 'django.contrib.sessions.backends.db'.",
                    hint=(
                        "Set SESSION_ENGINE = 'django.contrib.sessions.backends.db'"
                        " or set SINGLE_USER_SESSION = False."
                    ),
                    id="rg_session_security.E001",
                )
            )

        if "django.contrib.sessions" not in settings.INSTALLED_APPS:
            errors.append(
                Error(
                    "SINGLE_USER_SESSION requires 'django.contrib.sessions' in INSTALLED_APPS.",
                    hint="Add 'django.contrib.sessions' to INSTALLED_APPS or set SINGLE_USER_SESSION = False.",
                    id="rg_session_security.E002",
                )
            )

    return errors
