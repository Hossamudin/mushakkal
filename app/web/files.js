"use strict";
// Dropped files, and whole folders that run by themselves.
let fileQueue = Promise.resolve();
function addFile(blob, name, source = "file") {
  const doc = new Doc($("results"), name, "file"), mode = $("mode").value;
  doc.abort = new AbortController();
  doc.setInfo("waiting");
  doc.labels();
  fileQueue = fileQueue.then(() => runFile(doc, blob, name, mode, source)).finally(() => { doc.abort = null; doc.labels(); });
}
const speed = r => (r.audio_seconds / Math.max(r.seconds, 0.1)).toFixed(1);
async function runFile(doc, blob, name, mode, source) {
  let done = false, p = 0;
  const t0 = Date.now(), tick = () => doc.setInfo("working", { p, s: dur((Date.now() - t0) / 1000) });
  const line = m => {
    if (m.error) throw new Error(m.error);
    if (m.segment) {
      const s = doc.add(m.segment.start);
      s.end = m.segment.end;
      doc.set(s, m.segment.text);
      p = Math.round(m.segment.progress * 100);
    }
    if (m.done) {
      done = true;
      doc.id = m.done.id ?? null;
      m.done.text ? doc.setInfo("done", { s: dur(m.done.seconds), a: dur(m.done.audio_seconds), x: speed(m.done) }) : doc.setInfo("noSpeech", {}, true);
    }
  };
  let timer;
  try {
    doc.abort.signal.throwIfAborted();
    tick();
    timer = setInterval(tick, 1000);
    const r = await fetch(`/api/transcribe?name=${encodeURIComponent(name)}&mode=${mode}&source=${source}`, { method: "POST", body: blob, signal: doc.abort.signal });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = "";
    for (;;) {
      const { value, done: end } = await reader.read();
      if (end) break;
      const parts = (rest + value).split("\n");
      rest = parts.pop();
      parts.filter(Boolean).forEach(x => line(JSON.parse(x)));
    }
    if (!done) throw new TypeError();
  } catch (e) {
    if (e.name === "AbortError") doc.setInfo("cancelled");
    else doc.setInfo("error", { e: e instanceof TypeError ? t("lost") : e.message }, true);
  } finally { clearInterval(timer); }
}
$("fileBtn").onclick = () => $("file").click();
$("file").onchange = e => { [...e.target.files].forEach(f => addFile(f, f.name)); e.target.value = ""; };
["dragover", "drop"].forEach(ev => addEventListener(ev, e => e.preventDefault()));
["dragenter", "dragover"].forEach(ev => $("drop").addEventListener(ev, () => $("drop").classList.add("over")));
["dragleave", "drop"].forEach(ev => $("drop").addEventListener(ev, () => $("drop").classList.remove("over")));
$("drop").addEventListener("drop", e => { if (ready) [...e.dataTransfer.files].forEach(f => addFile(f, f.name)); });

/* ---------- a whole folder ---------- */
let job = { running: false };
function drawJob() {
  $("batchGo").disabled = !ready;
  $("batchGo").textContent = t(job.running ? "stopLive" : "batchGo");
  $("batchGo").classList.toggle("on", !!job.running);
  $("batchPath").disabled = $("batchPick").disabled = !!job.running;
  $("batchStatus").hidden = !job.total;
  if (!job.total) return;
  const finished = job.done + job.skipped + job.failed.length;
  $("batchBar").style.width = 100 * (finished + (job.running ? job.progress : 0)) / job.total + "%";
  const time = dur((job.finished || Date.now() / 1000) - job.started);
  let text = t(job.running ? "batchRunning" : job.stopped ? "batchStopped" : "batchDone", { d: finished, n: job.total, s: time });
  if (job.skipped) text += " · " + t("batchSkipped", { n: job.skipped });
  if (job.audio_seconds) text += " · " + t("batchAudio", { a: dur(job.audio_seconds) });
  if (job.running && job.seconds_left) text += " · " + t("batchLeft", { s: dur(job.seconds_left) });
  $("batchText").textContent = text;
  $("batchNow").replaceChildren(...job.current ? [el("bdi", { textContent: job.current }), ` · ${Math.round(job.progress * 100)}%`] : [job.running ? "" : t("batchWhere")]);
  $("batchFailed").hidden = !job.failed.length;
  $("batchFailed").firstElementChild.textContent = t("batchFailed", { n: job.failed.length });
  $("batchFailed").lastElementChild.replaceChildren(...job.failed.map(f => el("li", { textContent: `${f.file}: ${f.error}` })));
}
let polling = false;
async function pollJob() {
  if (polling) return;
  polling = true;
  try { do { job = await api("/api/batch"); drawJob(); if (job.running) await sleep(1500); } while (job.running); } catch {}
  polling = false;
}
$("batchGo").onclick = async () => {
  $("batchGo").disabled = true;
  try {
    if (job.running) await post("/api/batch/stop");
    else job = await post("/api/batch", { folder: $("batchPath").value, mode: $("mode").value, subfolders: $("batchSub").checked, save_files: $("batchSave").checked });
    store.set("folder", $("batchPath").value);
  } catch (e) { oops(e); }
  drawJob();
  pollJob();
};
$("batchPick").onclick = async () => {
  $("batchPick").disabled = true;
  try { $("batchPath").value = (await post("/api/pick-folder")).folder || $("batchPath").value; } catch { oops(new Error(t("batchPaste"))); }
  $("batchPick").disabled = false;
};
$("batchPath").value = store.get("folder") || "";
onReady.push(() => { $("fileBtn").disabled = !ready; drawJob(); if (ready) pollJob(); });
onLang.push(drawJob);
