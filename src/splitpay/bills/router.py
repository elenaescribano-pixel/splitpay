"""FastAPI routes for household bills."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.bills import storage
from splitpay.bills.schemas import BillOut, NewBill, ShareOut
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


@router.get("/api/bills/{bill_id}")
def get_bill(bill_id: int, session: SessionDep) -> BillOut:
    """Return one household bill."""
    bill = storage.get_bill(session, bill_id)

    if bill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"there is no bill {bill_id}",
        )

    return bill


@router.put("/api/bills/{bill_id}")
def change_bill(bill_id: int, new: NewBill, session: SessionDep) -> BillOut:
    """Update an existing household bill."""
    try:
        bill = storage.update_bill(session, bill_id, new)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from None

    if bill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"there is no bill {bill_id}",
        )

    return bill


@router.delete(
    "/api/bills/{bill_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_bill(bill_id: int, session: SessionDep) -> None:
    """Delete an existing household bill."""
    if not storage.delete_bill(session, bill_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"there is no bill {bill_id}",
        )


@router.get("/api/bills/{bill_id}/shares")
def get_bill_shares(bill_id: int, session: SessionDep) -> list[ShareOut]:
    """Return each member's prorated share of one household bill."""
    bill = storage.get_bill(session, bill_id)

    if bill is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"there is no bill {bill_id}",
        )

    shares = storage.bill_shares(session, bill)

    return [
        ShareOut(member_id=member_id, amount=amount)
        for member_id, amount in shares.items()
    ]
