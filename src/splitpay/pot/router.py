"""The API of the pot module: its endpoints under /api/pot."""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.pot import storage
from splitpay.pot.schemas import NewPotMovement, PotBalanceOut, PotMovementOut

router = APIRouter(tags=["pot"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_today() -> datetime.date:
    """Today's date. The tests replace it, to pretend that today is another day."""
    return datetime.date.today()


TodayDep = Annotated[datetime.date, Depends(get_today)]


@router.get("/api/pot/balance")
def get_balance(session: SessionDep, today: TodayDep) -> PotBalanceOut:
    return storage.pot_balance(session, today)


@router.get("/api/pot")
def list_movements(session: SessionDep) -> list[PotMovementOut]:
    return storage.load_movements(session)


@router.post("/api/pot", status_code=status.HTTP_201_CREATED)
def create_movement(new: NewPotMovement, session: SessionDep) -> PotMovementOut:
    try:
        movement = storage.add_movement(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return movement
