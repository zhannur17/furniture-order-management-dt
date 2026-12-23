// DIP-22. Static file credits are independent of order, customer and forecast data.
let catalog;

export function validReference(entry) {
  if (!entry || typeof entry.file !== 'string' || !/^[A-Za-z0-9._ ,()-]+\.jpg$/i.test(entry.file)) return false;
  const page = 'https://commons.wikimedia.org/wiki/File:' + entry.file.replaceAll(' ', '_');
  if (entry.source_url !== page || !entry.credit || !entry.caption) return false;
  if (entry.license === 'Public domain (author release)') return entry.license_url === page + '#Licensing';
  if (entry.license === 'CC0 1.0') return entry.license_url === 'https://creativecommons.org/publicdomain/zero/1.0/';
  const parts = /^CC (BY|BY-SA) ([234]\.0)$/.exec(entry.license);
  return Boolean(parts && entry.license_url === 'https://creativecommons.org/licenses/' + parts[1].toLowerCase() + '/' + parts[2] + '/');
}

function link(label, href) {
  const a = document.createElement('a');
  a.href = href;
  a.textContent = label;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  a.referrerPolicy = 'no-referrer';
  return a;
}

export async function displayPhotoSource(heading, productType) {
  // The manager may open a source page. Never request remote images or attach order details.
  catalog ??= fetch(new URL('./catalog-photos.json', import.meta.url), {mode:'same-origin', redirect:'error'})
    .then(response => response.ok ? response.json() : null)
    .then(manifest => Array.isArray(manifest?.entries) ? manifest.entries.filter(validReference) : [])
    .catch(() => []);
  const entry = (await catalog).find(row => row.product_type === productType);
  if (!entry || !heading.parentNode) return;
  const note = document.createElement('details');
  note.className = 'catalog-photo';
  const label = document.createElement('summary');
  label.textContent = 'Reference photo · ' + entry.caption;
  const credit = document.createElement('p');
  credit.append(link(entry.file + ' ↗', entry.source_url), ' · ' + entry.credit + ' · ', link(entry.license, entry.license_url));
  const text = document.createElement('small');
  text.textContent = 'Open the original on Wikimedia Commons. This example has no effect on the order or its forecast.';
  note.append(label, credit, text);
  heading.after(note);
}
