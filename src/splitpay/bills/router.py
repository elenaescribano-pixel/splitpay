"""FastAPI routes for household bills."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.bills import storage
from splitpay.bills.schemas import BillOut, NewBill
from splitpay.db import get_session

router = APIRouter(tags=["bills"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/api/bills")
def list_bills(session: SessionDep) -> list[BillOut]:
    """Return all saved household bills."""
    return storage.load_bills(session)


@router.post("/api/bills", status_code=status.HTTP_201_CREATED)
def create_bill(new: NewBill, session: SessionDep) -> BillOut:
    """Create and save a new household bill."""
    try:
        bill = storage.add_bill(session, new)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from None

    return bill
