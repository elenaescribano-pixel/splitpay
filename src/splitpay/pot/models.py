"""The pot_movements table: money that goes into or out of the shared pot."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base, Money


class PotMovement(Base):
    __tablename__ = "pot_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[datetime.date]
    description: Mapped[str] = mapped_column(String(200))

    # Positive: money put into the pot. Negative: money taken out of it.
    amount: Mapped[Decimal] = mapped_column(Money)

    # Who put the money in or took it out.
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
