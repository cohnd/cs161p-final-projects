// Support for showing a page inside an <iframe> (e.g. on a course page).
//
// - Adds the "embedded" class to <html> so CSS can tighten the layout.
// - Tells the parent page how tall the content is, as a
//   {type: 'pyhub:height', height} message, so a parent that listens can size
//   the iframe to fit (no inner scrollbar). Parents that don't listen ignore it.

export const isEmbedded = (() => {
  try {
    return window.self !== window.top;
  } catch {
    return true;          // cross-origin parent: we are framed
  }
})();

export function setupEmbedding() {
  if (!isEmbedded) return;
  document.documentElement.classList.add('embedded');
  let last = 0;
  const report = () => {
    // body, not <html>: the root's scrollHeight never drops below the frame's own height
    const height = Math.ceil(document.body.getBoundingClientRect().height);
    if (height !== last) {
      last = height;
      window.parent.postMessage({ type: 'pyhub:height', height }, '*');
    }
  };
  new ResizeObserver(report).observe(document.body);
  report();
}
