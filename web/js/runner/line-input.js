// Keyboard input for the running program, like a terminal's line discipline:
// echo, backspace, history (↑/↓), typing ahead, pasting several lines at once,
// and "scripted" lines from the Input tab that are typed in automatically.
import { ansi } from './terminal.js';

export class LineInput {
  /**
   * @param {import('./terminal.js').TerminalView} terminal
   * @param {{onInterrupt: () => void}} handlers  Ctrl+C
   */
  constructor(terminal, { onInterrupt }) {
    this.terminal = terminal;
    this.onInterrupt = onInterrupt;
    this.history = [];
    this.reset();
  }

  /** Forget pending lines (a new run is starting). History is kept. */
  reset() {
    this.queue = [];          // [{text, echoed} | {eof: true}]
    this.buffer = '';         // the line being typed
    this.deliver = null;      // set while the program waits for a line
    this.historyPos = this.history.length;
  }

  /** Lines to type automatically, in order, whenever the program asks. */
  addScripted(lines) {
    this.queue.push(...lines.map((text) => ({ text, echoed: false })));
  }

  get unusedScripted() {
    return this.queue.filter((item) => item.echoed === false).length;
  }

  /** The program wants a line; `deliver(item)` is called once with {text} or {eof: true}. */
  request(deliver) {
    this.deliver = deliver;
    this._flush();
  }

  /** The program ended; stop waiting. */
  cancel() {
    this.deliver = null;
  }

  /** Raw keyboard/paste data from the terminal. */
  handle(data) {
    if (data === '\x1b[A' || data === '\x1b[B') return this._recall(data === '\x1b[A' ? -1 : 1);
    if (data.startsWith('\x1b')) return undefined;          // other special keys: ignore
    for (const ch of data.replace(/\r\n?/g, '\r').replace(/\n/g, '\r')) {
      if (ch === '\r') this._commit();
      else if (ch === '\x7f' || ch === '\b') this._backspace();
      else if (ch === '\x03') this.onInterrupt();
      else if (ch === '\x04') { if (!this.buffer) this._enqueue({ eof: true }); }
      else if (ch === '\x15') this._clearLine();
      else if (ch >= ' ' || ch === '\t') { this.buffer += ch; this.terminal.write(ch); }
    }
    return undefined;
  }

  // ---- internals ----

  _commit() {
    this.terminal.write('\r\n');
    const text = this.buffer;
    this.buffer = '';
    if (text && this.history[this.history.length - 1] !== text) this.history.push(text);
    this.historyPos = this.history.length;
    this._enqueue({ text, echoed: true });
  }

  _enqueue(item) {
    this.queue.push(item);
    this._flush();
  }

  _flush() {
    if (!this.deliver || !this.queue.length) return;
    const item = this.queue.shift();
    const deliver = this.deliver;
    this.deliver = null;
    if (item.echoed === false) this.terminal.writeLine(ansi.cyan(item.text));   // scripted: show what was "typed"
    deliver(item);
  }

  _backspace() {
    if (!this.buffer) return;
    this.buffer = [...this.buffer].slice(0, -1).join('');
    this.terminal.erase(1);
  }

  _clearLine() {
    this.terminal.erase([...this.buffer].length);
    this.buffer = '';
  }

  _recall(step) {
    if (!this.history.length) return;
    this.historyPos = Math.max(0, Math.min(this.history.length, this.historyPos + step));
    this._clearLine();
    this.buffer = this.history[this.historyPos] ?? '';
    this.terminal.write(this.buffer);
  }
}
