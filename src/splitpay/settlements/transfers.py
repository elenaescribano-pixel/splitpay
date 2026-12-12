"""The minimum transfers: who pays whom, so that everybody ends up even.

Only maths, no database (like splits.py in Expenses and forecast.py in Pot).

The method (greedy): the member who owes the most pays the member who is owed
the most, as much as possible. At least one of the two ends up even, so with n
members there are at most n - 1 transfers.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Transfer:
    """One payment: from_member_id pays amount to to_member_id."""

    from_member_id: int
    to_member_id: int
    amount: Decimal


def biggest(amounts: dict[int, Decimal]) -> int:
    """The member with the biggest amount. If two are equal, the lowest id."""
    # min looks for the smallest (-amount, id): the biggest amount first, and
    # with equal amounts, the smallest id.
    return min(amounts, key=lambda member_id: (-amounts[member_id], member_id))


def minimum_transfers(balances: dict[int, Decimal]) -> list[Transfer]:
    """The transfers that leave every balance at 0.

    balances is {member id: balance}: positive if the others owe them money,
    negative if they owe money. Raises ValueError if they don't add up to 0.
    """
    # If they don't add up to 0, some money is missing and nobody could end even.
    if sum(balances.values(), Decimal("0.00")) != 0:
        raise ValueError("the balances don't add up to 0")

    # What each debtor owes and each creditor is owed, as positive numbers.
    # Members with a balance of 0 are already even, so they are left out.
    debts = {m: -balance for m, balance in balances.items() if balance < 0}
    credits = {m: balance for m, balance in balances.items() if balance > 0}

    transfers = []
    while debts:
        debtor = biggest(debts)
        creditor = biggest(credits)
        # As much as possible: what the debtor owes or what the creditor is owed.
        amount = min(debts[debtor], credits[creditor])
        transfers.append(Transfer(debtor, creditor, amount))

        debts[debtor] -= amount
        credits[creditor] -= amount
        # Whoever reaches 0 is even and leaves the lists.
        if debts[debtor] == 0:
            del debts[debtor]
        if credits[creditor] == 0:
            del credits[creditor]
    return transfers
