"""Reading and writing members in the database, and the days-stayed calculation.

The API calls these functions: all the SQL of the members module lives here.
"""

import calendar
import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from splitpay.members.models import Member
from splitpay.members.schemas import MemberDays, NewMember

# ---------------------------------------------------------------------------
# The calculation: days each member stayed per month
# ---------------------------------------------------------------------------


def days_stayed(
    move_in: datetime.date,
    move_out: datetime.date | None,
    year: int,
    month: int,
) -> int:
    """How many days of the month someone lived in the flat.

    Both move_in and move_out count as days lived in the flat.
    If move_out is None, the member still lives there, so they count until the
    end of the month.

    Example: moving in on 20 November gives 11 days in November (20 to 30).
    """
    first_day = datetime.date(year, month, 1)
    last_day = datetime.date(year, month, calendar.monthrange(year, month)[1])

    start = max(move_in, first_day)
    end = last_day if move_out is None else min(move_out, last_day)

    if end < start:
        return 0  # they didn't live in the flat at all that month
    return (end - start).days + 1


def parse_month(text: str) -> tuple[int, int]:
    """Turns "2026-11" into (2026, 11). Raises ValueError if it isn't a month."""
    try:
        date = datetime.datetime.strptime(text, "%Y-%m")
    except ValueError:
        raise ValueError(
            f"{text!r} is not a month: use YYYY-MM, like 2026-11"
        ) from None
    return date.year, date.month


def days_per_member(session: Session, year: int, month: int) -> list[MemberDays]:
    """The days each member lived in the flat in one month.

    Members who didn't live there that month appear with 0 days.
    """
    return [
        MemberDays(
            member_id=member.id,
            name=member.name,
            month=f"{year:04d}-{month:02d}",
            days=days_stayed(member.move_in, member.move_out, year, month),
            days_in_month=calendar.monthrange(year, month)[1],
        )
        for member in load_members(session)
    ]


# ---------------------------------------------------------------------------
# Create, read, update and delete
# ---------------------------------------------------------------------------


def check_rules(new: NewMember) -> None:
    """Raises ValueError if the member breaks a rule."""
    if not new.name.strip():
        raise ValueError("the name can't be empty")
    if new.move_out is not None and new.move_out < new.move_in:
        raise ValueError("the move-out date can't be before the move-in date")


def add_member(session: Session, new: NewMember) -> Member:
    """Saves a new member and returns it, with the id the database gave it."""
    check_rules(new)
    member = Member(name=new.name.strip(), move_in=new.move_in, move_out=new.move_out)
    session.add(member)
    session.commit()
    session.refresh(member)  # reads it again, now with its id
    return member


def load_members(session: Session) -> list[Member]:
    """All the members, in the order they moved in."""
    query = select(Member).order_by(Member.move_in, Member.id)
    return list(session.scalars(query))


def get_member(session: Session, member_id: int) -> Member | None:
    """One member, or None if there is no member with that id."""
    return session.get(Member, member_id)


def update_member(session: Session, member: Member, new: NewMember) -> Member:
    """Replaces the data of a member with the new data."""
    check_rules(new)
    member.name = new.name.strip()
    member.move_in = new.move_in
    member.move_out = new.move_out
    session.commit()
    session.refresh(member)
    return member


def delete_member(session: Session, member: Member) -> None:
    """Deletes a member.

    Raises ValueError if other data (expenses, pot movements...) belongs to them,
    because deleting them would leave that data without an owner.
    """
    session.delete(member)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ValueError(
            f"member {member.id} has expenses or other records, so they can't be "
            "deleted"
        ) from None
