// The Settlements page: the balances, the form to create the minimum transfers,
// and the list of transfers with their buttons. API_BASE comes from config.js,
// which the page loads first: it is the address of the API.

// We find the parts of the page we are going to change, once, at the start.
const settleForm = document.getElementById("settle-form");
const settleMessage = document.getElementById("settle-message");
const settleError = document.getElementById("settle-error");
const balancesError = document.getElementById("balances-error");
const listError = document.getElementById("list-error");
const paymentDate = document.getElementById("payment-date");

// The names of the members, by id: {1: "Ana", 2: "Ben"}. The tables show names, not ids.
let names = {};

// Today's date as "2026-12-11", in the local time zone ("en-CA" writes dates
// as year-month-day). The two date fields start with it.
const today = new Date().toLocaleDateString("en-CA");
settleForm.due_date.value = today;
paymentDate.value = today;

// Makes one cell of a table with a text. textContent (not innerHTML) is safer:
// the text is always shown as text, never run as HTML.
function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

// A row with one message as wide as the whole table, for example "No transfers yet".
function emptyRow(tbody, text, columns) {
  const tr = document.createElement("tr");
  const td = cell(text, "empty");
  td.colSpan = columns;
  tr.append(td);
  tbody.append(tr);
}

// Shows money with the euro sign: "12.50" -> "12.50 €". The API already sends
// it as text with two decimals, so we show that text as it is: no Number(),
// which could change the decimals.
function euros(amount) {
  return `${amount} €`;
}

// The name of a member, or "Member 3" if the name is missing.
function nameOf(memberId) {
  return names[memberId] ?? `Member ${memberId}`;
}

// Gets the error message the API sent back. A 400 has one message (detail is
// a text); a 422 from Pydantic has a list of messages.
async function errorText(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    // d.loc is where the error is, for example ["body", "due_date"]: the last part
    // is the name of the field, so the message says which field is wrong.
    if (Array.isArray(body.detail)) {
      return body.detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join(", ");
    }
  } catch {}
  return `Something went wrong (error ${response.status}). Try again.`;
}

// Reads the members from the API, to know their names.
async function loadMembers() {
  const response = await fetch(API_BASE + "/members");
  const members = await response.json();
  names = {};
  for (const m of members) names[m.id] = m.name;
}

// 1. Reads the balances and draws one row for each member.
async function loadBalances() {
  const tbody = document.getElementById("balances");
  balancesError.textContent = "";
  const response = await fetch(API_BASE + "/settlements/balances");
  if (!response.ok) {
    balancesError.textContent = await errorText(response);
    return;
  }
  const balances = await response.json();  // [{member_id, balance}, ...]
  tbody.replaceChildren();  // removes the old rows
  if (balances.length === 0) {
    emptyRow(tbody, "No members yet. Add them on the Members page.", 2);
  }
  for (const b of balances) {
    // + : the others owe them (green). - : they owe (red). 0 : they are even.
    // Number() is only to compare with 0; the text shown is the one the API sent.
    const amount = Number(b.balance);
    const color = amount > 0 ? "owed" : amount < 0 ? "owes" : "";
    const text = amount > 0 ? `+${euros(b.balance)}` : euros(b.balance);
    const tr = document.createElement("tr");
    tr.append(cell(nameOf(b.member_id)), cell(text, `num ${color}`));
    tbody.append(tr);
  }
}

// The status of a transfer in words, and red if it is late.
function statusOf(s) {
  if (s.status === "received") return { text: `received on ${s.received_on}`, color: "" };
  const sent = s.status === "sent" ? `sent on ${s.sent_on}, ` : "";
  if (s.days_overdue > 0) {
    return { text: `${sent}overdue · ${s.days_overdue} days late`, color: "owes" };
  }
  const left = s.days_left === 0 ? "due today" : `${s.days_left} days left`;
  return { text: `${sent || "pending · "}${left}`, color: "" };
}

// Makes one button of a row.
function button(text, onClick, className) {
  const b = document.createElement("button");
  b.textContent = text;
  b.onclick = onClick;
  if (className) b.className = className;
  return b;
}

// 3. Reads the transfers and draws one row for each one, with its buttons.
async function loadSettlements() {
  const tbody = document.getElementById("settlements");
  const response = await fetch(API_BASE + "/settlements");
  const settlements = await response.json();
  tbody.replaceChildren();
  if (settlements.length === 0) {
    emptyRow(tbody, 'No transfers yet. Use "Create the transfers" above.', 6);
  }
  for (const s of settlements) {
    const status = statusOf(s);
    const tr = document.createElement("tr");
    tr.append(
      cell(nameOf(s.from_member_id)),
      cell(nameOf(s.to_member_id)),
      cell(euros(s.amount), "num"),
      cell(s.due_date, "num"),
      cell(status.text, status.color),
    );
    // The buttons depend on the status: a received transfer has none,
    // and only a pending one can be deleted (the API says the same).
    const actions = cell("", "actions");
    if (s.status === "pending") {
      actions.append(button("Mark as sent", () => mark(s, "sent")));
    }
    if (s.status !== "received") {
      actions.append(button("Mark as received", () => mark(s, "received")));
    }
    if (s.status === "pending") {
      const del = button("Delete", () => deleteSettlement(s, del), "danger");
      actions.append(del);
    }
    tr.append(actions);
    tbody.append(tr);
  }
}

// Marks a transfer as sent or received, on the date of the "sent and received" field.
async function mark(s, what) {
  listError.textContent = "";
  const response = await fetch(`${API_BASE}/settlements/${s.id}/${what}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ date: paymentDate.value }),
  });
  // For example: "the date can't be in the future".
  if (!response.ok) listError.textContent = await errorText(response);
  await refresh();
}

// Deletes a pending transfer. The first click only asks to confirm, so nobody deletes by mistake.
async function deleteSettlement(s, del) {
  if (del.dataset.confirm !== "yes") {
    del.dataset.confirm = "yes";
    del.textContent = "Click again to delete";
    // After 3 seconds without a second click, the button goes back to normal.
    setTimeout(() => { del.dataset.confirm = ""; del.textContent = "Delete"; }, 3000);
    return;
  }
  listError.textContent = "";
  const response = await fetch(`${API_BASE}/settlements/${s.id}`, { method: "DELETE" });
  if (!response.ok) listError.textContent = await errorText(response);
  await refresh();
}

// 2. When the settle-up form is sent: create the minimum transfers.
settleForm.addEventListener("submit", async (event) => {
  event.preventDefault();  // stops the browser from reloading the page
  settleError.textContent = "";
  settleMessage.textContent = "";
  const response = await fetch(API_BASE + "/settlements/transfers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ due_date: settleForm.due_date.value }),
  });
  if (!response.ok) {
    // For example: "the due date can't be in the past".
    settleError.textContent = await errorText(response);
    return;
  }
  const created = await response.json();
  settleMessage.textContent = created.length === 0
    ? "Nothing to create: everybody is even, or the transfers are already planned."
    : `${created.length} transfer(s) created. They are in the table below.`;
  await refresh();
});

// The balances change when a transfer is received, so we read both again.
async function refresh() {
  await loadBalances();
  await loadSettlements();
}

// At the start: first the members (to know their names), then the rest.
async function start() {
  await loadMembers();
  await refresh();
}
start();
