"""The shared database of SplitPay.

Every module (members, expenses, bills...) saves its data in this one database.
This file has four things that all modules use:

1. Money: how we save amounts of money.
2. Base: the parent class of every table.
3. engine: the connection to the database file.
4. get_session: gives each API request a way to read and write the database.
"""

from decimal import Decimal

from sqlalchemy import Integer, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import NullPool
from sqlalchemy.types import TypeDecorator

# Where the database is: it comes from settings.py, with the other settings.
from splitpay.settings import DATABASE_URL


# ---------------------------------------------------------------------------
# 1. Money
# ---------------------------------------------------------------------------
# In Python, money is a Decimal (never a float: 0.1 + 0.2 is not 0.3 in floats).
# In the database, money is a whole number of cents: 12.50 euros is saved as 1250.
class Money(TypeDecorator):
    impl = Integer  # in the database, the column is a whole number
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Python -> database: turns euros (Decimal) into cents (int)."""
        if value is None:
            return None
        cents = Decimal(value) * 100
        # 12.505 euros would be 1250.5 cents: that is not a real amount.
        if cents != int(cents):
            raise ValueError(f"{value} has fractions of a cent")
        return int(cents)

    def process_result_value(self, value, dialect):
        """Database -> Python: turns cents (int) back into euros (Decimal)."""
        if value is None:
            return None
        return Decimal(value).scaleb(-2)  # 1250 -> 12.50 (always two decimals)


# ---------------------------------------------------------------------------
# 2. Base
# ---------------------------------------------------------------------------
# Every table of every module is a class that inherits from Base.
# Because they all share the same Base, they all end up in the same database.
class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# 3. engine
# ---------------------------------------------------------------------------
# The engine is the connection to the database.

# Azure SQL serverless should not keep idle database connections open.
# Local SQLite and PostgreSQL keep their existing connection behavior.
if DATABASE_URL.startswith("mssql+pyodbc://"):
    import pyodbc

    # Disable pyodbc's internal connection pooling before connecting.
    pyodbc.pooling = False

    # NullPool closes database connections when they are returned.
    engine = create_engine(DATABASE_URL, poolclass=NullPool)
else:
    engine = create_engine(DATABASE_URL)


# SQLite doesn't check foreign keys unless we ask it to, every time it connects.
# With this, saving an expense paid by member 99 fails if member 99 doesn't exist.
@event.listens_for(engine, "connect")
def turn_on_foreign_keys(connection, connection_record):
    if DATABASE_URL.startswith("sqlite"):
        connection.execute("PRAGMA foreign_keys = ON")


def create_tables():
    """Creates the tables that don't exist yet. Existing tables are not changed."""
    Base.metadata.create_all(engine)


# ---------------------------------------------------------------------------
# 4. get_session
# ---------------------------------------------------------------------------
# A session is a conversation with the database: we read and write through it.
# FastAPI calls this function for every request: it opens a session, gives it
# to the endpoint (that is what "yield" does), and closes it when the request ends.
def get_session():
    with Session(engine) as session:
        yield session
