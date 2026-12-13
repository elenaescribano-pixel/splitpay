"""The API of the dashboard: GET /api/dashboard."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from splitpay.dashboard import storage
from splitpay.dashboard.schemas import DashboardOut
from splitpay.db import get_session

router = APIRouter(tags=["dashboard"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_today() -> datetime.date:
    """Today's date. The tests replace it, to pretend that today is another day."""
    return datetime.date.today()


TodayDep = Annotated[datetime.date, Depends(get_today)]


@router.get("/api/dashboard")
def get_dashboard(session: SessionDep, today: TodayDep) -> DashboardOut:
    """The summary of the flat this month, combining all the modules."""
    return storage.build_dashboard(session, today)
