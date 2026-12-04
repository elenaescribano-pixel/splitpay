"""The budgets table: the spending limit of each category in each month."""

from decimal import Decimal

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base, Money


class Budget(Base):
    __tablename__ = "budgets"  # the name of the table in the database

    # Only one budget per category and month: two "food" budgets for the same
    # month would not say which limit counts.
    __table_args__ = (UniqueConstraint("category", "month"),)

    # A unique number for each budget. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # The category it limits, the same as in expenses, for example "food".
    category: Mapped[str] = mapped_column(String(50))

    # The month it is for, written YYYY-MM, for example "2026-12".
    month: Mapped[str] = mapped_column(String(7))

    # The most the flat wants to spend. Money = Decimal in Python, cents in the
    # database.
    amount: Mapped[Decimal] = mapped_column(Money)

    # Who created it: the id of a row in the members table.
    created_by_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
