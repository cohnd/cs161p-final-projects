// Links shown for a student/project: repository, demo video, walkthrough video.
// Both pages render them through here so they look and behave the same.
// Links always open in a new tab: the board is often embedded in an iframe.
import { esc } from './dom.js';

const svg = (body, filled = false) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true" fill="${filled ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

export const ICONS = {
  code: svg('<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>'),
  play: svg('<path d="M7 4.5v15l12.5-7.5z"/>', true),
  steps: svg('<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>'),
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
    repoUrl: student?.repoUrl || project?.repoUrl,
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

/** All available links as pills (missing ones are left out). */
export function linkPills(student, project) {
  return collectLinks(student, project).filter((l) => l.url).map(linkPill).join('');
}
