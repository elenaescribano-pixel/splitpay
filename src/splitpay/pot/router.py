"""The API of the pot module: its endpoints under /api/pot, and its page."""

import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.pot import storage
from splitpay.pot.schemas import NewPotMovement, PotBalanceOut, PotMovementOut

router = APIRouter(tags=["pot"])

SessionDep = Annotated[Session, Depends(get_session)]

# The web page of the module: page.html, in the same folder as this file.
# Path(__file__).parent is the folder of router.py (src/splitpay/pot).
PAGE = Path(__file__).parent / "page.html"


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


# GET /api/pot/3 -> the movement with id 3 (404 if there is none).
@router.get("/api/pot/{movement_id}")
def get_movement(movement_id: int, session: SessionDep) -> PotMovementOut:
    movement = storage.get_movement(session, movement_id)
    if movement is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no pot movement {movement_id}"
        )
    return movement


# PUT /api/pot/3 -> changes the movement with id 3.
# It receives the whole movement (the same as POST), not only what changes.
@router.put("/api/pot/{movement_id}")
def change_movement(
    movement_id: int, new: NewPotMovement, session: SessionDep
) -> PotMovementOut:
    try:
        movement = storage.update_movement(session, movement_id, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if movement is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no pot movement {movement_id}"
        )
    return movement


# DELETE /api/pot/3 -> deletes the movement with id 3 (204, or 404 if there is none).
@router.delete("/api/pot/{movement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_movement(movement_id: int, session: SessionDep) -> None:
    try:
        deleted = storage.delete_movement(session, movement_id)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if not deleted:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no pot movement {movement_id}"
        )


# GET /pot -> the web page of the module (not part of the API).
# response_class=HTMLResponse tells the browser it is a page, not JSON, and
# include_in_schema=False keeps it out of the /docs page.
@router.get("/pot", response_class=HTMLResponse, include_in_schema=False)
def pot_page() -> str:
    # read_text opens page.html and gives all its text.
    return PAGE.read_text(encoding="utf-8")
