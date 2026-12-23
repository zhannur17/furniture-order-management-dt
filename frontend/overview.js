import { confirmationForm } from "./order-confirmation.js?v=p80";
import { deadlineSummary,mountCapacityEditor,mountCapacityProposal,isReferenceCapacity,referenceProfileSummary } from "./capacity-view.js?v=cycle4";
import { api, escapeHtml } from "./shared.js?v=english1";
import { forecastExplanation } from './forecast-view.js?v=cycle4';
import { renderProductionTwin } from './production-view.js?v=hall1';

const PAGE_SIZE = 15;
const statuses = ["draft", "estimated", "confirmed", "in_production", "completed"];
let productCatalog = new Map();
const productionStageNames = { cutting: 'Cutting', assembly: 'Assembly', puttying: 'Puttying', sanding: 'Sanding', painting: 'Painting', drying: 'Drying', packing: 'Packing' };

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
  return value ? dayFormat.format(new Date(/^\d{4}-\d{2}-\d{2}T/.test(value)&&!/(Z|[+-]\d\d:\d\d)$/.test(value)?value+'Z':value)) : "—";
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
  let forecast = order.status === 'draft' ? 'Draft' : 'Recalculate';
  if (order.p80 && order.archived_forecast) {
    forecast = `${dateText(order.p80)}<small class="overview-current-stage">Previous P80 · saved forecast</small>`;
  } else if (order.p80) {
    const timing = order.p80 <= order.requested_date ? 'Meets request' : 'Later than requested';
    forecast = `<strong>${dateText(order.p80)}</strong><small class="overview-current-stage">P80 · ${timing}</small>`;
  } else if (order.most_likely) {
    forecast = `${dateText(order.most_likely)}<small class="overview-current-stage">Previous estimate</small>`;
  }
  return `<tr>
    <td><button type="button" class="overview-order-link" data-order="${escapeHtml(order.order_id)}">${escapeHtml(order.order_id)}</button></td>
    <td>${escapeHtml(order.customer)}</td>
    <td>${badge(order.status)}${order.production_stage ? `<small class="overview-current-stage">Stage: ${escapeHtml(productionStageNames[order.production_stage] || readable(order.production_stage))}</small>` : ''}</td>
    <td>${dateText(order.requested_date)}</td>
    <td>${dateText(order.committed_date)}</td>
    <td>${forecast}</td>
  </tr>`;
}

function itemRow(item) {
  const dims = item.dimensions_mm;
  const options = (item.options || []).map(option => escapeHtml(readable(option)));
  const product = productCatalog.get(item.product_type);
  const parameters = Object.entries(item.product_parameters || {});
  const parameterList = parameters.map(([key, value]) => {
    const schema = (product?.parameters_schema || []).find(field => field.key === key);
    const option = schema?.options?.find?.(entry => typeof entry === 'object' && entry.value === value);
    const display = typeof value === 'boolean' ? (value ? 'Yes' : 'No') : (option?.label || String(value)) + (schema?.unit ? ' ' + schema.unit : '');
    return `<span>${escapeHtml(schema?.label || readable(key))}: ${escapeHtml(display)}</span>`;
  }).join('');
  return `<tr>
    <td>${escapeHtml(product?.title || readable(item.product_type))}${parameterList ? `<div class="product-parameters">${parameterList}</div>` : ''}</td>
    <td>${dims.width} × ${dims.height} × ${dims.depth}</td>
    <td>${escapeHtml(readable(item.material))}</td>
    <td>${escapeHtml(readable(item.finish))}${item.color ? ` · ${escapeHtml(item.color)}` : ""}${item.coating_min_drying_hours ? `<div class="product-parameters">Coating hold: ${escapeHtml(String(item.coating_min_drying_hours))} h</div>` : ''}</td>
    <td>${options.join(", ") || "—"}</td>
    <td>${item.quantity}</td>
  </tr>`;
}

function detailField(label, value) {
  return `<div><dt>${label}</dt><dd>${value}</dd></div>`;
}

function estimatePanel(order) {
  const estimate=order.estimate;
  if (!estimate) return "";
  const editable = ['draft', 'estimated', 'confirmed'].includes(order.status);
  return `<section class="panel" data-estimate>
    <div class="panel-head"><h2>Order completion forecast</h2>
      ${editable ? `<button class="secondary" type="button" data-recalculate>
        ${estimate.p80 ? 'Recalculate P80' : 'Calculate P80 date'}</button>` : ''}
    </div>
    ${deadlineSummary(order)}
    ${estimate.material_ready_date ? `<p>Materials ready by ${dateText(estimate.material_ready_date)}</p>` : ""}
    ${forecastExplanation(order)}
    ${estimate.reasons.length && estimate.assessment !== 'insufficient_data' ? `<details class="hybrid-details"><summary>What affects this date</summary><ul class="overview-reasons">${estimate.reasons.map(reason =>
      `<li><strong>${escapeHtml(readable(reason.station))}</strong> · ${escapeHtml(reason.note)}</li>`
    ).join("")}</ul></details>` : ""}
    ${editable ? '<div class="capacity-proposal" data-capacity-proposal></div><details class="hybrid-details"><summary>Workshop profile and capacity sources</summary><div data-capacity-editor></div></details>' : ''}
  </section>`;
}

function orderDetail(order) {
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
      <div data-feedback aria-live="polite"></div>
    </section>
    ${estimatePanel(order)}
    <section class="panel">
      <div class="panel-head"><h2>Order items</h2></div>
      <div class="table-wrap"><table aria-label="Order items">
        <thead><tr><th>Product</th><th>W × H × D (mm)</th><th>Material</th><th>Finish / colour</th><th>Options</th><th>Quantity</th></tr></thead>
        <tbody>${order.items.map(itemRow).join("")}</tbody>
      </table></div>
    </section>
    <section class="panel production-panel" data-production><p class="production-empty" role="status">Loading order digital twin…</p></section>`;
}

export function renderOrders(root, initialOrderId=null) {
  const view = viewContainer(root);
  let status = "";
  let offset = 0;
  let version = 0;
  let sort = "-created_at";
  api('/catalog/products').then(catalog => { productCatalog = new Map(catalog.products.map(product => [product.product_type, product])); }).catch(() => {});

  function backToList() {
    if (location.hash.startsWith('#order/')) history.replaceState(null, '', '#orders');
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
          <th>Order ID</th><th>Customer</th><th>Status</th><th>Requested</th><th>Committed</th><th>Forecast</th>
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
    history.replaceState(null, '', '#order/' + encodeURIComponent(id));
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
    const detailVersion = version;
    const twin = view.querySelector('[data-production]');
    renderProductionTwin(twin, order, {
      isCurrent: () => detailVersion === version,
      onUpdate: updated => { if (detailVersion === version) showOrder(updated, 'Production stage saved.'); },
    }).then(() => {
      if (notice === 'Production stage saved.' && twin.isConnected && version === detailVersion) {
        twin.querySelector('[data-workshop-3d]')?.scrollIntoView({block:'center'});
      }
    });
    async function recalculate() {
      if (order.status === 'confirmed' && !window.confirm('Recalculating releases this order’s current reservation. Confirm again after reviewing the new date. Continue?')) return;
      const buttons = view.querySelectorAll('button:enabled');
      for (const button of buttons) button.disabled = true;
      feedback.textContent = 'Running 200 SimPy simulations with the current queue…';
      try {
        const updated = await api(`/orders/${encodeURIComponent(order.order_id)}`, {
          method: 'PUT',
          body: {
            customer: order.customer, requested_date: order.requested_date,
            items: order.items, allow_backorder: order.allow_backorder,
          },
        });
        if (detailVersion === version) showOrder(updated, 'Forecast updated.');
      } catch (error) {
        feedback.textContent = error.message;
        for (const button of buttons) button.disabled = false;
      }
    }
    const recalc=view.querySelector('[data-recalculate]');if(recalc)recalc.onclick=recalculate;
    const proposal=view.querySelector('[data-capacity-proposal]');if(proposal)mountCapacityProposal(proposal,order,{onApply:recalculate});
    const editor=view.querySelector('[data-capacity-editor]');if(editor)mountCapacityEditor(editor,{configuration:order.estimate?.deadline_plan?.current_configuration,onSaved:recalculate});
    if (order.status === "estimated") {
      const toolbarButtons = view.querySelectorAll(".overview-toolbar button, [data-recalculate]");
      const form = confirmationForm(order, updated => {
        showOrder(updated, "Order confirmed.");
      }, { lockDuringSave: toolbarButtons });
      view.querySelector("[data-estimate]").append(form);
      return;
    }
  }

  return initialOrderId?openOrder(initialOrderId):backToList();
}

function stationRow(station, bottleneck) {
  if(station.utilization==null)return `<tr><td>${escapeHtml(readable(station.station))}</td><td>Unknown</td><td>${station.queue_length}</td><td>Unknown</td><td>Unknown</td></tr>`;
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

export function factoryFreeHours(factory){
  if(factory.configuration_status==='missing_verified_capacity'||!factory.stations?.length||
      factory.stations.some(station=>typeof station.free_capacity_hours!=='number'||!Number.isFinite(station.free_capacity_hours)))return null;
  return factory.stations.reduce((sum,station)=>sum+station.free_capacity_hours,0);
}

function accuracyPanel(report) {
  const title = '<h2>Forecast performance</h2>';
  if (!report) return `<section class="panel">${title}<p>Performance data unavailable. Refresh to retry.</p></section>`;
  const rows = report.groups.map(group => `<tr>
    <td>${group.version === 'chair-cycle-v4' ? 'Current model' : 'Earlier forecasts'}</td>
    <td>${group.sample_count}</td>
    <td>${group.mae_days.toFixed(2)}</td>
    <td>${group.bias_days > 0 ? '+' : ''}${group.bias_days.toFixed(2)}</td>
    <td>${(group.by_p80_fraction * 100).toFixed(1)}%</td>
  </tr>`).join('');
  return `<section class="panel" data-forecast-accuracy>${title}
    ${rows ? `<div class="table-wrap"><table aria-label="Saved P80 versus reported packing in Almaty">
      <thead><tr><th>Forecast</th><th>Orders</th><th>Mean absolute error (days)</th>
      <th>Bias (days)</th><th>Packed by P80</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
      <p class="muted">Bias is the average packing date minus the saved P80 date, in Almaty calendar days. Positive values mean later packing.</p>` : ''}
    ${report.groups.some(group => group.version === 'chair-cycle-v4') ? '' :
      '<p>No completed orders with both a current P80 forecast and a valid packing record yet.</p>'}
    ${report.excluded_completed ? `<p class="muted">Missing or inconsistent records excluded ${report.excluded_completed} completed ${report.excluded_completed === 1 ? 'order' : 'orders'}.</p>` : ''}
    <p class="muted">Only completed orders with a saved forecast before confirmation and a manager-reported packing time count. Records may include demos. They have not been independently verified or used for training.</p>
  </section>`;
}

export async function renderFactory(root) {
  const view = viewContainer(root);
  async function load() {
    view.innerHTML = '<p class="muted" role="status">Loading factory status…</p>';
    try {
      const [factory,configuration,accuracy] = await Promise.all([
        api("/factory/status"), api('/factory/resources').catch(()=>null),
        api('/factory/forecast-accuracy').catch(()=>null),
      ]);
      const reference=isReferenceCapacity(configuration);
      const hasCapacity=factory.configuration_status!=='missing_verified_capacity';
      const freeHours = factoryFreeHours(factory);
      view.innerHTML = `${reference?referenceProfileSummary(configuration,{compact:true}):''}<div class="metrics">
        <div class="metric"><span>${reference?"Orders in research workshop queue":"Orders in progress"}</span><strong>${factory.orders_in_progress}</strong></div>
        <div class="metric"><span>Bottleneck</span><strong>${factory.bottleneck ? escapeHtml(readable(factory.bottleneck)) : "None"}</strong></div>
        <div class="metric"><span>Available capacity</span><strong>${freeHours==null?'Unknown':hoursFormat.format(freeHours)+' h'}</strong></div>
      </div>
      <section class="panel">
        <div class="panel-head overview-detail-heading">
          <div><h2>Stage capacity</h2><p class="muted">${hasCapacity?(reference?'Nominal queue over the next ten working dates, including the rest of today if open. Work ahead covers the whole queue. Drying counts staffed tunnel cycles only. Ambient storage capacity is unknown.':'Calculated for the next ten working days.'):'The datasets do not establish this workshop’s capacity. The order queue is known; utilisation and free hours have not been calculated.'}</p></div>
          <button type="button" class="secondary" data-refresh>Refresh</button>
        </div>
        <div class="table-wrap"><table aria-label="Station workload">
          <thead><tr><th>Station</th><th>Utilization</th><th>Queued orders</th><th>Work ahead</th><th>Free capacity</th></tr></thead>
          <tbody>${factory.stations.map(station => stationRow(station, factory.bottleneck)).join("")}</tbody>
        </table></div>
        <p class="overview-timestamp muted">Updated ${timeFormat.format(new Date(factory.as_of))}</p>
      </section>
      ${accuracyPanel(accuracy)}`;
      view.querySelector("[data-refresh]").onclick = load;
    } catch (error) {
      view.innerHTML = requestError(error);
      view.querySelector("[data-retry]").onclick = load;
    }
  }
  await load();
}
