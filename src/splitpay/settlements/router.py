"""The API of the settlements module: its endpoints under /api/settlements."""

import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.settlements import storage
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import (
    BalanceOut,
    NewSettlement,
    NewTransfers,
    PaymentDate,
    SettlementOut,
)

router = APIRouter(tags=["settlements"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_today() -> datetime.date:
    """Today's date. The tests replace it, to pretend that today is another day."""
    return datetime.date.today()


TodayDep = Annotated[datetime.date, Depends(get_today)]

# The web page of the module: page.html, in the same folder as this file.
PAGE = Path(__file__).parent / "page.html"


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


@router.get("/api/settlements/balances")
def list_balances(session: SessionDep) -> list[BalanceOut]:
    """What each member is owed (+) or owes (-), with the settlements received."""
    return [
        BalanceOut(member_id=member_id, balance=balance)
        for member_id, balance in storage.balances(session).items()
    ]


@router.post("/api/settlements/transfers", status_code=status.HTTP_201_CREATED)
def create_transfers(
    new: NewTransfers, session: SessionDep, today: TodayDep
) -> list[SettlementOut]:
    """Creates the minimum transfers as pending settlements, with this due date."""
    try:
        created = storage.create_transfers(session, new.due_date, today)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return [storage.to_out(settlement, today) for settlement in created]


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


@router.put("/api/settlements/{settlement_id}")
def change_settlement(
    settlement_id: int, new: NewSettlement, session: SessionDep, today: TodayDep
) -> SettlementOut:
    settlement = find_settlement(session, settlement_id)
    try:
        settlement = storage.update_settlement(session, settlement, new)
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


# GET /settlements -> the web page of the module (not part of the API).
# include_in_schema=False keeps it out of the /docs page.
@router.get("/settlements", response_class=HTMLResponse, include_in_schema=False)
def settlements_page() -> str:
    return PAGE.read_text(encoding="utf-8")
