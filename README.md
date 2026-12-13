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
Two features need several modules together:

- **Settlements** uses Expenses, Bills and Pot to calculate who owes whom.
- **The dashboard** (the home page, `GET /api/dashboard`) combines all six modules in one summary of the month: members living in the flat, what was spent, the bills, the money in the pot and when it runs out, the budgets at risk, each member's balance and the late payments. See [Dashboard](#dashboard).

## Architecture

One FastAPI app with one router per module, and one database shared by all the modules: PostgreSQL with Docker Compose, Azure SQL on Azure, and SQLite if you run it without Docker. Each module only talks to the database through its own `storage.py`, and the modules use each other through plain Python functions, like `shares(session)`.

```mermaid
flowchart TB
    user["Browser: the pages and /docs"]

    subgraph api["One FastAPI app (src/splitpay/main.py)"]
        members["members"]
        expenses["expenses"]
        bills["bills"]
        pot["pot"]
        budgets["budgets"]
        settlements["settlements"]
        dashboard["dashboard<br/>(no table)"]
    end

    db[("One database (db.py)<br/>members, expenses, bills,<br/>pot, budgets, settlements tables")]

    user -- "HTTP requests to /api/..." --> api
    members & expenses & bills & pot & budgets & settlements --> db

    expenses -- "who paid, who lived there that day" --> members
    settlements -- "who paid, shares(session)" --> expenses
    settlements -- "who paid, shares(session)" --> bills
    settlements -- "deposits, shares(session)" --> pot
    budgets -- "spent per category" --> expenses
    dashboard -- "the summary of the month" --> members & expenses & bills & pot & budgets & settlements
```

- Each box inside the app is a module folder with the same four files: `models.py`, `schemas.py`, `storage.py` and `router.py`. `main.py` adds each router with `app.include_router`. The dashboard is the exception: it has no table, so it has no `models.py`; it only reads the other modules.
- Every table inherits from the same `Base` in `db.py`, so they are all in the same database (with SQLite, that's the file `splitpay.db`).
- All the other modules save who did something as a foreign key to `members.id`. Expenses also reads `move_in` and `move_out` to split each expense between the members who lived in the flat that day.
- Every arrow is a link that works now: the modules use each other through plain functions in their `storage.py`, like `shares(session)`.

## Conventions

These are the rules we all follow, so that all the modules fit together in one app.

### Tools
Python 3.14, uv, FastAPI, SQLAlchemy, PostgreSQL (SQLite without Docker), Docker and Ruff.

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

### Categories
Expenses and Budgets use the same fixed list of categories, in `src/splitpay/categories.py`: `food`, `cleaning`, `household`, `transport`, `leisure` and `other`. A budget limits what is spent in one category, so a budget and its expenses must use exactly the same name (`food`, not `Food` or `groceries`). Any other name is refused with error `422`. Bills has its own categories (`electricity`, `water`, `internet`, `rent`), because a bill is not an expense.

### Errors
If the data is wrong (for example a negative amount), `storage.py` raises a `ValueError` and the router answers with error `400` and a message.

### Sharing the money between modules
Settlements needs to know how much each member has to pay in the other modules. So every module that splits money between members (Expenses, Bills...) has this function in its `storage.py`:

    shares(session) -> dict[int, Decimal]

It gives, for each member id, the total that member has to pay, for example `{1: Decimal("40.00"), 2: Decimal("40.00")}`. Settlements only calls this function, and doesn't need to know how each module splits its money.

The shares of each module add up to exactly its amounts, to the cent: 10.00 split by 3 is 3.34 + 3.33 + 3.33, not 3.33 three times. Settlements needs the balances to add up to exactly 0; otherwise the minimum transfers are off by a cent.

The shares of each expense or bill must add up to its amount exactly, to the cent: 10.00 split by 3 is 3.34 + 3.33 + 3.33, not 3.33 three times. Otherwise the balances in Settlements don't add up to 0 and the transfers are off by a cent.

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

5. **Before you push, run the same checks as the CI**, and commit the changes that `ruff format` makes, so it doesn't surprise you:

        uv run ruff check .
        uv run ruff format .
        uv run pytest

6. **When you finish, open a pull request** and write `Closes #<issue number>` in the description, so the issue closes by itself. The CI (GitHub Actions) runs Ruff and the tests on it, on SQLite and on PostgreSQL (a second check, **Tests on PostgreSQL**): you see a green tick if they pass, or a red cross and **Details** to see what failed.
7. **Another member reviews and approves it**, and the CI check **Ruff and tests** is green, before it goes into `main`. Only 1 approval is needed.
8. **Merge it with a merge commit**, then delete the branch.
9. **Update the board**: move your issue to In Progress when you start, and it moves to Done when your pull request is merged.

## Modules

Each module has its own section, in the same order as the team table: Members, Expenses, Bills, Pot, Budgets and Settlements. Add yours in its place with a `### <Module>` heading, so that we don't get conflicts in this file.

### Members

The people who share the flat, and the days each one actually lived there.

**Main entity:** `Member` (table `members`). The member called `name` lived in the flat from `move_in` until `move_out` (both days included). `move_out` is empty if they still live there.

**Calculated result**, worked out each time it is asked for (it isn't saved, so it is always right after a change):
- The days each member stayed in the flat in a month. For example, someone who moved in on 20 November stayed 11 days in November (20 to 30), and someone who still lives there counts until the end of the month.
- `days_stayed(move_in, move_out, year, month)` in `members/storage.py` does the maths without the database, so other modules can use it. Bills can use it to prorate a bill by days.

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/members` | Add a member |
| `GET /api/members` | List the members, in the order they moved in |
| `GET /api/members/{id}` | One member (404 if it doesn't exist) |
| `PUT /api/members/{id}` | Change a member: send the whole member again, like in `POST` (404 if it doesn't exist) |
| `DELETE /api/members/{id}` | Delete a member (204, or 404 if it doesn't exist) |
| `GET /api/members/days?month=2026-11` | The days each member stayed that month, for example `[{"member_id": 1, "name": "Lorena", "month": "2026-11", "days": 30, "days_in_month": 30}, ...]` |

The page `frontend/members.html` (http://localhost:8080/members.html with Docker) lists the members, lets you add, change and delete them, and shows the days in the flat for any month. It is the first page in the frontend shell, and the example for the other modules.

**Business rules:**
- The name can't be empty.
- The move-out date can't be before the move-in date.
- A member who already has expenses, bills or pot movements can't be deleted, because that data would be left without an owner.
- Changing a member follows the same rules as adding one. If the new data breaks a rule, nothing is changed.

**Errors:** 400 if a rule is broken or the month isn't `YYYY-MM`; 404 if there is no member with that id; 422 if a field is missing or has the wrong type (for example a date that isn't `YYYY-MM-DD`).

**Depends on:** nothing. All the other modules depend on Members: they save who did something as a foreign key to `members.id`, and Expenses reads `move_in` and `move_out` to split each expense between the members who lived in the flat that day.

**Next steps (M3):** Bills uses `days_stayed` to prorate each bill by days. Later (M4): the dashboard shows who lives in the flat each month.

### Expenses

The things the flat buys (groceries, cleaning products, a new pan...) and who paid for each one.

**Main entity:** `Expense` (table `expenses`). On `date`, the member `paid_by_id` paid `amount` for something described in `description`, in a `category` from the shared list in Conventions (for example `food`). `split` says how it is split: `equal` (the default), `percent` or `item`. For a `percent` split, `percentages` has the percent of each member, saved in the table `expense_percentages`:

    "split": "percent",
    "percentages": [{"member_id": 1, "percent": "50"}, {"member_id": 2, "percent": "25"}, {"member_id": 3, "percent": "25"}]

For an `item` split, `items` has each thing bought, its price and who uses it, saved in the tables `expense_items` and `expense_item_users`:

    "split": "item",
    "items": [{"description": "Bread", "price": "6.00", "member_ids": [1, 2, 3]}, {"description": "Wine", "price": "24.00", "member_ids": [1, 2]}]

**Calculated result**, worked out each time it is asked for (it isn't saved, so it is always right after a change or a delete):
- The share of each expense:
  - `equal`: split equally between the members who lived in the flat on its date.
  - `percent`: each member in `percentages` pays their percent. 10.00 with 50%, 25% and 25% is 5.00 + 2.50 + 2.50.
  - `item`: each item is split equally between the members who use it, and each member's parts are added up. In the example above, members 1 and 2 pay 2.00 + 12.00 = 14.00 each, and member 3 pays 2.00.

  All are done in whole cents, and the cents left over go one by one to the first members, so the shares always add up to the amount: 10.00 split by 3 is 3.34 + 3.33 + 3.33.
- `shares(session)` in `expenses/storage.py`: the total each member has to pay for all the expenses, for example `{1: Decimal("40.00"), 2: Decimal("40.00"), 3: Decimal("40.00")}`. Settlements uses it to work out who owes whom.

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/expenses` | Add an expense |
| `GET /api/expenses` | List the expenses, the newest first |
| `GET /api/expenses/{id}` | One expense (404 if it doesn't exist) |
| `PUT /api/expenses/{id}` | Change an expense: send the whole expense again, like in `POST` (404 if it doesn't exist) |
| `DELETE /api/expenses/{id}` | Delete an expense (204, or 404 if it doesn't exist) |
| `GET /api/expenses/{id}/shares` | How much of that expense each member has to pay, for example `[{"member_id": 1, "amount": "3.34"}, ...]` (404 if it doesn't exist) |

The page `frontend/expenses.html` (http://localhost:5500/expenses.html, see [The web frontend](#the-web-frontend)) lists the expenses, lets you add, change and delete them (delete asks you to click twice, and the category is chosen from the shared list), and shows how each expense is split. In the form you choose the kind of split: **Equally**, **By percentage** (a percent field for each member) or **By item** (a line for each item, with its price and a box for each member who uses it).

**Business rules:**
- The amount is more than 0.
- Money has cents, not fractions of a cent: 12.505 is not valid.
- The member who paid has to exist.
- The member who paid has to live in the flat on the date of the expense (between their `move_in` and `move_out`, both days included).
- An `equal` split has no percentages. A `percent` split has at least one: each member exists and appears only once, each percent is more than 0 with two decimals at most, and they add up to exactly 100.
- Percentages are only for a `percent` split, and items only for an `item` split. An `item` split has at least one item: each price is more than 0 with cents, each item has at least one member, each member exists and appears only once in the item, and the prices add up to exactly the amount.
- Changing an expense follows the same rules as adding one. If the new data breaks a rule, nothing is changed.

**Errors:** 400 if a rule is broken; 404 if there is no expense with that id; 422 if a field is missing or has the wrong type (for example an empty description, or a `split` that isn't `equal`, `percent` or `item`).

**Depends on:** Members (`paid_by_id` is a foreign key to `members.id`, and the split uses the `move_in` and `move_out` of each member). Settlements uses `load_expenses` (who paid) and `shares(session)` (each member's share) for the balances, and Budgets uses `load_expenses` to add up what was spent in each category.

**Next steps:** a split by income (it would need the income of each member, from Members).

### Bills

**Main entity:** `Bill` — the `bills` table stores the bill ID, category (electricity, water, internet or rent), description, amount, billing period (`period_start` and `period_end`), and `paid_by_id` linking to an existing member.

**Calculated result:** Each member's share of a bill, in proportion to the days they lived in the flat during its billing period. `bill_shares` in `bills/storage.py` works it out, and `GET /api/bills/{bill_id}/shares` returns it. The days are counted from the later of the member's `move_in` and `period_start` to the earlier of their `move_out` and `period_end`, both days included (a member who hasn't moved out counts until `period_end`). It is done in whole cents: each share is rounded down, and the cents left over go one by one to the members whose share lost the most when it was rounded down (if two lost the same, to the one with the smaller id), so the shares always add up to the amount. If no member lived in the flat during the period, the whole bill goes to the member who paid it.

**Endpoints:**
- `POST /api/bills` — creates a bill and saves it to the database (HTTP 201).
- `GET /api/bills` — lists saved bills, most recent billing period first (HTTP 200).

- `GET /api/bills/{bill_id}` - retrieves one bill (HTTP 200).
- `PUT /api/bills/{bill_id}` - updates an existing bill (HTTP 200).
- `DELETE /api/bills/{bill_id}` - deletes a bill (HTTP 204).
- `GET /api/bills/{bill_id}/shares` - returns each member's prorated share (HTTP 200).

**Frontend:** The Bills page is available at `http://localhost:8080/bills.html` when running the application with Docker Compose (`docker compose up -d --build`).

The page uses the shared `style.css`, `config.js`, and `nav.js` files. Users can create, view, edit, and delete bills, as well as see how each bill is split between members.

**Calculated shares:** Each bill is divided proportionally according to the number of days each member lived in the flat during the billing period. The calculation uses integer cents and distributes rounding remainders deterministically, so every bill is allocated exactly to the cent.

**Settlements integration:** Bills are included in settlement balances. The member who paid a bill is credited with its full amount, and each member's prorated share is subtracted from their balance.

**Business rules:**
- Categories: electricity, water, internet and rent.
- Amounts must be positive and cannot have fractions of a cent.
- The billing period end cannot precede its start.
- `paid_by_id` must reference an existing member.
- Money uses `Decimal` in Python and integer cents in the database.

**Errors:**
- HTTP 400 for invalid amounts, billing periods or nonexistent members.
- HTTP 422 for invalid request fields, dates or unsupported categories.

**Depends on:** Members for payer validation and for the `move_in` and `move_out` used to count the days, and the shared SQLAlchemy database.

### Pot

The money the flat keeps together for common things (cleaning products, toilet paper...), and when it is going to run out.

**Main entity:** `PotMovement` (table `pot_movements`). On `date`, the member `member_id` put money into the pot (`amount` is positive) or took money out of it (`amount` is negative), for something described in `description`. The balance is not saved: it is the sum of all the movements.

**Calculated result**, worked out each time it is asked for (it isn't saved, so it is always right after a change or a delete):
- The balance: everything put in minus everything taken out.
- The day the pot runs out, predicted like this:
  1. Spending: we look at the last 30 days, today included, and add up the money taken out. If the pot is newer than that, we look at the days after its first day: the money of the first day is the money the pot started with, not money that came in.
  2. Top-ups: money is usually put in once a month, so 30 days can have a deposit or not by chance. That is why the money put in is counted over the last 90 days (also from the day after the first day if the pot is newer). Its average is also shown per month.
     Here "per month" means 30 days, so the average doesn't depend on which month it is.
  3. Each one is divided by its days, to get an average per day. The pot loses `spending per day - top-ups per day` every day. If that is 0 or less, the pot is not shrinking, so it doesn't run out.
  4. If not, the balance lasts `balance / that average` days, rounded down. The day it runs out is today plus those days.
  5. With less than 7 days of history there is no prediction.

  For example: the pot has 550.00. In the last 30 days 150.00 were taken out (5.00 a day), and in the last 90 days 200.00 were put in (66.67 a month, 2.22 a day). The pot loses 2.78 a day, so it runs out in 198 days. Without those top-ups it would lose 5.00 a day and last only 110 days. Movements after today don't count, because they haven't happened yet.
- The alert: `runs_out_soon` is true when the pot lasts 7 days or less (`days_left`).

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/pot` | Put money into the pot (positive amount) or take it out (negative amount) |
| `GET /api/pot` | List the movements, the newest first |
| `GET /api/pot/balance` | The balance and the prediction of when the pot runs out |
| `GET /api/pot/{id}` | One movement (404 if it doesn't exist) |
| `PUT /api/pot/{id}` | Change a movement: send the whole movement again, like in `POST` (404 if it doesn't exist) |
| `DELETE /api/pot/{id}` | Delete a movement (204, or 404 if it doesn't exist) |

`GET /api/pot/balance` answers for example:

    {"balance": "210.00", "status": "shrinking", "run_out_date": "2027-02-18", "daily_outflow": "3.00", "monthly_topups": "0.00", "days_left": 70, "runs_out_soon": false}

`status` is `shrinking`, `not_shrinking` (`run_out_date`, `daily_outflow` and `days_left` are `null`: the pot doesn't run out) or `not_enough_data` (less than 7 days of history, so also `null`, and `monthly_topups` too). `daily_outflow` is what the pot loses each day after counting the top-ups, and `monthly_topups` is the money put in each month, on average. `runs_out_soon` is the alert: it is `true` only if the pot lasts 7 days or less.

The page `frontend/pot.html` (http://localhost:8080/pot.html with Docker, see [The web frontend](#the-web-frontend)) shows the balance, the prediction, the money put in every month and a red alert when the pot is about to run out, lists the movements, and lets you add, change and delete them (delete asks you to click twice).

**Business rules:**
- The amount can't be 0.
- Money has cents, not fractions of a cent: 12.505 is not valid.
- The member has to exist.
- The pot can't go below 0. This is checked when adding, when changing and when deleting: a movement can't take out more than there is, a deposit can't be changed to less (or deleted) if that money was already taken out, and a withdrawal can't be changed to a bigger one than the pot has.
- Changing a movement follows the same rules as adding one. If the new data breaks a rule, nothing is changed.

**Errors:** 400 if a rule is broken; 404 if there is no movement with that id; 422 if a field is missing or has the wrong type (for example an empty description or a date that isn't `YYYY-MM-DD`).

**Depends on:** Members (`member_id` is a foreign key to `members.id`). Settlements uses `deposits(session)` and `shares(session)` in `pot/storage.py`: every deposit counts as money its member paid, split between the members living there that day.

**Next steps:** show the alert on the dashboard too, and let the flat choose after how many days it is warned (now always 7).

### Budgets

How much the flat wants to spend in each category every month (for example 150.00 on `food` in December), so that the members can see if they are spending too fast.

**Main entity:** `Budget` (table `budgets`). For the `month` (written `YYYY-MM`), the flat plans to spend at most `amount` in the `category` (the same categories as Expenses, for example `food`). `created_by_id` is the member who created it.
**Calculated result**, worked out each time it is asked for (it isn't saved, so it is always right after a change), in `budgets/progress.py`, without the database:
- **% spent:** what was spent in the category that month, as a percentage of the budget.
- **Expected by now:** what the budget allows for the days of the month that have passed, if the money were spent evenly every day. Today counts as passed.
- **Pace:** `on_track` if what was spent is not more than expected by now, `too_fast` if it is more, `over` if it is more than the whole budget, and `not_started` before the month.
- **Forecast:** what will be spent by the end of the month at the same daily rate.

For example: 310.00 for `food` in December (31 days) is 10.00 a day. On 10 December, with 80.00 spent, that's 25.8 % spent, 100.00 expected by now, pace `on_track`, and a forecast of 248.00 (8.00 a day).

What was spent comes from Expenses: `spent_by_category(session, month)` in `budgets/storage.py` adds up, with `load_expenses()` of Expenses, the expenses of each category whose date is in that month. `GET /api/budgets/progress` gives the result for every budget of a month.

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/budgets` | Add a budget |
| `GET /api/budgets` | List the budgets, the most recent month first, then by category |
| `GET /api/budgets/progress?month=2026-12` | How every budget of that month is going today: its data plus `spent`, `percent_spent`, `expected_by_now`, `forecast` and `pace` (without `month`, the current month) |
| `GET /api/budgets/{id}` | One budget (404 if it doesn't exist) |
| `PUT /api/budgets/{id}` | Change a budget: send the whole budget again, like in `POST` (404 if it doesn't exist) |
| `DELETE /api/budgets/{id}` | Delete a budget (204, or 404 if it doesn't exist) |

The page `frontend/budgets.html` (http://localhost:8080/budgets.html with Docker, see [The web frontend](#the-web-frontend)) lets you add, change and delete budgets (delete asks you to click twice), and shows how every budget of a month is going: what was spent, a progress bar (green on track, orange too fast, red over the budget), the pace and the forecast.

**Business rules:**
- The amount is more than 0.
- Money has cents, not fractions of a cent: 12.505 is not valid.
- The member who created it has to exist.
- Only one budget per category and month: a second `food` budget for `2026-12` is refused.
- Changing a budget follows the same rules as adding one. If the new data breaks a rule, nothing is changed.
- Any budget can be deleted: no other data depends on it. After deleting it, a budget for the same category and month can be added again.

**Errors:** 400 if a rule is broken; 404 if there is no budget with that id; 422 if a field is missing or has the wrong type (for example an empty category, or a month that isn't `YYYY-MM`, like `2026-13`).

**Depends on:** Members (`created_by_id` is a foreign key to `members.id`). In M3 it also reads Expenses, to add up what was spent.

**Next steps (M4):** alerts when a category goes over its pace.

### Settlements

Payments between members to settle up, and which ones are overdue.

**Main entity:** `Settlement` (table `settlements`). `from_member_id` pays `amount` to `to_member_id` by `due_date`. `sent_on` is the day the payer says they sent it, and `received_on` is the day the receiver says it arrived. Both are empty until then.

**Calculated result**, worked out each time the API answers, with today's date:
- `status`: `pending` (nothing yet), `sent` or `received`.
- `days_left` and `days_overdue`: counted from the due date until the money is received. After that, both are `null`.
- `GET /api/settlements/overdue`: the settlements not received by their due date, the most late first.
- The **balances**: what each member is owed (+) or owes (-). Balance = what they paid − their share, in Expenses, Bills and the Pot, plus the settlements already **received**. They always add up to 0.
- The **minimum transfers** that leave everybody even, with a greedy method: the member who owes the most pays the member who is owed the most, as much as possible. At least one of the two ends up even each time, so with n members there are at most n − 1 transfers. If two members owe (or are owed) the same, the lowest id goes first.

**Endpoints:**

| Method and route | What it does |
|---|---|
| `POST /api/settlements` | Create a pending settlement |
| `GET /api/settlements` | List the settlements, the ones due first at the top |
| `GET /api/settlements/overdue` | The overdue settlements, the most late first |
| `GET /api/settlements/balances` | The balance of every member |
| `POST /api/settlements/transfers` | Create the minimum transfers as pending settlements, body `{"due_date": "YYYY-MM-DD"}` (201, an empty list if everybody is even) |
| `GET /api/settlements/{id}` | One settlement (404 if it doesn't exist) |
| `POST /api/settlements/{id}/sent` | The payer marks it as sent, body `{"date": "YYYY-MM-DD"}` |
| `POST /api/settlements/{id}/received` | The receiver marks it as received, body `{"date": "YYYY-MM-DD"}` |
| `PUT /api/settlements/{id}` | Change a pending settlement: send the whole settlement again, like in `POST` (404 if it doesn't exist) |
| `DELETE /api/settlements/{id}` | Delete a pending settlement |

The page `frontend/settlements.html` (http://localhost:8080/settlements.html with Docker, see [The web frontend](#the-web-frontend)) shows the balances, creates the minimum transfers with the due date you choose, and lists the transfers with their status (overdue ones in red). From the list you can mark a transfer as sent or received, and delete a pending one (delete asks you to click twice).

**Business rules:**
- What counts is the day the money **arrives**, not the day it is sent: the receiver needs to be able to use the money. So a settlement that was sent but not received can be overdue.
- A settlement can be marked as received without being marked as sent first (for example, cash). Then `sent_on` stays empty: the receiver agrees with the day it arrived.
- The due date is the last day to receive the money. It is overdue from the next day.
- Only a pending settlement can be changed or deleted. Once money was sent or received, the record stays as it is, so that the history is right. Changing it follows the same rules as creating it; if the new data breaks a rule, nothing is changed.
- The balances only count the settlements that were **received**. To create new transfers, the settlements not received yet also count, because they are already planned: asking for the transfers twice doesn't create them twice.
- The Pot counts like a shared expense (agreed with the Pot owner): every deposit is money its member paid, split equally between the members who lived in the flat that day. Money taken out of the pot doesn't count: it is spent on flat things, with money that already belongs to everybody.
- The user chooses the due date of the transfers. It can't be in the past.

**Errors (400):** the amount is 0 or less or has more than two decimals; a member doesn't exist; a member pays themselves; a date is in the future; it is received before it was sent; it is marked as sent or received twice; a settlement that isn't pending is changed or deleted; the due date of the transfers is in the past.

**Depends on:** Members (both members are foreign keys to `members.id`); Expenses (`load_expenses` and `shares`), Bills (`load_bills` and `shares`) and Pot (`deposits` and `shares`) for the balances.

**Next steps (M4):** a penalty for late payments; partial payments.

### Dashboard

Owner: Juan (shared job: Frontend shell and dashboard). It has no table of its own: `src/splitpay/dashboard/storage.py` builds it from the `storage.py` of every module, the same way Settlements uses `shares(session)`.

**Calculated result:** the summary of the month of today, worked out each time it is asked for:

| Field | From | What it is |
|---|---|---|
| `members_living` | Members (`days_per_member`) | how many members lived in the flat at least one day this month |
| `spent` | Expenses (`load_expenses`) | the total of the expenses of this month |
| `bills` | Bills (`load_bills`) | the total of the bills whose period starts this month |
| `pot_balance`, `pot_run_out_date`, `pot_runs_out_soon` | Pot (`pot_balance`) | the money in the pot, when it runs out, and the alert |
| `budgets_at_risk` | Budgets (`progress_of_month`) | the categories of this month whose pace is `too_fast` or `over` |
| `balances` | Settlements (`balances`) + Members | what each member is owed (+) or owes (-), with their name |
| `overdue` | Settlements (`overdue_settlements`) | how many payments are late |

**Endpoint:** `GET /api/dashboard`, for example `{"month": "2026-12", "members_living": 2, "spent": "50.00", ..., "overdue": 1}`. Amounts are text with two decimals, like in every module.

The home page `frontend/index.html` shows it as six cards, one per module (each one a link to its page), and a table of who owes whom. What needs attention is in red: the pot runs out soon, a budget goes too fast or is over, late payments, or a member who owes money.

**Tests:** `tests/dashboard/test_api.py` fills every module with data in December and November, and checks that only December counts.

## How to start the API

    uv sync
    uv run fastapi dev src/splitpay/main.py

Then open http://127.0.0.1:8000/docs to try the endpoints.

## The web frontend

The pages of the app are in `frontend/`, as plain HTML, CSS and JavaScript files, served on their own:

    frontend/
        index.html   -> the home page: the dashboard of the month, and the list of modules
        index.js     -> the code of the dashboard (GET /api/dashboard)
        config.js    -> API_BASE, the address of the API (the only line to change when the API moves)
        style.css    -> the common style of every page
        nav.js       -> the navigation bar, the same on every page
        members.html -> the Members page: the example to follow for the page of your module
        pot.html     -> the Pot page
        pot.js       -> the code of the Pot page

To run it, start the API (above) and, in another terminal:

    uv run python -m http.server 5500 --directory frontend

Then open http://localhost:5500. The API allows that origin (`CORS_ORIGINS` in `settings.py`).

**To add the page of your module**, create `frontend/<module>.html` (for example `budgets.html`) with the same `<head>` as `index.html`: it loads `style.css`, `config.js` and `nav.js`, so it has the common look and the navigation bar. Call the API with `fetch(API_BASE + "/<module>")`, never with a fixed address. The navigation already links to every module, in `PAGES` in `nav.js`.

## How to start the app with Docker

`docker compose up` starts the whole app in containers: the API (`api`), a PostgreSQL database (`db`) and the web frontend (`web`, the nginx image of `Dockerfile.frontend`, the same image that runs in Azure). You only need [Docker Desktop](https://www.docker.com/products/docker-desktop/); Python and uv are inside the image.

1. Create your `.env` from the example, and change the password in it:

        cp .env.example .env

2. Build the images and start everything:

        docker compose up --build

3. Open the app at http://localhost:8080 (the frontend, served by nginx). The page calls the API through nginx, at http://localhost:8080/api, the same as in Azure. The API is also at http://localhost:8000/api, and its documentation at http://localhost:8000/docs. If you change a file in `frontend/`, run `docker compose up --build` again: the pages are copied into the image.

Stop it with `Ctrl+C`, or with `docker compose down` from another terminal. The data stays in the `pgdata` volume, so it is still there the next time you start. `docker compose down -v` deletes the volume and all the data.

**If the tables changed** (a module added a column or a new table), an old `pgdata` volume still has the old tables, because `create_tables()` only creates the tables that don't exist yet; it doesn't change them. Until we add migrations, start again with an empty database:

    docker compose down -v
    docker compose up --build

**Configuration:** the settings come from environment variables, read in `src/splitpay/settings.py`. Each one has a default, so `uv run fastapi dev` keeps working without Docker, with SQLite.

| Variable | What it is | Default (without Docker) | In Docker |
|---|---|---|---|
| `DATABASE_URL` | Where the database is | `sqlite:///splitpay.db` | PostgreSQL in the `db` container (set in `compose.yaml`) |
| `CORS_ORIGINS` | The web pages (origins) allowed to call the API from a browser, separated by commas | `http://localhost:5500,http://127.0.0.1:5500` | `http://localhost:8080,http://127.0.0.1:8080`, the frontend served by nginx (set in `compose.yaml`) |
| `API_UPSTREAM` | Where nginx (the `web` service) sends the browser's `/api` requests | — | `http://api:8000`, the `api` service (set in `compose.yaml`). In Azure, the API's Container App: only this value changes |
| `POSTGRES_PASSWORD` | The password of the database | — | From your `.env`. Never commit `.env`, only `.env.example` |

**Files:** `Dockerfile` (the image of the API), `.dockerignore` (what stays out of it), `Dockerfile.frontend` (the image of the frontend: nginx with `frontend/` and the `/api` proxy of `deploy/`), `Dockerfile.frontend.dockerignore` (what stays out of it), `compose.yaml` (the services: `api`, `db` and `web`) and `.env.example` (the variables you have to set).

## Deployment on Azure

The product runs on Azure, in the team's resource group, in West Europe. The infrastructure is written as code in `deploy/` (Bicep), so it can be created again the same way.

**Addresses**

- Frontend: https://splitpay-web-g1.proudtree-5213739f.westeurope.azurecontainerapps.io
- API: https://splitpay-api-g1.proudtree-5213739f.westeurope.azurecontainerapps.io (the endpoints at [/docs](https://splitpay-api-g1.proudtree-5213739f.westeurope.azurecontainerapps.io/docs))

```mermaid
flowchart LR
    user["Browser"] -- "HTTPS" --> web["Container App splitpay-web-g1<br/>nginx: frontend/ and /api proxy"]
    user -- "HTTPS (its own public address)" --> api
    web -- "/api (inside the environment)" --> api["Container App splitpay-api-g1<br/>FastAPI"]
    api -- "DATABASE_URL (a secret)" --> sql[("Azure SQL Database<br/>serverless")]
    gha["GitHub Actions"] -- "az acr build" --> acr["Container Registry<br/>splitpay-api, splitpay-web images"]
    acr -- "images" --> web & api
```

**The Azure resources**

| Resource | Name | Tier and size | What it does |
|---|---|---|---|
| Container App (API) | `splitpay-api-g1` | Consumption, 0.5 vCPU, 1 GiB, 0 to 1 replicas | Runs the FastAPI image. External ingress on port 8000, so it has its own public address. |
| Container App (frontend) | `splitpay-web-g1` | Consumption, 0.25 vCPU, 0.5 GiB, 0 to 1 replicas | Runs the nginx image of the Compose `web` service: serves `frontend/` and passes `/api` to the API. External ingress on port 80. |
| Container Apps environment | `smd-g1-env` | Consumption workload profile | The shared environment of the two apps. |
| Container Registry | `smdg16rv5d7vazt2mg` | Basic (10 GB included) | Stores the images `splitpay-api` and `splitpay-web`. |
| Azure SQL Database | `splitpay-free` on `smd-g1-sql-…` | General Purpose serverless, Gen5, 0.5 to 2 vCores, on the **free offer** (`useFreeLimit`), auto-pause when nobody uses it | The database, as Alberto asked: it pauses by itself when nobody uses it. The API's `DATABASE_URL` secret points to `splitpay-free`. |
| Managed identity | (university-managed) | — | Lets the Container Apps pull the images from the registry, without passwords. |

**How it is deployed**

1. `deploy/main.bicep` creates the registry, the environment and the database (`infra.bicep` and `sql.bicep`). The database password is a `@secure()` parameter given at deployment time.
2. `The CI workflow` (.github/workflows/ci.yml) runs Ruff, Python tests and PostgreSQL tests. After successful tests on main, GitHub Actions uses Azure OIDC to build both Docker images, tagged with the commit SHA. It automatically deploys the images to both Azure Container Apps and verifies that the API and frontend proxy respond. The separate azure-images.yml workflow remains available for manual image publishing.
3. `deploy/apps.bicep` creates the two Container Apps with those images. The API gets `DATABASE_URL` as a Container Apps secret; the frontend gets `API_UPSTREAM`, and `deploy/40-render-config.sh` writes `config.js` with `API_BASE = "/api"`, so the browser calls the API through nginx and doesn't need CORS.

**Azure SQL firewall**

The course deployment allows Azure services to connect to Azure SQL using the allow-azure firewall rule (0.0.0.0 to 0.0.0.0). The rule is created with az sql server firewall-rule create on server smd-g1-sql-6rv5d7vazt2mg.
This also permits connection attempts from other Azure customers' resources. SQL authentication remains required, and production deployments should use more restrictive networking.

**No secrets in the repository:** the database password and `DATABASE_URL` only exist in Azure (a secure parameter and a Container Apps secret), and GitHub uses OIDC with the identifiers in repository variables (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`), which are not secrets.

**What it costs** (pay-as-you-go prices for West Europe, from the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices), in USD, December 2026)

| Resource | How it is charged | Price | Estimate per month |
|---|---|---|---|
| Container Apps (both) | Per second of vCPU and memory while a replica runs, plus requests. Both have 0 minimum replicas, so they stop when nobody uses them. Every subscription has a free monthly grant of 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests | — | 0 (inside the free grant) |
| Container Registry | Basic tier, 10 GB included | 0.1666 per day | 5.07 |
| Image builds (`az acr build`) | Per second of build | 0.0001 per vCPU-second | 0.04 per run of the workflow (both images, about 6 minutes) |
| Azure SQL Database | The [free offer](https://learn.microsoft.com/azure/azure-sql/database/free-offer): every month, 100,000 vCore-seconds, 32 GB of data and 32 GB of backups are free. With `freeLimitExhaustionBehavior: AutoPause`, if the free limits run out the database pauses until next month instead of charging | 0 | 0 |
| **Total** | | | **about 5 USD a month** (only the registry) |

To keep the cost low: the Container Apps scale to 0 by themselves and the database pauses by itself, so nothing has to be stopped by hand. The registry is the only cost that runs every day, even when nobody uses the app. 100,000 vCore-seconds are about 55 hours a month at 0.5 vCore, which is enough for a course project.

## How to run the tests

    uv run pytest
    uv run ruff check .
    uv run ruff format --check .
