// Shows one file: text with line numbers, an image, or a note for binary files.
import { esc, formatBytes } from '../lib/dom.js';

const TEXT_EXT = /\.(py|pyw|txt|md|csv|tsv|json|ipynb|html?|css|js|toml|cfg|ini|ya?ml|xml|log|sql|sh|bat|ps1|gitignore|env|rst|dat)$/i;
const IMAGE_EXT = /\.(png|jpe?g|gif|bmp|webp|svg|ico)$/i;
const MAX_TEXT_BYTES = 1024 * 1024;

export const isImagePath = (path) => IMAGE_EXT.test(path);

function looksBinary(bytes) {
  const n = Math.min(bytes.length, 4096);
  for (let i = 0; i < n; i++) if (bytes[i] === 0) return true;
  return false;
}

/**
 * @param {HTMLElement} container
 * @param {{path: string, url?: string, bytes?: Uint8Array}} file  url is used for images and the download link
 */
export function renderFile(container, { path, url, bytes }) {
  const name = path.split('/').pop();
  const download = url ? `<a href="${esc(url)}" download="${esc(name)}">download</a>` : '';
  const head = `<div class="vhead">${esc(path)}${download}</div>`;
  let body;
  if (isImagePath(path) && url) {
    body = `<img src="${esc(url)}" alt="${esc(name)}">`;
  } else if (bytes && bytes.length <= MAX_TEXT_BYTES && (TEXT_EXT.test(path) || !looksBinary(bytes))) {
    const lines = new TextDecoder().decode(bytes).replace(/\r\n?/g, '\n').replace(/\n$/, '').split('\n');
    body = `<pre>${lines.map((line) => `<span>${esc(line) || ' '}</span>`).join('')}</pre>`;
  } else {
    body = `<div class="help pad">Binary file${bytes ? `, ${formatBytes(bytes.length)}` : ''}.</div>`;
  }
  container.innerHTML = `<div class="viewer">${head}${body}</div>`;
}
