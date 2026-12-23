import { renderNewOrder } from './new-order.js?v=cycle4';
import { renderOrders, renderFactory } from './overview.js?v=cycle4';

const pages = new Map([
  ['new', { title: 'New order', render: renderNewOrder }],
  ['orders', { title: 'Orders', render: renderOrders }],
  ['factory', { title: 'Factory status', render: renderFactory }],
]);

async function navigate() {
  const hash = location.hash.slice(1);
  if (hash === 'main-content') return;
  const orderId=/^order\/(ORD-[A-Za-z0-9-]+)$/.exec(hash)?.[1];
  const route = orderId ? 'orders' : pages.has(hash) ? hash : 'new';
  const page = pages.get(route);
  document.title = `Sylva Twin · ${page.title}`;
  document.querySelector('#title').textContent = page.title;
  document.querySelector('#create').hidden = route !== 'orders';
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#' + route) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  // A response from the previous screen can finish after a route change.
  const screen = document.createElement('div');
  screen.className = 'screen';
  document.querySelector('#view').replaceChildren(screen);
  window.scrollTo(0, 0);
  try {
    await page.render(screen,orderId);
  } catch (error) {
    const alert = document.createElement('p');
    alert.className = 'message error';
    alert.setAttribute('role', 'alert');
    alert.textContent = error.message;
    const retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'secondary';
    retry.textContent = 'Try again';
    retry.addEventListener('click', navigate);
    screen.replaceChildren(alert, retry);
  }
}

document.querySelector('.skip-link').addEventListener('click', event => {
  event.preventDefault();
  document.querySelector('main').focus();
});
window.addEventListener('hashchange', navigate);
navigate();
