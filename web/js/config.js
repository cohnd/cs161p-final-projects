// Site-wide settings. Change course details and library versions here only.

/** Text shown at the top of the class board. */
export const SITE = Object.freeze({
  title: 'Class Projects',
  subtitle: 'CS 161P Computer Science 1 with Python · Fall 2026 final projects',
  // Where the instructor re-runs the site build (Run workflow button). Shown only on <site>/?admin.
  refreshUrl: 'https://github.com/cohnd/cs161p-final-projects/actions/workflows/pages.yml',
});

/** Pyodide (Python compiled for the browser), loaded from the jsDelivr CDN. */
export const PYODIDE_VERSION = '314.0.8';
export const PYODIDE_INDEX_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
