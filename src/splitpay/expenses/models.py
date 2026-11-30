"""The expenses table: every shared cost of the flat."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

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
