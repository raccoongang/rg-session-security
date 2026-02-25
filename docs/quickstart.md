# Quick Start

## Installation

```bash
uv add rg_session_security
# With audit logging support:
uv add "rg_session_security[auditlog]"
```

## Minimal configuration

### `settings.py`

```python
INSTALLED_APPS = [
    ...
    "django.contrib.sessions",
    "rg_session_security",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "rg_session_security.middleware.SessionSecurityMiddleware",
    ...
]

# Required for single-session enforcement
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# Optional: adjust timings (defaults match the spec — 55/60 minutes)
SESSION_SECURITY_WARN_AFTER = 3300   # 55 minutes
SESSION_SECURITY_EXPIRE_AFTER = 3600  # 60 minutes
```

### `urls.py`

```python
from django.urls import include, path

urlpatterns = [
    ...
    path("session-security/", include("rg_session_security.urls")),
]
```

### Base template

```html
{% load session_security_tags %}
...
{% include "rg_session_security/all.html" %}
</body>
```

### Run migrations

```bash
python manage.py migrate rg_session_security
```

## Disabling features

```python
# Disable inactivity timeout entirely (single-session enforcement still works)
SESSION_SECURITY_ENABLED = False

# Allow multiple concurrent sessions
SINGLE_USER_SESSION = False

# Keep only the current session on logout (don't delete all)
LOGOUT_ALL_SESSIONS = False

# Apply to all users, not just staff
SESSION_SECURITY_STAFF_ONLY = False
```

## Conditional single-session enforcement

`SINGLE_USER_SESSION` accepts a dotted import path to a callable that
receives the user object and returns a boolean:

```python
# myapp/session_policy.py
def should_enforce_single_session(user):
    return user.is_staff  # only enforce for staff

# settings.py
SINGLE_USER_SESSION = "myapp.session_policy.should_enforce_single_session"
```
