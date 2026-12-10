export function escapeHtml(value) {
  const replacements = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  return String(value ?? '').replace(/[&<>"']/g, character => replacements[character]);
}

export async function api(path, { body, headers = {}, ...options } = {}) {
  const request = { ...options, headers: { Accept: 'application/json', ...headers } };
  if (body !== undefined) {
    request.headers['Content-Type'] = 'application/json';
    request.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch('/api' + path, request);
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Cannot reach the order service. Check your connection and try again.');
  }
  if (response.ok) return response.status === 204 ? null : response.json();

  const payload = await response.json().catch(() => null);
  const info = payload?.error;
  const details = (info?.details ?? []).map(detail =>
    detail.field && detail.problem ? `${detail.field}: ${detail.problem}` : detail.material
  ).filter(Boolean);
  const message = info?.message || `The order service returned HTTP ${response.status}.`;
  throw new Error([message, ...details].join(' '));
}
