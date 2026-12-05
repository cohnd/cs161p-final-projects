// Load this first in <head> (classic script, not a module). If the server
// didn't make the page cross-origin isolated (needed for input()), register
// coi-sw.js from the site root and reload once. serve: hubkit/server.py.
(() => {
  if (window.crossOriginIsolated) {
    sessionStorage.removeItem('pyhub-coi-reloaded');
    return;
  }
  if (!window.isSecureContext || !('serviceWorker' in navigator)) return;
  const base = new URL('../../', document.currentScript.src);   // this file is web/js/coi.js
  const reloadOnce = () => {
    if (sessionStorage.getItem('pyhub-coi-reloaded')) return;   // never loop
    sessionStorage.setItem('pyhub-coi-reloaded', '1');
    location.reload();
  };
  window.__pyhubCoiPending = true;
  navigator.serviceWorker
    .register(new URL('coi-sw.js', base), { scope: base.pathname })
    .then((reg) => {
      if (reg.active && !navigator.serviceWorker.controller) reloadOnce();
      navigator.serviceWorker.addEventListener('controllerchange', reloadOnce);
      if (navigator.serviceWorker.controller) reloadOnce();   // controlled but headers missing: one retry
    })
    .catch((err) => console.warn('[hub] cross-origin isolation service worker failed:', err));
})();
