"""The settlements table: a payment from one member to another to settle up."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base, Money


class Settlement(Base):
    __tablename__ = "settlements"

    # A unique number for each settlement. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # Who pays: the member who owes the money.
    from_member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # Who receives the money.
    to_member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # How much. Money = Decimal in Python, cents in the database.
    amount: Mapped[Decimal] = mapped_column(Money)

    # The last day to receive the money. After it, the settlement is overdue.
    due_date: Mapped[datetime.date]

    # The day the payer says they sent it. Empty (None) until then.
    sent_on: Mapped[datetime.date | None]

    # The day the receiver says the money arrived. Empty (None) until then.
    # This is the date that counts: the debt is settled when the money arrives.
    received_on: Mapped[datetime.date | None]
