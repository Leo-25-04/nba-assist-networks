/* Motor de presentación: escalado a la ventana, navegación, pasos, pantalla completa y notas.
   Sin dependencias externas. Las diapositivas registran sus funciones en window.SLIDES[id]. */
(function () {
  "use strict";
  var stage = document.getElementById("stage");
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  var N = slides.length;
  var cur = -1, step = 0;
  var hooks = window.SLIDES || {};
  var progress = document.getElementById("progress");
  var counter = document.getElementById("counter");
  var notes = document.getElementById("notes");

  function call(i, name, arg) {
    var h = hooks[slides[i].id];
    if (h && typeof h[name] === "function") {
      try { h[name](arg); } catch (e) { console.error("[" + slides[i].id + "." + name + "]", e); }
    }
  }

  function fit() {
    var s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    stage.style.transform = "scale(" + s + ")";
  }

  function maxStep(i) {
    var m = 0;
    slides[i].querySelectorAll("[data-step]").forEach(function (e) { m = Math.max(m, +e.dataset.step); });
    return m;
  }

  function applySteps(i, k) {
    slides[i].querySelectorAll("[data-step]").forEach(function (e) {
      e.classList.toggle("pending", +e.dataset.step > k);
    });
    call(i, "step", k);
  }

  function pad(n) { return (n < 10 ? "0" : "") + n; }

  function go(i, k) {
    i = Math.max(0, Math.min(N - 1, i));
    var entering = i !== cur;
    if (entering && cur >= 0) {
      call(cur, "leave");
      slides[cur].classList.remove("active");
    }
    var prev = cur;
    cur = i;
    step = Math.max(0, Math.min(maxStep(i), k || 0));
    if (entering) slides[i].classList.add("active");
    applySteps(i, step);
    if (entering) call(i, "enter", { from: prev, backwards: prev > i });
    counter.textContent = pad(i + 1) + " / " + pad(N);
    progress.style.width = ((i + 1) / N * 100) + "%";
    var aside = slides[i].querySelector("aside.notes");
    notes.innerHTML = '<span class="label">Notas · ' + pad(i + 1) + " " + (slides[i].dataset.title || "") + "</span>" + (aside ? aside.innerHTML : "");
    if (history.replaceState) history.replaceState(null, "", "#" + (i + 1));
  }

  function next() {
    if (step < maxStep(cur)) { step++; applySteps(cur, step); }
    else if (cur < N - 1) go(cur + 1, 0);
  }
  function prev() {
    if (step > 0) { step--; applySteps(cur, step); }
    else if (cur > 0) go(cur - 1, maxStep(cur - 1));
  }

  function toggleFull() {
    var d = document;
    if (d.fullscreenElement || d.webkitFullscreenElement) {
      (d.exitFullscreen || d.webkitExitFullscreen).call(d);
    } else {
      var el = d.documentElement;
      (el.requestFullscreen || el.webkitRequestFullscreen).call(el);
    }
  }

  document.addEventListener("keydown", function (e) {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    switch (e.key) {
      case "ArrowRight": case "ArrowDown": case "PageDown": case " ": case "Enter":
        e.preventDefault(); next(); break;
      case "ArrowLeft": case "ArrowUp": case "PageUp": case "Backspace":
        e.preventDefault(); prev(); break;
      case "Home": e.preventDefault(); go(0, 0); break;
      case "End": e.preventDefault(); go(N - 1, maxStep(N - 1)); break;
      case "f": case "F": e.preventDefault(); toggleFull(); break;
      case "n": case "N": notes.classList.toggle("open"); break;
      default:
        if (/^[0-9]$/.test(e.key)) { /* sin atajos numéricos: evitar saltos accidentales */ }
    }
  });

  document.getElementById("btn-prev").addEventListener("click", prev);
  document.getElementById("btn-next").addEventListener("click", next);
  document.getElementById("btn-full").addEventListener("click", toggleFull);
  document.getElementById("btn-notes").addEventListener("click", function () { notes.classList.toggle("open"); });

  // Gestos táctiles (pantallas táctiles del aula)
  var tx = null;
  document.addEventListener("touchstart", function (e) { tx = e.touches[0].clientX; }, { passive: true });
  document.addEventListener("touchend", function (e) {
    if (tx === null) return;
    var dx = e.changedTouches[0].clientX - tx;
    if (Math.abs(dx) > 50) { dx < 0 ? next() : prev(); }
    tx = null;
  });

  // Controles visibles solo al mover el ratón
  var hideT = null;
  document.addEventListener("mousemove", function () {
    document.body.classList.add("show-chrome");
    clearTimeout(hideT);
    hideT = setTimeout(function () { document.body.classList.remove("show-chrome"); }, 2200);
  });

  window.addEventListener("resize", fit);
  document.addEventListener("fullscreenchange", fit);
  document.addEventListener("webkitfullscreenchange", fit);
  // Escribir #n a mano en la barra de direcciones salta a esa diapositiva sin recargar.
  window.addEventListener("hashchange", function () {
    var m = /^#(\d+)(?:\.(\d+))?$/.exec(location.hash || "");
    if (m) go(+m[1] - 1, m[2] ? +m[2] : 0);
  });

  function start() {
    fit();
    slides.forEach(function (s, i) {
      s.querySelectorAll(".pgnum").forEach(function (el) { el.textContent = pad(i + 1) + " / " + pad(N); });
      call(i, "render");
    });
    // #7 abre la diapositiva 7; #3.2 la abre en su paso 2.
    var m = /^#(\d+)(?:\.(\d+))?$/.exec(location.hash || "");
    go(m ? +m[1] - 1 : 0, m && m[2] ? +m[2] : 0);
    window.__deckReady = true;
    // Modo auditoría (index.html?audit): deja en <body data-audit> errores y fuentes cargadas.
    if (/audit/.test(location.search)) {
      setTimeout(function () {
        var fonts = [];
        if (document.fonts) document.fonts.forEach(function (f) { if (f.status === "loaded") fonts.push(f.family + " " + f.style + " " + f.weight); });
        document.body.setAttribute("data-audit", JSON.stringify({ errors: auditErrors, fonts: fonts, d3: !!window.d3, gsap: !!window.gsap, slides: N }));
      }, 2500);
    }
  }
  var auditErrors = [];
  window.addEventListener("error", function (e) { auditErrors.push(String(e.message) + " @" + (e.filename || "").split("/").pop() + ":" + e.lineno); });
  var origErr = console.error;
  console.error = function () { auditErrors.push(Array.prototype.join.call(arguments, " ")); origErr.apply(console, arguments); };

  window.Deck = { go: go, next: next, prev: prev, current: function () { return { slide: cur, step: step }; } };

  // Esperar a las fuentes locales para medir bien los textos de los gráficos.
  if (document.fonts && document.fonts.ready) {
    var done = false;
    var once = function () { if (!done) { done = true; start(); } };
    document.fonts.ready.then(once);
    setTimeout(once, 1500);
  } else {
    start();
  }
})();
