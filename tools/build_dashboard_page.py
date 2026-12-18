"""Write one self-contained HTML dashboard from a dashboard spec.

A dashboard is a short answer (one sentence and a few number tiles) on top of
interactive crc-viz charts and, for sites and companies, the hazard map. The
page, its script and the data are all inline, so it opens by double-click, can
be emailed or hosted anywhere. Skills describe their dashboard as a plain JSON
spec (see ``tools/dashboard_specs.py``); this module turns any spec into a page.

Spec fields (all JSON, no functions):

    links              optional [{label, url}] shown after the subtitle
    title, subtitle    heading and one line under it (place, brand, ...)
    source             badge text, e.g. "CRC Open · SSP5-8.5"
    sample             optional note shown as a badge when the data is a demo
    answer             the answer text; ``intro`` {headline, bullets} is how the page shows it
    (the headline sentence, then up to three short bullets)
    tiles              [{label, value, note?, colour?, depends?, variants?}]; colour edges the card;
                       a tile with
                       ``depends`` (a control id) shows ``variants[<option>]``
    controls           [{id, label, colour?, panel?, options: [{value, label, colour?}], default}];
                       the colour of an option (else of its control) is the button's "on" colour.
                       ``panel`` is a panel id: the switch then sits in that panel's header
    panels             [{id, title, caption, area, depends, variants}]; area is
                       "wide" (full row), "twothirds", "third" or unset (half a row); ``variants`` maps the selected
                       option values (joined with "|") to {kind, props}, with
                       kind one of curve, bar, donut, histogram, ridgeline, table
                       (a plain table: props {columns, rows, row?, col?}; ``table: true`` on the panel)
    map                optional {geojson, layers, depends, states}; adds the map panel.
                       ``states`` maps the selected control values (joined with "|") to
                       {visKey, title}, the field the map colours by and its legend title
    caveats            [str] shown in a collapsed "How sure are we" box
    footer             attribution line

Charts-only dashboards inline ``crc-viz-charts.js`` (about 0.5 MB); dashboards
with a map inline the full ``crc-viz.js``. Rebuild both with ``npm run build``
in ``tools/crc-viz-bundle``.
"""

from __future__ import annotations

import base64
import functools
import hashlib
import json
import os
import re
import tempfile
import zlib
from pathlib import Path
from typing import Any

from tools.dashboard_colours import css_vars
from tools.map_layers import deflate_text, pack_geojson

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "crc-viz"

CSS = """
/*ROOT*/
* { box-sizing: border-box; }
html, body { margin:0; background:var(--bg); color:var(--ink);
  font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
.wrap { max-width:1280px; margin:0 auto; padding:0 16px 40px; }
header.top { padding:20px 0 12px; }
header.top h1 { margin:0; font-size:24px; line-height:1.2; }
header.top .sub { color:var(--muted); margin-top:2px; }
.sub a { color:var(--accent); text-decoration:none; }
.sub a .pin { display:inline-block; width:14px; height:14px; fill:currentColor; vertical-align:-2px; margin-right:2px; }
.sub a:hover { text-decoration:underline; }
.badges { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
.badge { font-size:12px; padding:2px 9px; border-radius:99px; background:var(--soft); color:var(--badge-ink); }
.badge.warn { background:var(--warn-bg); color:var(--warn-ink); }
.answer p.headline { margin:0; font-weight:600; }
.answer ul { margin:8px 0 0; padding-left:20px; list-style:disc; font-size:15px; font-weight:400; }
.answer li { margin:3px 0; }
.answer { margin:16px 0 12px; padding:14px 16px; background:var(--card); border:1px solid var(--line);
  border-left:4px solid var(--accent); border-radius:8px; font-size:16px; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:10px; margin-bottom:12px; }
.tile { position:relative; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:10px 14px; }
.tile:has(.icon) { padding-right:44px; } /* keep the label clear of the icon */
.tile .icon { position:absolute; top:10px; right:12px; width:22px; height:22px; opacity:.75; fill:currentColor; }
.tile .label { font-size:12px; color:var(--muted); }
.tile .value { font-size:26px; font-weight:650; line-height:1.15; margin-top:2px; }
.tile .note { font-size:12px; color:var(--muted); margin-top:2px; }
.controls { display:flex; flex-wrap:wrap; gap:14px; align-items:center; margin:4px 0 12px; }
.control { display:flex; align-items:center; gap:8px; font-size:13px; color:var(--muted); }
.seg { display:inline-flex; gap:4px; padding:3px; border:1px solid var(--line); border-radius:99px; background:var(--card); }
.seg button { --c:var(--accent); display:inline-flex; align-items:center; gap:7px; border:0; border-radius:99px; background:none; padding:5px 13px; font:inherit; font-size:13px; color:var(--ink); cursor:pointer; transition:background .15s, color .15s, box-shadow .15s; }
.seg button .dot { width:8px; height:8px; border-radius:50%; background:var(--c); transition:background .15s; }
.seg button:hover { background:color-mix(in srgb, var(--c) 12%, var(--card)); }
.seg button[aria-pressed="true"] { background:var(--c); color:var(--on-accent); font-weight:600; box-shadow:0 1px 3px color-mix(in srgb, var(--c) 45%, transparent); }
.seg button[aria-pressed="true"] .dot { background:var(--on-accent); }
.grid { display:grid; grid-template-columns:repeat(6, minmax(0, 1fr)); gap:12px; align-items:stretch; }
.grid > .card { grid-column:span 3; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px 14px 14px; scroll-margin-top:56px; }
.card h2 { margin:0; font-size:15px; }
.cardtop { display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; }
.card .caption { color:var(--muted); font-size:12.5px; margin:1px 0 8px; }
.card { display:flex; flex-direction:column; }
.card .body { position:relative; flex:1 1 auto; min-height:320px; }
.card.tall .body { min-height:430px; }
.grid > .card.wide { grid-column:1 / -1; }
.grid > .card.twothirds { grid-column:span 4; }
.grid > .card.third { grid-column:span 2; }
.card.third .body { padding:12px 15%; }
.card.tabular .body { min-height:0; }
.tablewrap { overflow-x:auto; }
.dtable { width:100%; border-collapse:collapse; font-size:14px; font-variant-numeric:tabular-nums; }
.dtable th, .dtable td { padding:7px 12px; text-align:right; border-bottom:1px solid var(--line); white-space:nowrap; }
.dtable th:first-child, .dtable td:first-child { text-align:left; }
.dtable thead th { font-size:12px; font-weight:600; color:var(--muted); }
.dtable tbody th { font-weight:500; }
.dtable tbody tr:last-child th, .dtable tbody tr:last-child td { border-bottom:0; }
.dtable tr.sel > * { background:color-mix(in srgb, var(--accent) 9%, var(--card)); font-weight:600; }
.dtable td.sel, .dtable th.sel { background:color-mix(in srgb, var(--accent) 9%, var(--card)); font-weight:600; }
.dtable .click { cursor:pointer; }
.dtable tbody .click:hover { background:color-mix(in srgb, var(--accent) 14%, var(--card)); }
.dtable .click:focus-visible { outline:2px solid var(--accent); outline-offset:-2px; }
.dtable tr.sel > td.sel { background:color-mix(in srgb, var(--accent) 18%, var(--card)); }
.card.map { padding:0; overflow:hidden; display:flex; flex-direction:column; height:560px; }
.card.map .head { padding:12px 14px 6px; }
.card.map .body { height:auto; flex:1; }
.card.map .body { position:relative; }
.card.map .holder { position:absolute; inset:0; }
.card.map .nomap { margin:auto; padding:0 24px; text-align:center; color:var(--muted); font-size:14px; }
.card.map .nomap.cover { position:absolute; inset:0; z-index:1000; display:flex; align-items:center; justify-content:center; background:var(--card); margin:0; }
details.how { margin-top:14px; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:10px 14px; scroll-margin-top:56px; }
details.how summary { cursor:pointer; font-weight:600; }
details.how ul { margin:8px 0 0; padding-left:18px; color:var(--muted); font-size:13.5px; }
footer.foot { margin-top:14px; color:var(--muted); font-size:12px; }
#problems { position:fixed; left:8px; right:8px; bottom:8px; max-height:35%; overflow:auto; margin:0; padding:8px;
  background:var(--problem-bg); border:1px solid var(--problem-line); color:var(--problem-ink); font:12px/1.4 monospace; white-space:pre-wrap; z-index:99; display:none; }
@media (max-width: 860px) {
  .grid { grid-template-columns:minmax(0, 1fr); }
  .grid > .card, .grid > .card.twothirds, .grid > .card.third { grid-column:1 / -1; }
  .card.map { height:420px; }
}
@media print { .card { break-inside:avoid; } }
"""

BOOT = """
(function () {
  var S = SPEC, state = {}, charts = window.CrcViz || {};
  var problems = document.getElementById("problems");
  function report(text) { problems.style.display = "block"; problems.textContent += text + "\\n"; }
  window.addEventListener("error", function (e) { report("error: " + e.message); });
  window.addEventListener("unhandledrejection", function (e) { report("rejected: " + (e.reason && e.reason.message || e.reason)); });
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function $(id) { return document.getElementById(id); }

  // header
  $("title").textContent = S.title; $("subtitle").textContent = S.subtitle || "";
  (S.links || []).forEach(function (l) { // e.g. "view on map" links under the place name
    var a = el("a", ""); a.innerHTML = '<svg class="pin" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7m0 9.5a2.5 2.5 0 0 1 0-5 2.5 2.5 0 0 1 0 5"/></svg>';
    a.appendChild(document.createTextNode(l.label)); a.href = l.url; a.target = "_blank"; a.rel = "noopener noreferrer";
    $("subtitle").appendChild(document.createTextNode(" · ")); $("subtitle").appendChild(a);
  });
  [[S.source, ""], [S.sample, "warn"]].forEach(function (b) { if (b[0]) $("badges").appendChild(el("span", "badge " + b[1], b[0])); });
  var intro = S.intro || { headline: S.answer, bullets: [] }; // a headline sentence, then short bullets
  $("answer").appendChild(el("p", "headline", intro.headline));
  if (intro.bullets.length) {
    var list = el("ul", ""); intro.bullets.forEach(function (b) { list.appendChild(el("li", "", b)); });
    $("answer").appendChild(list);
  }

  // controls
  S.controls.forEach(function (c) {
    state[c.id] = c.default;
    var box = el("div", "control"); if (!c.panel) box.appendChild(el("span", "", c.label));
    var seg = el("div", "seg"); seg.setAttribute("role", "group"); seg.setAttribute("aria-label", c.label);
    c.options.forEach(function (o) {
      var b = el("button", ""); b.type = "button"; b.dataset.value = o.value;
      var colour = o.colour || c.colour;
      if (colour) { b.style.setProperty("--c", colour); b.appendChild(el("span", "dot")); }
      b.appendChild(document.createTextNode(o.label));
      b.addEventListener("click", function () { state[c.id] = o.value; mapOverride = null; refresh(); });
      seg.appendChild(b);
    });
    box.appendChild(seg); c.node = seg; c.box = box;
    if (!c.panel) $("controls").appendChild(box); // a panel's own switch is placed in its header below
  });

  // tiles
  var tileNodes = S.tiles.map(function (t) {
    var n = el("div", "tile"); var l = el("div", "label"), v = el("div", "value"), note = el("div", "note");
    n.appendChild(l); n.appendChild(v); n.appendChild(note); $("tiles").appendChild(n);
    return { n: n, t: t, l: l, v: v, note: note };
  });

  // panels
  var grid = $("grid"), wrap = grid, mapBody = null, mapHolder = null;
  var panelNodes = S.panels.map(function (p) {
    var card = el("section", "card " + (["wide", "third", "twothirds"].indexOf(p.area) >= 0 ? p.area : "") + (p.tall ? " tall" : "") + (p.table ? " tabular" : "")); card.id = "p-" + p.id;
    var top = el("div", "cardtop"); top.appendChild(el("h2", "", p.title)); card.appendChild(top);
    card.appendChild(el("div", "caption", p.caption || ""));
    var body = el("div", "body"); card.appendChild(body); wrap.appendChild(card);
    return { p: p, body: body, top: top, caption: card.querySelector(".caption") };
  });
  S.controls.forEach(function (c) {
    if (c.panel) panelNodes.forEach(function (n) { if (n.p.id === c.panel) n.top.appendChild(c.box); });
  });
  var mapOverride = null; // a map field the switches cannot express (it stays until a switch is used)
  //<map>
  if (S.map) {
    var m = el("section", "card map wide"); m.id = "p-map";
    var head = el("div", "head"); head.appendChild(el("h2", "", S.map.title || "Map")); head.appendChild(el("div", "caption", S.map.caption || ""));
    mapBody = el("div", "body"); m.appendChild(head); m.appendChild(mapBody); grid.appendChild(m);
    // the map is drawn into its own holder, so the cover over it is not wiped by a redraw
    mapHolder = el("div", "holder"); mapBody.appendChild(mapHolder);
  }
  // The map follows the controls: each control state names the field the map colours by.
  // Picking another field in the map's own settings moves the page's switches (and so the cards and charts).
  function followMap(layerId, visKey) {
    var deps = S.map.depends || [], hit = null;
    var set = (S.map.follows || {})[visKey];
    if (set) { // a field with its own switch settings, e.g. the hurricane count follows the hurricane hazard
      Object.keys(set).forEach(function (id) { state[id] = set[id]; });
      mapOverride = visKey; refresh(); return;
    }
    Object.keys(S.map.states).forEach(function (k) { if (!hit && S.map.states[k].visKey === visKey) hit = k; });
    if (hit === null || !deps.length) return;
    var parts = hit.split("|");
    deps.forEach(function (id, i) { state[id] = parts[i]; });
    mapOverride = null; refresh();
  }
  var mapFailed = false, mapWait = 0;
  function noMap() {
    if (mapFailed) return;
    mapFailed = true;
    try { charts.unmountHazardMap(mapHolder); } catch (e) {}
    mapBody.textContent = "";
    mapBody.style.display = "flex";
    mapBody.appendChild(el("div", "nomap", "The map needs a web browser. Open this dashboard in Chrome, Safari or Firefox to see it."));
  }
  function drawMap() {
    var cur = S.map.states[(S.map.depends || []).map(function (k) { return state[k]; }).join("|")];
    var layers = JSON.parse(JSON.stringify(S.map.layers));
    if (mapOverride) layers.forEach(function (l) {
      if (!l.fieldInfo || !l.fieldInfo[mapOverride]) return;
      var label = l.visKey === mapOverride ? l.title : (l.fieldInfo[mapOverride].label || l.title);
      l.visKey = mapOverride; l.title = label;
    });
    else if (cur) layers.forEach(function (l) {
      if (!l.fieldInfo || !l.fieldInfo[cur.visKey]) return;
      l.visKey = cur.visKey; l.title = cur.title || l.title;
    });
    // chat sandboxes cannot draw the map: no WebGL, or a canvas that never appears
    if (mapFailed) return;
    var gl = null;
    try { var cv = document.createElement("canvas"); gl = cv.getContext("webgl2") || cv.getContext("webgl"); } catch (e) { gl = null; }
    if (!gl) { noMap(); return; }
    try {
      if (!charts.mountHazardMap) throw new Error("map code missing from the bundle");
      charts.mountHazardMap(mapHolder, { source: S.map.geojson, layers: layers, controlsPlacement: "overlay-top-right", onVisKey: followMap });
    } catch (e) { report("map: " + e.message); noMap(); return; }
    // the map and its Settings button stay behind a blank cover until the map has drawn
    var wait = ++mapWait, tries = 0, cover = el("div", "nomap cover");
    mapBody.querySelectorAll(".cover").forEach(function (n) { n.remove(); });
    mapBody.appendChild(cover);
    (function look() {
      if (wait !== mapWait || mapFailed) return;
      // drawn once the canvas exists and the basemap style has loaded (it fills in the credits)
      var c = mapBody.querySelector("canvas.maplibregl-canvas");
      var credit = mapBody.querySelector(".maplibregl-ctrl-attrib-inner");
      if (c && c.clientWidth > 0 && c.clientHeight > 0 && credit && credit.textContent.trim()) {
        cover.remove();
        return;
      }
      // after 4 s say why it is blank; if the map does draw later (a slow connection) the cover goes away
      if (++tries === 8) cover.textContent = "The map needs a web browser. Open this dashboard in Chrome, Safari or Firefox to see it.";
      if (tries < 120) setTimeout(look, 500);
    })();
  }
  //</map>

  function pick(variants, keys) {
    return variants[keys.map(function (k) { return state[k]; }).join("|")];
  }
  // Hazard icons: the Material icons crc-viz uses (24x24, filled) for the cards.
  var ICONS = {
    heat: '<path d="M15 13V5c0-1.66-1.34-3-3-3S9 3.34 9 5v8c-1.21.91-2 2.37-2 4 0 2.76 2.24 5 5 5s5-2.24 5-5c0-1.63-.79-3.09-2-4m-4-2V5c0-.55.45-1 1-1s1 .45 1 1v1h-1v1h1v2h-1v1h1v1z"/>',
    rain: '<path d="M12 2c-5.33 4.55-8 8.48-8 11.8 0 4.98 3.8 8.2 8 8.2s8-3.22 8-8.2c0-3.32-2.67-7.25-8-11.8M7.83 14c.37 0 .67.26.74.62.41 2.22 2.28 2.98 3.64 2.87.43-.02.79.32.79.75 0 .4-.32.73-.72.75-2.13.13-4.62-1.09-5.19-4.12a.75.75 0 0 1 .74-.87"/>',
    fire: '<path d="m12 12.9-2.13 2.09c-.56.56-.87 1.29-.87 2.07C9 18.68 10.35 20 12 20s3-1.32 3-2.94c0-.78-.31-1.52-.87-2.07z M16 6l-.44.55C14.38 8.02 12 7.19 12 5.3V2S4 6 4 13c0 2.92 1.56 5.47 3.89 6.86-.56-.79-.89-1.76-.89-2.8 0-1.32.52-2.56 1.47-3.5L12 10.1l3.53 3.47c.95.93 1.47 2.17 1.47 3.5 0 1.02-.31 1.96-.85 2.75 1.89-1.15 3.29-3.06 3.71-5.3.66-3.55-1.07-6.9-3.86-8.52"/>',
    wind: '<path d="M12 8c-2.21 0-4 1.79-4 4s1.79 4 4 4 4-1.79 4-4-1.79-4-4-4m0 6c-1.1 0-2-.9-2-2s.9-2 2-2 2 .9 2 2-.9 2-2 2 M22 7.47V5.35C20.05 4.77 16.56 4 12 4c-2.15 0-4.11.86-5.54 2.24.13-.85.4-2.4 1.01-4.24H5.35C4.77 3.95 4 7.44 4 12c0 2.15.86 4.11 2.24 5.54-.85-.14-2.4-.4-4.24-1.01v2.12C3.95 19.23 7.44 20 12 20c2.15 0 4.11-.86 5.54-2.24-.14.85-.4 2.4-1.01 4.24h2.12c.58-1.95 1.35-5.44 1.35-10 0-2.15-.86-4.11-2.24-5.54.85.13 2.4.4 4.24 1.01M12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6 6 2.69 6 6-2.69 6-6 6"/>',
    dry: '<path d="m6.76 4.84-1.8-1.79-1.41 1.41 1.79 1.79zM4 10.5H1v2h3zm9-9.95h-2V3.5h2zm7.45 3.91-1.41-1.41-1.79 1.79 1.41 1.41zm-3.21 13.7 1.79 1.8 1.41-1.41-1.8-1.79zM20 10.5v2h3v-2zm-8-5c-3.31 0-6 2.69-6 6s2.69 6 6 6 6-2.69 6-6-2.69-6-6-6m-1 16.95h2V19.5h-2zm-7.45-3.91 1.41 1.41 1.79-1.8-1.41-1.41z"/>',
    damage: '<path d="M12 7V3H2v18h20V7zM6 19H4v-2h2zm0-4H4v-2h2zm0-4H4V9h2zm0-4H4V5h2zm4 12H8v-2h2zm0-4H8v-2h2zm0-4H8V9h2zm0-4H8V5h2zm10 12h-8v-2h2v-2h-2v-2h2v-2h-2V9h8zm-2-8h-2v2h2zm0 4h-2v2h2z"/>',
    pin: '<path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7m0 9.5a2.5 2.5 0 0 1 0-5 2.5 2.5 0 0 1 0 5"/>'
  };
  function luma(hex) { // brightness of #rrggbb, to pick readable text
    var c = hex.replace("#", "");
    return 0.299 * parseInt(c.slice(0, 2), 16) + 0.587 * parseInt(c.slice(2, 4), 16) + 0.114 * parseInt(c.slice(4, 6), 16);
  }
  // A plain table; props.row and props.col mark the row and column the switches selected.
  // props.rowSets / props.colSets hold, per row / column, the switch values a click on it sets
  // (the same switches the buttons and the map move), so the tiles, charts and map follow.
  function drawTable(body, props) {
    var rowSets = props.rowSets || [], colSets = props.colSets || [];
    function setsFor(i, j) { return Object.assign({}, i === null ? null : rowSets[i], j === null ? null : colSets[j]); }
    function pressable(node, sets, label) {
      if (!Object.keys(sets).length) return;
      node.classList.add("click"); node.tabIndex = 0; node.title = label;
      function apply() { Object.keys(sets).forEach(function (id) { state[id] = sets[id]; }); mapOverride = null; refresh(); }
      node.addEventListener("click", apply);
      node.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); apply(); } });
    }
    var table = el("table", "dtable"), head = el("tr", "");
    props.columns.forEach(function (c, j) {
      var th = el("th", j === props.col ? "sel" : "", c); th.scope = "col";
      pressable(th, setsFor(null, j), "Show " + c); head.appendChild(th);
    });
    table.appendChild(el("thead", "")).appendChild(head);
    var tbody = el("tbody", "");
    props.rows.forEach(function (r, i) {
      var tr = el("tr", i === props.row ? "sel" : "");
      r.forEach(function (cell, j) {
        var td = el(j === 0 ? "th" : "td", j === props.col ? "sel" : "", cell);
        pressable(td, j === 0 ? setsFor(i, null) : setsFor(i, j), "Show " + r[0] + (j ? ", " + props.columns[j] : ""));
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    var wrap = el("div", "tablewrap"); wrap.appendChild(table);
    body.replaceChildren(wrap);
  }
  function refresh() {
    S.controls.forEach(function (c) {
      Array.prototype.forEach.call(c.node.children, function (b) { b.setAttribute("aria-pressed", String(b.dataset.value === String(state[c.id]))); });
    });
    tileNodes.forEach(function (n) {
      var d = n.t.depends ? n.t.variants[state[n.t.depends]] : n.t;
      n.l.textContent = d.label || n.t.label; n.v.textContent = d.value; n.note.textContent = d.note || "";
      var ic = n.n.querySelector(".icon");
      if (ic) ic.remove();
      if (d.icon && ICONS[d.icon]) {
        ic = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        ic.setAttribute("viewBox", "0 0 24 24"); ic.setAttribute("class", "icon"); ic.setAttribute("aria-hidden", "true");
        ic.innerHTML = ICONS[d.icon]; n.n.appendChild(ic);
        if (d.colour && !d.fill) { // no card fill: the icon is drawn in the hazard colour
          ic.style.cssText = "opacity:1; color:" + d.colour;
        }
      }
      n.n.style.borderLeft = d.colour && !d.fill && !d.icon ? "4px solid " + d.colour : ""; // a card can carry its measure's colour
      n.n.style.background = d.colour && d.fill ? d.colour : ""; // or be filled with it
      n.n.style.color = d.colour && d.fill ? (luma(d.colour) > 150 ? "var(--ink)" : "var(--on-accent)") : "";
      n.l.style.color = n.note.style.color = d.fill ? "inherit" : "";
    });
    panelNodes.forEach(function (n) {
      var v = pick(n.p.variants, n.p.depends || []);
      if (!v) return;
      if (v.caption) n.caption.textContent = v.caption;
      try {
        if (v.kind === "table") drawTable(n.body, v.props); else charts.mountChart(n.body, v.kind, v.props);
      } catch (e) { report(n.p.id + ": " + e.message); }
    });
    //<map>
    if (S.map) drawMap();
    //</map>
  }

  // caveats + footer
  if (S.caveats && S.caveats.length) {
    var d = $("how"); S.caveats.forEach(function (c) { d.querySelector("ul").appendChild(el("li", "", c)); });
  } else { $("how").remove(); }
  $("foot").textContent = S.footer || "";
  refresh();
})();
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
{viz_css}
{css}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <h1 id="title"></h1><div class="sub" id="subtitle"></div><div class="badges" id="badges"></div>
  </header>
  <div class="answer" id="answer"></div>
  <div class="controls" id="controls"></div>
  <div class="tiles" id="tiles"></div>
  <div class="grid" id="grid"></div>
  <details class="how" id="how"><summary>How sure are we</summary><ul></ul></details>
  <footer class="foot" id="foot"></footer>
</div>
<pre id="problems"></pre>
<script>{js}</script>
<script>const SPEC = {spec};
{boot}</script>
</body>
</html>
"""


def write_atomic(path: Path, text: str) -> None:
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        handle.write(text)
    os.chmod(handle.name, 0o644)
    os.replace(handle.name, path)


def check_spec(spec: dict[str, Any]) -> None:
    """Fail early, with the field name, when a spec cannot make a working page."""
    for field in ("title", "answer", "tiles", "controls", "panels"):
        if field not in spec:
            raise ValueError(f"dashboard spec is missing '{field}'")
    ids = {c["id"] for c in spec["controls"]}
    options = {
        c["id"]: [str(o["value"]) for o in c["options"]] for c in spec["controls"]
    }
    for control in spec["controls"]:
        if str(control["default"]) not in options[control["id"]]:
            raise ValueError(f"control {control['id']}: default is not an option")
    for tile in spec["tiles"]:
        dep = tile.get("depends")
        if dep and (dep not in ids or set(tile["variants"]) != set(options[dep])):
            raise ValueError(
                f"tile '{tile['label']}': variants do not match control {dep}"
            )
    if spec.get("map"):
        deps = spec["map"].get("depends", [])
        keys = [""]
        for dep in deps:
            keys = [f"{k}|{o}" if k else o for k in keys for o in options[dep]]
        if set(spec["map"].get("states", {})) != set(keys):
            raise ValueError("map states do not cover every control state")
    for panel in spec["panels"]:
        for variant in panel["variants"].values():
            for key in ("rowSets", "colSets"):
                for sets in variant.get("props", {}).get(key, []):
                    for cid, value in (sets or {}).items():
                        if cid not in ids or str(value) not in options[cid]:
                            raise ValueError(
                                f"panel {panel['id']}: {key} sets {cid}={value}, not a switch value"
                            )
        deps = panel.get("depends", [])
        if any(d not in ids for d in deps):
            raise ValueError(f"panel {panel['id']}: unknown control in depends")
        keys = [""]
        for dep in deps:
            keys = [f"{k}|{o}" if k else o for k in keys for o in options[dep]]
        if set(panel["variants"]) != set(keys):
            raise ValueError(
                f"panel {panel['id']}: variants do not cover every control state"
            )


def build(spec: dict[str, Any], output: Path, viz: Path = ASSETS) -> Path:
    """Write ``output/index.html`` for ``spec`` and return its path."""
    check_spec(spec)
    name = "crc-viz" if spec.get("map") else "crc-viz-charts"
    js_file, css_file = viz / f"{name}.js", viz / f"{name}.css"
    if not js_file.is_file():
        raise SystemExit(
            f"{js_file} not found. Run `npm run build` in tools/crc-viz-bundle."
        )
    output.mkdir(parents=True, exist_ok=True)
    # "</" inside an inline script or style block would end it early.
    data = json.dumps(spec, separators=(",", ":")).replace("</", "<\\/")
    page = PAGE.format(
        title=spec["title"],
        viz_css=css_file.read_text(encoding="utf-8").replace("</style", "<\\/style"),
        css=CSS.replace("/*ROOT*/", css_vars()),
        js=js_file.read_text(encoding="utf-8").replace("</script", "<\\/script"),
        spec=data,
        boot=BOOT,
    )
    write_atomic(output / "index.html", page)
    return output / "index.html"


# ---------------------------------------------------------------- live links
# A live link opens a hosted copy of the page (docs/dashboard/charts or
# docs/dashboard/map) that reads its spec from the #fragment: the spec as raw-deflate
# JSON, base64url. The map's locations travel in the compact form of the map link
# (``pack_geojson``) and are turned back into GeoJSON by the page.
DASHBOARD_URL = "https://riskthinking.github.io/crc-docs/dashboard/"

VIEWER_BOOT = """
(function () {
  var TEMPLATES = TEMPLATES_SOURCE;
  function toBytes(text) {
    return Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), function (c) { return c.charCodeAt(0); });
  }
  var problems = document.getElementById("problems");
  function fail(text) {
    problems.style.display = "block"; problems.textContent = text;
    var box = document.createElement("div"); box.className = "answer";
    box.textContent = "This dashboard link is incomplete or was changed on the way (chat apps sometimes cut or retype long links). Ask for the link again, or open the dashboard file that came with the answer.";
    document.querySelector(".wrap").prepend(box);
  }
  function loadNow() {
    var raw = location.hash.slice(1);
    if (!raw) throw new Error("This page needs a dashboard link with data after the # sign.");
    // a template link is "<template>.<id>.<data>": the data continues the template's own
    // compressed bytes, so the page feeds those in first and drops the template's text
    var made = /^([A-Za-z0-9_]+)[.]([0-9a-f]{8})[.](.*)$/.exec(raw), head = null, skip = 0;
    if (made) {
      var tpl = TEMPLATES[made[1]];
      if (!tpl || tpl.i !== made[2]) throw new Error("this link was made for a newer version of the dashboard page. Reload the page, or open the dashboard file that came with the answer");
      head = toBytes(tpl.p); skip = tpl.n; raw = made[3];
    }
    var tail = toBytes(raw), bytes = new Uint8Array((head ? head.length : 0) + tail.length);
    if (head) bytes.set(head);
    bytes.set(tail, head ? head.length : 0);
    var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
    return new Response(stream).text().then(function (text) { return JSON.parse(text.slice(skip)); });
  }
  function load() { return new Promise(function (done) { done(loadNow()); }); }
  load().then(function (pack) {
    var spec = pack.spec, g = pack.geo;
    if (g) spec.map.geojson = { type: "FeatureCollection", features: g.r.map(function (r) {
      var properties = { city: r[2], title: r[2] };
      g.k.forEach(function (k, i) { properties[k] = r[3 + i]; });
      return { type: "Feature", geometry: { type: "Point", coordinates: [r[0], r[1]] }, properties: properties };
    }) };
    window.SPEC = spec;
    document.title = spec.title;
    var run = document.createElement("script");
    run.textContent = BOOT_SOURCE;
    document.body.appendChild(run);
  }).catch(function (e) { fail("Could not read the dashboard data: " + e.message); });
})();
"""


def link_base(spec: dict[str, Any], base: str = DASHBOARD_URL) -> str:
    return base + ("map/" if spec.get("map") else "charts/")


# A link carries its data in the URL, and chats cut or skip a very long one, so a link
# holds at most this many map locations and this many points per distribution; the
# dashboard file keeps everything.
LINK_MAP_LIMIT = 100
LINK_SERIES_POINTS = 100


def thin_values(values: list[float], points: int = LINK_SERIES_POINTS) -> list[float]:
    """``points`` evenly spaced quantiles of ``values``: the same distribution, fewer numbers."""
    if len(values) <= points:
        return values
    ordered = sorted(values)
    last = len(ordered) - 1
    return [ordered[round(i * last / (points - 1))] for i in range(points)]


def thin_series(node: Any) -> Any:
    """A copy of ``node`` whose long numeric ``values`` lists are replaced by quantiles."""
    if isinstance(node, dict):
        return {
            k: thin_values(v)
            if k == "values"
            and isinstance(v, list)
            and len(v) > LINK_SERIES_POINTS
            and all(isinstance(x, (int, float)) for x in v)
            else thin_series(v)
            for k, v in node.items()
        }
    if isinstance(node, list):
        return [thin_series(v) for v in node]
    return node


def link_locations(
    spec: dict[str, Any], limit: int = LINK_MAP_LIMIT
) -> tuple[dict[str, Any], int]:
    """The map's GeoJSON cut to the ``limit`` most exposed locations, and the full count.

    Each map state colours by one property (its ``visKey``); the kept locations are the
    top of every one of those, so each hazard and period still shows its worst places.
    """
    geojson = spec["map"]["geojson"]
    features = geojson["features"]
    if len(features) <= limit:
        return geojson, len(features)
    keys = list(
        dict.fromkeys(
            s["visKey"]
            for s in spec["map"].get("states", {}).values()
            if s.get("visKey")
        )
    )
    keep: set[int] = set()
    per_key = max(1, limit // max(1, len(keys)))
    for key in keys:
        ranked = sorted(
            (
                i
                for i, f in enumerate(features)
                if isinstance(f["properties"].get(key), (int, float))
            ),
            key=lambda i: features[i]["properties"][key],
            reverse=True,
        )
        keep.update(ranked[:per_key])
    for i in range(len(features)):  # fill any room left, in file order
        if len(keep) >= limit:
            break
        keep.add(i)
    kept = [features[i] for i in sorted(keep)][:limit]
    return {**geojson, "features": kept}, len(features)


# ------------------------------------------------------------- link templates
# Most of a dashboard's spec is wording that is the same in every run. For the charts-only
# skills the hosted page carries a reference spec per skill (``tools/link_templates.json``)
# and a link continues that template's own compressed stream: the page feeds the
# template's compressed bytes to the browser's decompressor first, so the link's data can
# point back into the template text and only has to spell out what is new. That takes a
# charts-only link from about 2,500 characters to about 600. A link is
# ``<template>.<id>.<data>``; the id says which version of the template it continues.
TEMPLATES_FILE = Path(__file__).with_name("link_templates.json")


def _pack_text(spec: dict[str, Any]) -> str:
    return json.dumps({"spec": spec}, separators=(",", ":"), ensure_ascii=False)


def template_id(spec: dict[str, Any]) -> str:
    text = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def template_ready(spec: Any) -> bool:
    """True when every string in ``spec`` stays in the basic plane, as the page counts it."""
    if isinstance(spec, str):
        return all(ord(c) < 0x10000 for c in spec)
    if isinstance(spec, dict):
        return all(template_ready(v) for v in spec.values())
    if isinstance(spec, list):
        return all(template_ready(v) for v in spec)
    return True


def _primed(text: str) -> tuple[Any, bytes]:
    """A raw-deflate stream that has written ``text`` and flushed, and those bytes.

    A sync flush ends on a byte boundary and keeps the history, so whatever is compressed
    next can refer back into ``text``.
    """
    stream = zlib.compressobj(9, zlib.DEFLATED, -15)
    return stream, stream.compress(text.encode("utf-8")) + stream.flush(
        zlib.Z_SYNC_FLUSH
    )


@functools.cache
def link_templates() -> dict[str, dict[str, Any]]:
    """``{name: {"i": id, "s": spec, "text": ..., "prefix": bytes}}`` from the file."""
    if not TEMPLATES_FILE.is_file():
        return {}
    out = {}
    for name, spec in json.loads(TEMPLATES_FILE.read_text(encoding="utf-8")).items():
        text = _pack_text(spec)
        out[name] = {
            "i": template_id(spec),
            "s": spec,
            "text": text,
            "prefix": _primed(text)[1],
        }
    return out


def viewer_templates(with_map: bool | None = None) -> dict[str, dict[str, Any]]:
    """What a hosted page needs of each template: id, compressed prefix, text length.

    The map page gets the templates of dashboards with a map, the charts page the rest.
    """
    return {
        name: {
            "i": t["i"],
            "p": base64.b64encode(t["prefix"]).decode("ascii"),
            "n": len(t["text"]),
        }
        for name, t in link_templates().items()
        if with_map is None or bool(t["s"].get("map")) == with_map
    }


def encode_link(
    spec: dict[str, Any], base: str = DASHBOARD_URL, template: str | None = None
) -> str:
    """A link to the hosted dashboard with the spec packed into the #fragment."""
    page, data = encode_link_parts(spec, base, template)
    return page + "#" + data


def link_pack(spec: dict[str, Any], locations: int = LINK_MAP_LIMIT) -> dict[str, Any]:
    """What a link carries: the spec (thinned) and, for a map, its locations in packed form.

    The map's own spec lists no locations (the page rebuilds them from ``geo``).
    """
    check_spec(spec)
    body = thin_series(dict(spec))
    pack: dict[str, Any] = {"spec": body}
    if spec.get("map"):
        geojson, total = link_locations(spec)
        shown = len(geojson["features"])
        body["map"] = {k: v for k, v in spec["map"].items() if k != "geojson"}
        if shown < total:
            note = (
                f"Showing the {shown} most exposed of {total} locations here; the "
                "downloaded dashboard file shows all of them."
            )
            body["map"]["caption"] = f"{body['map'].get('caption', '')} {note}".strip()
        pack["geo"] = pack_geojson(geojson)
    return pack


def encode_link_parts(
    spec: dict[str, Any], base: str = DASHBOARD_URL, template: str | None = None
) -> tuple[str, str]:
    """The hosted viewer's URL and the packed data that goes after its ``#``.

    Long distributions are thinned and a large map is cut to its most exposed locations (see
    ``LINK_MAP_LIMIT``); the page says so. ``build`` writes the complete dashboard. With
    ``template`` (a skill name; its ``skill`` and ``skill_*`` entries in
    ``link_templates.json``) the link continues the closest template's stream when that
    gives a shorter link; for a map the locations still travel in the link.
    """
    text = json.dumps(link_pack(spec), separators=(",", ":"), ensure_ascii=False)
    data = deflate_text(text)
    if template:
        for name, known in link_templates().items():
            if name != template and not name.startswith(f"{template}_"):
                continue
            stream, _ = _primed(known["text"])
            rest = stream.compress(text.encode("utf-8")) + stream.flush(zlib.Z_FINISH)
            tail = base64.urlsafe_b64encode(rest).decode("ascii").rstrip("=")
            short = f"{name}.{known['i']}.{tail}"
            if len(short) < len(data):
                data = short
    return link_base(spec, base), data


def decode_link(link: str) -> dict[str, Any]:
    """The spec inside a link, with the map's GeoJSON left in its packed form."""
    text = link.split("#", 1)[1]
    name, dot, rest = text.partition(".")
    if dot:
        known = link_templates().get(name)
        ident, _, rest = rest.partition(".")
        if known is None or known["i"] != ident:
            raise ValueError("this link was made for another version of the template")
        packed = known["prefix"] + base64.urlsafe_b64decode(
            rest + "=" * (-len(rest) % 4)
        )
        out = zlib.decompress(packed, -15).decode("utf-8")
        return json.loads(out[len(known["text"]) :])
    packed = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    return json.loads(zlib.decompress(packed, -15))


def viewer_boot(with_map: bool) -> str:
    """The page script; the charts viewer leaves out the map code its bundle cannot run."""
    if with_map:
        return BOOT
    return re.sub(r"[ ]*//<map>\n.*?//</map>\n", "", BOOT, flags=re.DOTALL)


def build_viewer(output: Path, with_map: bool, viz: Path = ASSETS) -> Path:
    """Write the hosted page that draws a dashboard from its link (for GitHub Pages)."""
    name = "crc-viz" if with_map else "crc-viz-charts"
    boot = VIEWER_BOOT.replace(
        "TEMPLATES_SOURCE",
        json.dumps(viewer_templates(with_map), separators=(",", ":")).replace(
            "</", "<\\/"
        ),
    ).replace("BOOT_SOURCE", json.dumps(viewer_boot(with_map)).replace("</", "<\\/"))
    # BOOT reads the global SPEC, which the loader sets once the link is decoded.
    page = PAGE.replace("const SPEC = {spec};\n", "").format(
        title="CRC dashboard",
        viz_css=(viz / f"{name}.css")
        .read_text(encoding="utf-8")
        .replace("</style", "<\\/style"),
        css=CSS.replace("/*ROOT*/", css_vars()),
        js=(viz / f"{name}.js")
        .read_text(encoding="utf-8")
        .replace("</script", "<\\/script"),
        boot=boot,
    )
    output.mkdir(parents=True, exist_ok=True)
    write_atomic(output / "index.html", page)
    return output / "index.html"
