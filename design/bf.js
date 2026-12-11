/* bf.js: beau-finopsorg design system motion, v1.0. No dependencies.
   Vendored copy; the source is beau-finopsorg/bf-design-system. Change it there first.
   Load with <script src="bf.js" defer></script>. Every effect is opt-in by
   attribute and leaves a still, readable page under reduced motion or no JS.

   [data-bf-reveal]       fade up once when scrolled into view (--bf-delay for stagger)
   [data-bf-scrub]        writes --bf-p: 0 as it enters at the bottom, 1 as it leaves the top
   [data-bf-parallax]     same progress; CSS drifts it by --bf-speed
   [data-bf-pin]          tall track; writes --bf-p across the pinned scroll
   [data-bf-pan]          inside a pin; writes --bf-pan-max so its image slides fully across
   canvas[data-bf-field]  hero field of drifting words (data-words="A,B,C")
   .bf-nav                gains .is-scrolled once the page moves */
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

    document.querySelectorAll('canvas[data-bf-field]').forEach(field);
  });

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
