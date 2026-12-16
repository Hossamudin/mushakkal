"use strict";
// History: search, folders, rename, move, delete, and what was saved.
let folder = "", shown = { sessions: [], folders: [], totals: { count: 0 } };

async function loadHistory() {
  try { shown = await api(`/api/library?q=${encodeURIComponent($("search").value)}&folder=${folder}`); drawHistory(); } catch (e) { oops(e); }
}
async function change(url, method, body) {
  try { await api(url, method, body); } catch (e) { oops(e); }
  await loadHistory();
}
function drawHistory() {
  if ($("tab-history").hidden) return;
  const { totals } = shown, minutes = totals.audio_seconds / 60;
  $("totals").replaceChildren(...(totals.count ? [
    ["sumCount", totals.count], ["sumAudio", dur(totals.audio_seconds)], ["sumWork", dur(totals.work_seconds)],
    ["sumSaved", "$" + (minutes * CLOUD_PRICE).toFixed(2)],
  ].map(([k, v]) => el("div", { title: t(k + "Hint") }, el("b", { textContent: v }), el("span", { textContent: t(k) }))) : []));

  const chip = (id, label) => el("button", { className: "small" + (folder === String(id) ? " active" : ""), textContent: label, onclick: () => { folder = String(id); loadHistory(); } });
  $("folders").replaceChildren(chip("", t("allFolders")), ...shown.folders.map(f => chip(f.id, `${f.name} (${f.count})`)), chip("none", t("noFolder")));
  const current = shown.folders.find(f => String(f.id) === folder);
  if (current) $("folders").append(
    el("button", { className: "small ghost", textContent: t("renameFolder"), onclick: async () => { const n = await ask(t("folderName"), current.name); if (n) change("/api/folders/" + current.id, "PATCH", { name: n }); } }),
    el("button", { className: "small ghost", textContent: t("deleteFolder"), onclick: async () => { if (await ask(t("deleteFolderAsk", { n: current.name }))) { folder = ""; change("/api/folders/" + current.id, "DELETE"); } } }));

  docs.forEach(d => { if (d.kind === "history") d.close(); });
  $("items").replaceChildren(...(shown.sessions.length ? shown.sessions.map(drawItem) : [el("p", { className: "hint", textContent: t($("search").value ? "noResults" : "emptyHistory") })]));
}
function drawItem(s) {
  const date = new Date(s.created * 1000).toLocaleString(lang === "ar" ? "ar-u-nu-latn" : "en-GB", { dateStyle: "medium", timeStyle: "short" });
  const move = el("select", { title: t("moveTo") }, new Option(t("noFolder"), ""), ...shown.folders.map(f => new Option(f.name, f.id)), new Option(t("newFolder"), "new"));
  move.value = s.folder_id ?? "";
  move.onchange = async () => {
    let id = move.value;
    if (id === "new") {
      const n = await ask(t("folderName"), "");
      if (!n) return move.value = s.folder_id ?? "";
      try { id = (await post("/api/folders", { name: n })).id; } catch (e) { return oops(e); }
    }
    change("/api/sessions/" + s.id, "PATCH", { folder_id: id ? Number(id) : null });
  };
  const open = el("button", { className: "title", dir: "auto", textContent: s.title });
  const item = el("div", { className: "item" }, open,
    el("div", { className: "hint", textContent: `${date} · ${t("itemTimes", { a: dur(s.audio_seconds), s: dur(s.work_seconds) })}` }),
    el("div", { className: "preview", dir: "rtl", textContent: s.preview }),
    el("div", { className: "row" }, move,
      el("button", { className: "small", textContent: t("rename"), onclick: async () => { const n = await ask(t("newName"), s.title); if (n) change("/api/sessions/" + s.id, "PATCH", { title: n }); } }),
      el("button", { className: "small ghost", textContent: t("remove"), onclick: async () => { if (await ask(t("deleteAsk", { n: s.title }))) { docs.forEach(d => { if (d.id === s.id) d.forget(); }); change("/api/sessions/" + s.id, "DELETE"); } } })));
  let doc = null;
  open.onclick = async () => {
    item.querySelector(".preview").hidden = !doc;
    if (doc) { doc.close(); return doc = null; }
    try {
      const full = await api("/api/sessions/" + s.id);
      doc = new Doc(item, s.title, "history");
      doc.id = s.id;
      full.segments.forEach(x => { const seg = doc.add(x.start); seg.end = x.end; doc.set(seg, x.text); });
      doc.text.scrollTop = 0;
    } catch (e) { oops(e); }
  };
  return item;
}
let searchTimer;
$("search").oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(loadHistory, 250); };
$("newFolder").onclick = async () => { const n = await ask(t("folderName"), ""); if (n) change("/api/folders", "POST", { name: n }); };
onTab.history = loadHistory;
onLang.push(drawHistory);
