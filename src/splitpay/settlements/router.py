"""The API of the settlements module: its endpoints under /api/settlements."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.settlements import storage
from splitpay.settlements.models import Settlement
from splitpay.settlements.schemas import (
    MemberBalance,
    NewSettlement,
    OverdueSettlement,
    PlanRequest,
    SettlementOut,
    Transfer,
)

router = APIRouter(tags=["settlements"])

SessionDep = Annotated[Session, Depends(get_session)]


def find_settlement(session: Session, settlement_id: int) -> Settlement:
    """The settlement with this id, or error 404 if there isn't one."""
    settlement = storage.get_settlement(session, settlement_id)
    if settlement is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no settlement {settlement_id}"
        )
    return settlement


@router.get("/api/settlements")
def list_settlements(session: SessionDep) -> list[SettlementOut]:
    return storage.load_settlements(session)


@router.post("/api/settlements", status_code=status.HTTP_201_CREATED)
def create_settlement(new: NewSettlement, session: SessionDep) -> SettlementOut:
    try:
        return storage.add_settlement(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


# These routes go before /api/settlements/{settlement_id}, so that "balances",
# "plan" and "overdue" aren't read as an id.
@router.get("/api/settlements/balances")
def balances(session: SessionDep) -> list[MemberBalance]:
    return storage.member_balances(session)


@router.get("/api/settlements/plan")
def plan(session: SessionDep) -> list[Transfer]:
    return storage.payment_plan(session)


@router.post("/api/settlements/plan", status_code=status.HTTP_201_CREATED)
def save_plan(request: PlanRequest, session: SessionDep) -> list[SettlementOut]:
    return storage.save_plan(session, request.due_date)


@router.get("/api/settlements/overdue")
def overdue(
    session: SessionDep,
    today: Annotated[
        datetime.date | None,
        Query(description="The day to compare with. Empty: today."),
    ] = None,
) -> list[OverdueSettlement]:
    return storage.overdue_settlements(session, today or datetime.date.today())


@router.get("/api/settlements/{settlement_id}")
def read_settlement(settlement_id: int, session: SessionDep) -> SettlementOut:
    return find_settlement(session, settlement_id)


@router.put("/api/settlements/{settlement_id}")
def change_settlement(
    settlement_id: int, new: NewSettlement, session: SessionDep
) -> SettlementOut:
    settlement = find_settlement(session, settlement_id)
    try:
        return storage.update_settlement(session, settlement, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None


@router.delete(
    "/api/settlements/{settlement_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_settlement(settlement_id: int, session: SessionDep) -> None:
    storage.delete_settlement(session, find_settlement(session, settlement_id))
