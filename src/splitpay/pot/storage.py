"""Reading and writing pot movements in the database."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.members.models import Member
from splitpay.pot.models import PotMovement
from splitpay.pot.schemas import NewPotMovement


def load_movements(session: Session) -> list[PotMovement]:
    """All the pot movements, the most recent first."""
    query = select(PotMovement).order_by(PotMovement.date.desc(), PotMovement.id.desc())
    return list(session.scalars(query))


def balance(session: Session) -> Decimal:
    """The money in the pot now: everything put in minus everything taken out."""
    return sum((m.amount for m in load_movements(session)), Decimal("0.00"))


def add_movement(session: Session, new: NewPotMovement) -> PotMovement:
    """
    Saves a new pot movement and returns it, with its id.

    Raises ValueError if the movement breaks a rule.
    """
    if new.amount == 0:
        raise ValueError("the amount can't be 0")
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")
    if session.get(Member, new.member_id) is None:
        raise ValueError(f"there is no member {new.member_id}")
    if balance(session) + new.amount < 0:
        raise ValueError("the pot doesn't have enough money")

    movement = PotMovement(
        date=new.date,
        description=new.description,
        amount=new.amount,
        member_id=new.member_id,
    )
    session.add(movement)
    session.commit()
    session.refresh(movement)  # reads it again, now with its id
    return movement
