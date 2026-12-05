// The runner's side panel: Setup (project, links, packages, log), Code
// (browse the project's files), Output files and Plots.
import { $, $$, esc, formatBytes, projectFileUrl } from '../lib/dom.js';
import { collectLinks } from '../lib/links.js';
import { isImagePath, renderFile } from './file-view.js';

export class SidePanel {
  constructor() {
    for (const button of $$('.tabs button')) button.addEventListener('click', () => this.showTab(button.dataset.tab));
    this.outputUrls = [];
    this.plotCount = 0;
  }

  showTab(name) {
    for (const b of $$('.tabs button')) b.classList.toggle('active', b.dataset.tab === name);
    for (const p of $$('.side .panel')) p.hidden = p.id !== `tab-${name}`;
  }

  // ---- Setup tab ----

  setProject(project, student) {
    // For a zip upload the "Handed in" row below replaces the repository link.
    const links = collectLinks(student, project).filter((l) => !(l.key === 'repoUrl' && project.source === 'zip')).map((l) => [
      l.label,
      l.url ? `<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.url.replace(/^https?:\/\/(www\.)?/, ''))}</a>`
        : '<span class="faint">not provided yet</span>',
    ]);
    const rows = [
      student ? ['Student', esc(student.name)] : null,
      ...links,
      ['Folder', `<span class="mono">projects/${esc(project.id)}</span>`],
      project.upload ? ['Handed in', `${esc(project.upload.zipFile || 'zip file')}${project.upload.imported ? `, ${esc(new Date(project.upload.imported).toLocaleDateString())}` : ''}`] : null,
      project.updated ? ['Last commit', esc(new Date(project.updated).toLocaleString())] : null,
      ['Detected', project.entryDetected ? `<code>${esc(project.entryDetected)}</code>` : '<span class="chip err">no Python file</span>'],
      ['Files', `${project.files.length} files, ${project.pyFiles} Python · ${formatBytes(project.totalBytes)}`],
      project.requirementsFile ? ['Requirements', `<code>${esc(project.requirementsFile)}</code>`] : null,
      project.skipped.length ? ['Skipped', project.skipped.map((s) => `<div><code>${esc(s.path)}</code> <span class="faint">${esc(s.reason)}</span></div>`).join('')] : null,
    ].filter(Boolean);
    $('#proj-info').innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('');
    this.setWarnings(project.warnings);
    this._renderCodeBrowser(project);
  }

  setWarnings(warnings) {
    $('#warn-info').innerHTML = warnings.length
      ? `<h3>Browser limitations</h3>${warnings.map((w) => `<div class="warn-row"><span class="chip warn">⚠ ${esc(w.module)}</span> <span class="muted">${esc(w.message)}</span></div>`).join('')}`
      : '';
  }

  setPackages(info) {
    const chips = (list, cls = '') => list.map((x) => `<span class="chip ${cls}">${esc(x)}</span>`).join('');
    const parts = [];
    if (info.imports.length) parts.push(`<div class="help">Imports: ${chips(info.imports)}</div>`);
    if (info.requirements.length) parts.push(`<div class="help">requirements.txt: ${chips(info.requirements)}</div>`);
    if (info.loaded.length) parts.push(`<div class="help">Loaded (Pyodide): ${chips(info.loaded, 'ok')}</div>`);
    if (info.installed.length) parts.push(`<div class="help">Installed (PyPI): ${chips(info.installed, 'ok')}</div>`);
    for (const f of info.failed) parts.push(`<div class="log error">Couldn't install ${esc(f.name)} (${esc(f.reason)}): ${esc(f.error)}</div>`);
    if (!parts.length) parts.push('<div class="help">Standard library only — nothing to install.</div>');
    parts.push(`<div class="faint small">Python ${esc(info.python)} · Pyodide ${esc(info.pyodide)}</div>`);
    $('#pkg-info').innerHTML = parts.join('');
    $('#pkg-info').classList.remove('muted');
    this.setWarnings(info.warnings);
  }

  /** Replace the setup log with a session's entries. */
  showLog(entries) {
    $('#setup-log').innerHTML = '';
    entries.forEach((e) => this.appendLog(e));
  }

  appendLog({ text, level }) {
    const div = document.createElement('div');
    div.className = level || 'info';
    div.textContent = text;
    $('#setup-log').append(div);
  }

  // ---- Code tab ----

  _renderCodeBrowser(project) {
    const list = $('#code-files');
    list.innerHTML = project.files
      .map((f, i) => `<li data-i="${i}"><span>${esc(f.path)}</span><span class="size">${formatBytes(f.size)}</span></li>`)
      .join('');
    list.onclick = async (ev) => {
      const item = ev.target.closest('li');
      if (!item) return;
      this._select(list, item);
      const { path } = project.files[Number(item.dataset.i)];
      const url = projectFileUrl(project.id, path);
      if (isImagePath(path)) return renderFile($('#code-view'), { path, url });
      try {
        const res = await fetch(url, { cache: 'no-store' });
        renderFile($('#code-view'), { path, url, bytes: new Uint8Array(await res.arrayBuffer()) });
      } catch (err) {
        $('#code-view').textContent = `Couldn't load ${path}: ${err.message}`;
      }
      return undefined;
    };
  }

  // ---- Output files tab ----

  /** Files the program created or changed: [{path, size, new, data?}] */
  setOutputFiles(files) {
    this.outputUrls.forEach(URL.revokeObjectURL);
    this.outputUrls = [];
    this._setCount('#files-count', files.length);
    $('#out-view').innerHTML = '';
    const list = $('#out-files');
    list.innerHTML = files
      .map((f, i) => `<li data-i="${i}"><span class="tag">${f.new ? 'new' : 'changed'}</span><span>${esc(f.path)}</span><span class="size">${formatBytes(f.size)}</span></li>`)
      .join('');
    list.onclick = (ev) => {
      const item = ev.target.closest('li');
      if (!item) return;
      this._select(list, item);
      const file = files[Number(item.dataset.i)];
      if (!file.data) {
        $('#out-view').innerHTML = '<div class="help">Too large to show here.</div>';
        return;
      }
      const url = URL.createObjectURL(new Blob([file.data]));
      this.outputUrls.push(url);
      renderFile($('#out-view'), { path: file.path, url, bytes: file.data });
    };
    list.querySelector('li')?.click();
  }

  // ---- Plots tab ----

  clearPlots() {
    for (const img of $$('#plots img')) URL.revokeObjectURL(img.src);
    $('#plots').innerHTML = '';
    this.plotCount = 0;
    this._setCount('#plots-count', 0);
  }

  addPlot(pngBytes, title) {
    const url = URL.createObjectURL(new Blob([pngBytes], { type: 'image/png' }));
    const div = document.createElement('div');
    div.className = 'plot';
    div.innerHTML = `<div class="cap"><span>${esc(title)}</span><a href="${url}" download="${esc(title.replace(/[^\w.-]+/g, '_'))}.png">download</a></div><img alt="${esc(title)}" src="${url}">`;
    $('#plots').append(div);
    this._setCount('#plots-count', ++this.plotCount);
    if (this.plotCount === 1) this.showTab('plots');
  }

  // ---- helpers ----

  _select(list, item) {
    for (const li of list.querySelectorAll('li')) li.classList.toggle('active', li === item);
  }

  _setCount(selector, n) {
    const el = $(selector);
    el.hidden = !n;
    el.textContent = n;
  }
}
