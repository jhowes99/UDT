// Changes and commit
const CH_LABEL = {
  "type-added": ["+", "add", "new UDT"], "type-removed": ["−", "del", "UDT removed"], parent: ["~", "mod", "parent"],
  "type-property": ["~", "mod", "UDT setting"], "parameter-added": ["+", "add", "parameter"], "parameter-removed": ["−", "del", "parameter"],
  "parameter-changed": ["~", "mod", "parameter"], "member-added": ["+", "add", "member"], "member-removed": ["−", "del", "member"], "member-changed": ["~", "mod", "member"],
};
function shown(v) {
  if (v === undefined || v === null) return "(not set)";
  return typeof v === "object" ? JSON.stringify(v) : String(v);
}
async function openChanges() {
  const against = $("chAgainst").value;
  $("chGwRow").hidden = against !== "gateway";
  let r;
  try {
    r = against === "gateway"
      ? await call("GET", "/api/v1/drift?url=" + encodeURIComponent($("chUrl").value) + "&provider=" + encodeURIComponent($("chProv").value))
      : await call("GET", "/api/v1/diff?against=" + against + "&path=" + encodeURIComponent($("chPath").value || ""));
  } catch (error) {
    $("chSummary").replaceChildren(el("div", { className: "verdict bad" }, pill("error", "Could not compare"), el("b", { textContent: error.message })));
    $("chList").replaceChildren();
    if (!$("chDlg").open) $("chDlg").showModal();
    return log(error.message, true);
  }
  if (!$("chPath").value && r.repoPath) $("chPath").value = r.repoPath;
  const byType = {};
  for (const c of r.changes) (byType[c.type] ||= []).push(c);
  $("chSummary").replaceChildren(el("div", { className: "verdict " + (r.changes.length ? "good" : "") },
    pill(r.changes.length ? "warning" : "ok", r.changes.length ? r.changes.length + " change(s)" : "No changes"),
    el("div", {}, el("b", { textContent: "Compared with " + r.label + "." }),
      el("div", { className: "plain", textContent: r.new ? "This file is new to the repository, so everything in it will be added."
        : against === "gateway"
          ? Object.keys(byType).length + " UDT(s) differ from the gateway. " + r.notOnGateway.length + " of yours are not on the gateway yet. " + r.onlyOnGateway.length + " exist only on the gateway and are left alone. The gateway was only read."
          : Object.keys(byType).length + " UDT(s) changed." }))),
    ...(against === "gateway" && r.onlyOnGateway.length ? [el("details", {}, el("summary", { textContent: "Only on the gateway (" + r.onlyOnGateway.length + ")" }), el("ul", { className: "detailList" }, ...r.onlyOnGateway.map(t => el("li", { textContent: t }))))] : []),
    ...(against === "gateway" && r.notOnGateway.length ? [el("details", {}, el("summary", { textContent: "Not on the gateway yet (" + r.notOnGateway.length + ")" }), el("ul", { className: "detailList" }, ...r.notOnGateway.map(t => el("li", { textContent: t }))))] : []));
  $("chList").replaceChildren(...Object.entries(byType).map(([type, list]) => el("div", {},
    el("div", { className: "chType" }, typeLinkIn("chDlg", type), el("span", { className: "muted", textContent: "  " + type })),
    ...list.map(c => {
      const [sign, cls, what] = CH_LABEL[c.kind] || ["~", "mod", c.kind];
      return el("div", { className: "chRow" },
        el("span", { className: "sign " + cls, textContent: sign }),
        el("span", {}, el("span", { className: "muted", textContent: what + " " }), el("code", { textContent: c.what })),
        el("span", {}, c.kind.endsWith("-changed") || c.kind === "parent" || c.kind === "type-property"
          ? [el("code", { className: "was", textContent: shown(c.before) }), " → ", el("code", { className: "now", textContent: shown(c.after) })]
          : c.after !== null && c.after !== undefined ? el("code", { textContent: shown(c.after) }) : c.before !== null && c.before !== undefined ? el("code", { className: "was", textContent: shown(c.before) }) : ""));
    }))));
  if (!$("chDlg").open) $("chDlg").showModal();
}
$("changesBtn").onclick = openChanges;
$("chAgainst").onchange = openChanges;
$("chUrl").onchange = $("chProv").onchange = openChanges;
$("chClose").onclick = () => $("chDlg").close();
$("chCommit").onclick = async () => {
  try {
    summary = await call("POST", "/api/v1/git/commit", { path: $("chPath").value, message: $("chMsg").value });
    log(summary.import?.git?.message || "Committed.");
    renderHeader();
    $("chMsg").value = "";
    $("chAgainst").value = "repo";
    await openChanges();
  } catch (error) {
    log(error.message, true);
  }
};
