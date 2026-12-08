// Device list -> UDT instances
function saveText(text, filename, type) {
  const link = el("a", { href: URL.createObjectURL(new Blob([text], { type })), download: filename });
  link.click();
  URL.revokeObjectURL(link.href);
}
$("bulkBtn").onclick = () => {
  $("bkFor").textContent = selected ? "(" + selected.split("/").pop() + ")" : "";
  $("bulkDlg").showModal();
};
$("bkClose").onclick = () => $("bulkDlg").close();
$("bkTemplate").onclick = async () => {
  if (!selected) return log("Pick a UDT first.", true);
  try {
    const t = await call("GET", "/api/v1/instances/template?id=" + encodeURIComponent(selected));
    saveText(t.csv, t.name, "text/csv");
    log("Saved " + t.name + ". Open it in Excel, add one row per device, and save.");
  } catch (error) {
    log(error.message, true);
  }
};
$("bkUpload").onclick = () => $("bkFile").click();
$("bkFile").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  $("bkResult").replaceChildren(el("div", { className: "busy", textContent: "Checking " + file.name + ($("bkSandbox").checked ? " and importing into the sandbox..." : "...") }));
  try {
    const r = await call("POST", "/api/v1/instances", { name: file.name, data: await base64Of(file), sandbox: $("bkSandbox").checked });
    const good = r.instanceCount && !r.errors;
    const [cls, text] = STATUS_PILL[r.sandbox.status] || ["info", r.sandbox.status];
    $("bkResult").replaceChildren(
      el("div", { className: "verdict " + (good ? "good" : "bad") },
        pill(good ? "ok" : "error", good ? "Tags made" : r.instanceCount ? "Some rows skipped" : "No tags made"),
        el("div", {}, el("b", { textContent: r.instanceCount + " of " + r.rowCount + " row(s) became tags." }),
          el("div", { className: "plain", textContent: r.errors + " row(s) with errors were left out. " + r.warnings + " warning(s) to check." }))),
      el("div", { className: "check" }, el("div", { className: "head" }, pill(cls, text), el("b", { textContent: "Sandbox round trip" })), el("div", { className: "plain", textContent: r.sandbox.summary }),
        r.sandbox.details?.length ? el("details", {}, el("summary", { textContent: "Details (" + r.sandbox.details.length + ")" }), el("ul", { className: "detailList" }, ...r.sandbox.details.map(detailLine))) : null),
      r.issues.length ? el("table", {}, el("thead", {}, el("tr", {}, ...["Row", "Name", "", "What to fix"].map(h => el("th", { textContent: h })))),
        el("tbody", {}, ...r.issues.map(i => el("tr", {}, el("td", { textContent: i.row }), el("td", { textContent: i.name }), el("td", {}, pill(i.severity, i.severity)), el("td", { textContent: i.message }))))) : null,
      el("div", { className: "row" },
        r.instanceCount ? el("button", { className: "primary", textContent: "Download tags (.json)", onclick: () => saveText(JSON.stringify(r.tags, null, 2) + "\n", file.name.replace(/\.[^.]+$/, "") + ".tags.json", "application/json") }) : null,
        el("span", { className: "muted", textContent: "Also saved in " + r.file + ". In the Designer: Tag Browser, right-click the provider, Import Tags. Import the UDTs first." })),
    );
    log(file.name + ": " + r.instanceCount + " tag(s) made, " + r.errors + " error(s), " + r.warnings + " warning(s). Sandbox: " + r.sandbox.status + ".");
  } catch (error) {
    $("bkResult").replaceChildren(el("div", { className: "verdict bad" }, pill("error", "Failed"), el("b", { textContent: error.message })));
  }
};
