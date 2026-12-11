// Bills page: list, create, edit, delete, and show each bill's shares.
// API_BASE comes from config.js, loaded before this file.

const form = document.getElementById("bill-form");
const formTitle = document.getElementById("form-title");
const submitBtn = document.getElementById("submit-btn");
const cancelBtn = document.getElementById("cancel-btn");
const formError = document.getElementById("form-error");
const listError = document.getElementById("list-error");
const paidBy = document.getElementById("paid-by");

let editingId = null;
let names = {};

// Use local dates rather than UTC to avoid date changes near midnight.
function today() {
  const d = new Date();
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

form.period_start.value = today();
form.period_end.value = today();

// Create a table cell safely.
function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

function euros(amount) {
  return `${amount} €`;
}

// Extract API error messages, including FastAPI validation errors.
async function errorText(response) {
  try {
    const body = await response.json();

    if (typeof body.detail === "string") {
      return body.detail;
    }

    if (Array.isArray(body.detail)) {
      return body.detail
        .map(d => `${d.loc.at(-1)}: ${d.msg}`)
        .join(", ");
    }
  } catch {
    // The response might not contain JSON.
  }

  return `Something went wrong (error ${response.status}). Try again.`;
}

// Load members into the payer dropdown.
async function loadMembers() {
  const response = await fetch(API_BASE + "/members");

  if (!response.ok) {
    throw new Error(await errorText(response));
  }

  const members = await response.json();

  names = {};
  paidBy.replaceChildren();

  for (const member of members) {
    names[member.id] = member.name;

    const option = document.createElement("option");
    option.value = member.id;
    option.textContent = member.name;

    paidBy.append(option);
  }

  if (members.length === 0) {
    formError.textContent =
      "Add the members first, on the Members page.";
    submitBtn.disabled = true;
  } else {
    submitBtn.disabled = false;
  }
}

// Load and display household bills.
async function loadBills() {
  const tbody = document.getElementById("bills");
  listError.textContent = "";

  const response = await fetch(API_BASE + "/bills");

  if (!response.ok) {
    throw new Error(await errorText(response));
  }

  const bills = await response.json();
  tbody.replaceChildren();

  if (bills.length === 0) {
    const tr = document.createElement("tr");
    const td = cell("No bills yet. Add the first one above.", "empty");

    td.colSpan = 7;
    tr.append(td);
    tbody.append(tr);
    return;
  }

  for (const bill of bills) {
    const tr = document.createElement("tr");

    tr.append(
      cell(bill.period_start, "num"),
      cell(bill.period_end, "num"),
      cell(bill.description),
      cell(bill.category),
      cell(names[bill.paid_by_id] ?? `Member ${bill.paid_by_id}`),
      cell(euros(bill.amount), "num")
    );

    const actions = cell("", "actions");

    // Display the split for the selected bill.
    const split = document.createElement("button");
    split.textContent = "Split";
    split.onclick = () => toggleSplit(bill, tr, split);

    // Edit the selected bill.
    const edit = document.createElement("button");
    edit.textContent = "Edit";
    edit.onclick = () => startEditing(bill);

    // Delete the selected bill.
    const del = document.createElement("button");
    del.textContent = "Delete";
    del.className = "danger";
    del.onclick = () => deleteBill(bill, del);

    actions.append(split, edit, del);
    tr.append(actions);
    tbody.append(tr);
  }
}

// Show or hide one bill's prorated shares.
async function toggleSplit(bill, tr, button) {
  if (tr.nextElementSibling?.classList.contains("split")) {
    tr.nextElementSibling.remove();
    button.textContent = "Split";
    return;
  }

  listError.textContent = "";

  try {
    const response = await fetch(
      `${API_BASE}/bills/${bill.id}/shares`
    );

    if (!response.ok) {
      listError.textContent = await errorText(response);
      return;
    }

    const shares = await response.json();

    const list = document.createElement("ul");

    for (const share of shares) {
      const li = document.createElement("li");

      li.textContent =
        `${names[share.member_id] ?? `Member ${share.member_id}`}: ` +
        euros(share.amount);

      list.append(li);
    }

    const splitRow = document.createElement("tr");
    splitRow.className = "split";

    const td = document.createElement("td");
    td.colSpan = 7;
    td.append(list);

    splitRow.append(td);
    tr.after(splitRow);

    button.textContent = "Hide split";
  } catch (error) {
    listError.textContent = error.message;
  }
}

// Populate the form with a bill's existing information.
function startEditing(bill) {
  editingId = bill.id;

  form.category.value = bill.category;
  form.description.value = bill.description;
  form.amount.value = bill.amount;
  form.period_start.value = bill.period_start;
  form.period_end.value = bill.period_end;
  form.paid_by_id.value = bill.paid_by_id;

  formTitle.textContent = `Change "${bill.description}"`;
  submitBtn.textContent = "Save changes";
  cancelBtn.hidden = false;
  formError.textContent = "";

  form.description.focus();
}

// Return to the Add Bill form.
function stopEditing() {
  editingId = null;

  form.reset();
  form.period_start.value = today();
  form.period_end.value = today();

  formTitle.textContent = "Add a bill";
  submitBtn.textContent = "Add bill";
  cancelBtn.hidden = true;
  formError.textContent = "";
}

// Confirm deletion with two clicks, as in the Expenses page.
async function deleteBill(bill, button) {
  if (button.dataset.confirm !== "yes") {
    button.dataset.confirm = "yes";
    button.textContent = "Click again to delete";

    setTimeout(() => {
      button.dataset.confirm = "";
      button.textContent = "Delete";
    }, 3000);

    return;
  }

  listError.textContent = "";
  button.disabled = true;

  try {
    const response = await fetch(
      `${API_BASE}/bills/${bill.id}`,
      { method: "DELETE" }
    );

    if (!response.ok) {
      listError.textContent = await errorText(response);
      button.disabled = false;
      return;
    }

    if (editingId === bill.id) {
      stopEditing();
    }

    await loadBills();
  } catch (error) {
    listError.textContent = error.message;
    button.disabled = false;
  }
}

// Submit either POST (new bill) or PUT (existing bill).
form.addEventListener("submit", async event => {
  event.preventDefault();
  formError.textContent = "";

  // Verify the billing period is valid.
  if (form.period_end.value < form.period_start.value) {
    formError.textContent =
      "Period end cannot be before period start.";
    return;
  }

  const body = {
    category: form.category.value,
    description: form.description.value,
    amount: form.amount.value,
    period_start: form.period_start.value,
    period_end: form.period_end.value,
    paid_by_id: Number(form.paid_by_id.value)
  };

  const url = editingId === null
    ? `${API_BASE}/bills`
    : `${API_BASE}/bills/${editingId}`;

  const method = editingId === null ? "POST" : "PUT";

  submitBtn.disabled = true;

  try {
    const response = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });

    if (!response.ok) {
      formError.textContent = await errorText(response);
      return;
    }

    stopEditing();
    await loadBills();
  } catch (error) {
    formError.textContent = error.message;
  } finally {
    submitBtn.disabled = false;
  }
});

cancelBtn.onclick = stopEditing;

// Load members first so their names appear in the Bills table.
async function start() {
  try {
    await loadMembers();
    await loadBills();
  } catch (error) {
    listError.textContent = error.message;
  }
}

start();
