const REFRESH_MS = 2000;

const byId = (id) => document.getElementById(id);
const formatter = new Intl.NumberFormat("zh-CN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

let lastVersion = null;

const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);

const money = (value) => `¥${formatter.format(Number(value) || 0)}`;

function setStatus(text, state) {
  byId("status-text").textContent = text;
  byId("status").dataset.state = state;
}

function renderOrders(orders) {
  const body = byId("orders-body");
  if (!orders.length) {
    body.innerHTML = '<tr class="placeholder"><td colspan="7">No orders in the database yet.</td></tr>';
    return;
  }

  body.innerHTML = orders.map((order) => `
    <tr>
      <td>${escapeHtml(order.order_id)}</td>
      <td>${escapeHtml(order.customer_id)}</td>
      <td>${escapeHtml(order.customer_name)}</td>
      <td><span class="region-tag">${escapeHtml(order.region)}</span></td>
      <td class="numeric">${escapeHtml(order.amount)}</td>
      <td class="currency">${escapeHtml(order.currency)}</td>
      <td class="numeric amount-cny">${money(order.amount_cny)}</td>
    </tr>
  `).join("");
}

function renderSummary(summary) {
  const body = byId("summary-body");
  if (!summary.length) {
    body.innerHTML = '<tr class="placeholder"><td colspan="2">No summary rows in the database yet.</td></tr>';
    return;
  }

  const highest = Math.max(...summary.map((row) => Number(row.avg_amount_cny) || 0), 0);

  body.innerHTML = summary.map((row) => {
    const average = Number(row.avg_amount_cny) || 0;
    const width = highest > 0 ? ((average / highest) * 100).toFixed(1) : 0;
    return `
      <tr>
        <td><span class="region-tag">${escapeHtml(row.region)}</span></td>
        <td>
          <div class="average-cell">
            <strong>${money(average)}</strong>
            <div class="bar" aria-hidden="true"><span style="width: ${width}%"></span></div>
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

function renderStats(orders, summary) {
  byId("order-count").textContent = orders.length;
  byId("region-count").textContent = summary.length;
  byId("total-cny").textContent = money(
    orders.reduce((total, order) => total + (Number(order.amount_cny) || 0), 0)
  );
  byId("orders-meta").textContent = `${orders.length} rows`;
  byId("summary-meta").textContent = `${summary.length} regions`;
}

async function refresh() {
  try {
    const response = await fetch("/api/data", { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();

    const banner = byId("error-banner");
    if (data.error) {
      banner.textContent = data.error;
      banner.hidden = false;
      setStatus("Database error", "error");
      return;
    }
    banner.hidden = true;

    if (data.version !== lastVersion) {
      renderOrders(data.orders);
      renderSummary(data.summary);
      renderStats(data.orders, data.summary);
      lastVersion = data.version;
    }

    byId("last-sync").textContent = `Last synced: ${new Date().toLocaleTimeString()}`;
    setStatus("Live · up to date", "live");
  } catch (error) {
    byId("error-banner").textContent = `Cannot reach the server: ${error.message}`;
    byId("error-banner").hidden = false;
    setStatus("Offline · retrying", "error");
  }
}

refresh();
setInterval(refresh, REFRESH_MS);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});
