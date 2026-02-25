"""Models for rg-session-security."""
from __future__ import annotations

from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserSession(models.Model):
    """Links Django sessions to users for efficient per-user session lookup.

    Required when SINGLE_USER_SESSION is enabled (the default). Requires:

    - ``SESSION_ENGINE = 'django.contrib.sessions.backends.db'``
    - ``'django.contrib.sessions'`` in ``INSTALLED_APPS``

    Created automatically on every login via the ``user_logged_in`` signal.
    Cascades on session or user deletion so no manual cleanup is needed.
    """

    session = models.OneToOneField(
        Session,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="usersessions",
        related_query_name="usersession",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
        verbose_name=_("user"),
    )

    class Meta:
        verbose_name = _("user session")
        verbose_name_plural = _("user sessions")

    def __str__(self) -> str:
        return f"{self.user} - {self.session.session_key}"
