"""The members table.

A minimal version, so that other modules can link their data to a member from the
start. The Members module extends it.
"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
