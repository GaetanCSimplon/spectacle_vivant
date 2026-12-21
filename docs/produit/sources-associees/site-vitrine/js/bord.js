/* BÒRD PRO · comportements communs */
(function () {
  // Menu mobile
  var toggle = document.querySelector('.menu-toggle');
  var menu = document.getElementById('menu');
  if (toggle && menu) {
    toggle.addEventListener('click', function () {
      var open = menu.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // Bordure de l'en-tête au défilement
  var head = document.querySelector('.head');
  if (head) {
    var onScroll = function () { head.classList.toggle('scrolled', window.scrollY > 8); };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  // Accueil : préparation d'une date, volet par volet
  var steps = [].slice.call(document.querySelectorAll('.step[data-step]'));
  if (steps.length) {
    var team = document.getElementById('team');
    var slot = document.querySelector('.step[data-step="s"] .inline-visual');
    if (team && slot) { slot.appendChild(team.cloneNode(true)).removeAttribute('id'); }

    var order = ['c', 'b', 's', 'r'];
    var tint = { c: '#EEF1F5', b: '#FFF0EE', s: '#E8F3F7', r: '#E2F1F6' };
    var screens = document.querySelectorAll('.screen');
    var pips = document.querySelectorAll('.pips b');
    var panel = document.querySelector('.screens');
    var state = document.getElementById('state');

    var activate = function (v) {
      var idx = order.indexOf(v);
      steps.forEach(function (s) { s.classList.toggle('is-active', s.dataset.step === v); });
      screens.forEach(function (s) { s.classList.toggle('is-active', s.dataset.screen === v); });
      pips.forEach(function (p) { p.classList.toggle('done', order.indexOf(p.dataset.v) <= idx); });
      if (panel) panel.style.setProperty('--panel', tint[v]);
      if (state) {
        var ready = idx === order.length - 1;
        state.classList.toggle('ok', ready);
        state.innerHTML = ready
          ? '<svg aria-hidden="true"><use href="#i-check"/></svg><span>Prête</span>'
          : '<svg aria-hidden="true"><use href="#i-clock"/></svg><span>' + (idx + 1) + ' / 4</span>';
      }
    };
    if ('IntersectionObserver' in window) {
      var io = new IntersectionObserver(function (es) {
        es.forEach(function (e) { if (e.isIntersecting) activate(e.target.dataset.step); });
      }, { rootMargin: '-45% 0px -45% 0px' });
      steps.forEach(function (s) { io.observe(s); });
    }
    activate('c');
  }

  // Fonctionnalités : sous-navigation active
  var subLinks = [].slice.call(document.querySelectorAll('.subnav a[href^="#"]'));
  if (subLinks.length && 'IntersectionObserver' in window) {
    var map = {};
    subLinks.forEach(function (a) { map[a.getAttribute('href').slice(1)] = a; });
    var so = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting) {
          subLinks.forEach(function (a) { a.classList.remove('is-active'); });
          var a = map[e.target.id];
          if (a) { a.classList.add('is-active'); a.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
        }
      });
    }, { rootMargin: '-40% 0px -55% 0px' });
    Object.keys(map).forEach(function (id) { var el = document.getElementById(id); if (el) so.observe(el); });
  }

  // Tarifs : mensuel / annuel
  var buttons = [].slice.call(document.querySelectorAll('.switch button'));
  if (buttons.length) {
    var setMode = function (mode) {
      buttons.forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.mode === mode ? 'true' : 'false'); });
      document.querySelectorAll('[data-monthly]').forEach(function (el) {
        el.innerHTML = el.getAttribute(mode === 'year' ? 'data-yearly' : 'data-monthly');
      });
      document.querySelectorAll('[data-eq-year]').forEach(function (el) {
        el.textContent = mode === 'year' ? el.getAttribute('data-eq-year') : el.getAttribute('data-eq-month');
      });
    };
    buttons.forEach(function (b) { b.addEventListener('click', function () { setMode(b.dataset.mode); }); });
  }
})();

/* Paratge : simulation « Et si… » (exemple fictif) et bascule du b en p */
(function () {
  var fmt = function (n) {
    var s = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 }).format(Math.abs(Math.round(n)));
    return (n < 0 ? '−' : '') + s.replace(/\s/g, ' ') + ' €';
  };
  document.querySelectorAll('[data-sim]').forEach(function (sim) {
    var BASE = 1950, P0 = 1800, R = 0.05, M = 0.10;
    var feu = sim.querySelector('[data-feu]'), note = sim.querySelector('[data-note]');
    var elP = sim.querySelector('[data-p]'), elPl = sim.querySelector('[data-plancher]'), elS = sim.querySelector('[data-solde]');
    var boxes = sim.querySelectorAll('input[type=checkbox]');
    var state = {};
    var calc = function () {
      var c = BASE, p = P0;
      boxes.forEach(function (b) {
        if (!b.checked) return;
        if (b.dataset.cost) c -= +b.dataset.cost;
        if (b.dataset.price) p = +b.dataset.price;
      });
      var solde = p * (1 - R) - c, plancher = c / (1 - R), conseille = c / (1 - R - M);
      var f = solde < 0 ? 'perte' : (p < conseille ? 'juste' : 'saine');
      elP.textContent = fmt(p); elPl.textContent = fmt(plancher); elS.textContent = fmt(solde);
      elS.classList.toggle('neg', solde < 0);
      feu.className = 'feu ' + f;
      feu.textContent = { perte: 'Perte', juste: 'Juste', saine: 'Saine' }[f];
      state = { p: p, conseille: conseille, f: f };
      note.classList.remove('ready');
      note.textContent = 'Paratge prépare, vous validez : rien ne part sans vous.';
    };
    boxes.forEach(function (b) { b.addEventListener('change', calc); });
    sim.querySelector('[data-prepare]').addEventListener('click', function () {
      var price = state.f === 'saine' ? state.p : Math.ceil(state.conseille / 50) * 50;
      note.classList.add('ready');
      note.textContent = 'Brouillon prêt : contre-proposition à ' + fmt(price) + ', avec les leviers cochés. À relire, puis à envoyer par vous. Rien n’a été envoyé.';
    });
    calc();
  });
  var sections = document.querySelectorAll('.paratge');
  if (sections.length && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) { if (e.isIntersecting) { setTimeout(function () { e.target.classList.add('is-in'); }, 500); io.unobserve(e.target); } });
    }, { threshold: 0.35 });
    sections.forEach(function (s) { io.observe(s); });
  } else { sections.forEach(function (s) { s.classList.add('is-in'); }); }
})();
