// The Expenses page: the list of expenses, the form to add or change one, and
// the split of each expense. API_BASE comes from config.js, which the page loads
// first: it is the address of the API.

// We find the parts of the page we are going to change, once, at the start.
const form = document.getElementById("expense-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const formError = document.getElementById("form-error");
const listError = document.getElementById("list-error");
const paidBy = document.getElementById("paid-by");

// The id of the expense we are changing, or null when we are adding a new one.
let editingId = null;
// The names of the members, by id: {1: "Ana", 2: "Ben"}. The list shows names, not ids.
let names = {};

// The date field starts with today's date. toISOString gives "2026-12-07T..."
// and slice(0, 10) keeps only the first 10 letters: "2026-12-07".
form.date.value = new Date().toISOString().slice(0, 10);

// Makes one cell of a table with a text. textContent (not innerHTML) is safer:
// the text is always shown as text, never run as HTML.
function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

// Shows money with the euro sign: "12.50" -> "12.50 €". The API already sends
// it as text with two decimals, so we show that text as it is: no Number(),
// which could change the decimals.
function euros(amount) {
  return `${amount} €`;
}

// Gets the error message the API sent back. A 400 has one message (detail is
// a text); a 422 from Pydantic has a list of messages.
async function errorText(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    // d.loc is where the error is, for example ["body", "amount"]: the last part is
    // the name of the field, so the message says which field is wrong.
    if (Array.isArray(body.detail)) {
      return body.detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join(", ");
    }
  } catch {}
  return `Something went wrong (error ${response.status}). Try again.`;
}

// Reads the members from the API and fills the "Paid by" list with their names.
async function loadMembers() {
  const response = await fetch(API_BASE + "/members");
  const members = await response.json();
  names = {};
  paidBy.replaceChildren();
  for (const m of members) {
    names[m.id] = m.name;
    // Each option shows the name, and its value is the id that the API needs.
    const option = document.createElement("option");
    option.value = m.id;
    option.textContent = m.name;
    paidBy.append(option);
  }
  // With no members, an expense can't be added: we say so in the form.
  if (members.length === 0) {
    formError.textContent = "Add the members first, on the Members page.";
  }
}

// Reads the expenses from the API and draws one row for each one.
async function loadExpenses() {
  const tbody = document.getElementById("expenses");
  const response = await fetch(API_BASE + "/expenses");
  const expenses = await response.json();
  tbody.replaceChildren();  // removes the old rows
  if (expenses.length === 0) {
    const tr = document.createElement("tr");
    const td = cell("No expenses yet. Add the first one above.", "empty");
    td.colSpan = 6;  // one cell as wide as the 6 columns
    tr.append(td);
    tbody.append(tr);
  }
  for (const e of expenses) {
    const tr = document.createElement("tr");
    // names[e.paid_by_id] turns the id into the name; ?? uses the id if the name is missing.
    tr.append(
      cell(e.date, "num"),
      cell(e.description),
      cell(e.category),
      cell(names[e.paid_by_id] ?? `Member ${e.paid_by_id}`),
      cell(euros(e.amount), "num"),
    );
    // The three buttons of the row: see the split, change it, delete it.
    const actions = cell("", "actions");
    const split = document.createElement("button");
    split.textContent = "Split";
    split.onclick = () => toggleSplit(e, tr, split);
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.onclick = () => startEditing(e);
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.className = "danger";
    del.onclick = () => deleteExpense(e, del);
    actions.append(split, edit, del);
    tr.append(actions);
    tbody.append(tr);
  }
}

// Shows or hides, under the expense, how much each member has to pay.
// It uses GET /api/expenses/{id}/shares, the calculated result of the module.
async function toggleSplit(e, tr, button) {
  // If the split is already open (the next row is a split row), we close it.
  if (tr.nextElementSibling?.classList.contains("split")) {
    tr.nextElementSibling.remove();
    button.textContent = "Split";
    return;
  }
  const response = await fetch(`${API_BASE}/expenses/${e.id}/shares`);
  if (!response.ok) {
    listError.textContent = await errorText(response);
    return;
  }
  const shares = await response.json();  // [{member_id: 1, amount: "3.34"}, ...]
  const list = document.createElement("ul");
  for (const s of shares) {
    const li = document.createElement("li");
    li.textContent = `${names[s.member_id] ?? `Member ${s.member_id}`}: ${euros(s.amount)}`;
    list.append(li);
  }
  // A new row under the expense, with one cell as wide as the whole table.
  const splitRow = document.createElement("tr");
  splitRow.className = "split";
  const td = document.createElement("td");
  td.colSpan = 6;
  td.append(list);
  splitRow.append(td);
  tr.after(splitRow);
  button.textContent = "Hide split";
}

// Puts the data of an expense in the form, to change it.
function startEditing(e) {
  editingId = e.id;
  form.date.value = e.date;
  form.description.value = e.description;
  form.category.value = e.category;
  form.amount.value = e.amount;
  form.paid_by_id.value = e.paid_by_id;
  formTitle.textContent = `Change "${e.description}"`;
  submitBtn.textContent = "Save changes";
  cancelBtn.hidden = false;  // shows the Cancel button
  formError.textContent = "";
  form.description.focus();  // puts the cursor in the description
}

// Leaves the form ready to add a new expense again.
function stopEditing() {
  editingId = null;
  form.reset();  // empties the fields
  form.date.value = new Date().toISOString().slice(0, 10);
  formTitle.textContent = "Add an expense";
  submitBtn.textContent = "Add expense";
  cancelBtn.hidden = true;
}

// Deletes an expense. The first click only asks to confirm, so nobody deletes by mistake.
async function deleteExpense(e, button) {
  if (button.dataset.confirm !== "yes") {
    button.dataset.confirm = "yes";
    button.textContent = "Click again to delete";
    // After 3 seconds without a second click, the button goes back to normal.
    setTimeout(() => { button.dataset.confirm = ""; button.textContent = "Delete"; }, 3000);
    return;
  }
  listError.textContent = "";
  const response = await fetch(`${API_BASE}/expenses/${e.id}`, { method: "DELETE" });
  if (!response.ok) listError.textContent = await errorText(response);
  if (editingId === e.id) stopEditing();
  await loadExpenses();
}

// When the form is sent: POST to add a new expense, or PUT to change one.
form.addEventListener("submit", async (event) => {
  event.preventDefault();  // stops the browser from reloading the page
  formError.textContent = "";
  // The JSON the API expects, the same as NewExpense in schemas.py.
  const body = {
    date: form.date.value,
    description: form.description.value,
    category: form.category.value,
    amount: form.amount.value,  // sent as text, like "12.50", so no decimals are lost
    paid_by_id: Number(form.paid_by_id.value),
  };
  const response = await fetch(editingId ? `${API_BASE}/expenses/${editingId}` : `${API_BASE}/expenses`, {
    method: editingId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    // A rule failed (400) or a field is wrong (422): we show the message and keep the form.
    formError.textContent = await errorText(response);
    return;
  }
  stopEditing();
  await loadExpenses();
});

cancelBtn.onclick = stopEditing;

// At the start: first the members (to know their names), then the expenses.
async function start() {
  await loadMembers();
  await loadExpenses();
}
start();
