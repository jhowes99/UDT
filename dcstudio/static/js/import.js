// Bringing UDTs in: files, drag and drop, gateway pull, the library list, and points read by OCR.

const KIND_LABELS = { "ignition-modbus": "Ignition Modbus path", "modbus-register": "Modbus register number", "bacnet-object": "BACnet object", "snmp-oid": "SNMP OID" };
let report = null;

function importMode() { return document.querySelector("input[name=mode]:checked").value; }
function busy(text) { $("busy").hidden = !text; $("busy").textContent = text || ""; }
function afterImport(result, what) {
  if (!summary.types.some(t => t.id === selected)) selected = summary.types[0]?.id || null;
  const skipped = result.skipped.length ? " Skipped " + result.skipped.length + " that already exist: " + result.skipped.join(", ") + "." : "";
  log(what + ": " + result.mode + ", added " + result.added.length + " UDT" + (result.added.length === 1 ? "" : "s") + "." + skipped);
  if (result.added.length && result.mode === "merge") selected = result.added[0];
}

async function handleFiles(files) {
  for (const file of files) {
    const lower = file.name.toLowerCase();
    const isJson = lower.endsWith(".json");
    const isBackup = lower.endsWith(".gwbk");
    busy(isBackup ? "Reading UDTs from backup " + file.name + "..." : (isJson ? "Importing " : "Reading ") + file.name + (isJson ? "..." : " with OCR. Scans can take a minute..."));
    try {
      if (isBackup) {
        summary = await call("POST", "/api/v1/import-backup", { name: file.name, mode: importMode(), data: await base64Of(file) });
        afterImport(summary.import, "Backup " + file.name + " [" + summary.import.provider + "]");
        if (summary.import.providers.length > 1) log("This backup also has UDTs in: " + summary.import.providers.filter(p => p !== summary.import.provider).join(", ") + ". Only [" + summary.import.provider + "] was read.");
        log("Only the UDT definitions were read. The backup itself was not kept.");
        await render();
        await renderLibrary();
      } else if (isJson) {
        let documentJson;
        try { documentJson = JSON.parse(await file.text()); } catch { throw new Error(file.name + " is not valid JSON."); }
        summary = await call("POST", "/api/v1/import", { name: file.name, mode: importMode(), document: documentJson });
        afterImport(summary.import, "Imported " + file.name);
        await render();
        await renderLibrary();
      } else {
        report = await call("POST", "/api/v1/extract", { name: file.name, data: await base64Of(file) });
        log("Read " + file.name + ": " + report.pages.length + " page(s), " + report.points.length + " point(s) found.");
        showExtract();
      }
    } catch (error) {
      log(error.message, true);
    }
  }
  busy("");
}

function base64Of(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
    reader.onerror = () => reject(new Error("Could not read " + file.name));
    reader.readAsDataURL(file);
  });
}

async function loadProviders() {
  try {
    const data = await call("GET", "/api/v1/gateway/providers?url=" + encodeURIComponent($("pullUrl").value.trim()));
    $("pullProvider").replaceChildren(...data.providers.map(p => el("option", { value: p, textContent: p, selected: p === "default" })));
    $("pullNote").textContent = "Found " + data.providers.length + " tag provider(s) on " + data.url + ".";
  } catch (error) {
    $("pullNote").textContent = error.message;
  }
}

async function pullFromGateway() {
  $("pullNote").textContent = "Reading UDTs...";
  try {
    summary = await call("POST", "/api/v1/gateway/pull", { url: $("pullUrl").value.trim(), provider: $("pullProvider").value, mode: importMode() });
    afterImport(summary.import, "Pulled [" + summary.import.provider + "] from " + $("pullUrl").value.trim());
    $("pull").close();
    await render();
    await renderLibrary();
  } catch (error) {
    $("pullNote").textContent = error.message;
  }
}

async function renderLibrary() {
  try {
    const { files } = await call("GET", "/api/v1/library");
    const items = [];
    let group = null;
    for (const f of files) {
      if (f.group !== group) { items.push(el("div", { className: "group", textContent: f.group })); group = f.group; }
      const load = async mode => {
        try {
          summary = await call("POST", "/api/v1/library/load", { id: f.id, mode });
          $("importDlg").close();
          afterImport(summary.import, "Loaded " + f.name);
          await render();
        } catch (error) { log(error.message, true); }
      };
      items.push(el("div", { className: "item" },
        el("span", { textContent: f.name, title: f.name }),
        el("button", { className: "link", textContent: "Add", title: "Merge these UDTs into the list. Existing names are skipped.", onclick: () => load("merge") }),
        el("button", { className: "link", textContent: "Open", title: "Replace the list with this file. Undo brings the old list back.", onclick: () => load("replace") }),
      ));
    }
    if (!files.length) items.push(el("div", { className: "muted", textContent: "No library files yet." }));
    items.push(el("div", { className: "muted", style: "margin-top:6px;font-size:12px", textContent: "Files you import are kept under Imported." }));
    $("library").replaceChildren(...items);
  } catch (error) {
    log(error.message, true);
  }
}

function memberName(point, index) {
  const base = (point.name || point.address || "").replace(/\{[^}]*\}/g, "").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  const name = base.slice(0, 40) || "Point_" + (index + 1);
  return /^[0-9]/.test(name) ? "P_" + name : name;
}

function showExtract() {
  $("exTitle").textContent = report.source + ": " + report.points.length + " point" + (report.points.length === 1 ? "" : "s") + " found";
  $("exNote").textContent = report.note + " Read with " + (report.engine || "the OCR container") + " in Docker, offline. Points are added read only, in a folder named Extracted, with the page and line in their documentation. Only Ignition-style paths fill in the OPC Item Path. Register numbers, BACnet objects, and OIDs are kept as text for you to turn into a path.";
  $("exTarget").replaceChildren(...summary.types.map(t => el("option", { value: t.id, textContent: t.id, selected: t.id === selected })));
  $("exAll").checked = false;
  const used = new Set();
  const rows = report.points.map((p, i) => {
    let suggested = memberName(p, i);
    for (let n = 2; used.has(suggested); n++) suggested = memberName(p, i) + "_" + n;
    used.add(suggested);
    const check = el("input", { type: "checkbox" });
    const name = el("input", { type: "text", value: suggested });
    const type = el("select", {}, ...options(DATA_TYPES, p.dataType || "Float4"));
    const row = el("tr", {},
      el("td", { className: "center" }, check),
      el("td", {}, name),
      el("td", {}, el("code", { textContent: p.address }), p.template ? el("div", { className: "sub", textContent: "uses parameters" }) : null),
      el("td", { textContent: KIND_LABELS[p.kind] || p.kind, title: p.addressNote || "" }),
      el("td", {}, type),
      el("td", { textContent: p.page + (p.method === "ocr" ? " (OCR)" : "") }),
      el("td", { className: "line", textContent: p.line, title: p.line }),
      el("td", {}, el("button", { textContent: "Add", onclick: () => addPoints([row]) })),
    );
    row.point = p; row.check = check; row.nameInput = name; row.typeSelect = type;
    return row;
  });
  $("exRows").replaceChildren(...(rows.length ? rows : [el("tr", {}, el("td", { colSpan: 8, className: "muted", textContent: "No addresses found. The full text is below." }))]));
  $("exPages").replaceChildren(...report.pages.map(p => el("div", {},
    el("div", { className: "muted", style: "margin-top:8px", textContent: "Page " + p.page + (p.method === "ocr" ? ", read by OCR" : ", text layer") }),
    el("pre", { textContent: p.text }),
  )));
  if (!$("extract").open) $("extract").showModal();
}

async function addPoints(rows) {
  const typeId = $("exTarget").value;
  if (!typeId) { log("Pick a UDT to add the points to.", true); return; }
  for (const row of rows) {
    const p = row.point;
    const name = row.nameInput.value.trim();
    try {
      summary = await call("POST", "/api/v1/udts/edit", {
        op: "addMember", typeId, folder: "Extracted", name,
        dataType: row.typeSelect.value, valueSource: "opc", readOnly: true,
        opcItemPath: p.opcItemPath || "",
        engUnit: p.unit || "",
        documentation: "UNVERIFIED. " + KIND_LABELS[p.kind] + " " + p.address + " from " + report.source + " page " + p.page + (p.method === "ocr" ? " (OCR)" : "") + ": \"" + p.line + "\". Check against the manufacturer's register map.",
      });
      log("Added Extracted/" + name + " to " + typeId);
      row.style.opacity = ".45";
      row.check.checked = false;
    } catch (error) {
      log(name + ": " + error.message, true);
    }
  }
  selected = typeId;
  await render();
}

// The Import window holds every way in: files, library, gateway pull, Sparkplug. It closes once a choice is made.
$("importBtn").onclick = () => { $("importDlg").showModal(); renderLibrary(); };
$("imClose").onclick = () => $("importDlg").close();
$("importDlg").onclick = e => { if (e.target === $("importDlg")) $("importDlg").close(); };
$("drop").onclick = () => $("fileInput").click();
for (const id of ["pullBtn", "spBtn"]) $(id).addEventListener("click", () => $("importDlg").close());
$("fileInput").onchange = async () => { const files = [...$("fileInput").files]; $("fileInput").value = ""; $("importDlg").close(); await handleFiles(files); };
let dragDepth = 0;
window.addEventListener("dragenter", e => { if ([...e.dataTransfer.types].includes("Files")) { dragDepth++; document.body.classList.add("dragging"); } });
window.addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove("dragging"); } });
window.addEventListener("dragover", e => e.preventDefault());
window.addEventListener("drop", async e => {
  e.preventDefault();
  dragDepth = 0;
  document.body.classList.remove("dragging");
  if (e.dataTransfer.files.length) { $("importDlg").close(); await handleFiles([...e.dataTransfer.files]); }
});
$("exClose").onclick = () => $("extract").close();
$("pullBtn").onclick = () => { $("pull").showModal(); loadProviders(); };$("pullClose").onclick = () => $("pull").close();
$("pullLoad").onclick = loadProviders;
$("pullGo").onclick = pullFromGateway;
$("exAll").onchange = () => { for (const row of $("exRows").children) if (row.check) row.check.checked = $("exAll").checked; };
$("exAddAll").onclick = () => {
  const rows = [...$("exRows").children].filter(row => row.check?.checked);
  if (!rows.length) { log("Check the points to add first.", true); return; }
  addPoints(rows);
};
$("exDownload").onclick = () => {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const link = el("a", { href: URL.createObjectURL(blob), download: report.source.replace(/\.[^.]+$/, "") + ".points.json" });
  link.click();
  URL.revokeObjectURL(link.href);
};
