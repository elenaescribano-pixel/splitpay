"""What the API receives and sends for a member."""

import datetime

from pydantic import BaseModel, Field


class NewMember(BaseModel):
    """The data someone sends to create or change a member."""

    name: str = Field(min_length=1, max_length=100)
    move_in: datetime.date
    move_out: datetime.date | None = None


class MemberOut(NewMember):
    """A member as the API sends it back: the same data, plus its id."""

    id: int


class MemberDays(BaseModel):
    """How many days a member lived in the flat in one month."""

    member_id: int
    name: str
    month: str  # "YYYY-MM", for example "2026-11"
    days: int
    days_in_month: int
