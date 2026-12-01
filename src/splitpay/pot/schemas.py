"""What the API receives and sends for a pot movement."""

import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class NewPotMovement(BaseModel):
    """The data someone sends to put money into the pot or take it out."""

    date: datetime.date
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal
    member_id: int


class PotMovementOut(NewPotMovement):
    """A pot movement as the API sends it back: the same data, plus its id."""

    id: int
