"""The API of the budgets module: its endpoints under /api/budgets.

Like api.py in the lab, but the endpoints belong to a router instead of the app:
main.py adds this router to the app with app.include_router(router).
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from splitpay.budgets import storage
from splitpay.budgets.schemas import BudgetOut, BudgetProgressOut, NewBudget
from splitpay.db import get_session

router = APIRouter(tags=["budgets"])

SessionDep = Annotated[Session, Depends(get_session)]


def get_today() -> datetime.date:
    """Today's date. The tests replace it, to pretend that today is another day."""
    return datetime.date.today()


TodayDep = Annotated[datetime.date, Depends(get_today)]


@router.get("/api/budgets")
def list_budgets(session: SessionDep) -> list[BudgetOut]:
    return storage.load_budgets(session)


# GET /api/budgets/progress?month=2026-12 -> how every budget of that month is
# going today. Without month, the current month. It must come before
# /api/budgets/{budget_id}: otherwise "progress" would be read as an id.
@router.get("/api/budgets/progress")
def budgets_progress(
    session: SessionDep,
    today: TodayDep,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] = None,
) -> list[BudgetProgressOut]:
    return storage.progress_of_month(session, month or today.strftime("%Y-%m"), today)


@router.post("/api/budgets", status_code=status.HTTP_201_CREATED)
def create_budget(new: NewBudget, session: SessionDep) -> BudgetOut:
    try:
        budget = storage.add_budget(session, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return budget


# GET /api/budgets/3 -> the budget with id 3 (404 if there is none).
@router.get("/api/budgets/{budget_id}")
def get_budget(budget_id: int, session: SessionDep) -> BudgetOut:
    budget = storage.get_budget(session, budget_id)
    if budget is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no budget {budget_id}"
        )
    return budget


# PUT /api/budgets/3 -> changes the budget with id 3.
# It receives the whole budget (the same as POST), not only what changes.
@router.put("/api/budgets/{budget_id}")
def change_budget(budget_id: int, new: NewBudget, session: SessionDep) -> BudgetOut:
    try:
        budget = storage.update_budget(session, budget_id, new)
    except ValueError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if budget is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no budget {budget_id}"
        )
    return budget


# DELETE /api/budgets/3 -> deletes the budget with id 3 (204, or 404 if there is none).
@router.delete("/api/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: int, session: SessionDep) -> None:
    if not storage.delete_budget(session, budget_id):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no budget {budget_id}"
        )
