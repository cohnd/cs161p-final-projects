// Class board (index.html): one row per student in students.csv with their
// project, links and a Run button, sorted by name; other projects underneath.
// Designed to be embedded in an iframe (see lib/embed.js).
import { SITE } from '../config.js';
import { $, esc, plural } from '../lib/dom.js';
import { isEmbedded, setupEmbedding } from '../lib/embed.js';
import { HubData, runUrl } from '../lib/hub-data.js';
import { ICONS, collectLinks, linkPill, zipBadge } from '../lib/links.js';
import { STATUS, statusBadge, statusLegend } from '../lib/status.js';

const COLUMNS = 7;
let hub = null;

function projectCell(project, student) {
  if (!project) {
    if (!student?.repoUrl) return '<span class="none" title="No repository submitted yet">—</span>';
    const repoName = student.repoUrl.split('/').pop();
    return `<div class="project-title">${esc(repoName)}</div>
      <div class="project-meta">Repository not available</div>`;
  }
  const meta = [];
  if (project.entry) meta.push(`<code>${esc(project.entry)}</code>`);
  else meta.push('<span class="chip err">no Python file</span>');
  if (project.imports.length) meta.push(esc(project.imports.join(', ')));
  const warnings = project.warnings
    .map((w) => `<span class="chip warn" title="${esc(w.message)}">${esc(w.module)}</span>`).join('');
  return `<div class="project-title">${esc(project.title)}</div>
    <div class="project-meta">${meta.join(' · ')}${warnings ? ` ${warnings}` : ''}</div>`;
}

function runCell(project) {
  if (!project?.entry) return '<span class="none">—</span>';
  // A framed page can't be cross-origin isolated (needed for input()), so run in a new tab.
  const target = isEmbedded ? ' target="_blank" rel="noopener"' : '';
  return `<a class="btn primary small" href="${runUrl(project.id)}"${target} title="Run ${esc(project.entry)} in the browser">${ICONS.play}Run</a>`;
}

function row({ student, project }) {
  const links = Object.fromEntries(collectLinks(student, project).map((l) => [l.key, l]));
  const name = student ? esc(student.name) : `<span class="mono">${esc(project.id)}</span>`;
  return `<tr>
    <td class="student" data-label="Student">${name}</td>
    <td data-label="Project">${projectCell(project, student)}</td>
    <td class="col-status" data-label="Status">${statusBadge(student?.status)}</td>
    <td class="col-link" data-label="Repo">${project?.source === 'zip' ? zipBadge(project, student) : linkPill(links.repoUrl)}</td>
    <td class="col-run" data-label="Run">${runCell(project)}</td>
    <td class="col-link" data-label="Demo">${linkPill(links.demoVideo)}</td>
    <td class="col-link" data-label="Walkthrough">${linkPill(links.walkthroughVideo)}</td>
  </tr>`;
}

function matches(query, { student, project }) {
  if (!query) return true;
  const haystack = [student?.name, student?.repoUrl, project?.id, project?.title, project?.entry,
    STATUS[student?.status?.state]?.label, ...(project?.imports || [])];
  return haystack.some((v) => v && String(v).toLowerCase().includes(query));
}

const emptyRow = (html) => `<tr class="empty-row"><td colspan="${COLUMNS}">${html}</td></tr>`;

function render() {
  const query = $('#q').value.trim().toLowerCase();
  const studentRows = [...hub.students]
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }))
    .map((s) => ({ student: s, project: hub.project(s.projectId) }));
  // Example projects (folders starting with _) never appear on the board; open them directly via run.html?p=<folder>.
  const otherRows = hub.unlinkedProjects().filter((p) => !p.example).map((p) => ({ student: null, project: p }));
  const shown = studentRows.filter((r) => matches(query, r));

  if (shown.length) {
    $('#students').innerHTML = shown.map(row).join('');
  } else if (studentRows.length) {
    $('#students').innerHTML = emptyRow('No students match your search.');
  } else {
    $('#students').innerHTML = emptyRow(`
      <h2>No students yet</h2>
      Add rows to <code>students.csv</code> (name, github_url, demo_video, walkthrough_video), then download their projects:
      <pre>python hub.py sync</pre>`);
  }

  const shownOthers = isEmbedded ? [] : otherRows.filter((r) => matches(query, r));
  $('#others-wrap').hidden = !shownOthers.length;
  $('#others').innerHTML = shownOthers.map(row).join('');

  const count = (state) => studentRows.filter((r) => r.student.status?.state === state).length;
  const demos = studentRows.filter((r) => r.student.demoVideo).length;
  const walkthroughs = studentRows.filter((r) => r.student.walkthroughVideo).length;
  $('#stats').textContent = [
    plural(studentRows.length, 'student'),
    ...Object.entries(STATUS).map(([state, s]) => `${count(state)} ${s.label.toLowerCase()}`),
    plural(demos, 'demo'), plural(walkthroughs, 'walkthrough'),
  ].join(' · ');
}

async function main() {
  setupEmbedding();
  document.title = SITE.title;
  $('#site-title').textContent = SITE.title;
  $('#site-subtitle').textContent = SITE.subtitle;
  if (location.protocol === 'file:') {
    $('#banner').hidden = false;
    $('#banner').innerHTML = 'This page has to be served over http. In this folder run <code>python hub.py</code> (or double-click <code>start-hub.bat</code>).';
  }
  try {
    hub = await HubData.load();
  } catch (err) {
    $('#students').innerHTML = emptyRow(`<h2>Couldn't load the project list</h2>
      Start the hub with <code>python hub.py</code>. (${esc(err.message)})`);
    return;
  }
  if (hub.generated) {
    $('#updated').textContent = `Updated ${hub.generated.toLocaleString(undefined, { month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit' })}`;
  }
  // Instructor only: open <site>/?admin to get a link to the page where the site rebuild is started.
  if (new URLSearchParams(location.search).has('admin')) {
    $('#refresh').href = SITE.refreshUrl;
    $('#refresh').hidden = false;
  }
  $('#legend').innerHTML = statusLegend();
  render();
  $('#q').addEventListener('input', render);
}

main();
