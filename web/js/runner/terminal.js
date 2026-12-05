// The terminal the program talks to. Wraps xterm.js (loaded by run.html as the
// global `Terminal`/`FitAddon`) with the few operations the runner needs.

/** ANSI colour helpers for text the hub itself writes. */
export const ansi = {
  gray: (s) => `\x1b[90m${s}\x1b[0m`,
  red: (s) => `\x1b[31m${s}\x1b[0m`,
  green: (s) => `\x1b[32m${s}\x1b[0m`,
  yellow: (s) => `\x1b[33m${s}\x1b[0m`,
  cyan: (s) => `\x1b[36m${s}\x1b[0m`,
};

const THEME = {
  background: '#0b0e12', foreground: '#e4e8ee', cursor: '#46c08a', cursorAccent: '#0b0e12',
  selectionBackground: '#2d4a6a',
  black: '#1b2029', red: '#f0717b', green: '#46c08a', yellow: '#e4b54f', blue: '#6aa9ff',
  magenta: '#c792ea', cyan: '#5fd1d6', white: '#d8dee9',
  brightBlack: '#69727f', brightRed: '#ff8f98', brightGreen: '#6fdcaa', brightYellow: '#f2cd73',
  brightBlue: '#94c2ff', brightMagenta: '#ddb2f5', brightCyan: '#8ae6ea', brightWhite: '#ffffff',
};

export class TerminalView {
  constructor(element) {
    this.xterm = new Terminal({
      convertEol: true,            // programs print "\n"; the terminal needs "\r\n"
      cursorBlink: true,
      fontFamily: 'ui-monospace, "Cascadia Mono", "Cascadia Code", Consolas, Menlo, monospace',
      fontSize: 14,
      lineHeight: 1.15,
      scrollback: 20000,
      theme: THEME,
    });
    this.fitAddon = new FitAddon.FitAddon();
    this.xterm.loadAddon(this.fitAddon);
    this.xterm.open(element);
    new ResizeObserver(() => this.fit()).observe(element);
    this.fit();
    this.atLineStart = true;
    this.progressShown = false;
  }

  get cols() { return this.xterm.cols; }
  get rows() { return this.xterm.rows; }

  fit() {
    try { this.fitAddon.fit(); } catch { /* element hidden */ }
  }

  focus() { this.xterm.focus(); }

  write(text) {
    if (!text) return;
    this.xterm.write(text);
    this.atLineStart = text.endsWith('\n');
  }

  writeLine(text = '') { this.write(`${text}\r\n`); }

  /** Start a new line unless already at the start of one. */
  ensureNewline() {
    if (!this.atLineStart) this.write('\r\n');
  }

  /** Erase the last `count` characters typed on the current line. */
  erase(count) {
    if (count > 0) this.xterm.write('\b \b'.repeat(count));
  }

  /** A single status line that is overwritten in place (while Python loads). */
  showProgress(text) {
    this.write(`\r\x1b[2K${ansi.gray(`… ${text}`)}`);
    this.progressShown = true;
  }

  clearProgress() {
    if (this.progressShown) {
      this.xterm.write('\r\x1b[2K');
      this.atLineStart = true;
    }
    this.progressShown = false;
  }

  /** Clear screen and scrollback, in order with pending writes (unlike xterm.clear()). */
  clearScreen() {
    this.xterm.write('\x1b[2J\x1b[3J\x1b[H');
    this.atLineStart = true;
  }

  reset() {
    this.xterm.reset();
    this.atLineStart = true;
    this.progressShown = false;
  }

  onData(callback) { this.xterm.onData(callback); }

  /**
   * Keyboard shortcuts: `shortcuts` maps "Ctrl+Enter"-style names to handlers.
   * Ctrl+C copies when text is selected; Ctrl+V is left to the browser (paste).
   */
  bindShortcuts(shortcuts) {
    this.xterm.attachCustomKeyEventHandler((ev) => {
      if (ev.type !== 'keydown' || !(ev.ctrlKey || ev.metaKey)) return true;
      const key = ev.key.length === 1 ? ev.key.toUpperCase() : ev.key;
      if (key === 'C' && this.xterm.hasSelection()) {
        navigator.clipboard?.writeText(this.xterm.getSelection());
        return false;
      }
      if (key === 'V') return false;
      const handler = shortcuts[`Ctrl+${key}`];
      if (handler) { handler(); return false; }
      return true;
    });
  }

  /** Everything in the buffer as plain text (for debugging and tests). */
  text() {
    const buf = this.xterm.buffer.active;
    const lines = [];
    for (let i = 0; i < buf.length; i++) lines.push(buf.getLine(i).translateToString(true));
    return lines.join('\n').trimEnd();
  }
}
