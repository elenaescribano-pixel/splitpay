// The navigation bar of SplitPay, the same on every page.
// Each page loads this file, and it adds the bar at the top of the page.

const PAGES = [
  { href: "index.html", label: "SplitPay", brand: true },
  { href: "members.html", label: "Members" },
  { href: "expenses.html", label: "Expenses" },
  { href: "bills.html", label: "Bills" },
  { href: "pot.html", label: "Pot" },
  { href: "budgets.html", label: "Budgets" },
  { href: "settlements.html", label: "Settlements" },
];

function addNavigation() {
  // The file name of this page, for example "budgets.html". "/" is the home page.
  const current = location.pathname.split("/").pop() || "index.html";

  const nav = document.createElement("nav");
  nav.className = "site-nav";
  nav.setAttribute("aria-label", "Modules");
  const list = document.createElement("ul");

  for (const page of PAGES) {
    const link = document.createElement("a");
    link.href = page.href;
    link.textContent = page.label;
    if (page.brand) {
      link.className = "brand";
    }
    if (page.href === current) {
      link.setAttribute("aria-current", "page");
    }
    const item = document.createElement("li");
    item.append(link);
    list.append(item);
  }

  nav.append(list);
  document.body.prepend(nav);
}

addNavigation();