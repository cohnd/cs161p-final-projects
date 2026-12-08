// readme.html?p=<project id>: a project's README (stored with the project on this site)
// rendered as a page of its own. The class board's Zip badge opens it.
import { $, esc, projectFileUrl } from '../lib/dom.js';
import { HubData } from '../lib/hub-data.js';
import { renderMarkdown } from '../lib/markdown.js';

function show(html) { $('#readme').innerHTML = html; }

async function main() {
  const id = new URLSearchParams(location.search).get('p');
  const hub = await HubData.load();
  const project = id && hub.project(id);
  if (!project) return show('<p>Project not found.</p>');
  const student = hub.studentFor(id);
  const title = student ? `${student.name}: ${project.title}` : project.title;
  document.title = `README · ${title}`;
  $('#crumb').textContent = title;
  if (!project.readme) return show('<p>This project has no README.</p>');
  const res = await fetch(projectFileUrl(id, project.readme));
  if (!res.ok) return show(`<p>Couldn't load the README (HTTP ${res.status}).</p>`);
  const text = await res.text();
  show(/\.(md|markdown)$/i.test(project.readme) ? renderMarkdown(text) : `<pre>${esc(text)}</pre>`);
}

main().catch((err) => show(`<p>Couldn't load the README: ${esc(err.message)}</p>`));
