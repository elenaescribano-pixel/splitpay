# SplitPay

A shared-expenses app for students who share a flat. Theme: **shared household**.

Splitwise tells you who owes whom. SplitPay also splits bills by the days each member actually lived in the flat, supports splits by item or by income, keeps a shared pot that predicts when it will run out, and builds a payment plan with due dates.

## Problem

Students who share a flat or travel together split rent, bills, groceries and trips informally, in chat threads and spreadsheets. Mid-month move-ins and move-outs, uneven incomes and shared purchases make "who owes whom" hard to agree on, and arguments about money follow.

## Target users

Flatmates, couples and small groups of friends who share recurring household costs, such as students at IE.

## Goals

- Record members and the days each one actually lived in the flat.
- Split expenses equally, by percentage, by item or by income.
- Split recurring bills (rent, electricity, water, internet) in proportion to days present.
- Keep a shared pot and predict when it will run out.
- Track budgets per category and month, with pace alerts.
- Produce a payment plan with the minimum number of transfers, due dates and overdue payments.

## Scope

In scope: one API, one database and one web frontend covering the six modules below, deployed on Azure.
Out of scope for now: real payments between members, bank integrations and mobile apps.

## Team

| Member | GitHub | Module | Main entity | Calculated result | Shared job |
|---|---|---|---|---|---|
| Lorena Marie Selman López | @lorenaselman | Members (users) | Member | Days each member stayed per month | Continuous integration |
| María Elena Escribano Arranz | @elenaescribano-pixel | Expenses | Expense | Each member's share of every expense | Documentation and board |
| Mads Myklebust Frafjord | @madsarne8-sketch | Bills | Bill | Each member's share prorated by days | Cloud deployment |
| Luis Felipe Christopher Haubold Giménez | @felipehau | Pot | Pot movement | Balance and predicted date it runs out | Database |
| Juan Patarroyo Rodríguez | @jcpatarroyor | Budgets | Budget | % spent, pace and forecast | Frontend shell and dashboard |
| Alejandro Jiménez Gómez | @alejimenezg99 | Settlements | Settlement | Minimum transfers and overdue payments | Containers and configuration |

## Cross-module feature
Settlements uses Expenses, Bills and Pot to calculate who owes whom, and the dashboard combines all modules.

## Conventions

These are the rules we all follow, so that all the modules fit together in one app.

### Tools
Python 3.14, uv, FastAPI, SQLAlchemy, SQLite and Ruff.

### Package names and where each module goes
The Python package is called `splitpay`, in `src/splitpay/`. Each module is a folder inside it, named after the module in lowercase (`members`, `expenses`, `bills`, `pot`, `budgets`, `settlements`).

Each module has the same four files. For example, the Expenses module:

    src/splitpay/expenses/
        models.py    -> the table in the database
        schemas.py   -> what the API receives (NewExpense) and sends back (ExpenseOut)
        storage.py   -> saves and reads from the database, and checks the rules
        router.py    -> the endpoints

To add a module to the app, add one line in `src/splitpay/main.py`:

    app.include_router(expenses_router)

Don't create another `main.py` or `db.py`: there is only one app and one database.

### API routes
Every module's endpoints start with `/api/<module>`. For example:
- `POST /api/expenses` adds an expense
- `GET /api/expenses` lists the expenses

### Database
- Every table inherits from `Base` in `db.py`, so all tables are in the same database.
- Table names are in English and plural: `members`, `expenses`, `bills`...
- To say who something belongs to, use a foreign key to `members.id`. For example, `paid_by_id` in `expenses`.

### Money
- In Python, money is a `Decimal`. Never a float, because floats make rounding mistakes (0.1 + 0.2 is not 0.3).
- In the database, money is saved in cents with the `Money` type from `db.py`: 12.50 € is saved as `1250`.
- The API shows it with two decimals: `"12.50"`.

### Dates
- In Python, a date is a `datetime.date`.
- In the database, it is saved as a `DATE` column.
- In the API, it is written `YYYY-MM-DD`, for example `"2026-11-30"`.

### Errors
If the data is wrong (for example a negative amount), `storage.py` raises a `ValueError` and the router answers with error `400` and a message.

## How we work

We use trunk-based development: there is only one main branch (`main`), and everyone adds small changes to it often. It is simpler than Gitflow (which has many long branches like develop and release) and fits a small team working on the same app at the same time.

1. **Nobody pushes to `main` directly.** `main` is protected.
2. **Each task has its own branch**, created from the latest `main`:

        git checkout main
        git pull
        git checkout -b feature/<module>

3. **Small commits**, one for each step, with a clear message. For example: "Add the expenses table", then "Add the expense schemas".
4. **Bring the latest `main` into your branch often**, so that your branch doesn't fall behind and you find conflicts early:

        git pull origin main

5. **When you finish, open a pull request** and write `Closes #<issue number>` in the description, so the issue closes by itself.
6. **Another member reviews and approves it** before it goes into `main`. Only 1 approval is needed.
7. **Merge it with a merge commit**, then delete the branch.
8. **Update the board**: move your issue to In Progress when you start, and it moves to Done when your pull request is merged.

## Modules

### Settlements

Who owes whom, the payments between members to settle up, and which are overdue.

**Main entity:** `Settlement` (table `settlements`): `from_member_id` pays `amount` to `to_member_id` before `due_date`. `paid_on` is empty while it is pending.

**Calculated results:**
- **Balances**: for each member, `paid - share + settlements sent - settlements received`. Positive: the others owe them. Negative: they owe money. Each expense is split equally, to the cent, between the members who lived in the flat on the day of the expense (with Members' `move_in` and `move_out`).
- **Minimum transfers**: the member who owes the most pays the member who is owed the most, until everyone is even. With n members, never more than n - 1 transfers. Pending settlements count as already planned, so saving the plan twice doesn't duplicate it.
- **Overdue payments**: unpaid settlements whose due date has passed, with the days overdue.

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/settlements` | Add a settlement (400 if the amount is not positive, has more than two decimals, a member doesn't exist or pays themselves) |
| `GET /api/settlements` | List settlements, the ones due first at the top |
| `GET/PUT/DELETE /api/settlements/{id}` | Read, change (for example, set `paid_on` to mark it paid) or delete one (404 if it doesn't exist) |
| `GET /api/settlements/balances` | Balance of each member |
| `GET /api/settlements/plan` | The minimum transfers still to plan |
| `POST /api/settlements/plan` | Save the plan as pending settlements, body `{"due_date": "2026-12-15"}` |
| `GET /api/settlements/overdue?today=2026-12-02` | Overdue settlements (`today` is optional, default today) |

**Depends on:** Members (`Member.move_in`, `move_out`) and Expenses (`Expense.amount`, `paid_by_id`, `date`).

**Pending, to agree with other modules:**
- Expenses: when expenses can be split by percentage, item or income, Settlements should read each member's share from Expenses instead of splitting equally. Proposal: Expenses exposes `shares(session) -> dict[int, Decimal]` per expense.
- Bills: the same for bills prorated by days (`members.storage.days_stayed`), once the Bills module exists.
- Pot: agree whether pot movements count in the balances, or only as a separate shared fund.

## How to start the API

    uv sync
    uv run fastapi dev src/splitpay/main.py

Then open http://127.0.0.1:8000/docs to try the endpoints.

## How to run the tests

    uv run pytest
    uv run ruff check .
