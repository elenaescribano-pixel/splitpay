"""Reading and writing pot movements in the database."""

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from splitpay.members.models import Member
from splitpay.pot.forecast import predict_run_out
from splitpay.pot.models import PotMovement
from splitpay.pot.schemas import NewPotMovement, PotBalanceOut


def load_movements(session: Session) -> list[PotMovement]:
    """All the pot movements, the most recent first."""
    query = select(PotMovement).order_by(PotMovement.date.desc(), PotMovement.id.desc())
    return list(session.scalars(query))


def balance(session: Session) -> Decimal:
    """The money in the pot now: everything put in minus everything taken out."""
    return sum((m.amount for m in load_movements(session)), Decimal("0.00"))


def pot_balance(session: Session, today: datetime.date) -> PotBalanceOut:
    """The balance of the pot and the prediction of the day it runs out.

    It is worked out each time it is asked for (it isn't saved), so it is always
    right after a new movement. The prediction depends on today, so today is a
    parameter: that way the tests can pretend that it is another day.
    """
    movements = load_movements(session)
    money = balance(session)
    forecast = predict_run_out(money, movements, today)
    return PotBalanceOut(
        balance=money,
        status=forecast.status,
        run_out_date=forecast.run_out_date,
        daily_outflow=forecast.daily_outflow,
    )


def check_rules(
    session: Session, new: NewPotMovement, replacing: PotMovement | None = None
) -> None:
    """Raises ValueError if the movement breaks a rule.

    Adding and changing a movement follow the same rules, so both call this.
    When we change a movement, `replacing` is the old one: its amount stops
    counting, because the new amount takes its place.
    """
    # Rule 1: a movement of 0 doesn't do anything.
    if new.amount == 0:
        raise ValueError("the amount can't be 0")

    # Rule 2: money has cents, not fractions of a cent (12.505 is not valid).
    if new.amount != round(new.amount, 2):
        raise ValueError(f"{new.amount} has more than two decimals")

    # Rule 3: the member must exist.
    if session.get(Member, new.member_id) is None:
        raise ValueError(f"there is no member {new.member_id}")

    # Rule 4: the pot can't go below 0.
    money = balance(session)
    if replacing is not None:
        money -= replacing.amount  # the balance without the old movement
    if money + new.amount < 0:
        raise ValueError("the pot doesn't have enough money")


def add_movement(session: Session, new: NewPotMovement) -> PotMovement:
    """
    Saves a new pot movement and returns it, with its id.

    Raises ValueError if the movement breaks a rule.
    """
    check_rules(session, new)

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


def get_movement(session: Session, movement_id: int) -> PotMovement | None:
    """The movement with this id, or None if there is none."""
    return session.get(PotMovement, movement_id)


def update_movement(
    session: Session, movement_id: int, new: NewPotMovement
) -> PotMovement | None:
    """Changes a movement: its old data is replaced by the new data.

    Returns the changed movement, or None if there is no movement with this id.
    Raises ValueError if the new data breaks a rule. Then nothing is changed.
    """
    movement = session.get(PotMovement, movement_id)
    if movement is None:
        return None  # the API answers 404

    check_rules(session, new, replacing=movement)

    movement.date = new.date
    movement.description = new.description
    movement.amount = new.amount
    movement.member_id = new.member_id
    session.commit()
    session.refresh(movement)
    return movement


def delete_movement(session: Session, movement_id: int) -> bool:
    """Deletes the movement with this id. Returns False if there is none.

    Raises ValueError if the pot would go below 0 without it: for example,
    deleting a deposit when that money was already taken out.
    """
    movement = session.get(PotMovement, movement_id)
    if movement is None:
        return False  # the API answers 404

    if balance(session) - movement.amount < 0:
        raise ValueError("the pot would go below 0 without this movement")

    session.delete(movement)
    session.commit()
    return True
