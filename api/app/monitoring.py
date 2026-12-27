"""Error reporting to GlitchTip (Sentry-compatible), off without a DSN.

People's data (spec §7) never goes out: no user info, cookies, request or
response bodies, query strings, SQL parameters or stack frame variables. Only
the exception, its stack trace and the request's method, path and user agent.

The app's own warnings and errors (`logging`) also go out, to GlitchTip's Logs;
an error also opens an issue. Info logs stay local: uvicorn's request log is off,
and nothing at that level is worth keeping.
"""

import logging

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

from app.config import config


def _redact_invite(event, hint):
    request = event.get("request", {})
    url = request.get("url", "")
    if "/api/auth/invites/" in url:
        request["url"] = url.split("/api/auth/invites/")[0] + "/api/auth/invites/redacted"
    return event


def init_monitoring() -> None:
    if not config.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=config.sentry_dsn,
        before_send=_redact_invite,
        environment=config.sentry_environment,
        release=config.release,
        traces_sample_rate=0,
        integrations=[LoggingIntegration(level=logging.WARNING, event_level=logging.ERROR)],
        max_request_body_size="never",
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "allowlist", "terms": ["user-agent"]}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "stack_frame_variables": False,
        },
    )
