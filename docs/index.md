# rg-session-security

Django session security package providing inactivity timeout with JS ping-pong and single-session enforcement.

## Features

- **Inactivity timeout** — warns after 55 minutes, auto-logs out after 60 minutes.
- **Cross-tab coordination** — activity in any tab resets the timer across all tabs.
- **Single-session enforcement** — new login invalidates all existing sessions.
- **Audit logging** — integrates with `django-auditlog` when available.
- **Staff-only by default** — non-staff users are unaffected.
- **Fully configurable** — all timings and features controlled via Django settings.

## Requirements

- Python 3.12+
- Django 5.0 / 6.0+

See the [Quick Start](quickstart.md) guide to get started.
