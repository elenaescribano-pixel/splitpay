"""The categories that Expenses and Budgets share (agreed in #23).

A budget limits what is spent in one category, so a budget and its expenses
must use exactly the same name: "food" and "Food" would never match. That's why
both modules take the category from this one list, and the API refuses any
other name with error 422.
"""

from typing import Literal

Category = Literal["food", "cleaning", "household", "transport", "leisure", "other"]
