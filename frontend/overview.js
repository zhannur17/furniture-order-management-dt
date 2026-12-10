import { api, escapeHtml } from "./shared.js";

const PAGE_SIZE = 15;
const statuses = ["draft", "estimated", "confirmed", "in_production", "completed"];
const progressActions = {
  confirmed: { status: "in_production", label: "Start production" },
  in_production: { status: "completed", label: "Mark completed" },
};

const dayFormat = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit", month: "short", year: "numeric", timeZone: "UTC",
});
const timeFormat = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  timeZone: "UTC", timeZoneName: "short",
});
const hoursFormat = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });

function readable(value) {
  const text = String(value).replaceAll("_", " ");
  if (text === "cnc" || text === "mdf") return text.toUpperCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function dateText(value) {
  return value ? dayFormat.format(new Date(value)) : "—";
}

function badge(status) {
  return `<span class="badge" data-status="${escapeHtml(status)}">${escapeHtml(readable(status))}</span>`;
}

function viewContainer(root) {
  const view = document.createElement("div");
  view.className = "overview";
  root.replaceChildren(view);
  return view;
}

function requestError(error) {
  return `<p role="alert" class="message error">${escapeHtml(error.message)}</p>
    <button type="button" class="secondary" data-retry>Try again</button>`;
}

function summaryRow(order) {
  return `<tr>
    <td><button type="button" class="overview-order-link" data-order="${escapeHtml(order.order_id)}">${escapeHtml(order.order_id)}</button></td>
    <td>${escapeHtml(order.customer)}</td>
    <td>${badge(order.status)}</td>
    <td>${dateText(order.requested_date)}</td>
    <td>${dateText(order.committed_date)}</td>
    <td>${dateText(order.most_likely)}</td>
  </tr>`;
}

function itemRow(item) {
  const dims = item.dimensions_mm;
  const options = item.options.map(option => escapeHtml(readable(option)));
  return `<tr>
    <td>${escapeHtml(readable(item.product_type))}</td>
    <td>${dims.width} × ${dims.height} × ${dims.depth}</td>
    <td>${escapeHtml(readable(item.material))}</td>
    <td>${escapeHtml(readable(item.finish))}${item.color ? ` · ${escapeHtml(item.color)}` : ""}</td>
    <td>${options.join(", ") || "—"}</td>
    <td>${item.quantity}</td>
  </tr>`;
}

function detailField(label, value) {
  return `<div><dt>${label}</dt><dd>${value}</dd></div>`;
}

function estimatePanel(estimate) {
  if (!estimate) return "";
  return `<section class="panel">
    <div class="panel-head"><h2>Delivery estimate</h2>${badge(estimate.assessment)}</div>
    <dl class="overview-fields">
      ${detailField("Earliest", dateText(estimate.earliest))}
      ${detailField("Most likely", dateText(estimate.most_likely))}
      ${detailField("Latest", dateText(estimate.latest))}
      ${detailField("Chance by requested date", `${Math.round(estimate.probability_on_requested_date * 100)}%`)}
      ${estimate.material_ready_date ? detailField("Materials ready", dateText(estimate.material_ready_date)) : ""}
    </dl>
    ${estimate.reasons.length ? `<ul class="overview-reasons">${estimate.reasons.map(reason =>
      `<li><strong>${escapeHtml(readable(reason.station))}</strong> · ${escapeHtml(reason.note)}</li>`
    ).join("")}</ul>` : ""}
  </section>`;
}

function orderDetail(order) {
  const next = progressActions[order.status];
  return `<div class="overview-toolbar">
      <button type="button" class="quiet" data-back>← Back to orders</button>
      <button type="button" class="secondary" data-refresh>Refresh</button>
    </div>
    <section class="panel">
      <div class="panel-head overview-detail-heading">
        <div><h2 tabindex="-1" data-order-title>${escapeHtml(order.order_id)}</h2>
        <p class="muted">${escapeHtml(order.customer.name)}${order.customer.contact ? ` · ${escapeHtml(order.customer.contact)}` : ""}</p></div>
        ${badge(order.status)}
      </div>
      <dl class="overview-fields">
        ${detailField("Requested", dateText(order.requested_date))}
        ${detailField("Committed", dateText(order.committed_date))}
        ${detailField("Created", dateText(order.created_at))}
        ${order.confirmed_at ? detailField("Confirmed", dateText(order.confirmed_at)) : ""}
        ${order.completed_date ? detailField("Completed", dateText(order.completed_date)) : ""}
      </dl>
      ${next ? `<div class="actions"><button type="button" class="primary" data-progress>${next.label}</button></div>` : ""}
      <div data-feedback aria-live="polite"></div>
    </section>
    <section class="panel">
      <div class="panel-head"><h2>Order items</h2></div>
      <div class="table-wrap"><table aria-label="Order items">
        <thead><tr><th>Product</th><th>W × H × D (mm)</th><th>Material</th><th>Finish / colour</th><th>Options</th><th>Quantity</th></tr></thead>
        <tbody>${order.items.map(itemRow).join("")}</tbody>
      </table></div>
    </section>
    ${estimatePanel(order.estimate)}`;
}

export function renderOrders(root) {
  const view = viewContainer(root);
  let status = "";
  let offset = 0;
  let version = 0;
  let sort = "-created_at";

  function backToList() {
    view.innerHTML = `<section class="panel">
      <div class="overview-toolbar overview-filterbar">
        <div class="overview-filters">
          <label>Status<select data-filter>
            <option value="">All statuses</option>
            ${statuses.map(s => `<option value="${s}">${readable(s)}</option>`).join("")}
          </select></label>
          <label>Sort by<select data-sort>
            <option value="-created_at">Newest first</option>
            <option value="created_at">Oldest first</option>
            <option value="requested_date">Requested date</option>
            <option value="committed_date">Committed date</option>
          </select></label>
        </div>
        <button class="secondary" type="button" data-refresh>Refresh</button>
      </div>
      <div data-list aria-live="polite"></div>
    </section>`;
    const filter = view.querySelector("[data-filter]");
    const sortBy = view.querySelector("[data-sort]");
    filter.value = status;
    sortBy.value = sort;
    filter.onchange = () => { status = filter.value; offset = 0; loadPage(); };
    sortBy.onchange = () => { sort = sortBy.value; offset = 0; loadPage(); };
    view.querySelector("[data-refresh]").onclick = loadPage;
    return loadPage();
  }

  async function loadPage() {
    const current = ++version;
    const list = view.querySelector("[data-list]");
    list.innerHTML = '<p class="muted">Loading orders…</p>';
    const query = new URLSearchParams({ limit: PAGE_SIZE, offset, sort });
    if (status) query.set("status", status);
    try {
      const page = await api(`/orders?${query}`);
      if (current !== version) return;
      if (offset > 0 && page.items.length === 0) {
        offset = Math.max(0, Math.floor((page.total - 1) / PAGE_SIZE) * PAGE_SIZE);
        return loadPage();
      }
      if (!page.items.length) {
        list.innerHTML = `<div class="empty"><h2>${status ? "No matching orders" : "No orders yet"}</h2>
          ${status ? '<button type="button" class="quiet" data-clear>Show all statuses</button>' : '<a class="primary" href="#new">Create your first order</a>'}
        </div>`;
        const clear = list.querySelector("[data-clear]");
        if (clear) clear.onclick = () => { status = ""; backToList(); };
        return;
      }
      list.innerHTML = `<div class="table-wrap"><table aria-label="Orders"><thead><tr>
          <th>Order ID</th><th>Customer</th><th>Status</th><th>Requested</th><th>Committed</th><th>Most likely</th>
        </tr></thead><tbody>${page.items.map(summaryRow).join("")}</tbody></table></div>
        <div class="overview-toolbar overview-pager">
          <span class="muted">${offset + 1}–${offset + page.items.length} of ${page.total} orders</span>
          <div class="actions">
            <button type="button" class="secondary" data-prev ${offset ? "" : "disabled"}>Previous</button>
            <button type="button" class="secondary" data-next ${offset + page.items.length < page.total ? "" : "disabled"}>Next</button>
          </div>
        </div>`;
      list.querySelector("[data-prev]").onclick = () => { offset -= PAGE_SIZE; loadPage(); };
      list.querySelector("[data-next]").onclick = () => { offset += PAGE_SIZE; loadPage(); };
      for (const button of list.querySelectorAll("[data-order]")) {
        button.onclick = () => openOrder(button.dataset.order);
      }
    } catch (error) {
      if (current !== version) return;
      list.innerHTML = requestError(error);
      list.querySelector("[data-retry]").onclick = loadPage;
    }
  }

  async function openOrder(id) {
    const current = ++version;
    const path = `/orders/${encodeURIComponent(id)}`;
    view.innerHTML = '<button type="button" class="quiet" data-back>← Back to orders</button><p class="muted" role="status">Loading order…</p>';
    view.querySelector("[data-back]").onclick = backToList;
    try {
      const order = await api(path);
      if (current === version) showOrder(order);
    } catch (error) {
      if (current !== version) return;
      view.insertAdjacentHTML("beforeend", requestError(error));
      view.querySelector("[role=status]").remove();
      view.querySelector("[data-retry]").onclick = () => openOrder(id);
    }
  }

  function showOrder(order, notice = "") {
    view.innerHTML = orderDetail(order);
    view.querySelector("[data-back]").onclick = backToList;
    view.querySelector("[data-refresh]").onclick = () => openOrder(order.order_id);
    const feedback = view.querySelector("[data-feedback]");
    feedback.textContent = notice;
    view.querySelector("[data-order-title]").focus({ preventScroll: true });
    const button = view.querySelector("[data-progress]");
    if (!button) return;
    button.onclick = async () => {
      const current = ++version;
      button.disabled = true;
      const refresh = view.querySelector("[data-refresh]");
      refresh.disabled = true;
      feedback.textContent = "Updating status…";
      try {
        const next = progressActions[order.status].status;
        const updated = await api(`/orders/${encodeURIComponent(order.order_id)}/status`, {
          method: "PATCH", body: { status: next },
        });
        if (current === version) showOrder(updated, `Status updated to ${readable(updated.status)}.`);
      } catch (error) {
        if (current !== version) return;
        feedback.innerHTML = `<p class="message error" role="alert">${escapeHtml(error.message)}</p>`;
        button.disabled = false;
        refresh.disabled = false;
      }
    };
  }

  return backToList();
}

function stationRow(station, bottleneck) {
  const percent = Math.round(station.utilization * 100);
  return `<tr>
    <td>${escapeHtml(readable(station.station))}${station.station === bottleneck ? ' <span class="badge">Bottleneck</span>' : ""}</td>
    <td><div class="overview-load">
      <span class="load-track" aria-hidden="true"><span class="load-fill" style="width:${Math.max(0, Math.min(percent, 100))}%"></span></span>
      <span>${percent}%</span>
    </div></td>
    <td>${station.queue_length}</td>
    <td>${hoursFormat.format(station.work_ahead_hours)} h</td>
    <td>${hoursFormat.format(station.free_capacity_hours)} h</td>
  </tr>`;
}

export async function renderFactory(root) {
  const view = viewContainer(root);
  async function load() {
    view.innerHTML = '<p class="muted" role="status">Loading factory status…</p>';
    try {
      const factory = await api("/factory/status");
      const freeHours = factory.stations.reduce((sum, station) => sum + station.free_capacity_hours, 0);
      view.innerHTML = `<div class="metrics">
        <div class="metric"><span>Orders in progress</span><strong>${factory.orders_in_progress}</strong></div>
        <div class="metric"><span>Bottleneck</span><strong>${factory.bottleneck ? escapeHtml(readable(factory.bottleneck)) : "None"}</strong></div>
        <div class="metric"><span>Free capacity</span><strong>${hoursFormat.format(freeHours)} h</strong></div>
      </div>
      <section class="panel">
        <div class="panel-head overview-detail-heading">
          <div><h2>Station workload</h2><p class="muted">Capacity for the next ten working days.</p></div>
          <button type="button" class="secondary" data-refresh>Refresh</button>
        </div>
        <div class="table-wrap"><table aria-label="Station workload">
          <thead><tr><th>Station</th><th>Utilization</th><th>Queued orders</th><th>Work ahead</th><th>Free capacity</th></tr></thead>
          <tbody>${factory.stations.map(station => stationRow(station, factory.bottleneck)).join("")}</tbody>
        </table></div>
        <p class="overview-timestamp muted">Updated ${timeFormat.format(new Date(factory.as_of))}</p>
      </section>`;
      view.querySelector("[data-refresh]").onclick = load;
    } catch (error) {
      view.innerHTML = requestError(error);
      view.querySelector("[data-retry]").onclick = load;
    }
  }
  await load();
}
