// Command palette (Ctrl+K) and keyboard shortcuts.

// Command palette
const COMMANDS = [
  ["Verify & build", "Ctrl+Enter", () => { openBuild(); runBuild(); }],
  ["Save", "Ctrl+S", () => $("save").click()],
  ["Export this UDT", "", () => $("exportType").click()],
  ["Export everything", "", () => $("exportAll").click()],
  ["Import UDTs: files, library, gateway, Sparkplug", "", () => $("importBtn").click()],
  ["Show issues of the selected UDT", "", () => showPane("issues")],
  ["Show equipment match of the selected UDT", "", () => showPane("match")],
  ["Show or hide the log", "", () => showFoot("log")],
  ["Show or hide the native JSON", "", () => showFoot("native")],
  ["Pull UDTs from a gateway on this PC", "", () => $("pullBtn").click()],
  ["New child UDT of the selected one", "", () => $("newChild").click()],
  ["Device addresses of the selected UDT", "", () => openAddresses()],
  ["Make tags from a device list (CSV or Excel)", "", () => $("bulkBtn").click()],
  ["Review & approve equipment definitions", "", () => openApprovals()],
  ["Prove addresses of the selected UDT with the Modbus or BACnet simulator", "", () => detail && detail.simulator ? $("simBtn").click() : log("Pick a Modbus or BACnet UDT first, for example UPS_Modbus or CRAH_BACnet.", true)],
  ["Fix plain-text {parameter} addresses on every UDT", "", () => edit({ op: "bindParameters", typeId: "*" }, "Addresses on every UDT now use parameter bindings.")],
  ["Add standard alarms & history to every equipment class", "", () => edit({ op: "applyStandard", typeId: "*" }, "Standard alarms and history added to every class that has a standard. Alarm limits are starting values: confirm them in Parameters.")],
  ["MQTT UDT from a Sparkplug birth message", "", () => $("spBtn").click()],
  ["Toggle inherited members", "", () => { $("showInherited").click(); }],
  ["Collapse all folders", "", () => { for (const t of summary.types) collapsed.add(t.id.split("/").slice(0, -1).join("/")); localStorage.setItem("dcstudio.collapsed", JSON.stringify([...collapsed])); renderTree(); }],
  ["Expand all folders", "", () => { collapsed.clear(); localStorage.setItem("dcstudio.collapsed", "[]"); renderTree(); }],
  ["Changes and commit", "", () => openChanges()],
  ["Drift: compare with a gateway on this PC (read only)", "", () => { $("chAgainst").value = "gateway"; openChanges(); }],
  ["Copy tag path", "", () => detail && copy(PROVIDER + detail.id, "tag path")],
  ["Copy native JSON", "", () => detail && copy(JSON.stringify(detail.native, null, 2), "native JSON for " + detail.id)],
  ["Undo", "Ctrl+Z", () => $("undo").click()],
  ["Redo", "Ctrl+Y", () => $("redo").click()],
  ["How it works", "", () => $("menu").showModal()],
];
let paletteItems = [];
let paletteIndex = 0;
function renderPalette() {
  const q = $("paletteInput").value.trim();
  const types = summary.types.filter(t => !q || fuzzy(t.id, q)).slice(0, 40).map(t => ({
    kind: "UDT", label: t.id, hint: (t.parent ? "inherits " + t.parent.split("/").pop() + " · " : "") + t.memberCount + " members", run: () => go(t.id),
  }));
  const members = q.length > 2 && detail ? [...detail.members, ...detail.inherited].filter(m => fuzzy(m.path, q)).slice(0, 10).map(m => ({
    kind: "Member", label: m.path, hint: "in " + detail.id.split("/").pop(), run: () => go(detail.id, m.path),
  })) : [];
  const cmds = COMMANDS.filter(([label]) => !q || fuzzy(label, q)).map(([label, hint, run]) => ({ kind: "Command", label, hint, run }));
  paletteItems = q && cmds.length && /^[a-z]/i.test(q) && !types.length ? [...cmds, ...members] : [...types, ...members, ...cmds];
  paletteIndex = Math.min(paletteIndex, Math.max(paletteItems.length - 1, 0));
  $("paletteList").replaceChildren(...paletteItems.map((item, i) => el("div", {
    className: i === paletteIndex ? "on" : "",
    onclick: () => runPalette(i),
    onmousemove: () => { if (paletteIndex !== i) { paletteIndex = i; renderPalette(); } },
  }, el("span", { className: "kind", textContent: item.kind }), el("span", { className: "label", textContent: item.label }), el("span", { className: "hint", textContent: item.hint }))));
  $("paletteList").children[paletteIndex]?.scrollIntoView({ block: "nearest" });
}
function openPalette() {
  $("paletteInput").value = "";
  paletteIndex = 0;
  renderPalette();
  $("palette").showModal();
  $("paletteInput").focus();
}
function runPalette(i) {
  const item = paletteItems[i];
  $("palette").close();
  if (item) item.run();
}
$("paletteBtn").onclick = openPalette;
$("paletteInput").oninput = () => { paletteIndex = 0; renderPalette(); };
$("paletteInput").onkeydown = e => {
  if (e.key === "ArrowDown") { e.preventDefault(); paletteIndex = Math.min(paletteIndex + 1, paletteItems.length - 1); renderPalette(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); paletteIndex = Math.max(paletteIndex - 1, 0); renderPalette(); }
  else if (e.key === "Enter") { e.preventDefault(); runPalette(paletteIndex); }
};
$("palette").onclick = e => { if (e.target === $("palette")) $("palette").close(); };

document.addEventListener("keydown", e => {
  const typing = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName) && document.activeElement.type !== "checkbox";
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); return; }
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); openBuild(); runBuild(); return; }
  if (typing || document.querySelector("dialog[open]") || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "/") { e.preventDefault(); $("filter").focus(); return; }
  if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "j" || e.key === "k") {
    const list = visibleTypes().filter(t => $("filter").value.trim() || !collapsed.has(t.id.split("/").slice(0, -1).join("/")) || t.id === selected);
    const at = list.findIndex(t => t.id === selected);
    const next = list[Math.min(Math.max(at + (e.key === "ArrowDown" || e.key === "j" ? 1 : -1), 0), list.length - 1)];
    if (next && next.id !== selected) { e.preventDefault(); go(next.id); }
  }
});
document.addEventListener("keydown", e => {
  if (!(e.ctrlKey || e.metaKey)) return;
  const key = e.key.toLowerCase();
  const typing = ["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName) && document.activeElement.type !== "checkbox";
  if (key === "s") { e.preventDefault(); document.activeElement?.blur(); $("save").click(); }
  else if (typing) return;
  else if (key === "z" && !e.shiftKey && !$("undo").disabled) { e.preventDefault(); $("undo").click(); }
  else if ((key === "y" || (key === "z" && e.shiftKey)) && !$("redo").disabled) { e.preventDefault(); $("redo").click(); }
});
