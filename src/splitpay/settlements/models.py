"""The settlements table: a payment that one member makes to another to settle up."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base, Money


class Settlement(Base):
    __tablename__ = "settlements"

    # A unique number for each settlement. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # Who pays: the member who owes money.
    from_member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # Who receives the money: the member who is owed.
    to_member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # How much. Money = Decimal in Python, cents in the database.
    amount: Mapped[Decimal] = mapped_column(Money)

    # The last day to pay. After this day, an unpaid settlement is overdue.
    due_date: Mapped[datetime.date]

    # The day it was paid. Empty (None) while it is still pending.
    paid_on: Mapped[datetime.date | None]
