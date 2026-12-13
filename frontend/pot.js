// The Pot page: the balance and the prediction, the list of movements, and the
// form to add or change one. API_BASE comes from config.js, which the page loads
// first: it is the address of the API.

// We find the parts of the page we are going to change, once, at the start.
const form = document.getElementById("pot-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const formError = document.getElementById("form-error");
const listError = document.getElementById("list-error");
const memberSelect = document.getElementById("member");
const balanceText = document.getElementById("balance");
const predictionText = document.getElementById("prediction");
const topupsText = document.getElementById("topups");
const alertText = document.getElementById("alert");

// The id of the movement we are changing, or null when we are adding a new one.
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

// Reads the members from the API and fills the "Member" list with their names.
async function loadMembers() {
  const response = await fetch(API_BASE + "/members");
  const members = await response.json();
  names = {};
  memberSelect.replaceChildren();
  for (const m of members) {
    names[m.id] = m.name;
    // Each option shows the name, and its value is the id that the API needs.
    const option = document.createElement("option");
    option.value = m.id;
    option.textContent = m.name;
    memberSelect.append(option);
  }
  // With no members, a movement can't be added: we say so in the form.
  if (members.length === 0) {
    formError.textContent = "Add the members first, on the Members page.";
  }
}

// Reads the balance and the prediction from the API and writes them on the page.
async function loadBalance() {
  const response = await fetch(API_BASE + "/pot/balance");
  alertText.hidden = true;  // the alert is hidden until we know the pot is about to run out
  topupsText.textContent = "";
  if (!response.ok) {
    predictionText.textContent = await errorText(response);
    return;
  }
  // {balance, status, run_out_date, daily_outflow, monthly_topups, days_left, runs_out_soon}
  const pot = await response.json();
  balanceText.textContent = euros(pot.balance);
  // The status says if there is a prediction, and which one.
  if (pot.status === "shrinking") {
    predictionText.textContent =
      `At this pace the pot runs out on ${pot.run_out_date} (it loses about ${euros(pot.daily_outflow)} a day).`;
  } else if (pot.status === "not_shrinking") {
    predictionText.textContent = "The pot is not losing money, so it doesn't run out.";
  } else {
    predictionText.textContent = "Not enough history yet to say when it runs out (it needs at least 7 days).";
  }
  // The money put in every month is already counted in the prediction. The API sends
  // it as text ("66.67"), and null if there is no prediction.
  if (pot.monthly_topups !== null) {
    topupsText.textContent = Number(pot.monthly_topups) > 0
      ? `On average ${euros(pot.monthly_topups)} is put in every month (the last 90 days), and the prediction counts it.`
      : "Nobody put money in during the last 90 days, so the prediction only looks at what is taken out.";
  }
  // The alert: the API says if the pot lasts 7 days or less.
  if (pot.runs_out_soon) {
    alertText.hidden = false;
    alertText.textContent = pot.days_left === 0
      ? "Careful: the pot runs out today!"
      : `Careful: the pot runs out in ${pot.days_left} day(s), on ${pot.run_out_date}. Time to put money in!`;
  }
}

// Reads the movements from the API and draws one row for each one.
async function loadMovements() {
  const tbody = document.getElementById("movements");
  const response = await fetch(API_BASE + "/pot");
  const movements = await response.json();
  tbody.replaceChildren();  // removes the old rows
  if (movements.length === 0) {
    const tr = document.createElement("tr");
    const td = cell("No movements yet. Add the first one above.", "empty");
    td.colSpan = 5;  // one cell as wide as the 5 columns
    tr.append(td);
    tbody.append(tr);
  }
  for (const m of movements) {
    const tr = document.createElement("tr");
    // names[m.member_id] turns the id into the name; ?? uses the id if the name is missing.
    // A movement with a negative amount is money taken out, so it gets the red style.
    const out = Number(m.amount) < 0;
    tr.append(
      cell(m.date, "num"),
      cell(m.description),
      cell(names[m.member_id] ?? `Member ${m.member_id}`),
      cell(euros(m.amount), out ? "num out" : "num"),
    );
    // The two buttons of the row: change it, delete it.
    const actions = cell("", "actions");
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.onclick = () => startEditing(m);
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.className = "danger";
    del.onclick = () => deleteMovement(m, del);
    actions.append(edit, del);
    tr.append(actions);
    tbody.append(tr);
  }
}

// Puts the data of a movement in the form, to change it.
function startEditing(m) {
  editingId = m.id;
  form.date.value = m.date;
  form.description.value = m.description;
  form.amount.value = m.amount;
  form.member_id.value = m.member_id;
  formTitle.textContent = `Change "${m.description}"`;
  submitBtn.textContent = "Save changes";
  cancelBtn.hidden = false;  // shows the Cancel button
  formError.textContent = "";
  form.description.focus();  // puts the cursor in the description
}

// Leaves the form ready to add a new movement again.
function stopEditing() {
  editingId = null;
  form.reset();  // empties the fields
  form.date.value = new Date().toISOString().slice(0, 10);
  formTitle.textContent = "Add a movement";
  submitBtn.textContent = "Add movement";
  cancelBtn.hidden = true;
}

// Deletes a movement. The first click only asks to confirm, so nobody deletes by mistake.
async function deleteMovement(m, button) {
  if (button.dataset.confirm !== "yes") {
    button.dataset.confirm = "yes";
    button.textContent = "Click again to delete";
    // After 3 seconds without a second click, the button goes back to normal.
    setTimeout(() => { button.dataset.confirm = ""; button.textContent = "Delete"; }, 3000);
    return;
  }
  listError.textContent = "";
  const response = await fetch(`${API_BASE}/pot/${m.id}`, { method: "DELETE" });
  // The API says no (400) if the pot would go below 0 without this movement.
  if (!response.ok) listError.textContent = await errorText(response);
  if (response.ok && editingId === m.id) stopEditing();
  await refresh();
}

// When the form is sent: POST to add a new movement, or PUT to change one.
form.addEventListener("submit", async (event) => {
  event.preventDefault();  // stops the browser from reloading the page
  formError.textContent = "";
  // The JSON the API expects, the same as NewPotMovement in schemas.py.
  const body = {
    date: form.date.value,
    description: form.description.value,
    amount: form.amount.value,  // sent as text, like "-12.50", so no decimals are lost
    member_id: Number(form.member_id.value),
  };
  const response = await fetch(editingId ? `${API_BASE}/pot/${editingId}` : API_BASE + "/pot", {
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
  await refresh();
});

cancelBtn.onclick = stopEditing;

// The balance changes with every movement, so we read both again.
async function refresh() {
  await loadMovements();
  await loadBalance();
}

// At the start: first the members (to know their names), then the movements and the balance.
async function start() {
  await loadMembers();
  await refresh();
}
start();
