"""The SplitPay API: one FastAPI application with the router of every module."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from splitpay.bills.router import router as bills_router
from splitpay.budgets.router import router as budgets_router
from splitpay.db import create_tables
from splitpay.expenses.router import router as expenses_router
from splitpay.members.router import router as members_router
from splitpay.pot.router import router as pot_router
from splitpay.settlements.router import router as settlements_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="SplitPay", lifespan=lifespan)

# Each module adds its router here, one line per module.
app.include_router(members_router)
app.include_router(expenses_router)
app.include_router(pot_router)
app.include_router(bills_router)
app.include_router(budgets_router)
app.include_router(settlements_router)
