"""The expenses tables: every shared cost of the flat, and how it is split."""

import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from splitpay.db import Base, Money


class Expense(Base):
    __tablename__ = "expenses"  # the name of the table in the database

    # A unique number for each expense. The database chooses it: 1, 2, 3...
    id: Mapped[int] = mapped_column(primary_key=True)

    # What was bought, for example "Groceries at Mercadona".
    description: Mapped[str] = mapped_column(String(200))

    # How much it cost. Money = Decimal in Python, cents in the database.
    amount: Mapped[Decimal] = mapped_column(Money)

    # The day it was paid.
    date: Mapped[datetime.date]

    # A group for the expense, for example "food" or "cleaning".
    category: Mapped[str] = mapped_column(String(50))

    # Who paid it: the id of a row in the members table.
    paid_by_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # How it is split: "equal" (between the members who lived in the flat that
    # day), "percent" (with the percentages below) or "item" (with the items
    # below).
    split: Mapped[str] = mapped_column(String(10), default="equal")

    # The percentages of a "percent" split, one row for each member. It is an
    # empty list for an "equal" split.
    # relationship() lets us use expense.percentages like a normal Python list:
    # SQLAlchemy reads and saves the rows of the expense_percentages table.
    # cascade="all, delete-orphan": when the expense is deleted, or a percentage
    # is taken out of the list, its row is deleted too.
    percentages: Mapped[list[ExpensePercentage]] = relationship(
        cascade="all, delete-orphan", order_by="ExpensePercentage.id"
    )

    # The items of an "item" split, for example the bread and the wine of a
    # shopping trip. It is an empty list for the other kinds of split.
    items: Mapped[list[ExpenseItem]] = relationship(
        cascade="all, delete-orphan", order_by="ExpenseItem.id"
    )


class ExpensePercentage(Base):
    """The part of one expense that one member pays, in a "percent" split."""

    __tablename__ = "expense_percentages"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Which expense it belongs to: the id of a row in the expenses table.
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"))

    # Which member pays this part: the id of a row in the members table.
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))

    # The percentage, for example 25.00. Money only means "a number with two
    # decimals, saved as a whole number" (25.00 -> 2500), so it works for it too.
    percent: Mapped[Decimal] = mapped_column(Money)


class ExpenseItem(Base):
    """One thing bought in an expense, in an "item" split: what, how much, who."""

    __tablename__ = "expense_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Which expense it belongs to: the id of a row in the expenses table.
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id"))

    # What it is, for example "Wine".
    description: Mapped[str] = mapped_column(String(200))

    # How much it cost, in euros (cents in the database, like the amount).
    price: Mapped[Decimal] = mapped_column(Money)

    # The members who use it, one row for each member in the next table.
    # When the item is deleted, these rows are deleted too.
    users: Mapped[list[ExpenseItemUser]] = relationship(
        cascade="all, delete-orphan", order_by="ExpenseItemUser.id"
    )

    # @property makes a function work like a normal field: item.member_ids
    # gives [1, 2]. The API uses it to send back who uses the item.
    @property
    def member_ids(self) -> list[int]:
        return [user.member_id for user in self.users]


class ExpenseItemUser(Base):
    """One member who uses one item. An item used by 3 members has 3 rows."""

    __tablename__ = "expense_item_users"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Which item: the id of a row in the expense_items table.
    item_id: Mapped[int] = mapped_column(ForeignKey("expense_items.id"))

    # Which member uses it: the id of a row in the members table.
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
