"""The expenses tables: every shared cost of the flat, and how it is split."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from splitpay.db import Base, Money


class Expense(Base):
    __tablename__ = "expenses"  # the name of the table in the database

    # A unique number for each expense. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # What was bought, for example "Groceries at Mercadona".
    description: Mapped[str] = mapped_column(String(200))

    # How much it cost. Money = Decimal in Python, cents in the database.
    amount: Mapped[Decimal] = mapped_column(Money)

    # The day it was paid.
    date: Mapped[datetime.date]

    # A group for the expense, for example "food" or "cleaning".
    category: Mapped[str] = mapped_column(String(50))

    # Who paid it: the id of a row in the members table.
    paid_by_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # How it is split: "equal" (between the members who lived in the flat that
    # day) or "percent" (with the percentages below).
    split: Mapped[str] = mapped_column(String(10), default="equal")

    # The percentages of a "percent" split, one row for each member. It is an
    # empty list for an "equal" split.
    # relationship() lets us use expense.percentages like a normal Python list:
    # SQLAlchemy reads and saves the rows of the expense_percentages table.
    # cascade="all, delete-orphan": when the expense is deleted, or a percentage
    # is taken out of the list, its row is deleted too.
    percentages: Mapped[list[ExpensePercentage]] = relationship(
        cascade="all, delete-orphan", order_by="ExpensePercentage.id"
    )


class ExpensePercentage(Base):
    """The part of one expense that one member pays, in a "percent" split."""

    __tablename__ = "expense_percentages"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Which expense it belongs to: the id of a row in the expenses table.
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"))

    # Which member pays this part: the id of a row in the members table.
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # The percentage, for example 25.00. Money only means "a number with two
    # decimals, saved as a whole number" (25.00 -> 2500), so it works for it too.
    percent: Mapped[Decimal] = mapped_column(Money)
