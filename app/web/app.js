"use strict";
// Shared parts: language, status, translation, and the transcript box. Loaded first.
const UI_VERSION = "1.0.0";
const CLOUD_PRICE = 0.006;                                // US dollars per minute, gpt-4o-transcribe, OpenAI price list, December 2026
const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const strip = t => t.replace(/[ً-ْٰ]/g, "");
const store = {
  get: k => { try { return localStorage.getItem("mushakkal." + k); } catch { return null; } },
  set: (k, v) => { try { localStorage.setItem("mushakkal." + k, v); } catch {} },
};
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}
function dur(s) {                                         // 75 -> 1:15
  s = Math.round(s);
  const two = n => String(n).padStart(2, "0"), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
  return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`;
}

/* ---------- language, brand, tabs ---------- */
let lang = store.get("lang") === "en" ? "en" : "ar";
const t = (key, vars = {}) => I18N[lang][key].replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
const docs = new Set();
const onLang = [];                                        // other scripts add what they must redraw
let lastStatus = ["connecting", {}, "loading"];
const onStatus = [];

function applyLang() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i18n]").forEach(e => e.textContent = t(e.dataset.i18n));
  document.querySelectorAll("[data-i18n-ph]").forEach(e => e.placeholder = t(e.dataset.i18nPh));
  document.title = `${BRAND.name[lang]} · ${BRAND.author[lang]}`;
  $("brandName").textContent = BRAND.name[lang];
  $("brandAuthor").textContent = BRAND.author[lang];
  $("brandAuthor").href = BRAND.authorUrl;
  $("brandLinks").replaceChildren(...BRAND.links.flatMap((l, i) => {
    const a = el("a", { href: l.url, textContent: l.label, target: "_blank", rel: "noopener" });
    return i ? [" · ", a] : [a];
  }));
  $("version").textContent = "v" + UI_VERSION;
  $("langBtn").textContent = lang === "ar" ? "English" : "العربية";
  setStatus(...lastStatus);
  docs.forEach(d => d.labels());
  onLang.forEach(f => f());
}
function setStatus(key, vars = {}, kind = "ready") {
  lastStatus = [key, vars, kind];
  $("statusText").textContent = t(key, vars);
  $("status").className = "status " + kind;
  onStatus.forEach(f => f());
}
$("langBtn").onclick = () => { lang = lang === "ar" ? "en" : "ar"; store.set("lang", lang); applyLang(); };

const onTab = {};
function showTab(name) {
  for (const b of document.querySelectorAll("nav button")) {
    b.classList.toggle("active", b.dataset.tab === name);
    $("tab-" + b.dataset.tab).hidden = b.dataset.tab !== name;
  }
  onTab[name]?.();
}
document.querySelectorAll("nav button").forEach(b => b.onclick = () => showTab(b.dataset.tab));

/* ask("question") -> true/false;  ask("question", "value") -> text or null */
function ask(question, value) {
  const d = $("ask"), input = d.querySelector("input"), [ok, no] = d.querySelectorAll("button");
  d.querySelector("p").textContent = question;
  input.hidden = value === undefined;
  input.value = value ?? "";
  ok.textContent = t("ok");
  no.textContent = t("back");
  no.onclick = () => d.close("");
  d.returnValue = "";
  d.showModal();
  if (!input.hidden) input.select();
  return new Promise(done => d.onclose = () => {
    const yes = d.returnValue === "ok";
    done(value === undefined ? yes : yes && input.value.trim() ? input.value.trim() : null);
  });
}

/* ---------- talking to the app ---------- */
let ready = false;
const onReady = [];
async function api(url, method = "GET", body) {
  const raw = body instanceof ArrayBuffer;
  let r;
  try { r = await fetch(url, { method, body: body && !raw ? JSON.stringify(body) : body, headers: body && !raw ? { "Content-Type": "application/json" } : {} }); }
  catch { throw new Error(t("lost")); }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
  return r.json();
}
const post = (url, body) => api(url, "POST", body);
const oops = e => setStatus("error", { e: e.message }, "bad");

async function watch() {
  let t0 = Date.now(), phase = "";
  const set = v => { if (ready !== v) { ready = v; onReady.forEach(f => f()); } };
  for (;;) {
    try {
      const h = await (await fetch("/api/health")).json();
      if (h.version !== UI_VERSION) { set(false); return setStatus("restart", {}, "bad"); }
      if (h.phase !== phase) { phase = h.phase; t0 = Date.now(); }
      if (phase === "error") return setStatus("loadFailed", { e: h.error }, "bad");
      if (phase === "ready") {
        if (!ready) { setStatus(h.device === "cpu" ? "onCpu" : "onGpu"); set(true); }
      } else if (phase === "downloading") setStatus("downloading", { p: h.percent }, "loading");
      else setStatus("loading", { s: Math.round((Date.now() - t0) / 1000) }, "loading");
    } catch { phase = ""; set(false); setStatus("noApp", {}, "bad"); }
    await sleep(ready ? 5000 : 1000);
  }
}

/* graphics card or processor: shown only when there is a choice */
let devs = { choices: [] };
function drawDevice() {
  $("device").hidden = !ready || devs.choices.length < 2;
  $("device").title = t("deviceHint");
  $("device").replaceChildren(...devs.choices.map(d => new Option(t(d === "cpu" ? "useCpu" : "useGpu"), d)));
  $("device").value = devs.device;
}
onReady.push(async () => { if (ready) { try { devs = await api("/api/device"); } catch {} } drawDevice(); });
onLang.push(drawDevice);
$("device").onchange = async () => {
  try { await post("/api/device", { device: $("device").value }); ready = false; onReady.forEach(f => f()); setStatus("loading", { s: 0 }, "loading"); }
  catch (e) { oops(e); drawDevice(); }
};

/* ---------- translation: Chrome's own translator, on this device ---------- */
const TR_LANGS = ["en", "fr", "es", "de", "tr", "id", "ur", "hi"];
let translator = null;
$("trField").hidden = !("Translator" in self);
onLang.push(() => {
  const keep = $("trLang").value || "";
  const names = new Intl.DisplayNames([lang], { type: "language" });
  $("trLang").replaceChildren(new Option(t("trNone"), ""), ...TR_LANGS.map(l => new Option(names.of(l), l)));
  $("trLang").value = keep;
});
async function setTranslation(target) {
  translator?.destroy?.();
  translator = null;
  docs.forEach(d => d.clearTranslation());
  if (!target) return;
  const before = lastStatus;
  try {
    const pair = { sourceLanguage: "ar", targetLanguage: target };
    const can = await Promise.race([Translator.availability(pair), sleep(6000).then(() => "unavailable")]);   // some browsers never answer
    if (can === "unavailable") throw new Error(t("trUnavailable"));
    if (can !== "available") setStatus("trDownload", { p: 0 }, "loading");
    translator = await Translator.create({ ...pair, monitor: m => m.addEventListener("downloadprogress", e => setStatus("trDownload", { p: Math.round(e.loaded * 100) }, "loading")) });
    if (lastStatus[0] === "trDownload") setStatus(...before);
    docs.forEach(d => d.translate());
  } catch (e) { $("trLang").value = ""; oops(e); }
}
$("trLang").onchange = () => setTranslation($("trLang").value);

/* ---------- a transcript: editable text, saved in the history, copy / txt / srt ---------- */
const stamp = s => new Date(Math.round(s * 1000)).toISOString().slice(11, 23).replace(".", ",");
class Doc {
  /* kind: "live", "file" or "history" */
  constructor(parent, name, kind) {
    Object.assign(this, { segs: [], name, kind, id: null, info: null, abort: null, work: 0, heard: 0, saving: Promise.resolve() });
    this.el = el("div", { className: "doc " + kind });
    this.el.innerHTML = `<div class="head"><b></b><span class="info"></span></div><div class="text"></div>
      <div class="tr" dir="auto" hidden></div>
      <div class="tools row"><button class="small" data-a="copy"></button><button class="small" data-a="copyTr"></button><button class="small" data-a="txt"></button>
      <button class="small" data-a="srt"></button><button class="small ghost" data-a="end"></button><span class="hint"></span></div>`;
    this.text = this.el.querySelector(".text");
    this.trBox = this.el.querySelector(".tr");
    this.el.querySelector(".head").hidden = kind !== "file";
    this.el.querySelector("b").textContent = name;
    this.el.querySelectorAll("button").forEach(b => b.onclick = () => this[b.dataset.a](b));
    docs.add(this);
    this.labels();
    kind === "file" ? parent.prepend(this.el) : parent.append(this.el);
  }
  labels() {
    const b = a => this.el.querySelector(`[data-a=${a}]`);
    ["copy", "copyTr", "txt", "srt"].forEach(a => b(a).textContent = t(a));
    b("end").textContent = t(this.kind === "live" ? "newSession" : this.abort ? "cancel" : "hide");
    this.text.dataset.ph = this.kind === "live" ? t("livePh") : "";
    this.el.querySelector(".hint").textContent = t("editHint");
    if (this.info) this.setInfo(...this.info);
    this.tools();
  }
  tools() {
    const has = this.segs.some(s => s.text);
    this.el.querySelectorAll(".tools > :not([data-a=end])").forEach(e => e.hidden = !has);
    this.el.querySelector("[data-a=copyTr]").hidden = !has || !translator;
    this.el.querySelector("[data-a=end]").hidden = this.kind === "history" || (this.kind === "live" && (!has || !!this.busy));
  }
  setInfo(key, vars = {}, bad = false) {
    this.info = [key, vars, bad];
    const i = this.el.querySelector(".info");
    i.textContent = t(key, vars);
    i.classList.toggle("bad", bad);
  }
  add(start = 0) {                                        // a grey placeholder that becomes final text later
    const s = { text: "", start, end: start, el: el("span", { className: "seg interim", textContent: "…" }), tr: el("span") };
    s.el.oninput = () => { s.text = s.el.textContent.trim(); this.save(); };
    s.el.onblur = () => this.translate(s);
    s.el.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); s.el.blur(); } };
    s.el.onpaste = e => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain").replace(/\s+/g, " ")); };
    this.segs.push(s);
    this.text.append(s.el, " ");
    this.trBox.append(s.tr, " ");
    this.bottom();
    return s;
  }
  set(s, text) {
    if (!text) return this.drop(s);
    s.text = text;
    this.paint(s); this.tools(); this.bottom(); this.translate(s);
    if (this.kind === "live") this.save();
  }
  paint(s) {
    const show = $("showTashkeel").checked;
    s.el.className = "seg";
    s.el.textContent = show ? s.text : strip(s.text);
    show ? s.el.setAttribute("contenteditable", "true") : s.el.removeAttribute("contenteditable");
  }
  drop(s) {
    for (const e of [s.el, s.tr]) { e.nextSibling?.remove(); e.remove(); }
    this.segs = this.segs.filter(x => x !== s);
    if (!this.segs.length) this.text.textContent = this.trBox.textContent = "";
    this.tools();
  }
  bottom() { for (const b of [this.text, this.trBox]) b.scrollTop = b.scrollHeight; }
  async translate(one) {
    if (!translator) return;
    this.trBox.hidden = false;
    for (const s of one ? [one] : this.segs) {
      const plain = strip(s.text);
      if (!plain || s.trOf === plain) continue;
      s.trOf = plain;
      try { s.tr.textContent = await translator.translate(plain); } catch { s.trOf = null; }
      this.onTranslated?.();
    }
    this.tools(); this.bottom();
  }
  clearTranslation() { this.trBox.hidden = true; this.segs.forEach(s => { s.tr.textContent = ""; s.trOf = null; }); this.tools(); }

  plainSegs() { return this.segs.filter(s => s.text).map(({ text, start, end }) => ({ text, start, end })); }
  save(now = false) {                                     // into the history; waits a moment so typing does not save every letter
    clearTimeout(this.timer);
    const go = () => this.saving = this.saving.then(async () => {
      const segments = this.plainSegs(), times = this.kind === "live" ? { audio_seconds: this.heard, work_seconds: this.work } : {};
      if (this.id) await api("/api/sessions/" + this.id, "PATCH", { segments, ...times });
      else if (this.kind === "live" && segments.length) this.id = (await post("/api/sessions", { title: this.name, source: "live", mode: $("mode").value, segments, ...times })).id;
    }).catch(oops);
    if (now) return go();
    this.timer = setTimeout(go, 1200);
  }
  final() {
    const show = $("showTashkeel").checked;
    return this.plainSegs().map(s => ({ ...s, text: show ? s.text : strip(s.text) }));
  }
  copy(b) { return copyText(b, this.final().map(s => s.text).join(" ")); }
  copyTr(b) { return copyText(b, this.segs.map(s => s.tr.textContent).filter(Boolean).join(" ")); }
  file(ext, body) {
    const a = el("a", { href: URL.createObjectURL(new Blob(["﻿" + body], { type: "text/plain" })), download: this.name.replace(/\.[a-z0-9]{2,4}$/i, "").replace(/[\\/:*?"<>|]/g, "-") + ext });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  txt() { this.file(".txt", this.final().map(s => s.text).join(" ")); }
  srt() { this.file(".srt", this.toSrt()); }
  toSrt() {                                               // same method as to_srt() in audio.py
    const cues = [];
    for (const s of this.final()) {
      const w = s.text.split(/\s+/), parts = [];
      for (let i = 0; i < w.length; i += 9) parts.push(w.slice(i, i + 9).join(" "));
      const size = parts.map(p => strip(p).length || 1), sum = size.reduce((a, b) => a + b, 0);
      let at = s.start;
      parts.forEach((p, i) => {
        const to = at + (s.end - s.start) * size[i] / sum;
        cues.push(`${cues.length + 1}\n${stamp(at)} --> ${stamp(to)}\n${p}\n`);
        at = to;
      });
    }
    return cues.join("\n");
  }
  async end() {
    if (this.abort) return this.abort.abort();
    if (this.kind === "live") {                           // start a new session: this one is already in the history
      await this.save(true);
      [...this.segs].forEach(s => this.drop(s));
      Object.assign(this, { id: null, work: 0, heard: 0 });
      return;
    }
    this.close();
  }
  forget() {                                              // deleted from the history: it must not be saved again
    clearTimeout(this.timer);
    Object.assign(this, { id: null, work: 0, heard: 0 });
    if (this.kind !== "live") this.close();
    else if (!this.busy) [...this.segs].forEach(s => this.drop(s));
  }
  close() { docs.delete(this); this.el.remove(); }
}
async function copyText(button, text) {
  const label = button.textContent;
  try { await navigator.clipboard.writeText(text); button.textContent = t("copied"); } catch { button.textContent = t("copyFailed"); }
  setTimeout(() => button.textContent = label, 1500);
}
$("showTashkeel").onchange = () => docs.forEach(d => d.segs.forEach(s => s.text && d.paint(s)));

addEventListener("load", () => { applyLang(); showTab("work"); watch(); });
