// Project status badges (Ready for review / In progress / Just started).
// The status itself is worked out by hubkit/progress.py; this only displays it.
import { esc } from './dom.js';

/** Display order is the order here. Add new states in progress.py and here. */
export const STATUS = {
  ready: {
    label: 'Ready for review', cls: 'ready',
    help: 'Finished and ready to try.',
  },
  'in-progress': {
    label: 'In progress', cls: 'progress',
    help: 'Still being worked on: parts may be missing or not work yet.',
  },
  'just-started': {
    label: 'Just started', cls: 'started',
    help: "Only a placeholder so far: it doesn't do anything yet.",
  },
};

/** Badge for a student's status ({state, source}), or a faint dash when there's none. */
export function statusBadge(status) {
  const info = status && STATUS[status.state];
  if (!info) return '<span class="none">—</span>';
  return `<span class="status ${info.cls}" title="${esc(info.help)}">${esc(info.label)}</span>`;
}

/** One-line key explaining the badges, for under a list of them. */
export function statusLegend() {
  return Object.values(STATUS)
    .map((s) => `<span><span class="status ${s.cls}">${esc(s.label)}</span> ${esc(s.help)}</span>`).join('');
}
