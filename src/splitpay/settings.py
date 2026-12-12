"""The settings of SplitPay, read from environment variables.

Every setting has a default for local development, so `uv run fastapi dev`
works without setting anything. Docker Compose (and Azure later) give the
real values through environment variables.
"""

import os

# Where the database is. Locally: a SQLite file in the project folder.
# In Docker: the PostgreSQL container (see compose.yaml).
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///splitpay.db")

# The web addresses (origins) whose pages can call the API from a browser (CORS),
# separated by commas. Locally: VS Code Live Server (port 5500).
# In Docker: the nginx frontend (see compose.yaml). Never "*" (that allows any site).
CORS_ORIGINS = os.environ.get(
    "CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500"
).split(",")
