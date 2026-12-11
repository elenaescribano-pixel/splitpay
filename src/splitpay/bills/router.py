"""FastAPI routes for household bills."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from splitpay.bills import storage
from splitpay.bills.schemas import BillOut, NewBill
from splitpay.db import get_session

router = APIRouter(tags=["bills"])

SessionDep = Annotated[Session, Depends(get_session)]
# The Bills HTML page lives in the same folder as this router.
PAGE = Path(__file__).parent / "page.html"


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


@router.get("/bills", response_class=HTMLResponse, include_in_schema=False)
def bills_page() -> str:
    """Serve the Bills frontend page."""
    return PAGE.read_text(encoding="utf-8")
