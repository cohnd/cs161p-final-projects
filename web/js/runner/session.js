// One Python worker: prepares a project, runs one file, then is thrown away.
// The page keeps a spare session prepared so "Run again" starts instantly.
import { CTRL, FromWorker, SIGINT, Stdin, ToWorker, createSharedBuffers, viewSharedBuffers } from './protocol.js';

const encoder = new TextEncoder();

export const SessionState = Object.freeze({
  PREPARING: 'preparing',
  READY: 'ready',
  RUNNING: 'running',
  FINISHED: 'finished',
  FAILED: 'failed',
});

export class Session {
  /**
   * @param {{base: string, files: string[], packages: string[]}} project
   * @param {(session: Session, msg: object) => void} onMessage  every worker message, after the session has handled it
   */
  constructor(project, onMessage) {
    this.state = SessionState.PREPARING;
    this.info = null;          // READY info (packages, timings, ...)
    this.log = [];             // setup log: [{text, level}]
    this.readyAt = 0;
    this.onMessage = onMessage;
    this.ready = new Promise((resolve, reject) => { this._resolve = resolve; this._reject = reject; });
    this.ready.catch(() => {});

    const buffers = createSharedBuffers();
    this.shared = viewSharedBuffers(buffers);
    this.worker = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
    this.worker.onmessage = (e) => this._handle(e.data);
    this.worker.onerror = (e) => this._handle({ type: FromWorker.FATAL, error: e.message || 'The Python worker failed to start.' });
    this.worker.postMessage({ type: ToWorker.PREPARE, shared: buffers, project });
  }

  get active() {
    return this.state === SessionState.PREPARING || this.state === SessionState.READY || this.state === SessionState.RUNNING;
  }

  /** Run a file. Only once per session. */
  start({ entry, cwd, cols, rows, refresh = null }) {
    this.state = SessionState.RUNNING;
    this.worker.postMessage({ type: ToWorker.RUN, entry, cwd, cols, rows, refresh });
  }

  sendLine(text) {
    const bytes = encoder.encode(text).subarray(0, this.shared.data.length);
    this.shared.data.set(bytes);
    Atomics.store(this.shared.ctrl, CTRL.LENGTH, bytes.length);
    this._signalStdin(Stdin.LINE_READY);
  }

  sendEOF() {
    this._signalStdin(Stdin.EOF);
  }

  /** Ask Python to raise KeyboardInterrupt (wakes it from sleep/input too). */
  interrupt() {
    this.shared.interrupt[0] = SIGINT;
    Atomics.notify(this.shared.sleep, 0);
  }

  /** Stop the worker immediately. */
  terminate(state = SessionState.FINISHED) {
    this.worker.terminate();
    this.state = state;
  }

  _signalStdin(state) {
    Atomics.store(this.shared.ctrl, CTRL.STATE, state);
    Atomics.notify(this.shared.ctrl, CTRL.STATE);
  }

  _handle(msg) {
    switch (msg.type) {
      case FromWorker.STATUS:
      case FromWorker.NOTE:
        this.log.push({ text: msg.text, level: msg.type === FromWorker.NOTE ? 'warn' : msg.level });
        break;
      case FromWorker.READY:
        this.state = SessionState.READY;
        this.info = msg.info;
        this.readyAt = performance.now();
        this.log.push({ text: `Ready in ${(msg.info.ms / 1000).toFixed(1)}s (Python ${msg.info.python}, Pyodide ${msg.info.pyodide})`, level: 'ok' });
        this._resolve();
        break;
      case FromWorker.FATAL:
        this.log.push({ text: msg.error, level: 'error' });
        if (this.state !== SessionState.RUNNING) {
          this.terminate(SessionState.FAILED);
          this._reject(new Error(msg.error));
        }
        break;
      case FromWorker.DONE:
        this.terminate(SessionState.FINISHED);
        break;
      default:
        break;
    }
    this.onMessage(this, msg);
  }
}
