"""The members table: the people who share the flat.

Other modules link their data to a member with a foreign key to members.id.
"""

import datetime

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from splitpay.db import Base


class Member(Base):
    __tablename__ = "members"

    # A unique number for each member. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # The member's name, for example "Lorena".
    name: Mapped[str] = mapped_column(String(100))

    # The first day the member lived in the flat.
    move_in: Mapped[datetime.date]

    # The last day the member lived in the flat. Empty (None) if they still live there.
    move_out: Mapped[datetime.date | None]
