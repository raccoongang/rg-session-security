from __future__ import annotations

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class RgSessionSecurityConfig(AppConfig):
    name = "rg_session_security"
    verbose_name = _("Session Security")
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from django.contrib.auth.signals import user_logged_in, user_logged_out

        from . import checks  # noqa: F401 — registers system checks
        from .signals import (
            log_inactivity_logout,
            log_self_logout,
            remove_all_sessions,
            remove_other_sessions,
            self_logout,
            session_expired,
        )

        user_logged_in.connect(remove_other_sessions)
        user_logged_out.connect(remove_all_sessions)
        session_expired.connect(log_inactivity_logout)
        self_logout.connect(log_self_logout)
