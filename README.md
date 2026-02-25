# rg-session-security

Django session security package providing:

- **Inactivity timeout** — warns users after 55 minutes of inactivity; auto-logs out at 60 minutes.
- **Cross-tab coordination** — a JS ping-pong mechanism keeps all open tabs in sync; activity in any tab resets the timer.
- **Single-session enforcement** — on login, any existing sessions for the same user are invalidated.
- **Audit logging** — logout reasons (voluntary, archival on new login) are recorded via `django-auditlog` when available.

Staff-only by default (`SESSION_SECURITY_STAFF_ONLY = True`). All features are independently configurable.

## Requirements

- Python 3.12+
- Django 5.0 / 6.0+

## Installation

```bash
uv add rg_session_security
# or with audit logging support:
uv add "rg_session_security[auditlog]"
```

## Quick start

### 1. Add to `INSTALLED_APPS`

```python
INSTALLED_APPS = [
    ...
    "django.contrib.sessions",
    "rg_session_security",
]
```

### 2. Configure `MIDDLEWARE`

Place `SessionSecurityMiddleware` after `AuthenticationMiddleware`:

```python
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "rg_session_security.middleware.SessionSecurityMiddleware",
    ...
]
```

### 3. Configure session settings

```python
# Required for single-session enforcement
SESSION_ENGINE = "django.contrib.sessions.backends.db"
# Recommended: expire session when browser is closed
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
```

### 4. Include URLs

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    ...
    path("session-security/", include("rg_session_security.urls")),
]
```

### 5. Add the dialog to your base template

```html
{# base.html #}
{% load static session_security_tags %}
...
{% include "rg_session_security/all.html" %}
</body>
```

The `all.html` template includes the warning dialog, the JS file, and the
initialization script.  It is a no-op for non-staff users (controlled by
`SESSION_SECURITY_STAFF_ONLY`).

### 6. Run migrations

```bash
python manage.py migrate rg_session_security
```

## Configuration

All inactivity settings are prefixed with `SESSION_SECURITY_`:

| Setting | Default | Description |
|---|---|---|
| `SESSION_SECURITY_ENABLED` | `True` | Master switch — set `False` to disable inactivity timeout entirely. |
| `SESSION_SECURITY_WARN_AFTER` | `3300` | Seconds before the warning dialog appears (55 min). |
| `SESSION_SECURITY_EXPIRE_AFTER` | `3600` | Seconds before auto-logout (60 min). |
| `SESSION_SECURITY_STAFF_ONLY` | `True` | Only apply to users with `is_staff=True`. |
| `SESSION_SECURITY_PASSIVE_URLS` | `[]` | URL paths that do not reset the idle timer. |
| `SESSION_SECURITY_PASSIVE_URL_NAMES` | `[]` | Django URL names that do not reset the idle timer. |
| `SESSION_SECURITY_INSECURE` | `False` | Suppress the `SESSION_EXPIRE_AT_BROWSER_CLOSE` warning. |

Session enforcement settings (no prefix):

| Setting | Default | Description |
|---|---|---|
| `SINGLE_USER_SESSION` | `True` | Invalidate existing sessions on new login. Accepts `True`, `False`, or a dotted import path to a `(user) -> bool` callable. |
| `LOGOUT_ALL_SESSIONS` | `True` | Delete all user sessions on explicit logout. |

## How it works

### Inactivity timeout

1. `SessionSecurityMiddleware` stores the last activity timestamp in the
   session under `_session_security` on every non-passive request.
2. The JS client tracks DOM events (mouse, keyboard, scroll, touch).
3. Every `warnAfter` seconds of client-side inactivity, the client pings
   `/session-security/ping/?idleFor=<seconds>`.
4. The server compares its own idle time with the client's report and uses
   the **more recent** of the two — preventing false logouts when the user
   is active in another tab.
5. At `warnAfter` seconds, the warning dialog appears with a countdown.
6. At `expireAfter` seconds, the page reloads (or redirects to `returnToUrl`).

### Single-session enforcement

On every login (`user_logged_in` signal), all previous sessions for that
user are deleted and a `UserSession` linking the new session to the user
is created. The audit log records the reason (`ARCHIVAL`).
