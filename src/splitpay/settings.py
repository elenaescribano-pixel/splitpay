"""The settings of SplitPay, read from environment variables.

Every setting has a default for local development, so `uv run fastapi dev`
works without setting anything. Docker Compose (and Azure later) give the
real values through environment variables.
"""

import os

# Where the database is. Locally: a SQLite file in the project folder.
# In Docker: the PostgreSQL container (see compose.yaml).
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///splitpay.db")
