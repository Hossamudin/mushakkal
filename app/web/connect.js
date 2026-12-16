"use strict";
// Connect: commands that are ready to copy, with the real paths of this computer.
let link = null;
function snippets() {
  const { url, python, mcp, docker, windows } = link;
  const server = { command: python, args: [mcp] };
  const curl = windows ? "curl.exe" : "curl";
  const list = docker ? [] : [
    ["cAgent", t("cAgentText", { p: python, m: mcp })],
    ["cClaudeCode", `claude mcp add --scope user mushakkal -- "${python}" "${mcp}"`],
    ["cJson", JSON.stringify({ mcpServers: { mushakkal: server } }, null, 2)],
    ["cCodex", `codex mcp add mushakkal -- "${python}" "${mcp}"`],
  ];
  return [...list,
    ["cApi", `${curl} -X POST --data-binary @voice.ogg "${url}/api/transcribe?name=voice.ogg&stream=false"`],
    ["cOpenai", `Base URL:  ${url}/v1\nAPI key:   mushakkal\nModel:     locked`],
  ];
}
function drawConnect() {
  if (!link) return;
  $("batchPick").hidden = $("batchSaveField").hidden = link.docker;
  if (link.docker && !$("batchPath").value) $("batchPath").value = "/recordings";
  $("snippets").replaceChildren(...snippets().map(([key, code]) => {
    const copy = el("button", { className: "small", textContent: t("copy"), onclick: () => copyText(copy, code) });
    return el("div", { className: "snippet" }, el("h3", { textContent: t(key) }), el("p", { className: "hint", textContent: t(key + "Hint") }),
      el("pre", { dir: key === "cAgent" ? "auto" : "ltr", textContent: code }), copy);
  }));
}
onReady.push(async () => { if (ready) { try { link = await api("/api/connect"); drawConnect(); } catch {} } });
onLang.push(drawConnect);
