/*
 * Service worker that makes the hub "cross-origin isolated" on hosts that can't
 * send custom headers (GitHub Pages, VS Code Live Server, ...). Isolation is
 * what lets a running program block on input(). The local server
 * (hubkit/server.py) sends the headers itself, so this only kicks in elsewhere.
 * Registered by web/js/coi.js. Must stay at the site root to cover every page.
 *
 * Based on coi-serviceworker (Guido Zuidhof) and mini-coi (Andrea Giammarchi), MIT.
 */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.cache === 'only-if-cached' && request.mode !== 'same-origin') return;
  // GitHub Pages lets browsers reuse a file for 10 minutes. Ask again each time for this site's own
  // files (a cheap "not modified" answer when nothing changed) so a fix shows up right away, also in
  // the Canvas iframe. Libraries from other sites (Pyodide, xterm) keep their normal caching.
  const sameSite = new URL(request.url).origin === self.location.origin && request.mode !== 'navigate';
  event.respondWith(
    fetch(sameSite ? new Request(request, { cache: 'no-cache' }) : request).then((response) => {
      if (!response.status || response.status > 399) return response;   // opaque or error
      const headers = new Headers(response.headers);
      headers.set('Cross-Origin-Opener-Policy', 'same-origin');
      headers.set('Cross-Origin-Embedder-Policy', 'require-corp');
      if (!headers.has('Cross-Origin-Resource-Policy')) headers.set('Cross-Origin-Resource-Policy', 'cross-origin');
      const noBody = response.status === 204 || response.status === 304;
      return new Response(noBody ? null : response.body, {
        status: response.status,
        statusText: response.statusText,
        headers,
      });
    })
  );
});
