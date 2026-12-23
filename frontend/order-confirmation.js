import { api } from './shared.js?v=english1';
import { deadlinePresentation } from './capacity-view.js?v=p80';

export function tomorrowUtc() {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
}

export function confirmationForm(order, onConfirmed, { onRevise = null, lockDuringSave = [] } = {}) {
  const deadline=deadlinePresentation(order);
  const form = document.createElement('form');
  form.className = 'order-confirm';
  if (!deadline.p80 || !deadline.known) {
    form.classList.add('capacity-confirmation-blocked');
    if(onRevise){const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent='Revise order or requested date';button.addEventListener('click',onRevise);form.append(button);}
    return form;
  }
  const submitLabel = deadline.reference ? 'Confirm in research workshop' : 'Confirm order';
  form.innerHTML = `
    ${!deadline.feasible ? '<p class="reference-confirmation-note"><strong>The forecast falls after the requested date.</strong> Agree on a later date before confirming.</p>' : ''}
    <label class="field"><span>${deadline.reference ? 'Planned date in the simulated queue' : 'Date promised to the customer'}</span>
      <input name="committed_date" type="date" required>
      <small class="muted">${deadline.p80 < tomorrowUtc() ? 'The forecast date has already arrived. Select a future date.' : 'Choose the P80 date or a later date.'}</small>
    </label>
    <p class="message error" role="alert" hidden></p>
    <div class="actions">
      <button type="submit" class="primary">${submitLabel}</button>
      ${onRevise ? '<button type="button" class="secondary revise">Revise order</button>' : ''}
    </div>`;
  const dateInput = form.querySelector('input');
  const buttons = form.querySelectorAll('button');
  const [submit, revise] = buttons;
  const errorBox = form.querySelector('[role="alert"]');
  const controls = [dateInput, ...buttons, ...lockDuringSave];
  const minimumDate = () => [tomorrowUtc(), deadline.p80].sort().at(-1);
  dateInput.min = minimumDate();
  dateInput.value = dateInput.min;
  if (onRevise) revise.addEventListener('click', onRevise);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    dateInput.min = minimumDate();
    if (!form.reportValidity()) return;
    errorBox.hidden = true;
    for (const control of controls) control.disabled = true;
    submit.textContent = 'Confirming…';
    let updated;
    try {
      updated = await api('/orders', {
        method: 'POST', body: { order_id: order.order_id, committed_date: dateInput.value },
      });
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.hidden = false;
      for (const control of controls) control.disabled = false;
      submit.textContent = submitLabel;
      return;
    }
    if (form.isConnected) onConfirmed(updated);
  });
  return form;
}
