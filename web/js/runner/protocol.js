// The contract between the runner page (session.js) and the Python worker
// (worker.js). Both import this file, so message names and the shared-memory
// layout are defined exactly once.

/** Messages the page sends to the worker. */
export const ToWorker = Object.freeze({
  PREPARE: 'prepare',   // {shared, project:{base, files:[path], packages}}  start Python, copy files, install packages
  RUN: 'run',           // {entry, cwd, cols, rows, refresh:[path]|null}      run a file (once per worker)
});

/** Messages the worker sends to the page. */
export const FromWorker = Object.freeze({
  STATUS: 'status',     // {text, level: info|warn|detail}   setup progress
  READY: 'ready',       // {info}                             prepared; see worker.js for the fields
  FATAL: 'fatal',       // {error}                            the worker can't continue
  OUTPUT: 'output',     // {stream: stdout|stderr, text}
  INPUT: 'input',       // {}                                 the program is waiting for a line
  CLEAR: 'clear',       // {}                                 os.system('cls')
  IMAGE: 'image',       // {data: Uint8Array (PNG), title}
  HINT: 'hint',         // {text}                             advice printed after an error
  NOTE: 'note',         // {text}                             something the hub adjusted for the program
  DONE: 'done',         // {code, ms, changed:[{path, size, new, data?}]}
});

/** Stdin handshake states, stored in ctrl[CTRL.STATE]. */
export const Stdin = Object.freeze({ IDLE: 0, WAITING: 1, LINE_READY: 2, EOF: 3 });

/** Int32 slots of the ctrl buffer. */
export const CTRL = Object.freeze({ STATE: 0, LENGTH: 1 });

/** Value written to the interrupt buffer to raise KeyboardInterrupt in Python. */
export const SIGINT = 2;

const STDIN_BYTES = 64 * 1024;

/** Allocate the buffers a worker shares with the page (requires cross-origin isolation). */
export function createSharedBuffers() {
  return {
    ctrl: new SharedArrayBuffer(4 * 2),
    data: new SharedArrayBuffer(STDIN_BYTES),
    sleep: new SharedArrayBuffer(4),
    interrupt: new SharedArrayBuffer(1),
  };
}

/** Typed views over createSharedBuffers()' result, the same on both sides. */
export function viewSharedBuffers(buffers) {
  return {
    ctrl: new Int32Array(buffers.ctrl),       // stdin state + line length
    data: new Uint8Array(buffers.data),       // the line, UTF-8
    sleep: new Int32Array(buffers.sleep),     // Atomics.wait target for time.sleep (notified on Stop)
    interrupt: new Uint8Array(buffers.interrupt), // Pyodide interrupt buffer (SIGINT = stop)
  };
}
