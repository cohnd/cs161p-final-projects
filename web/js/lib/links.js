// Links shown for a student/project: repository, demo video, walkthrough video.
// Both pages render them through here so they look and behave the same.
// Links always open in a new tab: the board is often embedded in an iframe.
import { esc, projectFileUrl } from './dom.js';

const svg = (body, filled = false) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true" fill="${filled ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

export const ICONS = {
  code: svg('<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>'),
  play: svg('<path d="M7 4.5v15l12.5-7.5z"/>', true),
  steps: svg('<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>'),
  zip: svg('<path d="M21 8v13H3V8M1 3h22v5H1zM10 12h4"/>'),
};

/** The link kinds, in display order. Add new kinds (e.g. slides) here. */
export const LINK_KINDS = [
  { key: 'repoUrl', label: 'Repository', short: 'Repo', icon: ICONS.code, cls: '' },
  { key: 'demoVideo', label: 'Demo video', short: 'Demo', icon: ICONS.play, cls: 'video' },
  { key: 'walkthroughVideo', label: 'Walkthrough video', short: 'Walkthrough', icon: ICONS.steps, cls: 'video' },
];

/** [{key, label, short, icon, cls, url}] for every link kind; url is null when missing. */
export function collectLinks(student, project) {
  const source = {
    // A project handed in as a zip is what runs, so don't point at a repository that isn't it.
    repoUrl: project?.source === 'zip' ? null : (student?.repoUrl || project?.repoUrl),
    demoVideo: student?.demoVideo,
    walkthroughVideo: student?.walkthroughVideo,
  };
  return LINK_KINDS.map((kind) => ({ ...kind, url: source[kind.key] || null }));
}

/** One link as a pill button, or a faint dash when it's missing. */
export function linkPill(link) {
  if (!link.url) return `<span class="link-none" title="${esc(link.label)} not provided yet">—</span>`;
  return `<a class="link-pill ${link.cls}" href="${esc(link.url)}" target="_blank" rel="noopener" title="${esc(link.label)}">${link.icon}${esc(link.short)}</a>`;
}

/**
 * Pill shown in place of the repository link for a project handed in as a zip. It opens the README:
 * the student's repository page if they have one (GitHub renders it), else the README in the zip.
 */
export function zipBadge(project, student) {
  const when = project.upload?.imported
    ? ` on ${new Date(project.upload.imported).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}` : '';
  const href = student?.repoUrl || (project.readme ? projectFileUrl(project.id, project.readme) : null);
  const title = `Handed in as ${project.upload?.zipFile || 'a zip file'}${when}${href ? '. Click to read the README.' : ''}`;
  const inner = `${ICONS.zip}Zip`;
  return href
    ? `<a class="link-pill zip" href="${esc(href)}" target="_blank" rel="noopener" title="${esc(title)}">${inner}</a>`
    : `<span class="link-pill zip" title="${esc(title)}">${inner}</span>`;
}

/** All available links as pills (missing ones are left out). */
export function linkPills(student, project) {
  const pills = collectLinks(student, project).filter((l) => l.url).map(linkPill);
  if (project?.source === 'zip') pills.unshift(zipBadge(project, student));
  return pills.join('');
}
