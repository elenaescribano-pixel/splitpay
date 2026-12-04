"""The API of the settlements module: its endpoints under /api/settlements."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.settlements import storage
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import NewSettlement, PaymentDate, SettlementOut

router = APIRouter(tags=["settlements"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_today() -> datetime.date:
    """Today's date. The tests replace it, to pretend that today is another day."""
    return datetime.date.today()


TodayDep = Annotated[datetime.date, Depends(get_today)]


def find_settlement(session: Session, settlement_id: int) -> Settlement:
    """The settlement with this id, or error 404 if there isn't one."""
    settlement = storage.get_settlement(session, settlement_id)
    if settlement is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no settlement {settlement_id}"
        )
    return settlement


@router.get("/api/settlements")
def list_settlements(session: SessionDep, today: TodayDep) -> list[SettlementOut]:
    return [storage.to_out(s, today) for s in storage.load_settlements(session)]


@router.post("/api/settlements", status_code=status.HTTP_201_CREATED)
def create_settlement(
    new: NewSettlement, session: SessionDep, today: TodayDep
) -> SettlementOut:
    try:
        settlement = storage.add_settlement(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return storage.to_out(settlement, today)


# This route goes before /api/settlements/{settlement_id}, so that "overdue"
# isn't read as an id.
@router.get("/api/settlements/overdue")
def list_overdue(session: SessionDep, today: TodayDep) -> list[SettlementOut]:
    return storage.overdue_settlements(session, today)


@router.get("/api/settlements/{settlement_id}")
def read_settlement(
    settlement_id: int, session: SessionDep, today: TodayDep
) -> SettlementOut:
    return storage.to_out(find_settlement(session, settlement_id), today)


@router.post("/api/settlements/{settlement_id}/sent")
def mark_sent(
    settlement_id: int, payment: PaymentDate, session: SessionDep, today: TodayDep
) -> SettlementOut:
    settlement = find_settlement(session, settlement_id)
    try:
        settlement = storage.mark_sent(session, settlement, payment.date, today)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return storage.to_out(settlement, today)


@router.post("/api/settlements/{settlement_id}/received")
def mark_received(
    settlement_id: int, payment: PaymentDate, session: SessionDep, today: TodayDep
) -> SettlementOut:
    settlement = find_settlement(session, settlement_id)
    try:
        settlement = storage.mark_received(session, settlement, payment.date, today)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return storage.to_out(settlement, today)


@router.delete(
    "/api/settlements/{settlement_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_settlement(settlement_id: int, session: SessionDep) -> None:
    settlement = find_settlement(session, settlement_id)
    try:
        storage.delete_settlement(session, settlement)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
