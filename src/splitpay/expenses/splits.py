"""How an expense is split between members: the calculation, without the database.

These functions only do maths. They don't read or write the database, so they
are easy to test and to explain. storage.py calls them.
"""

import datetime
from decimal import Decimal

from splitpay.members.models import Member


def lived_there_on(member: Member, day: datetime.date) -> bool:
    """True if the member lived in the flat on that day.

    Both the move-in day and the move-out day count, like in the Members module.
    """
    # They hadn't moved in yet.
    if day < member.move_in:
        return False
    # move_out is None when they still live there, so any later day is fine.
    if member.move_out is None:
        return True
    # They had already left if the day is after their move-out day.
    return day <= member.move_out


def split_equally(amount: Decimal, member_ids: list[int]) -> dict[int, Decimal]:
    """Splits an amount equally between some members, to the cent.

    The shares always add up to the amount exactly. If the cents can't be split
    equally, the first members in the list pay one cent more.

    Example: 10.00 between members 1, 2 and 3 gives
    {1: Decimal("3.34"), 2: Decimal("3.33"), 3: Decimal("3.33")}.

    Raises ValueError if the list of members is empty.
    """
    # With no members there is nobody to split between, and divmod below would
    # divide by 0 and crash. An empty list is False in Python, so "not" catches it.
    if not member_ids:
        raise ValueError("there are no members to split the amount between")

    # We work in whole cents, like the database: 10.00 euros -> 1000 cents.
    # Whole numbers can't have rounding mistakes.
    total_cents = int(amount * 100)

    # divmod gives two numbers: how many cents each member pays (each),
    # and how many cents are left over (left). 1000 cents / 3 -> each 333, left 1.
    each, left = divmod(total_cents, len(member_ids))

    shares = {}
    # enumerate gives the position of each member in the list: 0, 1, 2...
    for position, member_id in enumerate(member_ids):
        cents = each
        # The cents left over go one by one to the first members.
        if position < left:
            cents = cents + 1
        # Back to euros: scaleb(-2) moves the decimal point 2 places, like in db.py.
        # 334 -> 3.34, and 300 -> 3.00 (always two decimals).
        shares[member_id] = Decimal(cents).scaleb(-2)
    return shares


def split_by_percent(
    amount: Decimal, percentages: dict[int, Decimal]
) -> dict[int, Decimal]:
    """Splits an amount with a percentage for each member, to the cent.

    percentages is {member id: percent}, and the percents add up to 100
    (storage.py checks it). Like split_equally, the shares always add up to the
    amount exactly: the cents left over go one by one to the first members.

    Example: 10.00 with {1: 50, 2: 25, 3: 25} gives
    {1: Decimal("5.00"), 2: Decimal("2.50"), 3: Decimal("2.50")}.

    Raises ValueError if there are no percentages.
    """
    # With no percentages there is nobody to split between.
    if not percentages:
        raise ValueError("there are no members to split the amount between")

    # We work in whole cents, like in split_equally: 10.00 euros -> 1000 cents.
    total_cents = int(amount * 100)

    # First, each member gets their percent of the cents, rounded down.
    # int() cuts the decimals: 1000 * 33.33 / 100 = 333.3 -> 333 cents.
    cents = {}
    for member_id, percent in percentages.items():
        cents[member_id] = int(total_cents * percent / 100)

    # Rounding down can leave a few cents without an owner: with 33.33 + 33.33 +
    # 33.34, the members get 333 + 333 + 333 = 999 cents, so 1 cent is left over.
    left = total_cents - sum(cents.values())

    # The cents left over go one by one to the first members, like in
    # split_equally. enumerate gives the position: 0, 1, 2...
    for position, member_id in enumerate(cents):
        if position < left:
            cents[member_id] = cents[member_id] + 1

    # Back to euros with two decimals: 334 -> 3.34.
    return {member_id: Decimal(c).scaleb(-2) for member_id, c in cents.items()}


def split_by_item(items: list[tuple[Decimal, list[int]]]) -> dict[int, Decimal]:
    """Splits an expense item by item: each item between the members who use it.

    items is a list of (price, member ids), one for each item. Each item is
    split equally with split_equally, and then each member's parts are added up.

    Example: bread 6.00 for [1, 2, 3] and wine 24.00 for [1, 2] gives
    {1: Decimal("14.00"), 2: Decimal("14.00"), 3: Decimal("2.00")}.

    Raises ValueError if there are no items, or an item has no members.
    """
    if not items:
        raise ValueError("there are no items to split")

    totals: dict[int, Decimal] = {}
    for price, member_ids in items:
        # split_equally raises ValueError if this item has no members.
        for member_id, amount in split_equally(price, member_ids).items():
            # .get(member_id, Decimal("0.00")) gives 0.00 the first time we see
            # this member, and what they already have the next times.
            totals[member_id] = totals.get(member_id, Decimal("0.00")) + amount
    return totals
