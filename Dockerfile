# The image of the SplitPay API: Python 3.14 with uv, our dependencies and our code.
# A fixed tag (not "latest"), so the image built today is the same as next month.
FROM ghcr.io/astral-sh/uv:0.13.7-python3.14-trixie-slim

# Install Microsoft's ODBC Driver 18 for Azure SQL Database.
# The package also installs the ODBC libraries required by pyodbc.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
    && curl -fsSL \
        https://packages.microsoft.com/config/debian/13/packages-microsoft-prod.deb \
        -o /tmp/packages-microsoft-prod.deb \
    && dpkg -i /tmp/packages-microsoft-prod.deb \
    && rm /tmp/packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends \
        msodbcsql18 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# copy: uv copies the packages instead of linking them (links fail in Docker).
# bytecode: Python compiles the code now, so the container starts faster.
# unbuffered: the logs of the API appear at once in "docker compose logs".
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

# 1. The dependencies first. This layer only changes when pyproject.toml or
# uv.lock change, so Docker reuses it when we only change our code.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# 2. Then our code. README.md is needed because pyproject.toml names it.
COPY README.md ./
COPY src/ src/
RUN uv sync --locked --no-dev

# Use the programs of the virtual environment (fastapi) without "uv run".
ENV PATH="/app/.venv/bin:$PATH"

# Don't run as root: if someone breaks into the API, they can't change the system.
RUN useradd --system --no-create-home splitpay
USER splitpay

EXPOSE 8000

CMD ["fastapi", "run", "src/splitpay/main.py", "--port", "8000"]
