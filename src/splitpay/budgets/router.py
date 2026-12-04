"""The API of the budgets module: its endpoints under /api/budgets.

Like api.py in the lab, but the endpoints belong to a router instead of the app:
main.py adds this router to the app with app.include_router(router).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from splitpay.budgets import storage
from splitpay.budgets.schemas import BudgetOut, NewBudget
from splitpay.db import get_session

router = APIRouter(tags=["budgets"])

SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/api/budgets")
def list_budgets(session: SessionDep) -> list[BudgetOut]:
    return storage.load_budgets(session)


@router.post("/api/budgets", status_code=status.HTTP_201_CREATED)
def create_budget(new: NewBudget, session: SessionDep) -> BudgetOut:
    try:
        budget = storage.add_budget(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return budget
