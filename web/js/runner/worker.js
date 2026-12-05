// Web Worker that runs one Python program in Pyodide. One worker = one run:
// the page starts a fresh worker for every run so nothing leaks between runs.
// Message names and shared memory are defined in protocol.js.
import { PYODIDE_INDEX_URL } from '../config.js';
import { CTRL, FromWorker, SIGINT, Stdin, ToWorker, viewSharedBuffers } from './protocol.js';

// Python package loaded from web/python/_pyhub/ (see runtime.py for its API).
const RUNTIME_PACKAGE = '_pyhub';
const RUNTIME_FILES = ['__init__.py', 'scan.py', 'bridge.py', 'packages.py', 'shims.py', 'execute.py', 'outputs.py', 'runtime.py'];
const RUNTIME_URL = new URL(`../../python/${RUNTIME_PACKAGE}/`, import.meta.url);
const PROJECT_ROOT = '/project';   // must match runtime.py
const FETCH_PARALLEL = 8;

let pyodide = null;
let runtime = null;      // PyProxy of _pyhub.runtime
let shared = null;       // typed views from protocol.viewSharedBuffers
let projectBase = '';
let programRunning = false;
const lineDecoder = new TextDecoder();

const post = (type, fields = {}, transfer = []) => self.postMessage({ type, ...fields }, transfer);
const status = (text, level = 'info') => post(FromWorker.STATUS, { text, level });

self.onmessage = async ({ data: msg }) => {
  try {
    if (msg.type === ToWorker.PREPARE) await prepare(msg);
    else if (msg.type === ToWorker.RUN) await run(msg);
  } catch (err) {
    post(FromWorker.FATAL, { error: String((err && err.message) || err) });
  }
};

// ---- blocking calls made by Python (registered as the `_pyhub_bridge` module) ----

function readLine(timeoutMs) {
  const { ctrl, data, interrupt } = shared;
  if (Atomics.load(ctrl, CTRL.STATE) === Stdin.IDLE) {
    Atomics.store(ctrl, CTRL.STATE, Stdin.WAITING);
    post(FromWorker.INPUT);
  }
  Atomics.wait(ctrl, CTRL.STATE, Stdin.WAITING, timeoutMs);
  const state = Atomics.load(ctrl, CTRL.STATE);
  if (state === Stdin.LINE_READY) {
    const text = lineDecoder.decode(data.slice(0, Atomics.load(ctrl, CTRL.LENGTH)));
    Atomics.store(ctrl, CTRL.STATE, Stdin.IDLE);
    return text;
  }
  if (state === Stdin.EOF) {
    Atomics.store(ctrl, CTRL.STATE, Stdin.IDLE);
    return false;
  }
  if (interrupt[0] === SIGINT) pyodide.checkInterrupt();   // raises KeyboardInterrupt in Python
  return undefined;                                         // timed out -> None in Python
}

function sleep(seconds) {
  Atomics.wait(shared.sleep, 0, 0, Math.max(0, seconds * 1000));
  if (shared.interrupt[0] === SIGINT) pyodide.checkInterrupt();
}

const bridge = {
  read_line: readLine,
  sleep,
  status: (text, level) => status(text, level || 'info'),
  note: (text) => post(FromWorker.NOTE, { text }),
  hint: (text) => post(FromWorker.HINT, { text }),
  clear: () => post(FromWorker.CLEAR),
  image: (data, title) => {
    const bytes = data instanceof Uint8Array ? data : new Uint8Array(data);
    post(FromWorker.IMAGE, { data: bytes, title }, [bytes.buffer]);
  },
};

// ---- stdio --------------------------------------------------------------------

function outputWriter(stream) {
  const decoder = new TextDecoder();
  return {
    isatty: true,
    write(buffer) {
      const text = decoder.decode(buffer, { stream: true });
      if (text) {
        if (programRunning) post(FromWorker.OUTPUT, { stream, text });
        else status(text.trimEnd(), 'detail');      // output during setup (e.g. pip) goes to the log
      }
      return buffer.length;
    },
  };
}

function connectStdio() {
  pyodide.setStdout(outputWriter('stdout'));
  pyodide.setStderr(outputWriter('stderr'));
  pyodide.setStdin({
    isatty: true,
    stdin: () => {                  // sys.stdin.readline() etc.; input() uses shims.py
      for (;;) {
        const line = readLine(100);
        if (line === false) return null;
        if (typeof line === 'string') return `${line}\n`;
      }
    },
  });
}

// ---- files ----------------------------------------------------------------------

async function copyProjectFiles(base, files) {
  const FS = pyodide.FS;
  const queue = files.slice();
  const missing = [];
  let bytes = 0;
  async function next() {
    while (queue.length) {
      const rel = queue.shift();
      try {
        const res = await fetch(base + rel.split('/').map(encodeURIComponent).join('/'), { cache: 'no-store' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const content = new Uint8Array(await res.arrayBuffer());
        const full = `${PROJECT_ROOT}/${rel}`;
        FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));
        FS.writeFile(full, content);
        bytes += content.length;
      } catch (err) {
        missing.push(rel);
        status(`Couldn't load ${rel}: ${err.message}`, 'warn');
      }
    }
  }
  FS.mkdirTree(PROJECT_ROOT);
  await Promise.all(Array.from({ length: FETCH_PARALLEL }, next));
  return { count: files.length - missing.length, bytes, missing };
}

async function installRuntimePackage() {
  const dir = `/pyhub/${RUNTIME_PACKAGE}`;
  pyodide.FS.mkdirTree(dir);
  await Promise.all(RUNTIME_FILES.map(async (name) => {
    const res = await fetch(new URL(name, RUNTIME_URL), { cache: 'no-store' });
    if (!res.ok) throw new Error(`Couldn't load the hub runtime (${name}: HTTP ${res.status})`);
    pyodide.FS.writeFile(`${dir}/${name}`, await res.text());
  }));
  pyodide.runPython("import sys\nsys.path.append('/pyhub')");
  return pyodide.pyimport(`${RUNTIME_PACKAGE}.runtime`);
}

const toJs = (proxy) => {
  const value = proxy.toJs({ dict_converter: Object.fromEntries });
  proxy.destroy();
  return value;
};

// ---- prepare ----------------------------------------------------------------------

async function prepare({ shared: buffers, project }) {
  const started = performance.now();
  shared = viewSharedBuffers(buffers);
  projectBase = project.base;

  status('Starting Python');
  const { loadPyodide } = await import(`${PYODIDE_INDEX_URL}pyodide.mjs`);
  pyodide = await loadPyodide({
    indexURL: PYODIDE_INDEX_URL,
    env: { HOME: '/home/pyodide', MPLBACKEND: 'Agg', PYTHONIOENCODING: 'utf-8' },
  });
  connectStdio();
  pyodide.setInterruptBuffer(shared.interrupt);
  pyodide.registerJsModule('_pyhub_bridge', bridge);

  status(`Loading ${project.files.length} project file${project.files.length === 1 ? '' : 's'}`);
  const [copied, rt] = await Promise.all([copyProjectFiles(project.base, project.files), installRuntimePackage()]);
  runtime = rt;

  // 1) packages from Pyodide's own set, 2) the rest from PyPI (runtime.install)
  const planProxy = runtime.plan(pyodide.toPy(project.packages || []));
  const plan = planProxy.toJs({ dict_converter: Object.fromEntries });
  let loaded = [];
  if (plan.missing.length) {
    status(`Loading packages for: ${plan.missing.join(', ')}`);
    const packages = await pyodide.loadPackagesFromImports(plan.missing.map((m) => `import ${m}`).join('\n'), {
      messageCallback: (m) => status(m, 'detail'),
      errorCallback: (m) => status(m, 'warn'),
    });
    loaded = (packages || []).map((p) => `${p.name} ${p.version}`);
  }
  const installed = toJs(await runtime.install(planProxy));
  planProxy.destroy();

  post(FromWorker.READY, {
    info: {
      python: pyodide.runPython('import sys; sys.version.split()[0]'),
      pyodide: pyodide.version,
      imports: plan.imports,
      requirements: plan.requirements,
      warnings: plan.warnings,
      loaded,                          // from Pyodide's package set, e.g. "numpy 2.4.6"
      installed: installed.installed,  // from PyPI
      failed: installed.failed,        // [{name, reason, error}]
      files: copied.count,
      bytes: copied.bytes,
      missingFiles: copied.missing,
      ms: Math.round(performance.now() - started),
    },
  });
}

// ---- run ------------------------------------------------------------------------

async function run({ entry, cwd, cols, rows, refresh }) {
  if (refresh && refresh.length) {
    // prepared ahead of time: re-copy files in case they were edited since
    await copyProjectFiles(projectBase, refresh);
    runtime.take_snapshot();
  }
  const started = performance.now();
  shared.interrupt[0] = 0;
  programRunning = true;
  let code = 1;
  try {
    code = runtime.run(entry, cwd || 'entry', cols || 80, rows || 24);
  } catch (err) {
    post(FromWorker.OUTPUT, { stream: 'stderr', text: `\n${(err && err.message) || err}\n` });
  }
  programRunning = false;
  const ms = Math.round(performance.now() - started);

  let changed = [];
  try {
    changed = toJs(runtime.changed_files());
  } catch (err) {
    status(`Couldn't list output files: ${err.message}`, 'warn');
  }
  post(FromWorker.DONE, { code, ms, changed }, changed.filter((f) => f.data).map((f) => f.data.buffer));
}
