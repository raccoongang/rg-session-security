"""URL routing for rg-session-security.

Include in your project's ``urls.py``::

    from django.urls import include, path

    urlpatterns = [
        ...
        path("session-security/", include("rg_session_security.urls")),
    ]
"""
from __future__ import annotations

from django.urls import path

from .views import PingView

app_name = "rg_session_security"

urlpatterns = [
    path("ping/", PingView.as_view(), name="ping"),
]
