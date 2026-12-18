"""The monthly report as an A4 PDF, for admins to share with the group (spec §4)."""

from fastapi.responses import Response

from app.config import config
from app.db import SessionDep
from app.queries import monthly_report
from app.report_pdf import build
from app.routers.admin import admin_router
from app.routers.reports import Month, month_start
from app.timeutil import local_day, utcnow

router = admin_router("/reports")


@router.get("/{month}/pdf", response_class=Response)
def get_report_pdf(month: Month, session: SessionDep):
    """The same report as the public page, every expense listed."""
    report = monthly_report(session, month_start(month))
    site = config.public_base_url.rstrip("/").split("://", 1)[-1]
    pdf = build(report, site, local_day(utcnow()))
    return Response(
        pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="prestacao-de-contas-{month}.pdf"',
            "Cache-Control": "no-store",
        },
    )
