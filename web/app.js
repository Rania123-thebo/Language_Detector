/* LangX front end. No libraries, no internet. User code is only ever put on the page as text (never as HTML). */
"use strict";

const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode: ignore */ } },
};
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") n.className = v;
    else if (k === "style") n.style.cssText = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  return n;
}
const clear = (n) => { while (n.firstChild) n.removeChild(n.firstChild); return n; };
const reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

let LANGS = [], LANG = {};
let last = null, lastCode = "", lastFile = null;
let seq = 0, timer = null, fileName = null;

/* ---------------- api ---------------- */
async function api(path, body) {
  let res;
  try {
    res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch (e) { $("offline").hidden = false; throw new Error("offline"); }
  $("offline").hidden = true;
  let data = null;
  try { data = await res.json(); } catch (e) { /* not json */ }
  if (!res.ok) throw new Error((data && data.error) || `Server answered ${res.status}`);
  return data;
}
function toast(msg) {
  document.querySelectorAll(".toast").forEach((t) => t.remove());
  const t = el("div", { class: "toast", role: "status" }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 2200);
}
const dot = (lang) => el("i", { style: `background:${(LANG[lang] || {}).color || "#94a3b8"}` });

/* ---------------- theme ---------------- */
function applyTheme(t) {
  document.documentElement.setAttribute("data-theme", t);
  $("themeBtn").textContent = t === "dark" ? "Light" : "Dark";
}
$("themeBtn").addEventListener("click", () => {
  const t = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  store.set("langx-theme", t); applyTheme(t);
});
applyTheme(document.documentElement.getAttribute("data-theme"));

/* ---------------- routing ---------------- */
const pages = [...document.querySelectorAll("[data-page]")];
function route() {
  let id = location.hash.replace("#", "");
  if (!pages.some((p) => p.id === id)) id = "detect";
  pages.forEach((p) => { p.hidden = p.id !== id; });
  document.querySelectorAll(".links a").forEach((a) => {
    if (a.getAttribute("href") === "#" + id) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (id === "languages") renderLangGrid();
  window.scrollTo(0, 0);
}
addEventListener("hashchange", route);

/* ---------------- editor ---------------- */
const code = $("code"), gutter = $("gutter");
function updateGutter(issueLines) {
  const n = Math.min(code.value.split("\n").length, 20000);
  const bad = new Set(issueLines || []);
  const out = [];
  for (let i = 1; i <= n; i++) out.push(bad.has(i) ? `<b class="bad">${i}</b>` : String(i));
  gutter.innerHTML = out.join("\n");          // only numbers are inserted, never user text
  gutter.scrollTop = code.scrollTop;
  $("charCount").textContent = `${code.value.length.toLocaleString()} characters`;
}
code.addEventListener("scroll", () => { gutter.scrollTop = code.scrollTop; });
code.addEventListener("input", () => { fileName = null; $("srcLabel").textContent = "Typed code"; updateGutter(); schedule(350); });
code.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); detect(); }
  if (e.key === "Tab" && !e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey) {
    e.preventDefault();
    code.setRangeText("    ", code.selectionStart, code.selectionEnd, "end");
    code.dispatchEvent(new Event("input"));
  }
});
function schedule(ms) { clearTimeout(timer); timer = setTimeout(detect, ms); }
function setCode(text, name, label) {
  code.value = text; fileName = name || null;
  $("srcLabel").textContent = label || (name ? `File: ${name}` : "Typed code");
  updateGutter(); detect();
}
$("clearBtn").addEventListener("click", () => { setCode("", null, "Typed code"); code.focus(); });
$("openBtn").addEventListener("click", () => $("fileInput").click());

function decodeBuffer(buf) {
  const b = new Uint8Array(buf);
  if (b[0] === 0xff && b[1] === 0xfe) return new TextDecoder("utf-16le").decode(b.subarray(2));
  if (b[0] === 0xfe && b[1] === 0xff) return new TextDecoder("utf-16be").decode(b.subarray(2));
  return new TextDecoder("utf-8").decode(b).replace(/^﻿/, "");
}
async function readFile(file) {
  if (file.size > 1024 * 1024) throw new Error(`${file.name} is bigger than 1 MB. Open a smaller file.`);
  return decodeBuffer(await file.arrayBuffer());
}
async function openFile(file) {
  try {
    const text = await readFile(file);
    $("fileHint").hidden = true;
    setCode(text, file.name);
  } catch (e) { $("fileHint").hidden = false; $("fileHint").textContent = e.message; }
}
$("fileInput").addEventListener("change", (e) => { if (e.target.files[0]) openFile(e.target.files[0]); e.target.value = ""; });
["dragenter", "dragover"].forEach((ev) => $("editor").addEventListener(ev, (e) => { e.preventDefault(); $("editor").classList.add("drag"); }));
["dragleave", "drop"].forEach((ev) => $("editor").addEventListener(ev, (e) => { e.preventDefault(); $("editor").classList.remove("drag"); }));
$("editor").addEventListener("drop", (e) => { const f = e.dataTransfer && e.dataTransfer.files; if (f && f.length) openFile(f[0]); });
["dragover", "drop"].forEach((ev) => addEventListener(ev, (e) => { if (!e.target.closest || !e.target.closest("#editor, #batchDrop")) e.preventDefault(); }));

/* ---------------- detect ---------------- */
async function detect() {
  clearTimeout(timer);
  const text = code.value, my = ++seq;
  if (!text.trim()) { last = null; $("resultEmpty").hidden = false; $("resultBody").hidden = true; pipe.d = null; renderPipe(null); updateGutter(); return; }
  let data;
  try { data = await api("/api/analyze", { code: text, filename: fileName }); }
  catch (e) { if (my === seq && e.message !== "offline") toast(e.message); return; }
  if (my !== seq) return;                      // a newer request is already running
  last = data; lastCode = text; lastFile = fileName;
  render(data);
}

let curTab = "problems", prevAnswer = null;
function render(d) {
  $("resultEmpty").hidden = true; $("resultBody").hidden = false;
  const answer = d.winner || d.result;
  const changed = answer !== prevAnswer; prevAnswer = answer;
  $("stampName").textContent = answer;
  const dt = $("langDot"); dt.hidden = !d.winner; dt.style.background = d.winner && LANG[d.winner] ? LANG[d.winner].color : "";
  $("ringNum").textContent = d.winner ? `${Math.round(d.percent)}%` : "";
  const cb = $("confBadge"); cb.hidden = !d.winner; cb.textContent = `${d.confidence} confidence`; cb.className = `conf ${d.confidence}`;
  $("headline").textContent = d.headline;

  const notes = clear($("notes"));
  d.warnings.forEach((w) => notes.append(el("div", { class: "note " + (/syntax problem/.test(w) ? "bad" : "warn") }, w.replace("see the Syntax tab", "see the Problems tab"))));
  if (d.extension_hint.length && d.winner && d.extension_hint.includes(d.winner)) notes.append(el("div", { class: "note ok" }, `The file extension (${d.extension_hint.join(" / ")}) agrees with the code.`));

  const bars = clear($("bars"));
  const top = d.ranking.filter((r) => r.score > 0).slice(0, 5);
  top.forEach((r, i) => {
    const fill = el("div", { class: "fill", style: `background:${(LANG[r.lang] || {}).color || "#94a3b8"}` });
    bars.append(el("div", { class: "bar" + (i === 0 && d.winner ? " first" : "") },
      el("span", { class: "lab" }, r.lang), el("div", { class: "track" }, fill), el("span", { class: "num" }, `${r.score} pts`)));
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = `${Math.max(3, (r.score / (top[0].score || 1)) * 100)}%`; }));
  });

  const n = d.syntax_issues.length;
  $("issueBadge").hidden = !n; $("issueBadge").textContent = n;
  updateGutter(d.syntax_issues.map((i) => i.line));
  renderPane();
  renderPipe(d, changed || !pipe.d);
}

function renderPane() {
  const d = last, pane = clear($("pane"));
  if (!d) return;
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === curTab)));
  if (curTab === "problems") {
    if (!d.winner) pane.append(el("div", { class: "empty" }, "Problems are listed once a language is detected."));
    else if (!d.syntax_issues.length) pane.append(el("div", { class: "note ok" }, d.winner === "Python" || d.winner === "JSON" ? `No syntax problems. ${d.winner}'s own parser accepts this code.` : "No unmatched brackets or unfinished strings found."));
    else d.syntax_issues.forEach((i) => pane.append(el("div", { class: "issue", title: "Jump to this line", onclick: () => jumpTo(i.line) }, el("span", { class: "ln" }, `line ${i.line}`), el("span", {}, i.message))));
    if (d.winner && !["Python", "JSON"].includes(d.winner)) pane.append(el("div", { class: "sub", style: "margin-top:8px" }, "Only Python and JSON are checked by a real parser. For other languages this is a best-effort bracket and string check."));
  } else if (curTab === "evidence") {
    if (!d.winner) { pane.append(el("div", { class: "empty" }, "No language was chosen, so there is no evidence to show.")); return; }
    if (d.keywords.length) {
      const t = el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Keyword"), el("th", {}, "Times"), el("th", {}, "Points each"))), el("tbody", {}));
      d.keywords.forEach((k) => t.tBodies[0].append(el("tr", {}, el("td", {}, el("span", { class: "tag" }, k.word)), el("td", {}, k.count), el("td", {}, k.points))));
      pane.append(el("h3", { style: "font-size:.95rem;margin-bottom:6px" }, `Keywords that voted for ${d.winner}`), t);
    }
    if (d.patterns.length) {
      pane.append(el("h3", { style: "font-size:.95rem;margin:12px 0 6px" }, "Patterns found"));
      d.patterns.forEach((p) => pane.append(el("div", { style: "margin:3px 0" }, el("span", { class: "pill-lang" }, dot(p.lang), p.lang), `  +${p.points}  `, p.pattern)));
    }
    pane.append(el("h3", { style: "font-size:.95rem;margin:12px 0 6px" }, "Structure"));
    d.structure.forEach((r) => pane.append(el("div", { style: "margin:3px 0" }, el("b", {}, r[0] + ": "), `${r[1]} (${r[2]})`)));
  } else if (curTab === "tokens") {
    pane.append(el("div", { class: "sub", style: "margin-bottom:6px" }, `${d.token_total.toLocaleString()} tokens` + (d.token_total > d.tokens.length ? `, first ${d.tokens.length} shown` : "")));
    const box = el("div", {});
    d.tokens.forEach((t) => box.append(el("span", { class: "tok " + t[1], title: t[1] }, t[0])));
    pane.append(box);
  } else {
    pane.append(el("div", { class: "sub", style: "margin-bottom:6px" }, `${d.stats["Comments"]} comment(s) and ${d.stats["Strings"]} string(s) were blanked out before scoring.`), el("pre", { class: "clean" }, d.clean));
  }
}
$("tabs").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) { curTab = b.dataset.tab; renderPane(); } });
function jumpTo(line) {
  const lines = code.value.split("\n");
  let pos = 0;
  for (let i = 0; i < line - 1 && i < lines.length; i++) pos += lines[i].length + 1;
  code.focus(); code.setSelectionRange(pos, pos + (lines[line - 1] || "").length);
  code.scrollTop = Math.max(0, (line - 3) * 20.8);
}

/* report buttons */
async function fetchReport(fmt) {
  if (!last || !lastCode) throw new Error("Detect something first.");
  return api("/api/report", { code: lastCode, filename: lastFile, format: fmt });
}
function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = el("a", { href: url, download: name });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$("copyBtn").addEventListener("click", async () => {
  try {
    const r = await fetchReport("txt");
    try { await navigator.clipboard.writeText(r.text); }
    catch (e) { const ta = el("textarea", { class: "sr" }); ta.value = r.text; document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    toast("Report copied");
  } catch (e) { toast(e.message); }
});
$("txtBtn").addEventListener("click", async () => { try { const r = await fetchReport("txt"); download(r.filename, r.text, "text/plain"); } catch (e) { toast(e.message); } });
$("jsonBtn").addEventListener("click", async () => { try { const r = await fetchReport("json"); download(r.filename, r.text, "application/json"); } catch (e) { toast(e.message); } });

/* ---------------- compiler pipeline tree (SVG, rebuilt for every result) ---------------- */
const NS = "http://www.w3.org/2000/svg";
function sv(tag, attrs, ...kids) {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, String(v));
  kids.flat().forEach((k) => n.append(k.nodeType ? k : document.createTextNode(String(k))));
  return n;
}
const pipe = { d: null, step: 5, nodes: [], edges: [], timer: null, playing: false, lines: [] };

function pipeLines(d) {
  const k = d.kinds, s = d.stats;
  return [
    `Input: ${s["Total lines"]} line(s), ${s["Characters"]} character(s) received.`,
    `Noise remover: ${s["Comments"] + s["Strings"]} part(s) removed (${s["Comments"]} comments, ${s["Strings"]} strings).`,
    `Lexer: ${d.token_total} tokens (WORD ${k.WORD}, NUMBER ${k.NUMBER}, SYMBOL ${k.SYMBOL}, OPERATOR ${k.OPERATOR}).`,
    `Parser: braces ${d.balanced ? "balanced" : "NOT balanced"}, ${d.patterns.length} special pattern(s) found.`,
    `Scoring: ${d.ranking.slice(0, 5).map((r) => `${r.lang} ${r.score}`).join(" | ")}.`,
    d.winner ? `>> Result: ${d.winner} (${d.confidence} confidence, ${d.percent}% share)` : `>> Result: ${d.result}`,
  ];
}

function buildPipe(d) {
  const svg = clear($("pipeSvg"));
  pipe.nodes = []; pipe.edges = [];
  const removed = d.stats["Comments"] + d.stats["Strings"];
  const top = d.ranking.slice(0, 5);
  const total = d.ranking.reduce((a, r) => a + r.score, 0);
  const edgeLayer = sv("g"), nodeLayer = sv("g");
  svg.append(edgeLayer, nodeLayer);

  const edge = (id, x1, y1, x2, y2, at, win) => {
    const my = (y1 + y2) / 2;
    const path = sv("path", { id: "pe-" + id, class: "e", d: `M${x1},${y1} C${x1},${my} ${x2},${my} ${x2},${y2}` });
    const dotp = sv("circle", { class: "dotp", r: 5 });
    if (!reduce) dotp.append(sv("animateMotion", { dur: "1.5s", repeatCount: "indefinite", begin: `${(pipe.edges.length % 5) * 0.25}s` }, sv("mpath", { href: "#pe-" + id })));
    edgeLayer.append(path, dotp);
    pipe.edges.push({ path, at, win: !!win });
  };
  const node = (x, y, letter, title, sub, at, cls) => {
    const g = sv("g", { class: "nd " + (cls || ""), transform: `translate(${x},${y})` });
    g.append(sv("circle", { class: "c", r: 26 }), sv("text", { class: "mono", "text-anchor": "middle", y: 6, "font-size": 16, "font-weight": 700 }, letter));
    const lab = sv("g", { class: "lab", transform: "translate(0,52)" });
    lab.append(sv("rect", { x: -66, y: -18, width: 132, height: 44, rx: 8 }),
      sv("text", { "text-anchor": "middle", y: -1, "font-size": 14, "font-weight": 700 }, title),
      sv("text", { "text-anchor": "middle", y: 17, "font-size": 12.5 }, sub));
    g.append(lab); nodeLayer.append(g);
    pipe.nodes.push({ g, at });
  };

  const Y = { src: 40, mid: 195, sc: 345, leaf: 495 }, B = 78, T = 26;     // label bottom / circle top offsets
  edge("s-n", 480, Y.src + B, 220, Y.mid - T, 1); edge("s-l", 480, Y.src + B, 480, Y.mid - T, 2); edge("s-p", 480, Y.src + B, 740, Y.mid - T, 3);
  edge("n-s", 220, Y.mid + B, 480, Y.sc - T, 4); edge("l-s", 480, Y.mid + B, 480, Y.sc - T, 4); edge("p-s", 740, Y.mid + B, 480, Y.sc - T, 4);
  const xs = [96, 288, 480, 672, 864];
  top.forEach((r, i) => edge("r" + i, 480, Y.sc + B, xs[i], Y.leaf - T, 5, d.winner && i === 0));

  node(480, Y.src, "{}", "Source", `${d.stats["Total lines"]} lines`, 0);
  node(220, Y.mid, "N", "Noise", `${removed} removed`, 1);
  node(480, Y.mid, "L", "Lexer", `${d.token_total.toLocaleString()} tokens`, 2);
  node(740, Y.mid, "P", "Parser", d.balanced ? `${d.patterns.length} patterns` : "braces broken", 3);
  node(480, Y.sc, "S", "Scoring", `${total} pts`, 4);
  top.forEach((r, i) => node(xs[i], Y.leaf, (LANG[r.lang] ? LANG[r.lang].short : r.lang).slice(0, 3), r.lang, `${r.score} pts`, 5, d.winner && i === 0 ? "winner" : "loser"));
  pipe.lines = pipeLines(d);
}

function setPipeStep(n) {
  pipe.step = Math.max(0, Math.min(5, n));
  const s = pipe.step;
  pipe.nodes.forEach((o) => { o.g.classList.toggle("done", o.at < s); o.g.classList.toggle("active", o.at === s); });
  pipe.edges.forEach((e) => { const on = e.at <= s; e.path.classList.toggle("lit", on && !e.win); e.path.classList.toggle("win", on && e.win); });
  $("pFill").style.width = `${(s / 5) * 100}%`;
  $("pStep").textContent = `Step ${s} / 5`;
  $("pPrev").disabled = s <= 0; $("pNext").disabled = s >= 5;
  const tr = clear($("pipeTrace"));
  pipe.lines.slice(0, s + 1).forEach((t, i) => tr.append(el("div", { class: i === s ? (s === 5 ? "final" : "now") : "" }, t)));
  if (!pipe.playing) $("pPlay").textContent = s >= 5 ? "Replay" : "Play";
}
function stopPipe() { clearInterval(pipe.timer); pipe.timer = null; pipe.playing = false; $("pPlay").textContent = pipe.step >= 5 ? "Replay" : "Play"; }
function playPipe(from) {
  stopPipe();
  pipe.playing = true; $("pPlay").textContent = "Pause";
  setPipeStep(from);
  pipe.timer = setInterval(() => {
    setPipeStep(pipe.step + 1);
    if (pipe.step >= 5) stopPipe();
  }, 600);
}
function renderPipe(d, animate) {
  if (!d || d.empty) { $("pipeEmpty").hidden = false; $("pipeBody").hidden = true; stopPipe(); return; }
  $("pipeEmpty").hidden = true; $("pipeBody").hidden = false;
  pipe.d = d; buildPipe(d); stopPipe();
  if (animate && !reduce) playPipe(0); else setPipeStep(5);
}
$("pPlay").addEventListener("click", () => { if (pipe.playing) stopPipe(); else playPipe(pipe.step >= 5 ? 0 : pipe.step); });
$("pPrev").addEventListener("click", () => { stopPipe(); setPipeStep(pipe.step - 1); });
$("pNext").addEventListener("click", () => { stopPipe(); setPipeStep(pipe.step + 1); });

/* ---------------- samples ---------------- */
function buildSamples() {
  const box = clear($("sampleChips"));
  LANGS.forEach((l) => box.append(el("button", { class: "chip", onclick: () => { location.hash = "#detect"; setCode(l.sample, null, `Sample: ${l.name}`); } }, dot(l.name), l.name)));
}

/* ---------------- many files ---------------- */
let batchRows = [];
async function runBatch(files) {
  for (const f of files) {
    const row = { file: f.name };
    try {
      const text = await readFile(f);
      const d = await api("/api/analyze", { code: text, filename: f.name });
      Object.assign(row, { lang: d.winner || d.result, conf: d.winner ? d.confidence : "-", pct: d.winner ? d.percent + "%" : "-",
        ext: !d.extension_hint.length ? "unknown type" : d.winner ? (d.extension_hint.includes(d.winner) ? "matches" : "differs") : "-", issues: d.syntax_issues.length });
    } catch (e) { Object.assign(row, { lang: "Error", conf: e.message, pct: "-", ext: "-", issues: "-" }); }
    batchRows.push(row); renderBatch();
  }
}
function renderBatch() {
  const tb = clear($("batchTable").tBodies[0]);
  batchRows.forEach((r) => tb.append(el("tr", {}, el("td", {}, r.file), el("td", {}, el("span", { class: "pill-lang" }, dot(r.lang), r.lang)), el("td", {}, r.conf), el("td", {}, r.pct), el("td", {}, r.ext), el("td", {}, r.issues))));
  $("batchCard").hidden = !batchRows.length;
}
$("batchInput").addEventListener("change", (e) => { runBatch([...e.target.files]); e.target.value = ""; });
["dragenter", "dragover"].forEach((ev) => $("batchDrop").addEventListener(ev, (e) => { e.preventDefault(); $("batchDrop").classList.add("drag"); }));
["dragleave", "drop"].forEach((ev) => $("batchDrop").addEventListener(ev, (e) => { e.preventDefault(); $("batchDrop").classList.remove("drag"); }));
$("batchDrop").addEventListener("drop", (e) => { const f = [...(e.dataTransfer.files || [])]; if (f.length) runBatch(f); });
$("batchClear").addEventListener("click", () => { batchRows = []; renderBatch(); });
$("batchCsv").addEventListener("click", () => {
  const q = (s) => `"${String(s).replace(/"/g, '""')}"`;
  const lines = [["file", "language", "confidence", "share", "extension", "problems"].join(",")].concat(batchRows.map((r) => [r.file, r.lang, r.conf, r.pct, r.ext, r.issues].map(q).join(",")));
  download("langx-batch.csv", lines.join("\r\n") + "\r\n", "text/csv");
});

/* ---------------- accuracy ---------------- */
async function runAccuracy() {
  const body = clear($("accBody"));
  body.append(el("div", { class: "empty" }, "Testing every file in the dataset..."));
  let r;
  try { r = await api("/api/evaluate"); } catch (e) { clear(body).append(el("div", { class: "note bad" }, e.message === "offline" ? "The server is not running." : e.message)); return; }
  clear(body);
  const pct = Math.round(r.accuracy * 1000) / 10;
  body.append(el("div", { class: "acc-top" }, el("div", { class: "big" }, `${pct}%`),
    el("div", {}, el("h2", { style: "font-size:1.15rem" }, `${r.correct} of ${r.total} files identified correctly`),
      el("p", { class: "sub" }, `Top-2 accuracy: ${Math.round(r.top2_accuracy * 1000) / 10}%`))));

  const t = el("table", { style: "margin-top:16px" }, el("thead", {}, el("tr", {}, ...["Language", "Files", "Right", "Precision", "Recall"].map((h) => el("th", {}, h)))), el("tbody", {}));
  r.labels.forEach((l) => { const c = r.per_class[l]; t.tBodies[0].append(el("tr", {}, el("td", {}, el("span", { class: "pill-lang" }, dot(l), l)), el("td", {}, c.files), el("td", {}, c.correct), el("td", {}, Math.round(c.precision * 100) + "%"), el("td", {}, Math.round(c.recall * 100) + "%"))); });
  body.append(el("div", { class: "scroll-x" }, t));

  const cols = r.columns.filter((c) => r.labels.includes(c) || r.labels.some((a) => r.matrix[a][c]));
  const heat = el("table", { class: "heat", style: "margin-top:8px" }, el("thead", {}, el("tr", {}, el("th", {}), ...cols.map((c) => el("th", { title: c }, (LANG[c] ? LANG[c].short : c).slice(0, 5))))), el("tbody", {}));
  r.labels.forEach((a) => {
    const tr = el("tr", {}, el("th", { class: "rl" }, a));
    cols.forEach((c) => {
      const v = r.matrix[a][c], total = r.per_class[a].files || 1;
      const color = a === c ? "var(--accent)" : "var(--warn)";
      tr.append(el("td", { title: `${a} -> ${c}: ${v}`, style: v ? `background:color-mix(in srgb, ${color} ${Math.round(18 + 62 * v / total)}%, transparent)` : "" }, v ? String(v) : "·"));
    });
    heat.tBodies[0].append(tr);
  });
  body.append(el("h3", { style: "margin-top:20px" }, "Confusion matrix"), el("p", { class: "sub" }, "Rows are the real language, columns are what LangX answered. Blue on the diagonal is correct; amber is a mix-up."), el("div", { class: "scroll-x" }, heat));
  if (r.mistakes.length) {
    body.append(el("h3", { style: "margin-top:20px" }, "Files it got wrong"));
    r.mistakes.forEach((m) => body.append(el("div", { class: "note warn" }, `${m.file}: said ${m.predicted} (${m.confidence} confidence)`)));
  }
  body.append(el("div", { style: "margin-top:14px" }, el("button", { class: "btn small", onclick: runAccuracy }, "Run again")));
}
$("accRun").addEventListener("click", runAccuracy);

/* ---------------- languages ---------------- */
function renderLangGrid() {
  const g = clear($("langGrid"));
  LANGS.forEach((l) => g.append(el("div", { class: "card lang-card" },
    el("div", { class: "top" }, el("div", { class: "dot", style: `background:${l.color}` }, l.short), el("h3", {}, l.name)),
    el("div", { class: "chips" }, ...(l.extensions.length ? l.extensions.map((x) => el("span", { class: "tag" }, x)) : [el("span", { class: "sub" }, "no extension")])),
    el("button", { class: "btn small", onclick: () => { location.hash = "#detect"; setCode(l.sample, null, `Sample: ${l.name}`); } }, "Try the sample"))));
}

/* ---------------- start ---------------- */
(async function init() {
  try {
    const info = await api("/api/info");
    LANGS = info.languages;
    LANG = Object.fromEntries(LANGS.map((l) => [l.name, l]));
  } catch (e) { /* the offline banner is already showing */ }
  buildSamples(); updateGutter(); route();
})();
