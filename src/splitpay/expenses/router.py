"""The API of the expenses module: its endpoints under /api/expenses.

Like api.py in the lab, but the endpoints belong to a router instead of the app:
main.py adds this router to the app with app.include_router(router).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.expenses import storage
from splitpay.expenses.schemas import ExpenseOut, NewExpense

router = APIRouter(tags=["expenses"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/api/expenses")
def list_expenses(session: SessionDep) -> list[ExpenseOut]:
    return storage.load_expenses(session)


@router.post("/api/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(new: NewExpense, session: SessionDep) -> ExpenseOut:
    try:
        expense = storage.add_expense(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return expense
