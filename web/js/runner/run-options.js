// The runner's settings controls (Setup and Input tabs), remembered per project.
import { $ } from '../lib/dom.js';
import { getPref, projectPrefs, setPref } from '../lib/prefs.js';

export class RunOptions {
  constructor(project) {
    this.prefs = projectPrefs(project.id);
    this.cwdSelect = $('#cwd');
    this.autorunBox = $('#autorun');
    this.scriptArea = $('#auto-input');
    this.scriptBox = $('#auto-input-on');

    this.cwdSelect.value = this.prefs.get('cwd', project.cwd || 'entry');
    this.autorunBox.checked = getPref('autorun', true);
    this.scriptArea.value = this.prefs.get('autoInput', '');
    this.scriptBox.checked = this.prefs.get('autoInputOn', false);

    this.cwdSelect.addEventListener('change', () => this.prefs.set('cwd', this.cwd));
    this.autorunBox.addEventListener('change', () => setPref('autorun', this.autorun));
    this.scriptBox.addEventListener('change', () => this.prefs.set('autoInputOn', this.scriptBox.checked));
    this.scriptArea.addEventListener('input', () => {
      this.prefs.set('autoInput', this.scriptArea.value);
      if (this.scriptArea.value.trim() && !this.scriptBox.checked) {    // typing lines implies "use them"
        this.scriptBox.checked = true;
        this.prefs.set('autoInputOn', true);
      }
    });
  }

  /** "entry" (folder of the file being run) or "root" (project folder). */
  get cwd() { return this.cwdSelect.value; }

  get autorun() { return this.autorunBox.checked; }

  /** Lines to feed to input() automatically this run (empty if switched off). */
  scriptedLines() {
    if (!this.scriptBox.checked) return [];
    const lines = this.scriptArea.value.replace(/\r/g, '').split('\n');
    while (lines.length && lines[lines.length - 1] === '') lines.pop();
    return lines;
  }
}
