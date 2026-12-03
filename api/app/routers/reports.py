"""Prestação de contas (spec §4)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path

from app.crud import unprocessable
from app.db import SessionDep
from app.models.expense import MonthlyReport
from app.queries import monthly_report, report_months

router = APIRouter(prefix="/api/reports", tags=["public"])


@router.get("", response_model=list[str])
def list_months(session: SessionDep):
    return report_months(session)


@router.get("/{month}", response_model=MonthlyReport)
def get_report(month: Annotated[str, Path(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")], session: SessionDep):
    try:
        start = date.fromisoformat(f"{month}-01")
    except ValueError as e:
        raise unprocessable("Informe um mês válido no formato AAAA-MM.") from e
    return monthly_report(session, start)
