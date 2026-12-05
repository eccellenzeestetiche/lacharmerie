(function () {
  var d = document, b = d.body;
  d.documentElement.classList.add('js');

  // Menu mobile
  var burger = d.querySelector('.burger'), backdrop = d.querySelector('.nav-backdrop');
  function toggle(open) {
    b.classList.toggle('nav-open', open);
    if (burger) burger.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  if (burger) burger.addEventListener('click', function () { toggle(!b.classList.contains('nav-open')); });
  if (backdrop) backdrop.addEventListener('click', function () { toggle(false); });
  d.addEventListener('keydown', function (e) { if (e.key === 'Escape') toggle(false); });

  // Header ombra allo scroll
  var header = d.querySelector('.header');
  var onScroll = function () { if (header) header.classList.toggle('is-scrolled', window.scrollY > 10); };
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();

  // Animazioni all'ingresso
  var els = d.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { rootMargin: '0px 0px -8% 0px' });
    els.forEach(function (el) { io.observe(el); });
  } else { els.forEach(function (el) { el.classList.add('in'); }); }

  // Filtro trattamenti
  var tabs = d.querySelectorAll('[data-filter]');
  tabs.forEach(function (t) {
    t.addEventListener('click', function () {
      var f = t.getAttribute('data-filter');
      tabs.forEach(function (x) { x.setAttribute('aria-pressed', x === t ? 'true' : 'false'); });
      d.querySelectorAll('[data-cat]').forEach(function (c) {
        c.hidden = !(f === 'all' || c.getAttribute('data-cat') === f);
      });
    });
  });

  // Mappa caricata solo al click (privacy + velocità)
  d.querySelectorAll('[data-map]').forEach(function (m) {
    var btn = m.querySelector('button');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var f = d.createElement('iframe');
      f.src = m.getAttribute('data-map');
      f.title = 'Mappa La Charmerie Gallarate';
      f.loading = 'lazy';
      f.referrerPolicy = 'no-referrer-when-downgrade';
      m.appendChild(f);
      btn.remove();
    });
  });

  // Moduli di contatto
  d.querySelectorAll('form[data-ajax]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var status = form.querySelector('.form-status');
      var btn = form.querySelector('button[type=submit]');
      if (form._honey && form._honey.value) return;
      var data = {};
      new FormData(form).forEach(function (v, k) { data[k] = v; });
      btn.disabled = true; status.className = 'form-status'; status.textContent = 'Invio in corso…';
      // Con data-sheet la richiesta va al Google Apps Script del foglio LEADS (text/plain evita il preflight CORS)
      var sheet = form.hasAttribute('data-sheet');
      fetch(form.action, {
        method: 'POST',
        headers: sheet ? { 'Content-Type': 'text/plain;charset=utf-8' } : { 'Content-Type': 'application/json', 'Accept': 'application/json' },
        body: JSON.stringify(data)
      }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) {
          if (res.ok && String(res.j.success) !== 'false') {
            status.className = 'form-status ok';
            status.textContent = 'Grazie! Abbiamo ricevuto la tua richiesta: ti ricontatteremo al più presto.';
            form.reset();
            if (window.gtag) window.gtag('event', 'generate_lead', { form: form.getAttribute('data-ajax') });
          } else { throw new Error(); }
        })
        .catch(function () {
          status.className = 'form-status err';
          status.textContent = 'Si è verificato un errore. Chiamaci allo 0331 220899 o scrivi a lacharmeriegallarate@gmail.com.';
        })
        .finally(function () { btn.disabled = false; });
    });
  });

  // Tracciamento click su telefono / indicazioni (se GA4 attivo)
  d.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a');
    if (!a || !window.gtag) return;
    if (a.href.indexOf('tel:') === 0) window.gtag('event', 'click_call');
    else if (a.href.indexOf('google.com/maps') > -1 || a.href.indexOf('maps.app') > -1) window.gtag('event', 'click_directions');
  });

  var y = d.getElementById('y'); if (y) y.textContent = new Date().getFullYear();

  // Banner cookie iubenda: iubenda imposta sfondo e testo inline con !important, qui li riportiamo ai colori del brand
  function brandIubenda() {
    var c = d.querySelector('#iubenda-cs-banner .iubenda-cs-content');
    if (!c || c.getAttribute('data-brand')) return;
    c.style.setProperty('background-color', '#FBF7F1', 'important');
    c.style.setProperty('color', '#1E1915', 'important');
    c.setAttribute('data-brand', '1');
  }
  if ('MutationObserver' in window) {
    var mo = new MutationObserver(brandIubenda);
    mo.observe(d.body, { childList: true, subtree: true });
    setTimeout(function () { mo.disconnect(); }, 30000);
  }
})();
