// Runner page (run.html?p=<project folder>). The Runner class wires together
// the terminal, keyboard input, Python sessions (workers) and the side panel.
import { $, esc, projectFileUrl } from '../lib/dom.js';
import { HubData } from '../lib/hub-data.js';
import { linkPills } from '../lib/links.js';
import { getPref, projectPrefs, setPref } from '../lib/prefs.js';
import { statusBadge } from '../lib/status.js';
import { LineInput } from './line-input.js';
import { FromWorker } from './protocol.js';
import { RunOptions } from './run-options.js';
import { Session, SessionState } from './session.js';
import { SidePanel } from './side-panel.js';
import { TerminalView, ansi } from './terminal.js';

const STOP_GRACE_MS = 1500;                    // after Stop, wait this long for KeyboardInterrupt before killing
const REFRESH_MAX_BYTES = 2 * 1024 * 1024;     // files re-copied before a run that was prepared ahead of time
const REFRESH_AFTER_MS = 1500;

function setStatus(kind, text) {
  const pill = $('#state');
  pill.className = `pill ${kind}`;
  pill.textContent = text;
}

function showOverlay(html) {
  $('#overlay-box').innerHTML = html;
  $('#overlay').hidden = false;
}

class Runner {
  constructor(project, student) {
    this.project = project;
    this.student = student;
    this.prefs = projectPrefs(project.id);
    this.terminal = new TerminalView($('#terminal'));
    this.input = new LineInput(this.terminal, { onInterrupt: () => this.stop() });
    this.panel = new SidePanel();
    this.options = new RunOptions(project);
    this.entrySelect = $('#entry');
    this.current = null;     // session whose program is shown in the terminal
    this.spare = null;       // session being prepared for the next run
    this.finished = new WeakSet();
    this.notes = [];
    this.runStartedAt = 0;
    this.killTimer = null;
  }

  /** Fill in the page for this project (no Python yet). */
  render() {
    const { project, student } = this;
    document.title = `${student ? student.name : project.title} · Run`;
    $('#title').textContent = project.title;
    $('#student').textContent = student ? student.name : '';
    $('#status').innerHTML = student?.status ? statusBadge(student.status) : '';
    $('#links').innerHTML = linkPills(student, project);
    this.panel.setProject(project, student);

    this.entrySelect.innerHTML = project.entries
      .map((e) => `<option value="${esc(e)}">${esc(e)}${e === project.entryDetected ? '  ★' : ''}</option>`).join('');
    const saved = this.prefs.get('entry', null);
    this.entrySelect.value = project.entries.includes(saved) ? saved : project.entry || project.entries[0] || '';
    this.entrySelect.addEventListener('change', () => {
      this.prefs.set('entry', this.entrySelect.value);
      if (!this._starting()) this.run();       // a run that is still starting picks up the new choice
    });

    $('#run').addEventListener('click', () => this.run());
    $('#stop').addEventListener('click', () => this.stop());
    this.terminal.bindShortcuts({ 'Ctrl+Enter': () => this.run() });
    document.addEventListener('keydown', (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') { ev.preventDefault(); this.run(); }
    });
    this.terminal.onData((data) => {
      if (this.current?.active) this.input.handle(data);
      else if (data === '\r') this.run();
    });
  }

  /** Start Python in the background, and run straight away if autorun is on. */
  start() {
    this.spare = this._newSession();
    this.panel.showLog(this.spare.log);
    if (this.options.autorun) {
      this.run();
    } else {
      setStatus('busy', 'Loading');
      this.terminal.writeLine(ansi.gray('Python is loading in the background. Press Enter or ▶ Run to start.'));
      const session = this.spare;
      session.ready.then(() => { if (!this.current) setStatus('ok', 'Ready'); }, () => setStatus('err', 'Setup failed'));
    }
    this.terminal.focus();
  }

  async run() {
    if (!this.entrySelect.value) return;
    if (this.current?.state === SessionState.RUNNING) {
      this.current.terminate();
      this._finish(this.current, { killed: true, quiet: true });
    } else if (this._starting()) {
      return;
    }

    const session = this.spare?.active ? this.spare : this._newSession();
    this.spare = null;
    this.current = session;
    this.panel.showLog(session.log);
    if (session.info) this.panel.setPackages(session.info);
    this._resetForRun();
    setStatus('busy', session.state === SessionState.READY ? 'Starting' : 'Preparing');
    if (session.state === SessionState.PREPARING) this.terminal.showProgress('Starting Python');

    try {
      await session.ready;
    } catch (err) {
      if (this.current === session) this._setupFailed(err);
      return;
    }
    if (this.current !== session) return;          // replaced while loading
    this.terminal.clearProgress();

    const entry = this.entrySelect.value;          // read now: it may have changed while loading
    this.terminal.writeLine(ansi.gray(`▶ python ${entry}`));
    this._printSetupProblems(session.info);
    this.input.addScripted(this.options.scriptedLines());
    const preparedEarlier = performance.now() - session.readyAt > REFRESH_AFTER_MS;
    session.start({
      entry,
      cwd: this.options.cwd,
      cols: this.terminal.cols,
      rows: this.terminal.rows,
      refresh: preparedEarlier ? this.project.files.filter((f) => f.size <= REFRESH_MAX_BYTES).map((f) => f.path) : null,
    });
    this.runStartedAt = performance.now();
    setStatus('run', 'Running');
    $('#stop').disabled = false;
    this.terminal.focus();
  }

  stop() {
    const session = this.current;
    if (session?.state !== SessionState.RUNNING) return;
    session.interrupt();                           // lets the program's own `except KeyboardInterrupt` run
    setStatus('busy', 'Stopping');
    this.killTimer = setTimeout(() => {
      if (session.state === SessionState.RUNNING) {
        session.terminate();
        this._finish(session, { killed: true });
      }
    }, STOP_GRACE_MS);
  }

  // ---- worker messages ----

  _newSession() {
    const { project } = this;
    return new Session(
      { base: projectFileUrl(project.id), files: project.files.map((f) => f.path), packages: project.packages },
      (session, msg) => this._onMessage(session, msg),
    );
  }

  /** The session whose setup log the panel is showing. */
  get _logSession() {
    return this.current || this.spare;
  }

  _onMessage(session, msg) {
    const shown = session === this.current;
    const logged = session === this._logSession;
    switch (msg.type) {
      case FromWorker.STATUS:
        if (logged) this.panel.appendLog(session.log[session.log.length - 1]);
        if (shown && session.state === SessionState.PREPARING && msg.level !== 'detail') this.terminal.showProgress(msg.text);
        break;
      case FromWorker.NOTE:
        if (logged) this.panel.appendLog(session.log[session.log.length - 1]);
        if (shown) this.notes.push(msg.text);
        break;
      case FromWorker.READY:
        if (logged) {
          this.panel.appendLog(session.log[session.log.length - 1]);
          this.panel.setPackages(session.info);
        }
        break;
      case FromWorker.FATAL:
        if (logged) this.panel.appendLog(session.log[session.log.length - 1]);
        if (shown && session.state === SessionState.RUNNING) {
          this.terminal.ensureNewline();
          this.terminal.writeLine(ansi.red(`Python stopped unexpectedly: ${msg.error}`));
          this._finish(session, { code: 1 });
        }
        if (session === this.spare && session.state === SessionState.FAILED) this.spare = null;
        break;
      case FromWorker.OUTPUT:
        if (shown) this.terminal.write(msg.stream === 'stderr' ? `\x1b[31m${msg.text}\x1b[0m` : msg.text);
        break;
      case FromWorker.INPUT:
        if (!shown) break;
        setStatus('input', 'Waiting for input');
        this.input.request((item) => {
          if (session.state !== SessionState.RUNNING) return;
          setStatus('run', 'Running');
          if (item.eof) session.sendEOF();
          else session.sendLine(item.text);
        });
        break;
      case FromWorker.CLEAR:
        if (shown) this.terminal.clearScreen();
        break;
      case FromWorker.HINT:
        if (shown) { this.terminal.ensureNewline(); this.terminal.writeLine(ansi.yellow(`hint: ${msg.text}`)); }
        break;
      case FromWorker.IMAGE:
        if (!shown) break;
        this.panel.addPlot(msg.data, msg.title);
        this.terminal.ensureNewline();
        this.terminal.writeLine(ansi.gray(`[${msg.title} shown in the Plots tab]`));
        break;
      case FromWorker.DONE:
        this._finish(session, msg);
        break;
      default:
        break;
    }
  }

  // ---- run lifecycle helpers ----

  _starting() {
    const s = this.current;
    return Boolean(s) && (s.state === SessionState.PREPARING || s.state === SessionState.READY);
  }

  _resetForRun() {
    this.terminal.reset();
    this.input.reset();
    this.notes = [];
    this.panel.clearPlots();
    this.panel.setOutputFiles([]);
    $('#stop').disabled = true;
  }

  _printSetupProblems(info) {
    const lines = [
      ...info.failed.map((f) => ansi.red(`✗ couldn't install ${f.name}: ${f.error}`)),
      ...info.warnings.map((w) => ansi.yellow(`⚠ ${w.module}: ${w.message}`)),
      ...(info.missingFiles.length ? [ansi.yellow(`⚠ ${info.missingFiles.length} file(s) couldn't be loaded (see Setup tab)`)] : []),
    ];
    lines.forEach((line) => this.terminal.writeLine(line));
    if (lines.length) this.terminal.writeLine();
  }

  _setupFailed(err) {
    this.terminal.clearProgress();
    this.terminal.writeLine(ansi.red(`Couldn't start Python: ${err.message}`));
    this.terminal.writeLine(ansi.gray('Python is downloaded from cdn.jsdelivr.net - check the internet connection, then press Run.'));
    setStatus('err', 'Setup failed');
    this.current = null;
  }

  _finish(session, { code = null, ms, changed = [], killed = false, quiet = false }) {
    if (this.finished.has(session)) return;
    this.finished.add(session);
    clearTimeout(this.killTimer);
    if (session.state === SessionState.RUNNING) session.terminate();
    if (session !== this.current) return;

    this.input.cancel();
    $('#stop').disabled = true;
    if (!quiet) {
      const seconds = ((ms ?? performance.now() - this.runStartedAt) / 1000).toFixed(1);
      let verdict;
      if (killed) { verdict = ansi.yellow('■ Stopped'); setStatus('err', 'Stopped'); }
      else if (code === 0) { verdict = ansi.green('✓ Finished'); setStatus('ok', 'Finished'); }
      else if (code === 130) { verdict = ansi.yellow('■ Interrupted'); setStatus('err', 'Interrupted'); }
      else { verdict = ansi.red(`✗ Exited with code ${code}`); setStatus('err', `Exit code ${code}`); }
      this.terminal.ensureNewline();
      this.terminal.writeLine();
      this.terminal.writeLine(`${verdict} ${ansi.gray(`in ${seconds}s · press Enter or ▶ Run to run again`)}`);
      const unused = this.input.unusedScripted;
      if (unused) this.terminal.writeLine(ansi.gray(`(${unused} line(s) of automatic input weren't used)`));
      this.notes.forEach((n) => this.terminal.writeLine(ansi.gray(`note: ${n}`)));
      this.panel.setOutputFiles(changed);
    }
    if (!this.spare) this.spare = this._newSession();     // ready for "run again"
  }
}

// ---- page bootstrap ------------------------------------------------------------

function setupPanelToggle(onToggle) {
  const split = $('#split');
  if (getPref('sideHidden', false)) split.classList.add('no-side');
  $('#toggle-side').addEventListener('click', () => {
    setPref('sideHidden', split.classList.toggle('no-side'));
    setTimeout(onToggle, 0);
  });
}

function explainIsolation() {
  setStatus('busy', 'Setting up');
  showOverlay('<h2>Setting up…</h2>Enabling the browser features needed for <code>input()</code>. The page will reload.');
  setTimeout(() => {
    setStatus('err', 'Not supported');
    showOverlay(`<h2>This page isn't cross-origin isolated</h2>
      Programs need it to wait for keyboard input. Start the hub with <code>python hub.py</code>
      (or double-click <code>start-hub.bat</code>) and open the address it prints.
      Private/incognito windows in some browsers also block the fallback service worker.`);
  }, window.__pyhubCoiPending ? 5000 : 0);
}

async function main() {
  const projectId = new URLSearchParams(location.search).get('p');
  if (!projectId) {
    setStatus('err', 'No project');
    return showOverlay('<h2>No project selected</h2>Open one from the <a href="./">project list</a>.');
  }
  let hub;
  try {
    hub = await HubData.load();
  } catch (err) {
    setStatus('err', 'Error');
    return showOverlay(`<h2>Couldn't load the project list</h2>Start the hub with <code>python hub.py</code>. (${esc(err.message)})`);
  }
  const project = hub.project(projectId);
  if (!project) {
    setStatus('err', 'Not found');
    return showOverlay(`<h2>Project “${esc(projectId)}” not found</h2>Is it still in the <code>projects/</code> folder? Back to the <a href="./">project list</a>.`);
  }

  const runner = new Runner(project, hub.studentFor(projectId));
  window.pyhub = runner;                    // handy from the browser console
  runner.render();
  setupPanelToggle(() => runner.terminal.fit());

  if (!project.entries.length) {
    setStatus('err', 'Nothing to run');
    $('#run').disabled = true;
    return showOverlay('<h2>No Python files in this project</h2>The hub runs <code>.py</code> files and Jupyter notebooks (<code>.ipynb</code>). The Code tab shows what the repository contains.');
  }
  if (!window.crossOriginIsolated || typeof SharedArrayBuffer === 'undefined') return explainIsolation();
  runner.start();
  return undefined;
}

main();
