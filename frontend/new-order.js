import { api, escapeHtml } from './shared.js';

const dimensionNames = ['width', 'height', 'depth'];
const dayFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
});

function tomorrow() {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
}

function formatDate(date) {
  return dayFormatter.format(new Date(`${date}T00:00:00Z`));
}

function label(value) {
  if (value === 'mdf') return 'MDF';
  if (value === 'led_light') return 'LED light';
  if (value === 'cnc') return 'CNC';
  const words = value.replaceAll('_', ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function choices(values, previous) {
  return values.map(value =>
    `<option value="${escapeHtml(value)}"${value === previous ? ' selected' : ''}>${escapeHtml(label(value))}</option>`
  ).join('');
}

function makeItem(products) {
  const item = document.createElement('section');
  item.className = 'item-block';
  item.innerHTML = `
    <div class="order-item-head">
      <h3 class="item-heading"></h3>
      <button type="button" class="quiet remove-item">Remove</button>
    </div>
    <div class="form-grid">
      <label class="field"><span>Product</span>
        <select name="product_type">${choices(products.map(product => product.product_type))}</select>
      </label>
      <label class="field"><span>Quantity</span>
        <input name="quantity" type="number" min="1" max="50" step="1" value="1" required>
      </label>
      <div class="order-dimensions wide">
        ${dimensionNames.map(axis => `<label class="field"><span>${label(axis)} (mm)</span>
          <input name="${axis}" type="number" step="1" required></label>`).join('')}
      </div>
      <label class="field"><span>Material</span><select name="material"></select></label>
      <label class="field"><span>Finish</span><select name="finish"></select></label>
      <label class="field wide"><span>Colour <small class="muted">(optional)</small></span>
        <input name="color" maxlength="250">
      </label>
      <fieldset class="order-options wide"><legend>Fittings <small class="muted">(optional)</small></legend>
        <div class="order-option-list"></div>
      </fieldset>
    </div>`;

  const productSelect = item.querySelector('[name="product_type"]');
  function updateProduct() {
    const product = products.find(entry => entry.product_type === productSelect.value);
    for (const axis of dimensionNames) {
      const input = item.querySelector(`[name="${axis}"]`);
      const [min, max] = product.dimension_limits_mm[axis];
      input.min = min;
      input.max = max;
      input.placeholder = `${min}–${max}`;
    }
    for (const [field, values] of [['material', product.materials], ['finish', product.finishes]]) {
      const select = item.querySelector(`[name="${field}"]`);
      select.innerHTML = choices(values, select.value);
    }
    const selected = new Set(Array.from(item.querySelectorAll('[name="options"]:checked'), input => input.value));
    item.querySelector('.order-option-list').innerHTML = product.options.map(option => `
      <label class="order-option"><input type="checkbox" name="options" value="${escapeHtml(option)}"
        ${selected.has(option) ? 'checked' : ''}><span>${escapeHtml(label(option))}</span></label>`
    ).join('');
    item.querySelector('.order-options').hidden = !product.options.length;
  }
  productSelect.addEventListener('change', updateProduct);
  updateProduct();
  return item;
}

function readItem(item) {
  const value = name => item.querySelector(`[name="${name}"]`).value;
  return {
    product_type: value('product_type'),
    dimensions_mm: Object.fromEntries(dimensionNames.map(axis => [axis, Number(value(axis))])),
    material: value('material'),
    finish: value('finish'),
    color: value('color').trim() || null,
    quantity: Number(value('quantity')),
    options: Array.from(item.querySelectorAll('[name="options"]:checked'), input => input.value),
  };
}

function showError(container, error) {
  container.textContent = error.message;
  container.hidden = false;
}

function showEstimate(section, order, onEdit) {
  const estimate = order.estimate;
  const probability = Math.round(100 * estimate.probability_on_requested_date);
  section.innerHTML = `
    <div class="panel-head"><h2 tabindex="-1">Delivery estimate</h2>
      <span class="muted">${escapeHtml(order.order_id)}</span></div>
    <div class="metrics">
      ${[['Earliest', estimate.earliest], ['Most likely', estimate.most_likely], ['Latest', estimate.latest]]
        .map(([name, value]) => `<div class="metric"><small>${name}</small><strong>${formatDate(value)}</strong></div>`).join('')}
    </div>
    <p><strong>${probability}%</strong> chance of finishing by ${formatDate(order.requested_date)}.</p>
    ${estimate.material_ready_date ? `<p>Materials expected by ${formatDate(estimate.material_ready_date)}.</p>` : ''}
    ${estimate.reasons.length ? `<ul class="order-reasons">${estimate.reasons.map(reason =>
      `<li><strong>${escapeHtml(label(reason.station))}</strong> · ${escapeHtml(reason.note)}</li>`).join('')}</ul>` : ''}
    <form class="order-confirm">
      <label class="field"><span>Committed delivery date</span>
        <input name="committed_date" type="date" min="${tomorrow()}" required>
      </label>
      <div class="message error" role="alert" hidden></div>
      <div class="actions">
        <button type="submit" class="primary">Confirm order</button>
        <button type="button" class="secondary revise">Revise estimate</button>
      </div>
    </form>`;
  section.hidden = false;
  section.querySelector('h2').focus();
  const form = section.querySelector('form');
  const dateInput = form.elements.committed_date;
  dateInput.value = estimate.most_likely < dateInput.min ? dateInput.min : estimate.most_likely;
  const submit = form.querySelector('[type="submit"]');
  const revise = form.querySelector('.revise');
  const errorBox = form.querySelector('[role="alert"]');
  revise.addEventListener('click', onEdit);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    errorBox.hidden = true;
    submit.disabled = revise.disabled = dateInput.disabled = true;
    submit.textContent = 'Confirming…';
    try {
      await api('/orders', {
        method: 'POST', body: { order_id: order.order_id, committed_date: dateInput.value },
      });
      if (section.isConnected) location.hash = 'orders';
    } catch (error) {
      showError(errorBox, error);
    } finally {
      submit.disabled = revise.disabled = dateInput.disabled = false;
      submit.textContent = 'Confirm order';
    }
  });
}

export async function renderNewOrder(root) {
  const page = document.createElement('div');
  page.className = 'order-flow';
  root.replaceChildren(page);
  page.innerHTML = '<div class="panel muted" role="status">Loading product catalog…</div>';
  let products;
  try {
    ({ products } = await api('/catalog/products'));
    if (!products.length) throw new Error('The catalog contains no furniture products.');
  } catch (error) {
    page.innerHTML = `<div class="panel"><p class="message error" role="alert"></p>
      <button type="button" class="secondary">Retry catalog</button></div>`;
    showError(page.querySelector('p'), error);
    page.querySelector('button').addEventListener('click', () => renderNewOrder(root));
    return;
  }
  if (!page.isConnected) return;

  page.innerHTML = `
    <form class="order-form">
      <fieldset class="order-fields">
        <section class="panel">
          <div class="panel-head"><h2>Customer</h2></div>
          <div class="form-grid">
            <label class="field"><span>Customer name</span><input name="customer" autocomplete="name" maxlength="160" required></label>
            <label class="field"><span>Contact <small class="muted">(optional)</small></span><input name="contact" maxlength="250"></label>
            <label class="field"><span>Requested delivery date</span><input name="requested_date" type="date" min="${tomorrow()}" required></label>
          </div>
        </section>
        <section class="panel">
          <div class="panel-head"><h2>Order items</h2></div>
          <div class="order-items"></div>
          <button class="secondary add-item" type="button">Add item</button>
        </section>
        <div class="panel">
          <label class="order-option"><input name="allow_backorder" type="checkbox">
            <span>Allow backorders for unavailable materials</span></label>
          <div class="message error" role="alert" hidden></div>
          <div class="actions"><button type="submit" class="primary">Estimate delivery</button></div>
        </div>
      </fieldset>
    </form>
    <section class="panel order-result" hidden></section>`;
  const form = page.querySelector('.order-form');
  const fields = form.querySelector('.order-fields');
  const items = form.querySelector('.order-items');
  const add = form.querySelector('.add-item');
  const submit = form.querySelector('[type="submit"]');
  const errorBox = form.querySelector('[role="alert"]');
  const result = page.querySelector('.order-result');
  const nameInput = form.elements.customer;
  let orderId;

  function updateItemControls() {
    const count = items.children.length;
    add.disabled = count >= 20;
    Array.from(items.children).forEach((item, index) => {
      item.querySelector('.item-heading').textContent = `Item ${index + 1}`;
      const remove = item.querySelector('.remove-item');
      remove.hidden = count === 1;
      remove.setAttribute('aria-label', `Remove item ${index + 1}`);
    });
  }
  function addItem() {
    const item = makeItem(products);
    items.append(item);
    item.querySelector('.remove-item').addEventListener('click', () => {
      item.remove();
      updateItemControls();
      add.focus();
    });
    updateItemControls();
    return item;
  }
  addItem();
  add.addEventListener('click', () => addItem().querySelector('select').focus());
  nameInput.addEventListener('input', () => nameInput.setCustomValidity(''));
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (fields.disabled) return;
    const name = nameInput.value.trim();
    if (!name) {
      nameInput.setCustomValidity('Enter a customer name.');
      nameInput.reportValidity();
      return;
    }
    const body = {
      customer: { name, contact: form.elements.contact.value.trim() || null },
      requested_date: form.elements.requested_date.value,
      allow_backorder: form.elements.allow_backorder.checked,
      items: Array.from(items.children, readItem),
    };
    fields.disabled = true;
    errorBox.hidden = true;
    submit.textContent = 'Calculating…';
    try {
      const order = orderId
        ? await api(`/orders/${encodeURIComponent(orderId)}`, { method: 'PUT', body })
        : await api('/orders/estimate', { method: 'POST', body });
      if (!page.isConnected) return;
      orderId = order.order_id;
      form.hidden = true;
      showEstimate(result, order, () => {
        result.hidden = true;
        form.hidden = false;
        nameInput.focus();
      });
    } catch (error) {
      showError(errorBox, error);
    } finally {
      fields.disabled = false;
      submit.textContent = orderId ? 'Recalculate estimate' : 'Estimate delivery';
    }
  });
}
