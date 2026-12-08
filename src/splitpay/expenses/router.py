"""The API of the expenses module: its endpoints under /api/expenses, and its page.

Like api.py in the lab, but the endpoints belong to a router instead of the app:
main.py adds this router to the app with app.include_router(router).
"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from splitpay.db import get_session
from splitpay.expenses import storage
from splitpay.expenses.schemas import ExpenseOut, NewExpense, ShareOut

# The router groups the endpoints of this module. tags=["expenses"] puts them
# together under "expenses" in the /docs page.
router = APIRouter(tags=["expenses"])

# Every endpoint that receives "session: SessionDep" gets a database session:
# FastAPI calls get_session() for each request and closes it at the end.
SessionDep = Annotated[Session, Depends(get_session)]

# The web page of the module: page.html, in the same folder as this file.
# Path(__file__).parent is the folder of router.py (src/splitpay/expenses).
PAGE = Path(__file__).parent / "page.html"


# GET /api/expenses -> the list of all the expenses.
@router.get("/api/expenses")
def list_expenses(session: SessionDep) -> list[ExpenseOut]:
    return storage.load_expenses(session)


# POST /api/expenses -> creates an expense. If it works, the answer is 201 Created.
@router.post("/api/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(new: NewExpense, session: SessionDep) -> ExpenseOut:
    try:
        expense = storage.add_expense(session, new)
    except ValueError as error:
        # A rule failed (for example a negative amount): error 400 with the message.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    return expense


# GET /api/expenses/3 -> the expense with id 3.
# {expense_id} is the part of the address that changes: FastAPI reads it and
# gives it to the function as expense_id (a whole number).
@router.get("/api/expenses/{expense_id}")
def get_expense(expense_id: int, session: SessionDep) -> ExpenseOut:
    expense = storage.get_expense(session, expense_id)
    if expense is None:
        # There is no expense with that id: error 404 Not Found.
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no expense {expense_id}"
        )
    return expense


# PUT /api/expenses/3 -> changes the expense with id 3.
# It receives the whole expense (NewExpense, the same as POST), not only what changes.
@router.put("/api/expenses/{expense_id}")
def change_expense(expense_id: int, new: NewExpense, session: SessionDep) -> ExpenseOut:
    try:
        expense = storage.update_expense(session, expense_id, new)
    except ValueError as error:
        # The new data breaks a rule: error 400, and nothing is changed.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    if expense is None:
        # storage gives None when there is no expense with that id: error 404.
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no expense {expense_id}"
        )
    return expense


# DELETE /api/expenses/3 -> deletes the expense with id 3.
# If it works, the answer is 204 No Content: "done, nothing to send back".
@router.delete("/api/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: int, session: SessionDep) -> None:
    # storage gives False when there is no expense with that id: error 404.
    if not storage.delete_expense(session, expense_id):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no expense {expense_id}"
        )


# GET /api/expenses/3/shares -> how much of expense 3 each member has to pay.
@router.get("/api/expenses/{expense_id}/shares")
def get_expense_shares(expense_id: int, session: SessionDep) -> list[ShareOut]:
    expense = storage.get_expense(session, expense_id)
    if expense is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no expense {expense_id}"
        )
    # storage gives a dictionary {member id: euros}, for example {1: 3.34, 2: 3.33}.
    # .items() gives each pair, and we turn each one into a ShareOut.
    shares = storage.expense_shares(session, expense)
    return [
        ShareOut(member_id=member_id, amount=amount)
        for member_id, amount in shares.items()
    ]


# GET /expenses -> the web page of the module (not part of the API).
# response_class=HTMLResponse tells the browser it is a page, not JSON, and
# include_in_schema=False keeps it out of the /docs page.
@router.get("/expenses", response_class=HTMLResponse, include_in_schema=False)
def expenses_page() -> str:
    # read_text opens page.html and gives all its text.
    return PAGE.read_text(encoding="utf-8")
