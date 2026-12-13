// The home page: the dashboard, one summary of the month that combines all the
// modules (GET /api/dashboard). API_BASE comes from config.js.

const statusText = document.getElementById("dashboard-status");

// Shows money with the euro sign. The API sends it as text with two decimals
// ("12.50"), so we show it as it comes, never through Number().
function euros(amount) {
  return `${amount} €`;
}

// Writes a text into the element with that id. textContent, never innerHTML.
function show(id, text, className) {
  const element = document.getElementById(id);
  element.textContent = text;
  if (className) element.className = `value ${className}`;
}

// The Pot card: the balance, and when it runs out (in red if it is soon).
function showPot(data) {
  show("pot-balance", euros(data.pot_balance), data.pot_runs_out_soon ? "warn" : "");
  const note = document.getElementById("pot-note");
  if (data.pot_run_out_date === null) {
    note.textContent = "It isn't running out";
  } else {
    note.textContent = `Runs out on ${data.pot_run_out_date}`;
  }
  note.className = data.pot_runs_out_soon ? "note warn" : "note";
}

// The Budgets card: how many categories go too fast or are over, and which.
function showBudgets(data) {
  const atRisk = data.budgets_at_risk;
  show("budgets-count", String(atRisk.length), atRisk.length > 0 ? "warn" : "");
  const note = document.getElementById("budgets-note");
  note.textContent = atRisk.length > 0 ? atRisk.join(", ") : "All on track";
}

// The table of balances: + the others owe them (green), - they owe (red).
function showBalances(balances) {
  const tbody = document.getElementById("balances");
  tbody.replaceChildren();
  for (const member of balances) {
    const tr = document.createElement("tr");
    const name = document.createElement("td");
    name.textContent = member.name;
    const balance = document.createElement("td");
    balance.textContent = euros(member.balance);
    // The balance is text like "-12.50": we only look at its sign.
    if (member.balance.startsWith("-")) {
      balance.className = "num warn";
    } else if (member.balance !== "0.00") {
      balance.className = "num owed";
    } else {
      balance.className = "num";
    }
    tr.append(name, balance);
    tbody.append(tr);
  }
  const hasBalances = balances.length > 0;
  document.getElementById("balances-title").hidden = !hasBalances;
  document.getElementById("balances-table").hidden = !hasBalances;
}

async function loadDashboard() {
  try {
    const response = await fetch(API_BASE + "/dashboard");
    if (!response.ok) {
      throw new Error(`${response.status} ${response.statusText}`);
    }
    const data = await response.json();

    document.getElementById("dashboard-title").textContent = `This month (${data.month})`;
    show("members-living", String(data.members_living));
    show("spent", euros(data.spent));
    show("bills", euros(data.bills));
    showPot(data);
    showBudgets(data);
    show("overdue", String(data.overdue), data.overdue > 0 ? "warn" : "");
    showBalances(data.balances);

    statusText.hidden = true;
    document.getElementById("cards").hidden = false;
  } catch (error) {
    statusText.textContent = `No answer from the API at ${API_BASE} (${error.message}).`;
    statusText.className = "error";
  }
}

loadDashboard();
