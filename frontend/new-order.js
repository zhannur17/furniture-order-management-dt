import { confirmationForm, tomorrowUtc } from './order-confirmation.js?v=p80';
import { api, escapeHtml } from './shared.js?v=english1';
import { forecastExplanation } from './forecast-view.js?v=cycle4';
import { renderProductionTwin } from './production-view.js?v=hall1';
import { displayPhotoSource } from './catalog-photos.js';
import { deadlineSummary, mountCapacityEditor, mountCapacityProposal, isReferenceCapacity, referenceProfileSummary } from './capacity-view.js?v=cycle4';

const dimensionNames = ['width', 'height', 'depth'];
const dayFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
});

function formatDate(date) {
  return dayFormatter.format(new Date(`${date}T00:00:00Z`));
}

function label(value) {
  const labels={laminated_chipboard:'Laminated chipboard',solid_wood:'Solid wood',raw:'Unfinished',painted:'Painted',veneer:'Veneer',laminated:'Laminated',soft_close_hinges:'Soft-close hinges',led_light:'LED lighting',mirror_door:'Mirror door'};
  if(labels[value])return labels[value];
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

function makeItem(products,referenceConfig=null) {
  const reference=isReferenceCapacity(referenceConfig);
  const item = document.createElement('section');
  item.className = 'item-block';
  item.innerHTML = `
    <div class="order-item-head">
      <h3 class="item-heading"></h3>
      <button type="button" class="quiet remove-item">Remove</button>
    </div>
    <div class="form-grid">
      <label class="field"><span>Furniture type</span>
        <select name="product_type">${products.map(p=>`<option value="${escapeHtml(p.product_type)}">${escapeHtml(p.title)}</option>`).join('')}</select>
      </label>
      <label class="field"><span>Number of identical units</span>
        <input name="quantity" type="number" min="1" max="5000" step="1" value="1" required>
        <small class="muted">For example, 1,000 identical chairs are one order item with a quantity of 1,000.</small>
      </label>
      <div class="order-dimensions wide">
        ${dimensionNames.map(axis => `<label class="field"><span>${label(axis)} (mm)</span>
          <input name="${axis}" type="number" step="1" required></label>`).join('')}
      </div>
      <label class="field"><span>Material</span><select name="material"></select></label>
      <label class="field"><span>Finish</span><select name="finish"></select></label>
      <label class="field wide"><span>Material available on <small class="muted">(optional)</small></span>
        <input name="material_available_on" type="date" max="2100-12-31">
        <small class="muted">Enter the supplier’s date if stock is pending. The whole order waits for the last delivery.</small>
      </label>
      <div class="wide product-specific"></div>
      <label class="field wide coating-setting"><span>Minimum coating hold, hours</span><input name="coating_min_drying_hours" type="number" min="0.1" max="720" step="0.1" value="48"><small class="muted"></small></label>
      <label class="field wide"><span>Colour <small class="muted">(optional)</small></span>
        <input name="color" maxlength="250">
      </label>
      <fieldset class="order-options wide"><legend>Fittings <small class="muted">(optional)</small></legend>
        <div class="order-option-list"></div>
      </fieldset>
    </div>`;

  const productSelect = item.querySelector('[name="product_type"]');
  if(reference&&products.some(product=>product.product_type==='chair'))productSelect.value='chair';
  function updateCoating() {
    const finish = item.querySelector('[name="finish"]').value;
    const solidWood = item.querySelector('[name="material"]').value === 'solid_wood';
    const tunnel = reference && productSelect.value === 'chair' && solidWood && finish === 'painted';
    const coated = ['painted', 'veneer'].includes(finish);
    const input = item.querySelector('[name="coating_min_drying_hours"]');
    item.querySelector('.coating-setting').hidden = !coated;
    input.disabled = !coated;
    input.required = coated;
    input.min = tunnel ? referenceConfig.packing_min_hours : 0.1;
    const defaultHours = tunnel ? referenceConfig.packing_min_hours : finish === 'veneer' ? 24 : 48;
    if (input.value === input.defaultValue || !input.value || Number(input.value) < Number(input.min)) {
      input.value = defaultHours;
    }
    input.defaultValue = defaultHours;
    item.querySelector('.coating-setting small').textContent = tunnel
      ? `Allow at least ${referenceConfig.packing_min_hours} h at 20 °C after the chair tunnel. Enter a longer hold if the coating requires it.`
      : `Enter the coating specification for each unit. The default of ${defaultHours} h assumes continuous ${reference ? 'ambient' : 'rack'} drying.`;
  }
  function updateParameterVisibility(product){
    const values=Object.fromEntries([...item.querySelectorAll('[data-parameter]')].map(i=>[i.dataset.parameter,i.type==='checkbox'?i.checked:i.value]));
    for(const spec of product.parameters_schema){
      const input=item.querySelector(`[data-parameter="${spec.key}"]`);
      const visible=!spec.visible_when||Object.entries(spec.visible_when).every(([key,allowed])=>allowed.includes(values[key]));
      input.disabled=!visible;input.closest('label').hidden=!visible;
    }
  }
  function parametersForm(product){
    const host=item.querySelector('.product-specific');host.replaceChildren();
    const title=document.createElement('h4');title.textContent='Parameters: '+product.title;host.append(title);
    displayPhotoSource(title, product.product_type);
    const grid=document.createElement('div');grid.className='form-grid';host.append(grid);
    for(const spec of product.parameters_schema){
      const wrapper=document.createElement('label');wrapper.className='field';
      const title=document.createElement('span');title.textContent=spec.label+(spec.unit?' ('+spec.unit+')':'');wrapper.append(title);
      const input=document.createElement(spec.type==='select'?'select':'input');input.dataset.parameter=spec.key;input.dataset.parameterType=spec.type;
      if(spec.type==='select'){for(const option of spec.options){const o=document.createElement('option');o.value=option.value;o.textContent=option.label;input.append(o);}input.value=spec.default;}
      else if(spec.type==='boolean'){input.type='checkbox';input.checked=spec.default;}
      else{input.type='number';input.min=spec.min;input.max=spec.max;input.step=1;input.value=spec.default;input.required=true;}
      wrapper.append(input);grid.append(wrapper);input.addEventListener('change',()=>updateParameterVisibility(product));
    }
    const note=document.createElement('small');note.className='muted';note.textContent='Parameters determine the design and estimated workload. Process coefficients have not yet been calibrated for this factory.';host.append(note);
    updateParameterVisibility(product);
  }
  function updateProduct() {
    const product = products.find(entry => entry.product_type === productSelect.value);
    for (const axis of dimensionNames) {
      const input = item.querySelector(`[name="${axis}"]`);
      const [min, max] = product.dimension_limits_mm[axis];
      input.min = min;
      input.max = max;
      input.placeholder = `${min}–${max}`;
      input.previousElementSibling.textContent=product.dimension_labels[axis]+' (mm)';
      if(input.value&&(Number(input.value)<min||Number(input.value)>max))input.value='';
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
    if(reference&&productSelect.value==='chair'){item.querySelector('[name="material"]').value='solid_wood';item.querySelector('[name="finish"]').value='painted';}
    parametersForm(product);updateCoating();
  }
  item.querySelector('[name="finish"]').addEventListener('change',updateCoating);
  item.querySelector('[name="material"]').addEventListener('change',updateCoating);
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
    product_parameters:Object.fromEntries([...item.querySelectorAll('[data-parameter]')].filter(input=>!input.disabled).map(input=>[input.dataset.parameter,input.dataset.parameterType==='integer'?Number(input.value):input.dataset.parameterType==='boolean'?input.checked:input.value])),
    material_available_on:value('material_available_on') || null,
    coating_min_drying_hours:item.querySelector('[name="coating_min_drying_hours"]').disabled?0:Number(value('coating_min_drying_hours')),
  };
}

function showError(container, error) {
  container.textContent = error.message;
  container.hidden = false;
}

function showEstimate(section, order, onEdit, onRecalculate) {
  const estimate = order.estimate;

  section.innerHTML = `
    <div class="panel-head"><h2 tabindex="-1">Order completion forecast</h2>
      <span class="muted">${escapeHtml(order.order_id)}</span></div>
    ${deadlineSummary(order)}
    <section class="capacity-proposal" data-capacity-proposal hidden></section>
    <details class="capacity-settings capacity-result-editor" ${estimate.method==='capacity_data_missing'?'open':''}><summary>Workshop profile and capacity sources</summary><div data-result-capacity-editor></div></details>
    <p class="message error" role="alert" data-result-error hidden></p>
    ${forecastExplanation(order)}
    ${estimate.material_ready_date ? `<p>Materials expected by ${formatDate(estimate.material_ready_date)}.</p>` : ''}
    ${estimate.reasons.length ? `<details class="hybrid-details"><summary>What affects this date</summary><ul class="order-reasons">${estimate.reasons.map(reason =>
      `<li><strong>${escapeHtml(label(reason.station))}</strong> · ${escapeHtml(reason.note)}</li>`).join('')}</ul></details>` : ''}
    <section class="panel" data-new-order-twin></section>`;
  const twin = section.querySelector('[data-new-order-twin]');
  twin.before(confirmationForm(order, () => { location.hash = 'orders'; }, { onRevise: onEdit }));
  section.hidden = false;
  section.querySelector('h2').focus();
  mountCapacityProposal(section.querySelector('[data-capacity-proposal]'),order,{onApply:onRecalculate});
  mountCapacityEditor(section.querySelector('[data-result-capacity-editor]'),{configuration:estimate.deadline_plan?.current_configuration,onSaved:onRecalculate});
  renderProductionTwin(twin,order,{onUpdate:()=>{location.hash='orders';},isCurrent:()=>twin.isConnected});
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
            <label class="field"><span>Customer alias</span><input name="customer" autocomplete="off" maxlength="160" required><small class="muted">Use an anonymous project code for the demonstration.</small></label>
            <label class="field"><span>Internal reference <small class="muted">(optional)</small></span><input name="contact" autocomplete="off" maxlength="250"><small class="muted">Leave out phone numbers and email addresses.</small></label>
            <label class="field"><span>Customer requested date</span><input name="requested_date" type="date" min="${tomorrowUtc()}" required><small class="muted">The twin checks how many runs finish the full order by this date.</small></label>
          </div>
        </section>
        <section class="panel">
          <div class="panel-head"><h2>Order items</h2></div>
          <div class="order-items"></div>
          <button class="secondary add-item" type="button">Add item</button>
        </section>
        <details class="panel capacity-settings"><summary>Workshop profile · machines, workers, drying and sources</summary><div data-capacity-editor></div></details>
        <div class="panel">
          <label class="order-option"><input name="allow_backorder" type="checkbox">
            <span>Allow backorders for unavailable materials</span></label>
          <div class="message error" role="alert" hidden></div>
          <div class="actions"><button type="submit" class="primary">Calculate P80 date</button></div>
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
  let lastBody;
  let calculating=false;
  let resourceSettings;

  const revise=()=>{result.hidden=true;form.hidden=false;nameInput.focus();};
  async function calculate(body){
    if(calculating)return;
    calculating=true;fields.disabled=true;submit.textContent='Running 200 SimPy simulations…';
    try{
      const order=orderId?await api(`/orders/${encodeURIComponent(orderId)}`,{method:'PUT',body}):await api('/orders/estimate',{method:'POST',body});
      if(!page.isConnected)return;
      orderId=order.order_id;lastBody=body;form.hidden=true;
      showEstimate(result,order,revise,async()=>{
        if(!page.isConnected)return;
        await resourceSettings?.reload();
        await calculate(lastBody);
      });
    }finally{calculating=false;fields.disabled=false;submit.textContent=orderId?'Recalculate P80 date':'Calculate P80 date';}
  }

  resourceSettings=await mountCapacityEditor(form.querySelector('[data-capacity-editor]'));
  if(!page.isConnected)return;
  const activeReference=resourceSettings?.getConfiguration();
  if (isReferenceCapacity(activeReference)) {
    form.insertAdjacentHTML('afterbegin', referenceProfileSummary(activeReference, {compact:true}));
    form.elements.allow_backorder.closest('label').hidden = true;
    submit.before(Object.assign(document.createElement('small'), {
      className: 'muted', textContent: 'If a material date is blank, the research workshop assumes that material is in stock.',
    }));
  }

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
    const item = makeItem(products,resourceSettings?.getConfiguration());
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
    if (fields.disabled||calculating) return;
    const name = nameInput.value.trim();
    if (!name) {
      nameInput.setCustomValidity('Enter a customer alias.');
      nameInput.reportValidity();
      return;
    }
    if(resourceSettings?.hasUnsavedChanges()){
      showError(errorBox,new Error('Workshop data has unsaved changes. Save the actual values with their source or restore saved values before checking the order.'));
      return;
    }
    const body = {
      customer: { name, contact: form.elements.contact.value.trim() || null },
      requested_date: form.elements.requested_date.value,
      allow_backorder: form.elements.allow_backorder.checked,
      items: Array.from(items.children, readItem),
    };
    errorBox.hidden = true;
    try {
      await calculate(body);
    } catch (error) {
      showError(errorBox, error);
    }
  });
}
