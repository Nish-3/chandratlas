/* Two small jobs, both of which need to know something CSS cannot tell it.

   1. The change bar beside Table 2 draws downward once as the correction
      ledger comes into view — the page's only piece of motion. The table is
      fully readable without it; with JavaScript off the bar is simply there.

   2. A plate or a table that is too wide for the screen scrolls sideways.
      That scrolling has to be reachable from the keyboard, so those boxes are
      made focusable — but only while they actually overflow, so no page gets
      a tab stop it does not need. */

(function () {
  'use strict';

  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* --- the change bar ------------------------------------------------- */

  var ledger = document.querySelector('.ledger');

  if (ledger) {
    if (still || !('IntersectionObserver' in window)) {
      ledger.classList.add('is-drawn');
    } else {
      var watch = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add('is-drawn');
          watch.unobserve(entry.target);
        });
      }, { rootMargin: '0px 0px -18% 0px', threshold: 0.2 });
      watch.observe(ledger);
    }
  }

  /* --- keyboard-reachable sideways scrolling --------------------------- */

  var boxes = document.querySelectorAll('.table-scroll, .plate-frame');
  if (!boxes.length) return;

  function sync() {
    Array.prototype.forEach.call(boxes, function (box) {
      var overflows = box.scrollWidth - box.clientWidth > 1;
      box.classList.toggle('is-scrollable', overflows);
      if (overflows === box.hasAttribute('tabindex')) return;
      if (overflows) {
        box.setAttribute('tabindex', '0');
        box.setAttribute('role', 'group');
        box.setAttribute('aria-label', (box.dataset.scrollLabel || 'Figure') + ' — scrollable sideways');
      } else {
        box.removeAttribute('tabindex');
        box.removeAttribute('role');
        box.removeAttribute('aria-label');
      }
    });
  }

  sync();
  window.addEventListener('load', sync);

  var pending;
  window.addEventListener('resize', function () {
    clearTimeout(pending);
    pending = setTimeout(sync, 150);
  });
})();
