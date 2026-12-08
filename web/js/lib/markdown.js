// A small Markdown-to-HTML renderer for student READMEs: headings, paragraphs, lists,
// code, quotes, rules, links, bold/italic. Everything is HTML-escaped first, and only
// http(s)/mailto links are kept, so a README can't inject markup or scripts.
import { esc } from './dom.js';

const safeUrl = (url) => (/^(https?:|mailto:)/i.test(url.trim()) ? url.trim() : null);

/** Inline formatting for one line of already-plain text. */
function inline(text) {
  const spans = [];
  const keep = (html) => `\u0000${spans.push(html) - 1}\u0000`;
  let s = text
    .replace(/`([^`]+)`/g, (_, code) => keep(`<code>${esc(code)}</code>`))
    .replace(/!?\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, (all, label, url) => {
      const href = safeUrl(url.replace(/&amp;/g, '&'));
      return keep(href && !all.startsWith('!')
        ? `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(label) || esc(href)}</a>` : esc(label));
    })
    .replace(/<?(https?:\/\/[^\s<>)]+[^\s<>).,;:!?])>?/g, (_, url) => keep(`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(url)}</a>`));
  s = esc(s)
    .replace(/\*\*([^*]+)\*\*|__([^_]+)__/g, (_, a, b) => `<strong>${a || b}</strong>`)
    .replace(/(^|[^\w*])\*([^*\s][^*]*)\*(?!\w)|(^|[^\w_])_([^_\s][^_]*)_(?!\w)/g,
      (_, p1, a, p2, b) => `${p1 ?? p2}<em>${a ?? b}</em>`);
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => spans[Number(i)]);
}

const LIST_ITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;

export function renderMarkdown(source) {
  const lines = String(source).replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  let para = [];
  const flush = () => { if (para.length) out.push(`<p>${para.map(inline).join(' ')}</p>`); para = []; };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const fence = line.match(/^\s*(```|~~~)/);
    if (fence) {
      flush();
      const code = [];
      for (i++; i < lines.length && !lines[i].trim().startsWith(fence[1]); i++) code.push(lines[i]);
      out.push(`<pre><code>${esc(code.join('\n'))}</code></pre>`);
      continue;
    }
    if (!line.trim()) { flush(); continue; }
    const heading = line.match(/^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/);
    if (heading) { flush(); out.push(`<h${heading[1].length}>${inline(heading[2])}</h${heading[1].length}>`); continue; }
    if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); out.push('<hr>'); continue; }
    if (/^\s*>/.test(line)) {
      flush();
      const quote = [];
      for (; i < lines.length && /^\s*>/.test(lines[i]); i++) quote.push(lines[i].replace(/^\s*>\s?/, ''));
      i--;
      out.push(`<blockquote>${renderMarkdown(quote.join('\n'))}</blockquote>`);
      continue;
    }
    const item = line.match(LIST_ITEM);
    if (item) {
      flush();
      const ordered = /\d/.test(item[2]);
      const items = [];
      for (; i < lines.length; i++) {
        const m = lines[i].match(LIST_ITEM);
        if (m) items.push(inline(m[3]));
        else if (lines[i].trim() && /^\s+\S/.test(lines[i]) && items.length) items[items.length - 1] += ' ' + inline(lines[i].trim());
        else break;
      }
      i--;
      out.push(`<${ordered ? 'ol' : 'ul'}>${items.map((t) => `<li>${t}</li>`).join('')}</${ordered ? 'ol' : 'ul'}>`);
      continue;
    }
    para.push(line.trim());
  }
  flush();
  return out.join('\n');
}
