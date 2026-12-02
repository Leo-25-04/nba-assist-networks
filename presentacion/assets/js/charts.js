/* Visualizaciones y animaciones de cada diapositiva.
   Todo se dibuja con D3 a partir de window.DATA (datos reales del proyecto).
   GSAP solo anima; si no está disponible, el contenido se ve igual, sin movimiento. */
(function () {
  "use strict";
  var D = window.DATA;
  var S = (window.SLIDES = {});
  var G = window.gsap || null;
  var RM = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  // ?static desactiva animaciones (útil para capturas, impresión o equipos muy lentos).
  var STATIC = /static/.test(location.search);
  if (STATIC) document.body.classList.add("static");
  var ANIM = !!G && !RM && !STATIC;

  var C = {
    paper: "#F2EEE5", paper2: "#E8E2D4", rule: "#CDC5B3", ink: "#1B1C1F", ink2: "#45464A", muted: "#7F7A70",
    leather: "#B9481A", leatherL: "#E07A45", slate: "#1D6767", slateL: "#6FB3AE",
    night: "#16181B", nightInk: "#EDE8DD", nightMuted: "#9C988E", nightRule: "#3A3D43"
  };
  var SERIF = "Newsreader, Georgia, serif", SANS = "'Instrument Sans', 'Segoe UI', Arial, sans-serif", MONO = "'IBM Plex Mono', Consolas, monospace";

  /* ---------------- utilidades ---------------- */
  function season(y) { return y + "-" + String((y + 1) % 100).padStart(2, "0"); }
  function pct(x, d) { return (x * 100).toFixed(d == null ? 0 : d) + "%"; }
  function fmt(n) { return d3.format(",")(n); }
  function box(id) { var el = document.getElementById(id); return { el: el, w: el.clientWidth, h: el.clientHeight }; }
  function svgIn(id) {
    var b = box(id);
    b.el.innerHTML = "";
    var svg = d3.select(b.el).append("svg").attr("width", b.w).attr("height", b.h)
      .attr("viewBox", "0 0 " + b.w + " " + b.h).style("overflow", "visible").style("display", "block");
    return { svg: svg, w: b.w, h: b.h };
  }
  function text(g, x, y, str, o) {
    o = o || {};
    var t = g.append("text").attr("x", x).attr("y", y).text(str)
      .style("font-family", o.font || SANS).style("font-size", (o.size || 24) + "px")
      .style("font-weight", o.weight || 400).style("fill", o.fill || C.ink2);
    if (o.anchor) t.attr("text-anchor", o.anchor);
    if (o.italic) t.style("font-style", "italic");
    if (o.ls) t.style("letter-spacing", o.ls);
    if (o.upper) t.style("text-transform", "uppercase");
    if (o.baseline) t.attr("dominant-baseline", o.baseline);
    if (o.cls) t.attr("class", o.cls);
    return t;
  }
  function mono(g, x, y, str, o) { o = o || {}; o.font = MONO; o.size = o.size || 22; o.fill = o.fill || C.muted; return text(g, x, y, str, o); }
  function wrap(t, width, lh) {
    var words = t.text().split(/\s+/), x = t.attr("x"), y = t.attr("y"), line = [], n = 0;
    t.text(null);
    var ts = t.append("tspan").attr("x", x).attr("y", y);
    words.forEach(function (w) {
      line.push(w); ts.text(line.join(" "));
      if (ts.node().getComputedTextLength() > width && line.length > 1) {
        line.pop(); ts.text(line.join(" ")); line = [w]; n++;
        ts = t.append("tspan").attr("x", x).attr("y", +y + n * lh).text(w);
      }
    });
    return n + 1;
  }

  /* Revelado editorial de los elementos .rv de la diapositiva */
  function reveal(id) {
    if (!ANIM) return;
    var els = document.getElementById(id).querySelectorAll(".rv");
    G.fromTo(els, { opacity: 0, y: 22 }, { opacity: 1, y: 0, duration: 0.7, ease: "power2.out", stagger: 0.07, overwrite: true });
  }
  function drawIn(sel, o) {
    if (!ANIM) return;
    o = o || {};
    sel.each(function (d, i) {
      var el = this, L = el.getTotalLength ? el.getTotalLength() : 0;
      if (!L) return;
      G.fromTo(el, { strokeDasharray: L + " " + L, strokeDashoffset: L },
        { strokeDashoffset: 0, duration: o.dur || 1.4, delay: (o.delay || 0) + (o.stagger || 0) * i, ease: o.ease || "power2.inOut",
          overwrite: true, onComplete: function () { el.style.strokeDasharray = "none"; } });
    });
  }
  function fadeIn(sel, o) {
    if (!ANIM) return;
    o = o || {};
    G.fromTo(sel.nodes(), { opacity: 0 }, { opacity: function (i, el) { return el.getAttribute("data-op") || 1; }, duration: o.dur || 0.6,
      delay: o.delay || 0, stagger: o.stagger || 0, ease: "power1.out", overwrite: true });
  }
  function def(id, h) {
    S[id] = {
      render: h.render,
      enter: function (info) { reveal(id); if (h.enter) h.enter(info); },
      leave: h.leave,
      step: h.step
    };
  }

  /* ---------------- geometría de flechas (estilo pizarra de jugadas) ---------------- */
  function toward(p, q, dist) { var dx = q.x - p.x, dy = q.y - p.y, L = Math.hypot(dx, dy) || 1; return { x: p.x + dx / L * dist, y: p.y + dy / L * dist }; }
  function edgeGeom(a, b, ra, rb, bend, head) {
    var dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
    var c = { x: (a.x + b.x) / 2 + nx * bend * L, y: (a.y + b.y) / 2 + ny * bend * L };
    var s = toward(a, c, ra + 4), tip = toward(b, c, rb + 4), base = toward(tip, c, head);
    return { d: "M" + s.x + "," + s.y + " Q" + c.x + "," + c.y + " " + base.x + "," + base.y, tip: tip, base: base };
  }
  function headPoints(tip, base, hw) {
    var dx = tip.x - base.x, dy = tip.y - base.y, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
    return [tip, { x: base.x + nx * hw, y: base.y + ny * hw }, { x: base.x - nx * hw, y: base.y - ny * hw }]
      .map(function (p) { return p.x.toFixed(1) + "," + p.y.toFixed(1); }).join(" ");
  }

  /* ---------------- redes de asistencias ---------------- */
  var MW = 136, MG = 646; // escala común a todas las redes (arista y creador máximos de GSW/CLE)
  function shortName(n) {
    if (n === "Tristan Thompson") return "T. Thompson";
    var p = n.split(" "); return p[p.length - 1];
  }
  function layoutNet(team, w, h, padX, padY) {
    var T = D.networks[team];
    var nodes = T.nodes.map(function (n, i) {
      var a = i / T.nodes.length * 2 * Math.PI;
      return { id: n.id, name: n.name, short: shortName(n.name), given: n.given, received: n.received, x: Math.cos(a) * 220, y: Math.sin(a) * 220 };
    });
    var links = T.edges.map(function (e) { return { source: e[0], target: e[1], w: e[2] }; });
    var sim = d3.forceSimulation(nodes)
      .force("link", d3.forceLink(links).id(function (d) { return d.id; }).distance(function (l) { return 300 - l.w; }).strength(function (l) { return 0.12 + l.w / 260; }))
      .force("charge", d3.forceManyBody().strength(-2600))
      .force("center", d3.forceCenter(0, 0))
      .stop();
    for (var i = 0; i < 500; i++) sim.tick();
    var xs = d3.extent(nodes, function (d) { return d.x; }), ys = d3.extent(nodes, function (d) { return d.y; });
    var s = Math.min((w - 2 * padX) / (xs[1] - xs[0] || 1), (h - 2 * padY) / (ys[1] - ys[0] || 1));
    var cx = (xs[0] + xs[1]) / 2, cy = (ys[0] + ys[1]) / 2;
    nodes.forEach(function (n) { n.x = w / 2 + (n.x - cx) * s; n.y = h / 2 + (n.y - cy) * s; });
    return { nodes: nodes, links: links, w: w, h: h };
  }
  function nodeR(n) { return 12 + 26 * Math.sqrt(n.given / MG); }
  function edgeW(w) { return 1.4 + 11 * w / MW; }

  /* Dibuja una red; devuelve un controlador con animación de balones */
  function drawNet(g, net, o) {
    var dark = !!o.dark, hl = o.hl;
    var inkC = dark ? C.nightInk : C.ink, accent = dark ? C.leatherL : C.leather, bg = dark ? C.night : (o.bg || C.paper);
    var cx = net.w / 2, cy = net.h / 2;
    var links = net.links.slice().sort(function (a, b) { return a.w - b.w; });
    var gE = g.append("g"), gB = g.append("g"), gN = g.append("g"), gL = g.append("g");
    links.forEach(function (l) {
      var sw = edgeW(l.w), isHl = l.source.id === hl;
      var col = isHl ? accent : inkC, op = isHl ? 0.85 : (dark ? 0.32 : 0.3);
      l.g = gE.append("g").attr("opacity", op).attr("data-op", op);
      l.path = l.g.append("path").attr("fill", "none").attr("stroke", col).attr("stroke-width", sw).attr("stroke-linecap", "round");
      l.head = l.g.append("polygon").attr("fill", col);
      l.sw = sw;
    });
    net.nodes.forEach(function (n) {
      var r = nodeR(n), isHl = n.id === hl;
      n.g = gN.append("g");
      n.circle = n.g.append("circle").attr("r", r).attr("fill", isHl ? accent : bg).attr("stroke", isHl ? accent : inkC).attr("stroke-width", 3);
      n.lg = gL.append("g");
      n.label = n.lg.append("text").text(n.short).attr("class", "player-label")
        .style("paint-order", "stroke").style("stroke", bg).style("stroke-width", "7px").style("stroke-linejoin", "round");
      n.r = r;
    });
    function update() {
      links.forEach(function (l) {
        var geo = edgeGeom(l.source, l.target, l.source.r, l.target.r, 0.12, 8 + l.sw * 1.4);
        l.path.attr("d", geo.d);
        l.head.attr("points", headPoints(geo.tip, geo.base, 5 + l.sw * 0.8));
      });
      // Etiquetas: se prueban 8 direcciones y se elige la que menos choca con nodos
      // y etiquetas ya colocadas, prefiriendo la dirección hacia fuera de la red.
      var placed = [];
      net.nodes.slice().sort(function (a, b) { return b.r - a.r; }).forEach(function (n) {
        n.g.attr("transform", "translate(" + n.x + "," + n.y + ")");
        n.lg.attr("transform", "translate(" + n.x + "," + n.y + ")");
        var wL = n.short.length * 13 + 6, hL = 26, ra = Math.atan2(n.y - cy, n.x - cx), best = null;
        for (var k = 0; k < 8; k++) {
          var a = k * Math.PI / 4, co = Math.cos(a), si = Math.sin(a), off = n.r + 10;
          var ax = co * off, ay = si * off;
          var x0 = n.x + ax - (co > 0.35 ? 0 : co < -0.35 ? wL : wL / 2);
          var y0 = n.y + ay - hL / 2 + (si > 0.6 ? hL / 2 + 2 : si < -0.6 ? -hL / 2 - 2 : 0);
          var box = [x0, y0, x0 + wL, y0 + hL], cost = 0;
          net.nodes.forEach(function (m) {
            if (m === n) return;
            var qx = Math.max(box[0], Math.min(m.x, box[2])), qy = Math.max(box[1], Math.min(m.y, box[3]));
            var d = Math.hypot(qx - m.x, qy - m.y);
            if (d < m.r + 4) cost += (m.r + 4 - d) * 20;
          });
          placed.forEach(function (b) {
            var ox = Math.min(box[2], b[2]) - Math.max(box[0], b[0]), oy = Math.min(box[3], b[3]) - Math.max(box[1], b[1]);
            if (ox > 0 && oy > 0) cost += ox * oy;
          });
          if (box[0] < 0 || box[2] > net.w) cost += 4000;
          var da = Math.abs(Math.atan2(Math.sin(a - ra), Math.cos(a - ra)));
          cost += da * 60;
          if (!best || cost < best.cost) best = { cost: cost, box: box, co: co, si: si, ax: ax, ay: ay };
        }
        placed.push(best.box);
        n.label.attr("x", best.ax).attr("y", best.ay + 8)
          .attr("text-anchor", best.co > 0.35 ? "start" : best.co < -0.35 ? "end" : "middle")
          .attr("dy", best.si > 0.6 ? 14 : best.si < -0.6 ? -10 : 0);
      });
    }
    update();

    var raf = null, balls = [], last = 0;
    function frame(t) {
      var dt = last ? Math.min(50, t - last) : 16; last = t;
      links.forEach(function (l) {
        if (Math.random() < (o.rate || 0.012) * (l.w / MW) * dt / 16) {
          var c = gB.append("circle").attr("r", 5).attr("fill", dark ? "#F2C79B" : C.leather).attr("opacity", 0.95);
          balls.push({ l: l, t: 0, c: c, L: l.path.node().getTotalLength() });
        }
      });
      balls = balls.filter(function (b) {
        b.t += dt / 1100;
        if (b.t >= 1) { b.c.remove(); return false; }
        var p = b.l.path.node().getPointAtLength(b.t * b.L);
        b.c.attr("cx", p.x).attr("cy", p.y);
        return true;
      });
      raf = requestAnimationFrame(frame);
    }
    return {
      update: update, links: links, nodes: net.nodes, gE: gE, gN: gN, gL: gL,
      start: function () { if (RM || raf) return; last = 0; raf = requestAnimationFrame(frame); },
      stop: function () { if (raf) cancelAnimationFrame(raf); raf = null; balls.forEach(function (b) { b.c.remove(); }); balls = []; }
    };
  }
  function netEnter(ctrl, delay) {
    if (!ANIM) { ctrl.start(); return; }
    G.fromTo(ctrl.gN.selectAll("g").nodes(), { opacity: 0, scale: 0.4, transformOrigin: "50% 50%" },
      { opacity: 1, scale: 1, duration: 0.6, stagger: 0.06, delay: delay || 0, ease: "back.out(1.6)", overwrite: true });
    G.fromTo(ctrl.gL.node(), { opacity: 0 }, { opacity: 1, duration: 0.6, delay: (delay || 0) + 0.5, overwrite: true });
    G.fromTo(ctrl.links.map(function (l) { return l.g.node(); }), { opacity: 0 },
      { opacity: function (i, el) { return +el.getAttribute("data-op"); }, duration: 0.8, stagger: 0.02, delay: (delay || 0) + 0.3, overwrite: true,
        onComplete: function () { ctrl.start(); } });
  }

  /* ============================== 01 · Portada ============================== */
  var cover = null;
  def("s-cover", {
    render: function () {
      var s = svgIn("cover-net");
      var net = layoutNet("GSW", s.w, s.h, 130, 70);
      cover = drawNet(s.svg.append("g"), net, { dark: true, hl: 203110, rate: 0.014 });
    },
    enter: function () { netEnter(cover, 0.3); },
    leave: function () { cover.stop(); }
  });

  /* ============================== 02 · La pregunta ============================== */
  function court(id, kind) {
    var s = svgIn(id), g = s.svg.append("g"), lc = C.rule;
    var line = function (d) { return g.append("path").attr("d", d).attr("fill", "none").attr("stroke", lc).attr("stroke-width", 2.5); };
    g.append("rect").attr("x", 10).attr("y", 8).attr("width", 780).attr("height", 414).attr("fill", kind === "a" ? "#EDE6D7" : "#E9E5DA").attr("stroke", lc).attr("stroke-width", 2.5);
    line("M300 8 V250 H500 V8");
    line("M330 250 A70 70 0 0 0 470 250");
    g.append("path").attr("d", "M330 250 A70 70 0 0 1 470 250").attr("fill", "none").attr("stroke", lc).attr("stroke-width", 2.5).attr("stroke-dasharray", "8 8");
    line("M60 8 V150 A353.8 353.8 0 0 0 740 150 V8");
    line("M370 38 H430");
    g.append("circle").attr("cx", 400).attr("cy", 52).attr("r", 11).attr("fill", "none").attr("stroke", lc).attr("stroke-width", 2.5);
    var P = [{ x: 400, y: 340, n: "1" }, { x: 140, y: 250, n: "2" }, { x: 660, y: 250, n: "3" }, { x: 225, y: 95, n: "4" }, { x: 565, y: 130, n: "5" }];
    var passes = kind === "a" ? [[0, 1], [0, 2], [0, 3], [0, 4]] : [[0, 1], [1, 3], [3, 4], [4, 2], [2, 0], [1, 4], [0, 3], [4, 0]];
    var col = kind === "a" ? C.leather : C.slate, sw = kind === "a" ? 7 : 4.5, gA = g.append("g");
    passes.forEach(function (p, i) {
      var geo = edgeGeom(P[p[0]], P[p[1]], 27, 27, kind === "a" ? 0.06 : 0.14, 18);
      var gp = gA.append("g").attr("class", "pass");
      gp.append("path").attr("d", geo.d).attr("fill", "none").attr("stroke", col).attr("stroke-width", sw).attr("stroke-linecap", "round");
      gp.append("polygon").attr("points", headPoints(geo.tip, geo.base, 11)).attr("fill", col);
    });
    P.forEach(function (p, i) {
      var star = kind === "a" && i === 0;
      var gp = g.append("g").attr("class", "pl").attr("transform", "translate(" + p.x + "," + p.y + ")");
      gp.append("circle").attr("r", star ? 32 : 26).attr("fill", star ? C.leather : C.paper).attr("stroke", star ? C.leather : C.ink).attr("stroke-width", 3);
      text(gp, 0, 8, p.n, { font: MONO, size: 24, weight: 600, anchor: "middle", fill: star ? C.paper : C.ink });
    });
    return g;
  }
  var courts = [];
  def("s-question", {
    render: function () { courts = [court("court-a", "a"), court("court-b", "b")]; },
    enter: function () {
      courts.forEach(function (g, k) {
        drawIn(g.selectAll(".pass path"), { dur: 0.7, stagger: 0.12, delay: 0.5 + k * 0.4 });
        fadeIn(g.selectAll(".pass polygon"), { delay: 1.0 + k * 0.4, stagger: 0.12 });
      });
    }
  });

  /* ============================== 03 · La flecha ============================== */
  var arrow = null;
  def("s-arrow", {
    render: function () {
      var s = svgIn("arrow-net");
      var net = layoutNet("GSW", s.w, s.h, 150, 70);
      var CURRY = 201939, KLAY = 202691;
      net.nodes.forEach(function (n) { n.bx = n.x; n.by = n.y; n.ax = n.x; n.ay = n.y; });
      var cu = net.nodes.find(function (n) { return n.id === CURRY; }), kl = net.nodes.find(function (n) { return n.id === KLAY; });
      cu.ax = 230; cu.ay = s.h / 2; kl.ax = s.w - 230; kl.ay = s.h / 2;
      var ctrl = drawNet(s.svg.append("g"), net, { hl: -1 });
      var key = ctrl.links.find(function (l) { return l.source.id === CURRY && l.target.id === KLAY; });
      key.path.attr("stroke", C.leather); key.head.attr("fill", C.leather);
      var lab = s.svg.append("g").attr("opacity", 0);
      var labT = text(lab, 0, 0, "131 asistencias", { font: SERIF, size: 44, weight: 500, anchor: "middle", fill: C.leather });
      var labS = mono(lab, 0, 34, "Curry → Thompson · 2016-17", { anchor: "middle" });
      arrow = { s: s, net: net, ctrl: ctrl, key: key, lab: lab, st: { t: 0, w: 0, o: 0, l: 0 }, cur: -1 };
      arrow.apply = function () {
        var st = arrow.st;
        net.nodes.forEach(function (n) { n.x = n.ax + (n.bx - n.ax) * st.t; n.y = n.ay + (n.by - n.ay) * st.t; });
        key.sw = 3 + (edgeW(key.w) * 1.6 - 3) * st.w; // en el primer plano se exagera para leerse a distancia
        if (st.t > 0) key.sw = key.sw + (edgeW(key.w) - key.sw) * st.t;
        key.path.attr("stroke-width", key.sw);
        ctrl.update();
        net.nodes.forEach(function (n) { if (n !== cu && n !== kl) { n.g.attr("opacity", st.o); n.lg.attr("opacity", st.o); } });
        ctrl.links.forEach(function (l) { if (l !== key) l.g.attr("opacity", 0.3 * st.o); });
        key.g.attr("opacity", 0.95);
        var mx = (cu.x + kl.x) / 2, my = (cu.y + kl.y) / 2 - 60;
        lab.attr("transform", "translate(" + mx + "," + my + ")").attr("opacity", st.l);
        labT.style("font-size", "44px"); labS.attr("opacity", 1);
      };
      arrow.apply();
    },
    step: function (k) {
      if (!arrow) return;
      var target = { t: k >= 2 ? 1 : 0, w: k >= 1 ? 1 : 0, o: k >= 2 ? 1 : 0, l: k === 1 ? 1 : 0 };
      var active = document.getElementById("s-arrow").classList.contains("active");
      if (ANIM && active && arrow.cur !== -1) {
        G.to(arrow.st, Object.assign({ duration: 1.1, ease: "power2.inOut", onUpdate: arrow.apply, overwrite: true }, target));
      } else { Object.assign(arrow.st, target); arrow.apply(); }
      arrow.cur = k;
    },
    leave: function () { if (arrow) arrow.cur = -1; }
  });

  /* ============================== 04 · La escala ============================== */
  var funnel = null;
  def("s-scale", {
    render: function () {
      var s = svgIn("funnel"), g = s.svg.append("g"), T = D.totals;
      var rows = [
        [T.bronze_rows, "eventos", "cada tiro, falta, rebote o cambio"],
        [T.made_fg, "canastas", "convertidas, con su asistente si lo hubo"],
        [T.team_games, "redes de partido", "un equipo en un partido"],
        [T.team_seasons, "redes de temporada", "un equipo en una temporada"],
        [1, "pregunta", "¿repartir el balón ayuda a ganar?"]
      ];
      var x = d3.scaleLinear().domain([0, Math.log10(T.bronze_rows)]).range([0, 400]);
      var bars = [];
      rows.forEach(function (r, i) {
        var y = i * 110 + 50, last = i === rows.length - 1;
        text(g, 380, y + 20, fmt(r[0]), { font: SERIF, size: 66, weight: 500, anchor: "end", fill: last ? C.leather : C.ink });
        g.append("line").attr("x1", 0).attr("x2", s.w).attr("y1", y + 48).attr("y2", y + 48).attr("stroke", C.rule);
        var bw = Math.max(6, x(Math.log10(r[0])));
        bars.push(g.append("rect").attr("x", 420).attr("y", y - 18).attr("height", 34).attr("width", bw).attr("data-w", bw).attr("fill", last ? C.leather : C.ink));
        text(g, 860, y - 2, r[1], { size: 30, weight: 600, fill: C.ink });
        text(g, 860, y + 30, r[2], { size: 23, fill: C.muted });
      });
      funnel = bars;
    },
    enter: function () {
      if (!ANIM) return;
      funnel.forEach(function (b, i) { G.fromTo(b.node(), { attr: { width: 0 } }, { attr: { width: +b.attr("data-w") }, duration: 1, delay: 0.4 + i * 0.15, ease: "power3.out", overwrite: true }); });
    }
  });

  /* ============================== 05 · El proceso ============================== */
  var proc = null;
  def("s-process", {
    render: function () {
      var s = svgIn("process"), g = s.svg.append("g");
      var stages = [
        { n: "00", t: "Descargar", b: "Archivos públicos jugada por jugada de 29 temporadas.", o: "2.7 GB", time: null },
        { n: "01", t: "Leer y guardar", b: "Convertir los CSV a un formato por columnas, rápido de consultar.", o: "16.7 M filas", time: 57 },
        { n: "02", t: "Limpiar y verificar", b: "Quitar duplicados, validar al asistente y reconstruir el marcador.", o: "707 duplicados fuera", time: 53 },
        { n: "03", t: "Armar redes y medir", b: "Una red por equipo y partido; nueve medidas por cada red.", o: "68,626 redes", time: 108 }
      ];
      var cw = 380, gap = (s.w - 4 * cw) / 3, shades = ["#B3AA97", "#7D776C", C.ink];
      var cols = [];
      stages.forEach(function (st, i) {
        var x0 = i * (cw + gap), cg = g.append("g").attr("class", "col");
        cg.append("line").attr("x1", x0).attr("x2", x0 + cw).attr("y1", 0).attr("y2", 0).attr("stroke", st.time ? C.ink : C.muted).attr("stroke-width", 3);
        mono(cg, x0, 44, st.n, { fill: C.leather, weight: 600 });
        text(cg, x0, 98, st.t, { font: SERIF, size: 40, weight: 500, fill: C.ink });
        wrap(text(cg, x0, 146, st.b, { size: 25, fill: C.ink2 }), cw - 10, 34);
        text(cg, x0, 278, st.o, { font: SERIF, size: 40, weight: 500, fill: st.time ? C.leather : C.muted });
        if (i < 3) {
          var ax = x0 + cw + 10, bx = x0 + cw + gap - 10;
          cg.append("line").attr("x1", ax).attr("x2", bx - 12).attr("y1", 98 - 12).attr("y2", 98 - 12).attr("stroke", C.muted).attr("stroke-width", 2.5);
          cg.append("polygon").attr("points", headPoints({ x: bx, y: 86 }, { x: bx - 14, y: 86 }, 7)).attr("fill", C.muted);
        }
        cols.push(cg.node());
      });
      // cronómetro
      var ty = 380, total = 57 + 53 + 108, x = d3.scaleLinear().domain([0, total]).range([0, s.w]);
      mono(g, 0, ty - 22, "Cronómetro del proceso completo", { upper: true, ls: ".06em" });
      text(g, s.w, ty - 18, "3 min 38 s", { font: SERIF, size: 40, weight: 500, anchor: "end", fill: C.ink });
      var acc = 0, segs = [];
      [57, 53, 108].forEach(function (v, i) {
        var r = g.append("rect").attr("x", x(acc)).attr("y", ty).attr("height", 54).attr("width", x(v) - 3).attr("data-w", x(v) - 3).attr("fill", shades[i]);
        text(g, x(acc) + 16, ty + 37, stages[i + 1].n + " · " + v + " s", { font: MONO, size: 22, weight: 600, fill: i === 0 ? C.ink : C.paper });
        segs.push(r.node()); acc += v;
      });
      [0, 60, 120, 180].forEach(function (t) {
        g.append("line").attr("x1", x(t)).attr("x2", x(t)).attr("y1", ty + 60).attr("y2", ty + 70).attr("stroke", C.muted);
        mono(g, x(t), ty + 96, t + " s", { anchor: t === 0 ? "start" : "middle" });
      });
      proc = { cols: cols, segs: segs };
    },
    enter: function () {
      if (!ANIM) return;
      G.fromTo(proc.cols, { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.6, stagger: 0.15, delay: 0.4, ease: "power2.out", overwrite: true });
      var d = 1.1;
      proc.segs.forEach(function (r, i) {
        var w = +r.getAttribute("data-w"), dur = [57, 53, 108][i] / 90;
        G.fromTo(r, { attr: { width: 0 } }, { attr: { width: w }, duration: dur, delay: d, ease: "none", overwrite: true });
        d += dur;
      });
    }
  });

  /* ============================== 06 · Confianza ============================== */
  var trust = null;
  def("s-trust", {
    render: function () {
      var s = svgIn("match-grid"), g = s.svg.append("g");
      var x0 = 140, cell = 24, gap = 4, years = d3.range(1996, 2025);
      var byKey = {}; D.quality.forEach(function (q) { byKey[q.type + q.season] = q; });
      var cells = [];
      [["regular", "Regular", 40], ["playoffs", "Playoffs", 74]].forEach(function (row) {
        mono(g, 0, row[2] + 19, row[1], {});
        years.forEach(function (y, i) {
          var q = byKey[row[0] + y];
          cells.push(g.append("rect").attr("x", x0 + i * (cell + gap)).attr("y", row[2]).attr("width", cell).attr("height", cell)
            .attr("fill", q && q.match === 1 ? C.slate : C.leather).node());
        });
      });
      years.forEach(function (y, i) {
        var dups = (byKey["regular" + y] || {}).dups + (byKey["playoffs" + y] || {}).dups;
        var cx = x0 + i * (cell + gap) + cell / 2;
        if (dups > 0) g.append("polygon").attr("points", headPoints({ x: cx, y: 32 }, { x: cx, y: 20 }, 7)).attr("fill", C.leather);
        if ([1996, 2004, 2012, 2020].indexOf(y) >= 0 || y === 2024) mono(g, cx, 128, season(y), { anchor: "middle", size: 20 });
      });
      var ly = 186;
      g.append("rect").attr("x", 0).attr("y", ly - 18).attr("width", 22).attr("height", 22).attr("fill", C.slate);
      text(g, 34, ly, "marcador reconstruido = oficial en el 100% de los partidos", { size: 23 });
      g.append("polygon").attr("points", headPoints({ x: 11, y: ly + 44 }, { x: 11, y: ly + 30 }, 9)).attr("fill", C.leather);
      text(g, 34, ly + 44, "temporada con duplicados eliminados (707 en total, desde 2014-15)", { size: 23 });

      var r = svgIn("reliability"), rg = r.svg.append("g");
      var names = { top1_creator_share: "Peso del creador principal", edge_entropy_norm: "Reparto entre parejas", gini_out_strength: "Desigualdad de la creación",
        density: "Conexiones entre jugadores", gini_in_strength: "Desigualdad de la anotación", top1_finisher_share: "Peso del anotador principal",
        max_pagerank: "Centralidad máxima", reciprocity: "Pases de ida y vuelta" };
      var xr = d3.scaleLinear().domain([0.5, 1]).range([350, 540]);
      rg.append("line").attr("x1", xr(0.8)).attr("x2", xr(0.8)).attr("y1", 10).attr("y2", 8 * 52 + 4).attr("stroke", C.muted).attr("stroke-dasharray", "4 5");
      var dots = [];
      D.reliability.forEach(function (d, i) {
        var y = 34 + i * 52;
        text(rg, 0, y + 8, names[d.metric] || d.metric, { size: 24, fill: C.ink });
        rg.append("line").attr("x1", xr(0.5)).attr("x2", xr(1)).attr("y1", y).attr("y2", y).attr("stroke", C.rule);
        dots.push(rg.append("circle").attr("cx", xr(d.rel)).attr("cy", y).attr("r", 10).attr("fill", d.rel >= 0.8 ? C.ink : C.leather).attr("data-x", xr(d.rel)).node());
        mono(rg, 620, y + 8, d.rel.toFixed(2), { anchor: "end", fill: C.ink, weight: 600 });
      });
      [0.5, 0.8, 1].forEach(function (t) { mono(rg, xr(t), 8 * 52 + 34, t === 1 ? "1" : String(t), { anchor: "middle", size: 20 }); });
      trust = { cells: cells, dots: dots, x0: xr(0.5) };
    },
    enter: function () {
      if (!ANIM) return;
      G.fromTo(trust.cells, { opacity: 0, scale: 0, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: 0.35, stagger: 0.012, delay: 0.5, ease: "back.out(2)", overwrite: true });
      trust.dots.forEach(function (c, i) { G.fromTo(c, { attr: { cx: trust.x0 } }, { attr: { cx: +c.getAttribute("data-x") }, duration: 0.9, delay: 0.6 + i * 0.07, ease: "power3.out", overwrite: true }); });
    }
  });

  /* ============================== 07 · Tendencia ============================== */
  var trend = null;
  def("s-trend", {
    render: function () {
      var s = svgIn("trend"), g = s.svg.append("g"), T = D.trend;
      var x = d3.scaleLinear().domain([1996, 2024]).range([90, 1540]);
      function roll(key) { return T.map(function (d, i) { if (i === 0 || i === T.length - 1) return null; return { season: d.season, v: (T[i - 1][key] + d[key] + T[i + 1][key]) / 3 }; }).filter(Boolean); }
      function panel(y0, h, key, dom, ticks, col, title) {
        var y = d3.scaleLinear().domain(dom).range([y0 + h, y0]);
        mono(g, 0, y0 - 36, title, { upper: true, ls: ".05em", fill: C.ink2, weight: 500 });
        ticks.forEach(function (t) {
          g.append("line").attr("x1", 90).attr("x2", 1560).attr("y1", y(t)).attr("y2", y(t)).attr("stroke", C.rule);
          mono(g, 70, y(t) + 7, pct(t), { anchor: "end" });
        });
        var dots = g.append("g").selectAll("circle").data(T).enter().append("circle")
          .attr("cx", function (d) { return x(d.season); }).attr("cy", function (d) { return y(d[key]); })
          .attr("r", 6).attr("fill", col).attr("opacity", 0.38).attr("data-op", 0.38);
        var line = g.append("path").datum(roll(key)).attr("fill", "none").attr("stroke", col).attr("stroke-width", 6).attr("stroke-linecap", "round").attr("stroke-linejoin", "round")
          .attr("d", d3.line().curve(d3.curveMonotoneX).x(function (d) { return x(d.season); }).y(function (d) { return y(d.v); }));
        return { y: y, dots: dots, line: line };
      }
      var A = panel(40, 300, "creator", [0.16, 0.31], [0.2, 0.25, 0.3], C.leather, "A · Parte de las asistencias del equipo que da su mejor pasador");
      var B = panel(450, 140, "assisted", [0.545, 0.645], [0.55, 0.6], C.slate, "B · Canastas que fueron asistidas");
      var f = T[0], l = T[T.length - 1];
      var ann = g.append("g");
      text(ann, x(f.season) + 14, A.y(f.creator) - 18, pct(f.creator, 1), { font: SERIF, size: 46, weight: 500, fill: C.leather });
      text(ann, 1576, A.y(l.creator) + 14, pct(l.creator, 1), { font: SERIF, size: 46, weight: 500, fill: C.leather });
      var mn = T.reduce(function (a, b) { return b.assisted < a.assisted ? b : a; }), mx = T.reduce(function (a, b) { return b.assisted > a.assisted ? b : a; });
      ann.append("line").attr("x1", x(mn.season)).attr("x2", x(mn.season)).attr("y1", B.y(mn.assisted) + 10).attr("y2", B.y(mn.assisted) + 36).attr("stroke", C.slate);
      text(ann, x(mn.season), B.y(mn.assisted) + 62, pct(mn.assisted) + " · mínimo, " + season(mn.season), { size: 24, weight: 600, fill: C.slate, anchor: "middle" });
      text(ann, 1576, B.y(mx.assisted) + 10, pct(mx.assisted), { font: SERIF, size: 40, weight: 500, fill: C.slate });
      text(ann, 1576, B.y(mx.assisted) + 40, "máximo", { size: 22, fill: C.slate });
      [1996, 2004, 2012, 2020, 2024].forEach(function (yv) { mono(g, x(yv), 690, season(yv), { anchor: "middle" }); });
      trend = { A: A, B: B, ann: ann };
    },
    enter: function () {
      drawIn(trend.A.line, { delay: 0.5, dur: 1.8 });
      drawIn(trend.B.line, { delay: 1.0, dur: 1.6 });
      fadeIn(trend.A.dots, { delay: 0.4, stagger: 0.02 });
      fadeIn(trend.B.dots, { delay: 0.9, stagger: 0.02 });
      fadeIn(trend.ann.selectAll("*"), { delay: 2.2, stagger: 0.08 });
    }
  });

  /* ============================== 08 · Heliocéntricos ============================== */
  var helio = null;
  def("s-helio", {
    render: function () {
      var s = svgIn("helio"), g = s.svg.append("g");
      var team = { NOH: "Hornets", OKC: "Thunder", PHX: "Suns", CLE: "Cavaliers" };
      var x = d3.scaleLinear().domain([0, 0.6]).range([600, 1400]);
      mono(g, 0, 0, "Creador · equipo", { upper: true, ls: ".05em" });
      mono(g, 1680, 0, "Victorias", { upper: true, ls: ".05em", anchor: "end" });
      [0, 0.2, 0.4, 0.6].forEach(function (t) { mono(g, x(t), 0, pct(t), { anchor: "middle" }); });
      var typ = d3.mean(D.trend, function (d) { return d.creator; });
      var top = 40, step = 52, n = D.helio.length;
      g.append("line").attr("x1", x(typ)).attr("x2", x(typ)).attr("y1", top - 8).attr("y2", top + n * step + 8).attr("stroke", C.slate).attr("stroke-width", 2).attr("stroke-dasharray", "6 6");
      text(g, x(typ), top + n * step + 32, "equipo típico ≈ " + pct(typ), { size: 22, fill: C.slate, weight: 600, anchor: "middle" });
      var stems = [], dots = [];
      D.helio.forEach(function (d, i) {
        var y = top + i * step + 18, bad = d.win < 0.5;
        g.append("line").attr("x1", 0).attr("x2", 1680).attr("y1", y + 22).attr("y2", y + 22).attr("stroke", C.rule).attr("opacity", 0.6);
        var t = text(g, 0, y + 9, "", { size: 27, fill: C.ink });
        t.append("tspan").text(d.player).style("font-weight", 600);
        t.append("tspan").text("  " + team[d.team] + " " + season(d.season)).style("fill", C.muted);
        stems.push(g.append("line").attr("x1", x(0)).attr("x2", x(d.share)).attr("y1", y).attr("y2", y).attr("stroke", C.ink).attr("stroke-width", 2).attr("data-x", x(d.share)).node());
        dots.push(g.append("circle").attr("cx", x(d.share)).attr("cy", y).attr("r", 11).attr("fill", C.leather).attr("data-x", x(d.share)).node());
        mono(g, x(d.share) + 22, y + 8, pct(d.share, 1), { fill: C.ink, weight: 600 });
        text(g, 1680, y + 11, pct(d.win), { font: SERIF, size: 34, weight: 500, anchor: "end", fill: bad ? C.leather : C.ink });
        if (bad) mono(g, 1600, y + 8, "menos de la mitad", { anchor: "end", fill: C.leather, size: 20 });
      });
      helio = { stems: stems, dots: dots, x0: x(0) };
    },
    enter: function () {
      if (!ANIM) return;
      helio.stems.forEach(function (l, i) { G.fromTo(l, { attr: { x2: helio.x0 } }, { attr: { x2: +l.getAttribute("data-x") }, duration: 0.9, delay: 0.6 + i * 0.06, ease: "power3.out", overwrite: true }); });
      helio.dots.forEach(function (c, i) { G.fromTo(c, { attr: { cx: helio.x0 } }, { attr: { cx: +c.getAttribute("data-x") }, duration: 0.9, delay: 0.6 + i * 0.06, ease: "power3.out", overwrite: true }); });
    }
  });

  /* ============================== 09 · Caso ============================== */
  var cnets = [], caseCI = null;
  def("s-case", {
    render: function () {
      [["net-gsw", "GSW", 203110], ["net-cle", "CLE", 2544]].forEach(function (c) {
        var s = svgIn(c[0]);
        var net = layoutNet(c[1], s.w, s.h, 140, 50);
        cnets.push(drawNet(s.svg.append("g"), net, { hl: c[2], rate: 0.01 }));
      });
      var s = svgIn("case-ci"), g = s.svg.append("g"), K = D.case;
      var x = d3.scaleLinear().domain([-0.2, 0.1]).range([760, 1640]);
      mono(g, 0, 10, "Diferencia Warriors − Cavaliers (puntos porcentuales)", { upper: true, ls: ".05em", fill: C.ink2, weight: 500 });
      g.append("line").attr("x1", x(0)).attr("x2", x(0)).attr("y1", 26).attr("y2", 150).attr("stroke", C.ink).attr("stroke-width", 2);
      var rows = [["top1_creator_share", "Peso del creador principal", C.slate], ["top1_finisher_share", "Peso del anotador principal", C.leather]];
      var marks = [];
      rows.forEach(function (r, i) {
        var d = K[r[0]], y = 64 + i * 58;
        var t = text(g, 0, y + 9, "", { size: 26, fill: C.ink });
        t.append("tspan").text(r[1]).style("font-weight", 600);
        t.append("tspan").text("   GSW " + pct(d.GSW, 1) + " · CLE " + pct(d.CLE, 1)).style("fill", C.muted).style("font-size", "23px");
        g.append("line").attr("x1", x(-0.2)).attr("x2", x(0.1)).attr("y1", y).attr("y2", y).attr("stroke", C.rule);
        var m = g.append("g");
        m.append("line").attr("x1", x(d.lo)).attr("x2", x(d.hi)).attr("y1", y).attr("y2", y).attr("stroke", r[2]).attr("stroke-width", 6).attr("stroke-linecap", "round");
        m.append("circle").attr("cx", x(d.diff)).attr("cy", y).attr("r", 11).attr("fill", r[2]);
        text(m, x(d.diff), y - 20, (d.diff > 0 ? "+" : "−") + Math.abs(d.diff * 100).toFixed(1) + " pp", { font: MONO, size: 22, weight: 600, anchor: "middle", fill: r[2] });
        marks.push(m.node());
      });
      [-0.2, -0.1, 0, 0.1].forEach(function (t) { mono(g, x(t), 176, (t > 0 ? "+" : t < 0 ? "−" : "") + Math.abs(t * 100) + " pp", { anchor: "middle", size: 20 }); });
      caseCI = marks;
    },
    enter: function () {
      netEnter(cnets[0], 0.4); netEnter(cnets[1], 0.7);
      if (ANIM) G.fromTo(caseCI, { opacity: 0, scaleX: 0.2, transformOrigin: "50% 50%" }, { opacity: 1, scaleX: 1, duration: 0.8, stagger: 0.2, delay: 1.4, ease: "power2.out", overwrite: true });
    },
    leave: function () { cnets.forEach(function (c) { c.stop(); }); }
  });

  /* ============================== 10 · Entre equipos ============================== */
  var dec = null;
  def("s-between", {
    render: function () {
      var s = svgIn("deciles"), g = s.svg.append("g"), Dd = D.deciles;
      var y = d3.scaleLinear().domain([0, 0.6]).range([560, 60]);
      var bw = (1080 - 80) / Dd.length;
      mono(g, 0, 26, "% de victorias del grupo", { upper: true, ls: ".05em", fill: C.ink2, weight: 500 });
      [0, 0.2, 0.4].forEach(function (t) {
        g.append("line").attr("x1", 70).attr("x2", 1160).attr("y1", y(t)).attr("y2", y(t)).attr("stroke", C.rule);
        mono(g, 56, y(t) + 7, pct(t), { anchor: "end" });
      });
      var col = d3.interpolateLab(C.slate, C.leather), bars = [];
      Dd.forEach(function (d, i) {
        var x0 = 90 + i * bw;
        bars.push(g.append("rect").attr("x", x0).attr("width", bw - 22).attr("y", y(d.win)).attr("height", y(0) - y(d.win)).attr("fill", col(i / (Dd.length - 1)))
          .attr("data-y", y(d.win)).attr("data-h", y(0) - y(d.win)).node());
        mono(g, x0 + (bw - 22) / 2, y(d.win) - 14, pct(d.win), { anchor: "middle", fill: C.ink, weight: 600 });
        mono(g, x0 + (bw - 22) / 2, 596, pct(d.share), { anchor: "middle" });
      });
      g.append("line").attr("x1", 70).attr("x2", 1160).attr("y1", y(0.5)).attr("y2", y(0.5)).attr("stroke", C.ink).attr("stroke-dasharray", "6 6");
      mono(g, 56, y(0.5) + 7, "50%", { anchor: "end", fill: C.ink, weight: 600 });
      text(g, 90, 646, "← más repartidos", { size: 24, weight: 600, fill: C.slate });
      text(g, 615, 646, "creador principal: parte de las asistencias", { size: 22, fill: C.muted, anchor: "middle" });
      text(g, 1160, 646, "más concentrados →", { size: 24, weight: 600, fill: C.leather, anchor: "end" });
      dec = { bars: bars, y0: y(0) };
    },
    enter: function () {
      if (!ANIM) return;
      dec.bars.forEach(function (b, i) {
        G.fromTo(b, { attr: { y: dec.y0, height: 0 } }, { attr: { y: +b.getAttribute("data-y"), height: +b.getAttribute("data-h") }, duration: 0.8, delay: 0.5 + i * 0.07, ease: "power3.out", overwrite: true });
      });
    }
  });

  /* ============================== 11 · Dentro del equipo (forest plot) ============================== */
  var forest = null;
  def("s-within", {
    render: function () {
      var s = svgIn("forest"), g = s.svg.append("g");
      var names = { assisted_fg_share: "Más canastas asistidas", density: "Más conexiones entre jugadores", reciprocity: "Más pases de ida y vuelta",
        gini_out_strength: "Creación más desigual", top1_creator_share: "Más peso del creador principal", max_pagerank: "Un jugador como centro de la red",
        gini_in_strength: "Anotación más desigual", top1_finisher_share: "Más peso del anotador principal", edge_entropy_norm: "Asistencias repartidas por igual" };
      var rows = D.p2.slice().sort(function (a, b) { return b.beta - a.beta; });
      var x = d3.scaleLinear().domain([-0.02, 0.05]).range([480, 1060]);
      mono(g, 0, 22, "Cambio en la probabilidad de ganar", { upper: true, ls: ".05em", fill: C.ink2, weight: 500 });
      var top = 70, step = 64, marks = [];
      g.append("rect").attr("x", -16).attr("y", top - 30).attr("width", 1212).attr("height", 60).attr("fill", C.paper2);
      d3.range(-2, 6).forEach(function (t) {
        g.append("line").attr("x1", x(t / 100)).attr("x2", x(t / 100)).attr("y1", top - 30).attr("y2", top + rows.length * step - 30)
          .attr("stroke", t === 0 ? C.ink : C.rule).attr("stroke-width", t === 0 ? 2 : 1);
        mono(g, x(t / 100), top + rows.length * step + 4, (t > 0 ? "+" : t < 0 ? "−" : "") + Math.abs(t), { anchor: "middle", size: 20 });
      });
      mono(g, 1060, top + rows.length * step + 34, "puntos porcentuales", { anchor: "end", size: 20 });
      rows.forEach(function (d, i) {
        var y = top + i * step, sig = d.lo > 0 || d.hi < 0;
        var col = !sig ? C.muted : d.beta > 0 ? C.leather : C.slate;
        text(g, 0, y + 9, names[d.metric] || d.metric, { size: 27, fill: C.ink, weight: i === 0 ? 600 : 400 });
        var m = g.append("g");
        m.append("line").attr("x1", x(d.lo)).attr("x2", x(d.hi)).attr("y1", y).attr("y2", y).attr("stroke", col).attr("stroke-width", 5).attr("stroke-linecap", "round");
        m.append("circle").attr("cx", x(d.beta)).attr("cy", y).attr("r", i === 0 ? 13 : 10).attr("fill", col);
        marks.push(m.node());
        var v = d.beta * 100;
        text(g, 1180, y + 10, sig ? (v > 0 ? "+" : "−") + Math.abs(v).toFixed(1) : "≈ 0", { font: SERIF, size: 34, weight: 500, anchor: "end", fill: col });
      });
      forest = marks;
    },
    enter: function () {
      if (ANIM) G.fromTo(forest, { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.6, stagger: 0.09, delay: 0.5, ease: "power2.out", overwrite: true });
    }
  });

  /* ============================== 12 · La cifra clave ============================== */
  var keyCI = null;
  def("s-key", {
    render: function () {
      var s = svgIn("key-ci"), g = s.svg.append("g");
      var d = D.p2.find(function (r) { return r.metric === "assisted_fg_share"; });
      var x = d3.scaleLinear().domain([0, 0.05]).range([10, 720]);
      g.append("line").attr("x1", x(0)).attr("x2", x(0.05)).attr("y1", 70).attr("y2", 70).attr("stroke", C.nightRule).attr("stroke-width", 2);
      [0, 0.01, 0.02, 0.03, 0.04, 0.05].forEach(function (t) {
        g.append("line").attr("x1", x(t)).attr("x2", x(t)).attr("y1", 62).attr("y2", 78).attr("stroke", C.nightRule).attr("stroke-width", 2);
        mono(g, x(t), 112, (t * 100) + "", { anchor: "middle", fill: C.nightMuted, size: 22 });
      });
      var band = g.append("rect").attr("x", x(d.lo)).attr("width", x(d.hi) - x(d.lo)).attr("y", 58).attr("height", 24).attr("fill", C.leatherL).attr("opacity", 0.45);
      var dot = g.append("circle").attr("cx", x(d.beta)).attr("cy", 70).attr("r", 15).attr("fill", C.leatherL);
      mono(g, x(d.lo), 30, (d.lo * 100).toFixed(1), { anchor: "middle", fill: C.nightInk, weight: 600 });
      mono(g, x(d.hi), 30, (d.hi * 100).toFixed(1), { anchor: "middle", fill: C.nightInk, weight: 600 });
      mono(g, x(0), 30, "Intervalo del 95%", { fill: C.nightMuted, upper: true, ls: ".05em" });
      mono(g, x(0.05), 142, "pp", { anchor: "end", fill: C.nightMuted, size: 20 });
      keyCI = { band: band.node(), dot: dot.node() };
    },
    enter: function () {
      if (!ANIM) return;
      G.fromTo(keyCI.band, { scaleX: 0, transformOrigin: "50% 50%" }, { scaleX: 1, duration: 0.9, delay: 1.0, ease: "power2.out", overwrite: true });
      G.fromTo(keyCI.dot, { scale: 0, transformOrigin: "50% 50%" }, { scale: 1, duration: 0.6, delay: 1.5, ease: "back.out(2)", overwrite: true });
    }
  });

  /* ============================== 13 · Playoffs (gráfico de pendientes) ============================== */
  var slope = null;
  def("s-playoffs", {
    render: function () {
      var s = svgIn("slope"), g = s.svg.append("g"), P = D.playoffs;
      var maxV = d3.max(P, function (p) { return Math.max(p[0], p[1]); });
      var y = d3.scaleLinear().domain([0, Math.ceil(maxV * 10) / 10]).range([640, 70]);
      var xa = 200, xb = 880;
      text(g, xa, 30, "Temporada regular", { size: 26, weight: 600, anchor: "middle", fill: C.ink });
      text(g, xb, 30, "Playoffs", { size: 26, weight: 600, anchor: "middle", fill: C.ink });
      y.ticks(6).forEach(function (t) {
        g.append("line").attr("x1", xa).attr("x2", xb).attr("y1", y(t)).attr("y2", y(t)).attr("stroke", C.rule).attr("opacity", 0.6);
        mono(g, xa - 24, y(t) + 7, pct(t), { anchor: "end" });
      });
      [xa, xb].forEach(function (xx) { g.append("line").attr("x1", xx).attr("x2", xx).attr("y1", 56).attr("y2", 650).attr("stroke", C.ink).attr("stroke-width", 2); });
      var lines = g.append("g").selectAll("line").data(P).enter().append("line")
        .attr("x1", xa).attr("y1", function (p) { return y(p[0]); }).attr("x2", xb).attr("y2", function (p) { return y(p[1]); })
        .attr("stroke", function (p) { return p[1] > p[0] ? C.leather : C.slate; }).attr("stroke-width", 1.6).attr("opacity", 0.2);
      var m0 = d3.mean(P, function (p) { return p[0]; }), m1 = d3.mean(P, function (p) { return p[1]; });
      var mean = g.append("g");
      mean.append("line").attr("x1", xa).attr("x2", xb).attr("y1", y(m0)).attr("y2", y(m1)).attr("stroke", C.ink).attr("stroke-width", 7).attr("stroke-linecap", "round");
      mean.append("circle").attr("cx", xa).attr("cy", y(m0)).attr("r", 12).attr("fill", C.ink);
      mean.append("circle").attr("cx", xb).attr("cy", y(m1)).attr("r", 12).attr("fill", C.ink);
      text(mean, xb + 30, y(m1) + 14, pct(m1, 1), { font: SERIF, size: 48, weight: 500, fill: C.ink });
      text(mean, xb + 30, y(m1) + 46, "promedio", { size: 22, fill: C.muted });
      text(mean, xa - 100, y(m0) + 16, pct(m0, 1), { font: SERIF, size: 44, weight: 500, fill: C.ink, anchor: "end" });
      var ly = 694;
      g.append("line").attr("x1", xa).attr("x2", xa + 40).attr("y1", ly - 8).attr("y2", ly - 8).attr("stroke", C.leather).attr("stroke-width", 4);
      text(g, xa + 52, ly, "concentra más en playoffs", { size: 23 });
      g.append("line").attr("x1", xa + 400).attr("x2", xa + 440).attr("y1", ly - 8).attr("y2", ly - 8).attr("stroke", C.slate).attr("stroke-width", 4);
      text(g, xa + 452, ly, "concentra menos", { size: 23 });
      slope = { lines: lines, mean: mean.node(), xa: xa, y: y };
    },
    enter: function () {
      if (!ANIM) return;
      slope.lines.each(function (p, i) {
        G.fromTo(this, { attr: { x2: slope.xa, y2: slope.y(p[0]) } }, { attr: { x2: 880, y2: slope.y(p[1]) }, duration: 0.9, delay: 0.5 + (i % 60) * 0.012, ease: "power2.out", overwrite: true });
      });
      G.fromTo(slope.mean, { opacity: 0 }, { opacity: 1, duration: 0.6, delay: 1.7, overwrite: true });
    }
  });

  /* ============================== 14 · Duplas (línea de tiempo) ============================== */
  var duos = null;
  def("s-duos", {
    render: function () {
      var s = svgIn("duos"), g = s.svg.append("g");
      var x = d3.scaleLinear().domain([1996, 2025]).range([600, 1420]);
      var warriors = { "Stephen Curry": 1, "Draymond Green": 1 };
      mono(g, 0, 0, "Pasador → anotador", { upper: true, ls: ".05em" });
      mono(g, 1680, 0, "Asistencias", { upper: true, ls: ".05em", anchor: "end" });
      [1996, 2005, 2015, 2025].forEach(function (yv) {
        mono(g, x(yv), 0, String(yv), { anchor: "middle" });
        g.append("line").attr("x1", x(yv)).attr("x2", x(yv)).attr("y1", 16).attr("y2", 552).attr("stroke", C.rule).attr("opacity", 0.7);
      });
      var top = 50, step = 51, bars = [];
      D.duos.forEach(function (d, i) {
        var y = top + i * step + 14, gsw = warriors[d.from] && (d.to === "Klay Thompson" || d.to === "Stephen Curry");
        var col = gsw ? C.slate : C.leather;
        var t = text(g, 0, y + 9, "", { size: 26, fill: C.ink });
        t.append("tspan").text(d.from).style("font-weight", 600);
        t.append("tspan").text(" → " + d.to);
        var bw = x(d.last + 1) - x(d.first);
        bars.push(g.append("rect").attr("x", x(d.first)).attr("y", y - 11).attr("height", 22).attr("width", bw).attr("data-w", bw).attr("fill", col).node());
        if (i === 0) text(g, x(d.last + 1) + 16, y + 8, "← juntos desde 1985: antes de 1996 no hay datos", { size: 22, fill: C.muted, italic: true });
        text(g, 1560, y + 11, fmt(d.ast), { font: SERIF, size: 34, weight: 500, anchor: "end", fill: C.ink });
        mono(g, 1680, y + 8, d.seasons + " temp.", { anchor: "end", size: 20 });
      });
      duos = bars;
    },
    enter: function () {
      if (!ANIM) return;
      duos.forEach(function (b, i) { G.fromTo(b, { attr: { width: 0 } }, { attr: { width: +b.getAttribute("data-w") }, duration: 0.9, delay: 0.5 + i * 0.07, ease: "power3.out", overwrite: true }); });
    }
  });

  /* Diapositivas sin gráfico: solo revelado tipográfico */
  ["s-limits", "s-close"].forEach(function (id) { def(id, {}); });
})();
