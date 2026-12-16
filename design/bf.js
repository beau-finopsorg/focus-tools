/* bf.js: beau-finopsorg design system motion and doc helpers, v1.2. No dependencies.
   Load with <script src="bf.js" defer></script>. Every effect is opt-in by
   attribute and leaves a still, readable page under reduced motion or no JS.

   [data-bf-reveal]       fade up once when scrolled into view (--bf-delay for stagger)
   [data-bf-scrub]        writes --bf-p: 0 as it enters at the bottom, 1 as it leaves the top
   [data-bf-parallax]     same progress; CSS drifts it by --bf-speed
   [data-bf-pin]          tall track; writes --bf-p across the pinned scroll
   [data-bf-pan]          inside a pin; writes --bf-pan-max so its image slides fully across
   canvas[data-bf-field]  hero field of drifting words (data-words="A,B,C")
   .bf-nav                gains .is-scrolled once the page moves
   .bf-nav__links         gains .is-overflowing only when its links do not fit (drives the fade)
   .bf-subnav__links      the same (v1.2); in both, a scrolled list starts at its a[aria-current]
   .bf-subnav__menu       (v1.3) closes on Escape, an outside click, or when another one opens

   v1.1 doc and tool helpers (each optional; pages stay usable without JS):
   details.bf-sidenav     closed on screens under 1000px, opened again when wider
   .bf-toc a[href^="#"]   aria-current="location" on the link for the section in view
   [data-bf-seg]          button group; sets aria-pressed on click and fires "bf:seg"
   [data-bf-drawer-open="id"] / [data-bf-drawer-close]  opens or closes .bf-drawer#id */
(function () {
  'use strict';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  var clamp = function (v) { return v < 0 ? 0 : v > 1 ? 1 : v; };

  function ready(fn) { document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', fn) : fn(); }

  ready(function () {
    var nav = document.querySelector('.bf-nav');
    var scrubs = [].slice.call(document.querySelectorAll('[data-bf-scrub],[data-bf-parallax]'));
    var pins = [].slice.call(document.querySelectorAll('[data-bf-pin]'));
    var pans = [].slice.call(document.querySelectorAll('[data-bf-pan]'));

    // Reveals
    var reveals = document.querySelectorAll('[data-bf-reveal]');
    if ('IntersectionObserver' in window && !reduce.matches) {
      var io = new IntersectionObserver(function (es) {
        es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); } });
      }, { rootMargin: '0px 0px -12% 0px' });
      reveals.forEach(function (el) { io.observe(el); });
    } else reveals.forEach(function (el) { el.classList.add('is-in'); });

    // Pan extents depend on image and frame widths.
    function measurePans() {
      pans.forEach(function (el) {
        var img = el.querySelector('img, .bf-pan__track');
        if (img) el.style.setProperty('--bf-pan-max', Math.max(0, img.getBoundingClientRect().width - el.clientWidth) + 'px');
      });
    }
    pans.forEach(function (el) { var img = el.querySelector('img'); if (img && !img.complete) img.addEventListener('load', measurePans); });

    // Scroll progress
    var ticking = false;
    function update() {
      ticking = false;
      var vh = window.innerHeight;
      if (nav) nav.classList.toggle('is-scrolled', window.scrollY > 8);
      if (reduce.matches) return;
      scrubs.forEach(function (el) {
        var r = el.getBoundingClientRect();
        if (r.bottom < -vh || r.top > 2 * vh) return;
        el.style.setProperty('--bf-p', clamp((vh - r.top) / (vh + r.height)).toFixed(4));
      });
      pins.forEach(function (el) {
        var r = el.getBoundingClientRect(), run = r.height - vh;
        if (r.bottom < 0 || r.top > vh) return;
        var p = run > 0 ? clamp(-r.top / run) : 0;
        el.style.setProperty('--bf-p', p.toFixed(4));
        el.querySelectorAll('[data-bf-pan],.bf-progress').forEach(function (c) { c.style.setProperty('--bf-p', p.toFixed(4)); });
      });
    }
    function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(update); } }
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', function () { measurePans(); onScroll(); });
    window.addEventListener('load', function () { measurePans(); update(); });
    measurePans(); update();

    docHelpers();

    // Nav fade only when the links overflow.
    var navLinks = [].slice.call(document.querySelectorAll('.bf-nav__links, .bf-subnav__links'));
    function checkNav() { navLinks.forEach(function (ul) { ul.classList.toggle('is-overflowing', ul.scrollWidth > ul.clientWidth + 1); }); }
    if (navLinks.length) {
      // Scroll a list that does not fit so the current link shows, once, at load.
      navLinks.forEach(function (ul) {
        var cur = ul.querySelector('a[aria-current]');
        if (!cur || ul.scrollWidth <= ul.clientWidth + 1) return;
        var left = cur.getBoundingClientRect().left - ul.getBoundingClientRect().left;
        if (left + cur.offsetWidth > ul.clientWidth) ul.scrollLeft = left - 16;
      });
      checkNav();
      window.addEventListener('resize', checkNav);
      window.addEventListener('load', checkNav);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(checkNav);
    }

    // v1.3: section-row dropdowns close on Escape, an outside click, or opening another.
    var menus = [].slice.call(document.querySelectorAll('.bf-subnav__menu'));
    if (menus.length) {
      menus.forEach(function (m) {
        m.addEventListener('toggle', function () { if (m.open) menus.forEach(function (o) { if (o !== m) o.open = false; }); });
      });
      document.addEventListener('click', function (e) { menus.forEach(function (m) { if (m.open && !m.contains(e.target)) m.open = false; }); });
      document.addEventListener('keydown', function (e) {
        if (e.key !== 'Escape') return;
        menus.forEach(function (m) { if (m.open) { m.open = false; m.querySelector('summary').focus(); } });
      });
    }

    document.querySelectorAll('canvas[data-bf-field]').forEach(field);
  });

  /* v1.1: side nav, on-this-page, segmented buttons, drawer. */
  function docHelpers() {
    // Side nav: open by default in markup; collapse on narrow screens.
    var narrow = window.matchMedia('(max-width: 999px)');
    var navs = document.querySelectorAll('details.bf-sidenav');
    function syncNav() { navs.forEach(function (d) { d.open = !narrow.matches; }); }
    if (navs.length) { syncNav(); narrow.addEventListener && narrow.addEventListener('change', syncNav); }

    // On this page: mark the link for the heading nearest the top.
    var links = [].slice.call(document.querySelectorAll('.bf-toc a[href^="#"]'));
    var targets = links.map(function (a) { try { return document.getElementById(decodeURIComponent(a.hash.slice(1))); } catch (e) { return null; } });
    if (links.length && 'IntersectionObserver' in window) {
      var visible = new Map();
      var spy = new IntersectionObserver(function (es) {
        es.forEach(function (e) { visible.set(e.target, e.isIntersecting); });
        var idx = -1;
        for (var i = 0; i < targets.length; i++) if (targets[i] && visible.get(targets[i])) { idx = i; break; }
        if (idx < 0) return;
        links.forEach(function (a, i) { if (i === idx) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current'); });
      }, { rootMargin: '-56px 0px -60% 0px' });
      targets.forEach(function (t) { if (t) spy.observe(t); });
    }

    // Segmented buttons
    document.querySelectorAll('[data-bf-seg]').forEach(function (g) {
      g.setAttribute('role', g.getAttribute('role') || 'group');
      var btns = [].slice.call(g.querySelectorAll('button'));
      if (!btns.some(function (b) { return b.getAttribute('aria-pressed') === 'true'; }) && btns[0]) btns[0].setAttribute('aria-pressed', 'true');
      btns.forEach(function (b) {
        if (!b.hasAttribute('aria-pressed')) b.setAttribute('aria-pressed', 'false');
        b.addEventListener('click', function () {
          btns.forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
          g.dispatchEvent(new CustomEvent('bf:seg', { bubbles: true, detail: { value: b.value || b.getAttribute('data-value') || b.textContent.trim() } }));
        });
      });
    });

    // Drawer
    var scrim = null, lastFocus = null;
    function closeAll() {
      document.querySelectorAll('.bf-drawer.is-open').forEach(function (d) { d.classList.remove('is-open'); d.setAttribute('aria-hidden', 'true'); });
      if (scrim) scrim.classList.remove('is-open');
      document.querySelectorAll('[data-bf-drawer-open]').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
      if (lastFocus) { lastFocus.focus(); lastFocus = null; }
    }
    function open(id, opener) {
      var d = document.getElementById(id); if (!d) return;
      if (!scrim) { scrim = document.createElement('div'); scrim.className = 'bf-scrim'; scrim.addEventListener('click', closeAll); document.body.appendChild(scrim); }
      lastFocus = opener || document.activeElement;
      d.classList.add('is-open'); d.removeAttribute('aria-hidden'); scrim.classList.add('is-open');
      if (opener) opener.setAttribute('aria-expanded', 'true');
      var f = d.querySelector('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'); if (f) f.focus();
    }
    document.querySelectorAll('.bf-drawer').forEach(function (d) { if (!d.classList.contains('is-open')) d.setAttribute('aria-hidden', 'true'); });
    document.addEventListener('click', function (e) {
      var o = e.target.closest && e.target.closest('[data-bf-drawer-open]');
      if (o) { e.preventDefault(); open(o.getAttribute('data-bf-drawer-open'), o); return; }
      if (e.target.closest && e.target.closest('[data-bf-drawer-close]')) { e.preventDefault(); closeAll(); }
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && document.querySelector('.bf-drawer.is-open')) closeAll(); });
  }

  /* Hero field: words in three depth layers drift sideways and part with scroll.
     Pauses off screen; draws a single still frame under reduced motion. */
  function field(cv) {
    var words = (cv.getAttribute('data-words') || '').split(',').map(function (w) { return w.trim(); }).filter(Boolean);
    if (!words.length) return;
    var ctx = cv.getContext('2d'), dpr = Math.min(2, window.devicePixelRatio || 1);
    var accent = getComputedStyle(cv).getPropertyValue('--bf-field-accent').trim() || '#c5f24a';
    var ink = getComputedStyle(cv).getPropertyValue('--bf-field-ink').trim() || '245,245,244';
    var mono = getComputedStyle(document.documentElement).getPropertyValue('--bf-mono') || 'monospace';
    var W = 0, H = 0, items = [], visible = true, t0 = performance.now();

    function seed(n) { var x = Math.sin(n * 9301 + 49297) * 233280; return x - Math.floor(x); }
    function build() {
      var r = cv.getBoundingClientRect();
      W = r.width; H = r.height;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      items = [];
      var rows = Math.ceil(H / 34) + 6, k = 0;
      for (var row = 0; row < rows; row++) {
        var z = [0.35, 0.65, 1][row % 3];
        var size = 10 + z * 9, x = -seed(row) * 400;
        ctx.font = '500 ' + size + 'px ' + mono;
        while (x < W + 400) {
          var w = words[k++ % words.length];
          var tw = ctx.measureText(w).width;
          items.push({ w: w, x: x, y: (row - 3) * 34 + seed(k) * 10, z: z, size: size,
                       hot: seed(k * 7) < 0.07, a: 0.07 + z * 0.18 + seed(k * 3) * 0.08, tw: tw });
          x += tw + 34 + z * 30;
        }
      }
    }
    function draw(now) {
      var t = reduce.matches ? 0 : (now - t0) / 1000;
      var sy = reduce.matches ? 0 : window.scrollY;
      ctx.clearRect(0, 0, W, H);
      var span = W + 800;
      for (var i = 0; i < items.length; i++) {
        var it = items[i];
        var dir = (Math.round(it.y / 34) % 2) ? 1 : -1;
        var x = ((it.x + dir * t * (6 + it.z * 14)) % span + span) % span - 400;
        var y = it.y - sy * (0.08 + it.z * 0.32);
        if (y < -40 || y > H + 40) continue;
        ctx.font = '500 ' + it.size + 'px ' + mono;
        ctx.fillStyle = it.hot ? accent : 'rgba(' + ink + ',' + it.a.toFixed(3) + ')';
        ctx.globalAlpha = it.hot ? 0.55 + it.z * 0.4 : 1;
        ctx.fillText(it.w, x, y);
      }
      ctx.globalAlpha = 1;
    }
    function loop(now) { if (visible && !reduce.matches) { draw(now); requestAnimationFrame(loop); } }
    build(); draw(performance.now());
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (es) {
        var was = visible; visible = es[0].isIntersecting;
        if (visible && !was) requestAnimationFrame(loop);
      }).observe(cv);
    }
    var rz; window.addEventListener('resize', function () { clearTimeout(rz); rz = setTimeout(function () { build(); draw(performance.now()); }, 150); });
    reduce.addEventListener && reduce.addEventListener('change', function () { draw(performance.now()); requestAnimationFrame(loop); });
    requestAnimationFrame(loop);
  }
})();
