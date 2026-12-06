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
