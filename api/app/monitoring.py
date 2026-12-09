"""Error reporting to GlitchTip (Sentry-compatible), off without a DSN.

People's data (spec §7) never goes out: no user info, cookies, request or
response bodies, query strings, SQL parameters or stack frame variables. Only
the exception, its stack trace and the request's method, path and user agent.
"""

import sentry_sdk

from app.config import config


def init_monitoring() -> None:
    if not config.sentry_dsn:
        return
    sentry_sdk.init(
        dsn=config.sentry_dsn,
        environment=config.sentry_environment,
        release=config.release,
        traces_sample_rate=0,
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
