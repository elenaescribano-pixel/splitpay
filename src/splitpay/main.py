"""The SplitPay API: one FastAPI application with the router of every module."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from splitpay.db import create_tables
from splitpay.members import models as members_models  # noqa: F401  (registers the table)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="SplitPay", lifespan=lifespan)

# Each module adds its router here, for example:
# app.include_router(expenses_router)
