// The Budgets page: the form to add or change a budget, and how every budget of
// a month is going (GET /api/budgets/progress). API_BASE comes from config.js,
// which the page loads first: it is the address of the API.

// We find the parts of the page we are going to change, once, at the start.
const form = document.getElementById("budget-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const formError = document.getElementById("form-error");
const listError = document.getElementById("list-error");
const createdBy = document.getElementById("created-by");
const monthInput = document.getElementById("month");

// The id of the budget we are changing, or null when we are adding a new one.
let editingId = null;

// The words shown for each pace that the API sends.
const PACE = {
  not_started: "Not started",
  on_track: "On track",
  too_fast: "Too fast",
  over: "Over budget",
};

// Both month fields start with this month: "2026-12".
const thisMonth = new Date().toISOString().slice(0, 7);
monthInput.value = thisMonth;
form.month.value = thisMonth;

// Makes one cell of a table with a text. textContent (not innerHTML) is safer:
// the text is always shown as text, never run as HTML.
function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

// Shows money with the euro sign. The API sends it as text with two decimals
// ("150.00"), so we show that text as it is: no Number(), no float.
function euros(amount) {
  return `${amount} €`;
}

// Gets the error message the API sent back. A 400 or 404 has one message
// (detail is a text); a 422 has a list, and each problem says its field.
async function errorText(response) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail.map(d => `${d.loc.at(-1)}: ${d.msg}`).join(", ");
    }
  } catch {}
  return `Something went wrong (error ${response.status}). Try again.`;
}

// Reads the members and fills the "Created by" list with their names.
async function loadMembers() {
  const response = await fetch(API_BASE + "/members");
  const members = await response.json();
  createdBy.replaceChildren();
  for (const m of members) {
    const option = document.createElement("option");
    option.value = m.id;
    option.textContent = m.name;
    createdBy.append(option);
  }
  if (members.length === 0) {
    formError.textContent = "Add the members first, on the Members page.";
  }
}

// The progress cell: a bar filled up to the % spent (at most full), and the %.
function progressCell(b) {
  const td = document.createElement("td");
  td.className = "progress";
  const bar = document.createElement("div");
  bar.className = "bar";
  const fill = document.createElement("span");
  // Number() only to size the bar; the text shown is the one the API sent.
  fill.style.width = `${Math.min(Number(b.percent_spent), 100)}%`;
  fill.className = b.pace;
  bar.append(fill);
  const percent = document.createElement("small");
  percent.textContent = `${b.percent_spent} %`;
  td.append(bar, percent);
  return td;
}

// Reads how every budget of the chosen month is going, and draws one row each.
async function loadProgress() {
  const tbody = document.getElementById("budgets");
  listError.textContent = "";
  const response = await fetch(
    `${API_BASE}/budgets/progress?month=${monthInput.value}`
  );
  tbody.replaceChildren();
  if (!response.ok) {
    listError.textContent = await errorText(response);
    return;
  }
  const budgets = await response.json();
  if (budgets.length === 0) {
    const tr = document.createElement("tr");
    const td = cell("No budgets for this month yet. Add one above.", "empty");
    td.colSpan = 7;
    tr.append(td);
    tbody.append(tr);
    return;
  }
  for (const b of budgets) {
    const tr = document.createElement("tr");
    tr.append(
      cell(b.category),
      cell(euros(b.amount), "num"),
      cell(euros(b.spent), "num"),
      progressCell(b),
      cell(PACE[b.pace], `pace ${b.pace}`),
      cell(euros(b.forecast), "num"),
    );
    const actions = document.createElement("td");
    actions.className = "actions";
    const edit = document.createElement("button");
    edit.textContent = "Change";
    edit.onclick = () => startEditing(b);
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.className = "danger";
    del.onclick = () => deleteBudget(b, del);
    actions.append(edit, del);
    tr.append(actions);
    tbody.append(tr);
  }
}

// Puts a budget in the form, to change it.
function startEditing(b) {
  editingId = b.id;
  form.category.value = b.category;
  form.month.value = b.month;
  form.amount.value = b.amount;
  form.created_by_id.value = b.created_by_id;
  formTitle.textContent = `Change the ${b.category} budget`;
  submitBtn.textContent = "Save changes";
  cancelBtn.hidden = false;
  formError.textContent = "";
  form.scrollIntoView({ behavior: "smooth" });
}

// Goes back to adding a new budget.
function stopEditing() {
  editingId = null;
  form.reset();
  form.month.value = monthInput.value;
  formTitle.textContent = "Add a budget";
  submitBtn.textContent = "Add budget";
  cancelBtn.hidden = true;
}

// Deletes a budget. The first click asks to click again, so nothing is deleted
// by mistake.
async function deleteBudget(b, button) {
  if (button.dataset.confirm !== "yes") {
    button.dataset.confirm = "yes";
    button.textContent = "Click again to delete";
    setTimeout(() => {
      button.dataset.confirm = "";
      button.textContent = "Delete";
    }, 3000);
    return;
  }
  const response = await fetch(`${API_BASE}/budgets/${b.id}`, { method: "DELETE" });
  if (!response.ok) listError.textContent = await errorText(response);
  if (editingId === b.id) stopEditing();
  await loadProgress();
}

// Sends the form: POST to add a budget, or PUT to change the one being edited.
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formError.textContent = "";
  // The JSON the API expects, the same as NewBudget in schemas.py.
  const body = {
    category: form.category.value,
    month: form.month.value,
    amount: form.amount.value,
    created_by_id: Number(form.created_by_id.value),
  };
  const url = editingId ? `${API_BASE}/budgets/${editingId}` : `${API_BASE}/budgets`;
  const response = await fetch(url, {
    method: editingId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    formError.textContent = await errorText(response);
    return;
  }
  // Show the month of the budget that was just saved.
  monthInput.value = body.month;
  stopEditing();
  await loadProgress();
});

cancelBtn.onclick = stopEditing;
monthInput.addEventListener("change", loadProgress);

loadMembers();
loadProgress();
