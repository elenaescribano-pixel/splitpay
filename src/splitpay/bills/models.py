"""The bills table: recurring household costs."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base, Money


class Bill(Base):
    __tablename__ = "bills"

    # Unique database identifier.
    id: Mapped[int] = mapped_column(primary_key=True)

    # Type of bill: electricity, water, internet or rent.
    category: Mapped[str] = mapped_column(String(50))

    # Additional information, such as "November electricity".
    description: Mapped[str] = mapped_column(String(200))

    # Decimal in Python, stored as integer cents.
    amount: Mapped[Decimal] = mapped_column(Money)

    # First and last days covered by the bill.
    period_start: Mapped[datetime.date]
    period_end: Mapped[datetime.date]

    # The member responsible for paying this bill.
    paid_by_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
