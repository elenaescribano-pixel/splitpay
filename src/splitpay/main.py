"""The SplitPay API: one FastAPI application with the router of every module."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from splitpay.bills.router import router as bills_router
from splitpay.budgets.router import router as budgets_router
from splitpay.dashboard.router import router as dashboard_router
from splitpay.db import create_tables
from splitpay.expenses.router import router as expenses_router
from splitpay.members.router import router as members_router
from splitpay.pot.router import router as pot_router
from splitpay.settings import CORS_ORIGINS
from splitpay.settlements.router import router as settlements_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="SplitPay", lifespan=lifespan)

# CORS: the browser only lets pages from these origins read the API's answers.
# Today the pages come from the API itself (same origin), so it isn't needed yet;
# it is for the nginx frontend, which runs on another port.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)

# Each module adds its router here, one line per module.
app.include_router(members_router)
app.include_router(expenses_router)
app.include_router(pot_router)
app.include_router(bills_router)
app.include_router(budgets_router)
app.include_router(settlements_router)
app.include_router(dashboard_router)
