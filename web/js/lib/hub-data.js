// Loads projects.json (built by hubkit/manifest.py; see its docstring for the shape)
// and answers the questions the pages ask about students and projects.

const SUPPORTED_VERSION = 1;

export class HubData {
  constructor(manifest) {
    if (manifest.version !== SUPPORTED_VERSION) {
      console.warn(`[hub] projects.json version ${manifest.version}; this page expects ${SUPPORTED_VERSION}`);
    }
    this.generated = manifest.generated ? new Date(manifest.generated) : null;
    this.students = manifest.students || [];
    this.projects = manifest.projects || [];
    this._projects = new Map(this.projects.map((p) => [p.id, p]));
  }

  static async load(url = 'projects.json') {
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`projects.json: HTTP ${res.status}`);
    return new HubData(await res.json());
  }

  project(id) {
    return this._projects.get(id) || null;
  }

  /** The roster entry whose repository is this project, if any. */
  studentFor(projectId) {
    return this.students.find((s) => s.projectId === projectId) || null;
  }

  /** Projects no student is linked to (examples, manually cloned repos). */
  unlinkedProjects() {
    const linked = new Set(this.students.map((s) => s.projectId).filter(Boolean));
    return this.projects.filter((p) => !linked.has(p.id));
  }
}

export const runUrl = (projectId) => `run.html?p=${encodeURIComponent(projectId)}`;
