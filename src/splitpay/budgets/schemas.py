"""What the API receives and sends for a budget (like NewTransaction in the lab)."""

from decimal import Decimal

from pydantic import BaseModel, Field

from splitpay.categories import Category


class NewBudget(BaseModel):
    """The data someone sends to create a budget."""

    category: Category

    # YYYY-MM: four digits, a dash, and a month from 01 to 12, like "2026-12".
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")

    amount: Decimal
    created_by_id: int


class BudgetOut(NewBudget):
    """A budget as the API sends it back: the same data, plus its id."""

    id: int
