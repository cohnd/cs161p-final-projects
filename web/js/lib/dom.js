// Small DOM and formatting helpers shared by every page.

export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

/** Escape text for use inside HTML markup or attribute values. */
export const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);

/** 1536 -> "1.5 KB" */
export function formatBytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(n < 10240 ? 1 : 0)} KB`;
  return `${(n / 1048576).toFixed(1)} MB`;
}

export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

/** URL of a file inside a project folder, with each path segment encoded. */
export function projectFileUrl(projectId, path = '') {
  const encoded = path.split('/').map(encodeURIComponent).join('/');
  return new URL(`projects/${encodeURIComponent(projectId)}/${encoded}`, document.baseURI).href;
}
