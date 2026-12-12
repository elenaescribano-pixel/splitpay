"""What the API receives and sends for a settlement."""

import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class NewSettlement(BaseModel):
    """The data someone sends to create a settlement."""

    from_member_id: int
    to_member_id: int
    amount: Decimal
    due_date: datetime.date


class PaymentDate(BaseModel):
    """The date someone sends to mark a settlement as sent or as received."""

    date: datetime.date


class SettlementOut(NewSettlement):
    """A settlement as the API sends it back: its data, its id and its status today."""

    id: int
    sent_on: datetime.date | None
    received_on: datetime.date | None

    # Calculated each time the API answers (they depend on today), not saved.
    status: Literal["pending", "sent", "received"]
    days_left: int | None  # days until the due date; None once received
    days_overdue: int | None  # days past the due date; None once received


class NewTransfers(BaseModel):
    """The data someone sends to create the minimum transfers: only the due date."""

    due_date: datetime.date


class BalanceOut(BaseModel):
    """What a member is owed (+) or owes (-)."""

    member_id: int
    balance: Decimal
