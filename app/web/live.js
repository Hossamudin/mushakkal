"use strict";
// Live mode and recording: microphone, computer sound (a video or a meeting), or both.
const FRAME = 2048;
let session = null, recorder = null, clockT0 = 0, pip = null;
const liveDoc = new Doc($("liveDoc"), "", "live");

function buttons() {
  $("liveBtn").disabled = !ready || !!recorder;
  $("recBtn").disabled = !ready || !!session;
  $("source").disabled = !!session || !!recorder;
  $("liveLabel").textContent = t(session ? "stopLive" : "live");
  $("liveBtn").classList.toggle("on", !!session);
  $("recLabel").textContent = t(recorder ? "stopRecord" : "record");
  $("recBtn").classList.toggle("on", !!recorder);
  liveDoc.busy = !!session;
  liveDoc.tools();
  captions();
}
setInterval(() => $("clock").textContent = session || recorder ? dur((Date.now() - clockT0) / 1000) : "", 500);
const when = () => { const d = new Date(), two = n => String(n).padStart(2, "0"); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}.${two(d.getMinutes())}`; };

/* ---------- where the sound comes from ---------- */
function sourceChanged() {
  $("micField").hidden = $("source").value === "computer";
  $("srcHint").hidden = $("source").value === "mic";
}
$("source").onchange = sourceChanged;
if (!navigator.mediaDevices?.getDisplayMedia) $("source").parentElement.hidden = true;

async function listMics() {
  const keep = $("mic").value || store.get("mic") || "";
  const all = await (navigator.mediaDevices?.enumerateDevices() ?? []);
  const devs = all.filter(d => d.kind === "audioinput" && d.deviceId && !["default", "communications"].includes(d.deviceId));
  $("mic").replaceChildren(new Option(t("defaultMic"), ""), ...devs.map((d, i) => new Option(d.label || t("micN", { n: i + 1 }), d.deviceId)));
  if (devs.some(d => d.deviceId === keep)) $("mic").value = keep;
}
navigator.mediaDevices?.addEventListener?.("devicechange", () => listMics().catch(() => {}));
$("mic").onchange = () => { store.set("mic", $("mic").value); if (session || recorder) setStatus("micNext"); };

const WORKLET = `registerProcessor("cap", class extends AudioWorkletProcessor {
  constructor() { super(); this.b = new Float32Array(${FRAME}); this.n = 0; }
  process([c]) {
    if (c && c.length) for (let i = 0; i < c[0].length; i++) {
      let s = 0; for (const ch of c) s += ch[i];
      this.b[this.n++] = s / c.length;
      if (this.n === ${FRAME}) { this.port.postMessage(this.b.slice()); this.n = 0; }
    }
    return true;
  } });`;

async function openSound(onFrame, onEnded) {
  const source = $("source").value, streams = [], names = [];
  const stopAll = () => streams.forEach(s => s.getTracks().forEach(x => x.stop()));
  let ctx;
  try {
    if (source !== "mic") {                               // first: the browser wants a fresh click for this window
      let s;
      try { s = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false }, systemAudio: "include" }); }
      catch (e) { e.computer = true; throw e; }
      streams.push(s);
      if (!s.getAudioTracks().length) throw Object.assign(new Error(), { computer: true, name: "NoSound" });
      names.push(t("srcComputer"));
      s.getTracks().forEach(x => x.addEventListener("ended", () => onEnded()));
    }
    if (source !== "computer") {
      if (!navigator.mediaDevices) throw new DOMException("", "NotAllowedError");
      const id = $("mic").value;
      const s = await navigator.mediaDevices.getUserMedia({ audio: { ...(id ? { deviceId: { exact: id } } : {}), echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      streams.push(s);
      names.push(s.getAudioTracks()[0].label);
      listMics().catch(() => {});
    }
    ctx = new AudioContext();
    await ctx.resume();
    const url = URL.createObjectURL(new Blob([WORKLET], { type: "text/javascript" }));
    await ctx.audioWorklet.addModule(url);
    URL.revokeObjectURL(url);
  } catch (e) { stopAll(); ctx?.close(); throw e; }

  const node = new AudioWorkletNode(ctx, "cap"), mix = ctx.createMediaStreamDestination();
  for (const s of streams) {
    const src = ctx.createMediaStreamSource(new MediaStream(s.getAudioTracks()));
    src.connect(node);
    src.connect(mix);
  }
  node.connect(ctx.destination);                          // it outputs silence; this keeps it running
  const m = { stream: mix.stream, sr: ctx.sampleRate, peak: 0, label: names.join(" + "), source, t0: Date.now(), warned: false };
  clockT0 = Date.now();
  node.port.onmessage = ({ data: f }) => {
    let s = 0;
    for (const x of f) s += x * x;
    const rms = Math.sqrt(s / f.length);
    m.peak = Math.max(m.peak, rms);
    $("level").style.width = Math.min(100, Math.sqrt(rms) * 220) + "%";
    if (m.warned && m.peak >= 0.002) { m.warned = false; setStatus(...listening(m)); }
    else if (!m.warned && m.peak < 0.002 && Date.now() - m.t0 > (source === "mic" ? 4000 : 15000)) { m.warned = true; setStatus(source === "mic" ? "silentMic" : "silentComputer", { m: m.label }, "bad"); }
    onFrame?.(f, rms);
  };
  m.close = async () => { node.port.onmessage = null; stopAll(); await ctx.close(); $("level").style.width = 0; };
  return m;
}
const listening = m => m.source === "computer" ? ["capWait"] : ["listening", { m: m.label }];
function soundError(e) {
  const key = e.computer ? (e.name === "NoSound" ? "shareNoSound" : "shareCancelled")
    : { NotAllowedError: "micDenied", NotFoundError: "micNone", OverconstrainedError: "micGone", NotReadableError: "micBusy" }[e.name] || "micOther";
  setStatus(key, { e: e.message }, "bad");
}

/* ---------- live: cut on pauses, grey preview while talking, final text after each pause ---------- */
const PAUSE = 0.7, PREROLL = 0.35, MIN_SPEECH = 0.25, MAX_LEN = 14;                       // seconds
function toPcm(frames) {
  const out = new Int16Array(frames.length * FRAME);
  let o = 0;
  for (const f of frames) for (const x of f) out[o++] = Math.max(-1, Math.min(1, x)) * 32767;
  return out.buffer;
}
let liveQueue = Promise.resolve();
class Live {
  constructor() {
    Object.assign(this, { noise: 0.004, pre: [], pending: 0, clock: 0, every: 1200, heard: false, busy: false });
    this.base = Math.max(0, ...liveDoc.segs.map(s => s.end));
    this.reset();
  }
  reset() { this.buf = []; this.rms = []; this.speech = this.quiet = 0; this.seg = null; }
  get dt() { return FRAME / this.mic.sr; }
  begin(back) { this.heard = true; this.last = performance.now(); return liveDoc.add(this.base + Math.max(0, this.clock - back)); }
  frame(f, r) {
    if (!this.mic) return;
    this.clock += this.dt;
    const talking = r > Math.max(0.004, this.noise * 2.5);
    if (!talking) this.noise = Math.min(0.02, this.noise * 0.95 + r * 0.05);
    if (!this.seg) {
      this.pre.push(f);
      if (this.pre.length * this.dt > PREROLL) this.pre.shift();
      if (talking) {
        this.buf = this.pre; this.rms = this.buf.map(() => 1); this.pre = [];
        this.speech = this.dt;
        this.seg = this.begin(this.buf.length * this.dt);
      }
      return;
    }
    this.buf.push(f);
    this.rms.push(r);
    if (talking) { this.speech += this.dt; this.quiet = 0; } else this.quiet += this.dt;
    const n = this.buf.length;
    if (this.quiet >= PAUSE) { this.close(); this.reset(); }
    else if (n * this.dt >= MAX_LEN) {                    // no pause: cut at the quietest moment of the last 4 s
      let cut = n - 1;
      for (let i = n - Math.floor(4 / this.dt); i < n; i++) if (this.rms[i] < this.rms[cut]) cut = i;
      const rest = this.buf.slice(cut), rms = this.rms.slice(cut);
      this.finish(this.buf.slice(0, cut), this.seg);
      this.reset();
      this.buf = rest; this.rms = rms; this.speech = rest.length * this.dt;
      this.seg = this.begin(this.speech);
    } else if (performance.now() - this.last > this.every) this.preview();
  }
  close() { if (this.seg) this.speech >= MIN_SPEECH ? this.finish(this.buf, this.seg) : liveDoc.drop(this.seg); }
  finish(frames, s) {
    const url = `/api/live?sr=${this.mic.sr}&mode=${$("mode").value}`, length = frames.length * this.dt;
    this.pending++;
    s.end = s.start + length;
    liveQueue = liveQueue.then(async () => {
      try {
        const j = await post(url, toPcm(frames));
        liveDoc.work += j.seconds;
        liveDoc.heard += length;
        liveDoc.set(s, j.text);
      } catch (e) { liveDoc.drop(s); oops(e); }
      finally { this.pending--; captions(); }
    });
  }
  async preview() {                                       // skipped while final text is waiting; slower on slow computers
    if (this.busy || this.pending || !this.seg || this.every > 8000) return;
    this.busy = true;
    this.last = performance.now();
    const s = this.seg;
    try {
      const j = await post(`/api/live?sr=${this.mic.sr}&mode=preview`, toPcm(this.buf));
      this.every = Math.max(1200, j.seconds * 2500);
      if (!s.text && j.text) { s.el.textContent = j.text; liveDoc.bottom(); captions(); }
    } catch {} finally { this.busy = false; }
  }
  async stop() { await this.mic.close(); this.close(); this.reset(); await liveQueue; await liveDoc.save(true); }
}
async function stopLive() {
  const s = session;
  if (!s || s.stopping) return;
  s.stopping = true;
  $("liveBtn").disabled = true;
  setStatus("finishing", {}, "loading");
  try { await s.stop(); } catch (e) { oops(e); }
  session = null;
  if (!s.heard) setStatus(s.mic.source === "computer" ? "silentComputer" : "nothing", {}, "bad");
  else if (lastStatus[2] !== "bad") setStatus("stopped", { a: dur(liveDoc.heard), s: dur(liveDoc.work) });
  buttons();
}
$("liveBtn").onclick = async () => {
  if (session) return stopLive();
  $("liveBtn").disabled = true;
  try {
    const s = new Live();
    if (!liveDoc.id && !liveDoc.segs.length) liveDoc.name = t("liveTitle", { d: when() });
    s.mic = await openSound((f, r) => s.frame(f, r), stopLive);
    session = s;
    setStatus(...listening(s.mic));
  } catch (e) { session = null; soundError(e); }
  buttons();
};

/* ---------- record, then transcribe ---------- */
$("recBtn").onclick = async () => {
  if (recorder) return recorder.stop();
  $("recBtn").disabled = true;
  try {
    const m = await openSound(null, () => recorder?.stop()), chunks = [], r = new MediaRecorder(m.stream);
    r.ondataavailable = e => chunks.push(e.data);
    r.onstop = async () => {
      recorder = null;
      await m.close();
      buttons();
      if (m.peak < 0.002) return setStatus("silentMic", { m: m.label }, "bad");
      setStatus("ready");
      addFile(new Blob(chunks, { type: r.mimeType }), `${t("recTitle", { d: when() })}.${r.mimeType.includes("mp4") ? "mp4" : "webm"}`, "recording");
    };
    r.start();
    recorder = r;
    setStatus("recording", { m: m.label });
  } catch (e) { recorder = null; soundError(e); }
  buttons();
};

/* ---------- floating captions: a small window that stays on top of a video or a meeting ---------- */
function captions() {
  if (!pip) return;
  const last = liveDoc.segs.filter(s => !session || s.start >= session.base).slice(-2);
  pip.document.getElementById("ar").textContent = last.map(s => s.el.textContent).join(" ");
  pip.document.getElementById("tr").textContent = translator ? last.map(s => s.tr.textContent).join(" ") : "";
  const st = pip.document.getElementById("st"), bad = lastStatus[2] === "bad";   // never an empty window: say what is happening
  st.hidden = !bad && last.some(s => !["", "…"].includes(s.el.textContent));
  st.dir = document.documentElement.dir;
  st.className = bad ? "bad" : "";
  st.textContent = bad || lastStatus[2] === "loading" ? $("statusText").textContent
    : t(!session ? "capStart" : session.mic.source === "mic" ? "capMic" : "capWait");
  const go = pip.document.getElementById("go");
  go.hidden = !ready || !!session || !!recorder || $("liveBtn").disabled;
  go.textContent = t("capGo");
  pip.scrollTo(0, 1e6);
}
liveDoc.onTranslated = captions;
onStatus.push(captions);
$("floatBtn").hidden = !("documentPictureInPicture" in self);
function listenToVideo() {
  if (!ready || session || recorder || $("liveBtn").disabled) return;
  if ($("source").value === "mic") { $("source").value = "computer"; sourceChanged(); }
  $("liveBtn").onclick();
}
$("floatBtn").onclick = async () => {                     // one button does it all: listen to the video and show the text over it
  if (pip && session) return pip.close();
  if (!pip) try {                                         // first this window, then the share question: both at once makes Chrome cancel the share
    pip = await documentPictureInPicture.requestWindow({ width: 720, height: 190 });
    pip.document.head.append(el("link", { rel: "stylesheet", href: new URL("styles.css", location.href).href }));
    pip.document.body.className = "captions";
    pip.document.body.append(el("div", { id: "ar", dir: "rtl" }), el("div", { id: "tr", dir: "auto" }), el("div", { id: "st" }), el("button", { id: "go", className: "primary", onclick: listenToVideo }));
    pip.addEventListener("pagehide", () => pip = null);
    captions();
  } catch (e) { pip = null; return oops(e); }
  listenToVideo();
};

addEventListener("beforeunload", e => { if (session || recorder) e.preventDefault(); });
onReady.push(buttons);
onLang.push(buttons, () => listMics().catch(() => {}));
sourceChanged();
