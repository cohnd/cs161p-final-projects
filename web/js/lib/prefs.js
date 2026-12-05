// Preferences remembered in this browser (localStorage), namespaced by "pyhub:".

const PREFIX = 'pyhub:';

export function getPref(key, fallback) {
  try {
    const raw = localStorage.getItem(PREFIX + key);
    return raw === null ? fallback : JSON.parse(raw);
  } catch {
    return fallback;
  }
}

export function setPref(key, value) {
  try {
    localStorage.setItem(PREFIX + key, JSON.stringify(value));
  } catch {
    // storage unavailable (private mode, quota): preferences just won't persist
  }
}

/** Preferences scoped to one project: prefs.get('entry'), prefs.set('entry', 'main.py') */
export function projectPrefs(projectId) {
  return {
    get: (key, fallback) => getPref(`${projectId}:${key}`, fallback),
    set: (key, value) => setPref(`${projectId}:${key}`, value),
  };
}
