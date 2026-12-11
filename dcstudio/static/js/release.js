// The release checks page: load up to two releases (A and B), then run a check on them.

let slots = { a: null, b: null };
const files = { points: null, parents: null };
const lastCsv = {};
const GOOD = new Set(["match", "same", "unchanged", "not available"]);
const BAD = new Set(["different", "different register", "different type", "mapped but not available", "not in release", "secret", "nested-self", "removed", "unused"]);

function readBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function showSlots(state) {
  slots = state;
  for (const s of ["a", "b"]) {
    const held = state[s];
    const key = s.toUpperCase();
    $("held" + key).replaceChildren(held
      ? el("span", {}, el("b", { textContent: held.name }), " ",
          el("span", { className: "muted", textContent: [held.kind === "backup" ? "gateway backup, provider " + held.provider : held.kind === "workspace" ? "the editor" : "tag export",
            held.types + " UDT(s)", held.instances + " instance(s)", held.kind === "backup" ? held.devices + " device connection(s), " + held.users + " user(s)" : ""].filter(Boolean).join(" · ") }))
      : "Nothing loaded.");
    $("provRow" + key).hidden = !(held && held.providers && held.providers.length > 1);
    if (held && held.providers) $("prov" + key).replaceChildren(...held.providers.map(p => el("option", { value: p, textContent: p, selected: p === held.provider })));
  }
  $("ptTypes").replaceChildren(...(state.a ? state.a.typeIds : []).map(id => el("option", { value: id })));
}

async function loadInto(slot, file, provider = "") {
  log("Reading " + file.name + " into " + slot.toUpperCase() + "...");
  try {
    showSlots(await call("POST", "/api/v1/release/load", { slot, name: file.name, provider, data: await readBase64(file) }));
    log("Loaded " + file.name + " into " + slot.toUpperCase() + ".");
  } catch (error) {
    log(error.message, true);
  }
}

for (const s of ["a", "b"]) {
  const key = s.toUpperCase();
  let lastFile = null;
  $("file" + key).onchange = e => { lastFile = e.target.files[0]; if (lastFile) loadInto(s, lastFile); e.target.value = ""; };
  $("prov" + key).onchange = e => { if (lastFile) loadInto(s, lastFile, e.target.value); else log("Pick the backup again to read another provider.", true); };
  $("ws" + key).onclick = async () => { try { showSlots(await call("POST", "/api/v1/release/workspace", { slot: s })); } catch (error) { log(error.message, true); } };
  $("clear" + key).onclick = async () => { showSlots(await call("POST", "/api/v1/release/clear", { slot: s })); };
}

for (const tab of document.querySelectorAll(".tab")) {
  tab.onclick = () => {
    for (const other of document.querySelectorAll(".tab")) other.classList.toggle("active", other === tab);
    for (const pane of document.querySelectorAll(".pane")) pane.hidden = pane.id !== "pane-" + tab.dataset.tab;
  };
}

function cellText(value) {
  if (value === null || value === undefined || value === "") return "";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

// One result: the counts, a CSV download, and a table of the rows.
function render(out, result, rows, columns, csvName) {
  lastCsv[out] = result.csv;
  const counts = Object.entries(result.counts || {});
  const head = el("div", { className: "counts" },
    ...counts.map(([k, v]) => el("span", { className: "count " + (GOOD.has(k) ? "good" : BAD.has(k) ? "bad" : "") }, el("b", { textContent: v }), " " + k)),
    result.csv ? el("button", { className: "small", textContent: "Download CSV", onclick: () => {
      const link = el("a", { href: URL.createObjectURL(new Blob([lastCsv[out]], { type: "text/csv" })), download: csvName });
      link.click();
      URL.revokeObjectURL(link.href);
    } }) : null);
  const notes = (result.notes || []).map(n => el("div", { className: "note", textContent: n }));
  if (!rows.length) {
    $(out).replaceChildren(head, ...notes, el("div", { className: "empty", textContent: "Nothing to show." }));
    return;
  }
  const table = el("table", {},
    el("thead", {}, el("tr", {}, ...columns.map(([, label]) => el("th", { textContent: label })))),
    el("tbody", {}, ...rows.slice(0, 2000).map(row => el("tr", { className: GOOD.has(row.status) ? "good" : BAD.has(row.status) ? "bad" : row.status ? "warn" : "" },
      ...columns.map(([key]) => el("td", { className: key === "status" ? "status" : "", textContent: cellText(row[key]), title: cellText(row[key]) }))))));
  const more = rows.length > 2000 ? [el("div", { className: "note", textContent: "Showing 2000 of " + rows.length + " rows. The CSV has all of them." })] : [];
  $(out).replaceChildren(head, ...notes, ...more, el("div", { className: "tableWrap" }, table));
}

async function run(out, url, body, draw) {
  $(out).replaceChildren(el("div", { className: "muted", textContent: "Working..." }));
  try {
    draw(await call("POST", url, body));
  } catch (error) {
    $(out).replaceChildren(el("div", { className: "error", textContent: error.message }));
  }
}

$("cleanRun").onclick = () => run("cleanOut", "/api/v1/release/check", { slot: $("cleanSlot").value }, r =>
  render("cleanOut", r, r.findings, [["area", "Area"], ["what", "What"], ["status", "Finding"], ["note", "Detail"]], "clean-release.csv"));

function fillColumns(header, chosen, selects) {
  for (const [id, key] of selects) {
    $(id).replaceChildren(el("option", { value: "", textContent: "(none)" }), ...header.map(h => el("option", { value: h, textContent: h, selected: chosen[key] === h })));
  }
}
function fillSheets(id, sheets, chosen) {
  if (sheets && sheets.length) $(id).replaceChildren(...sheets.map(s => el("option", { value: s, textContent: s, selected: s === chosen })));
}
const PT_COLUMNS = [["ptColPoint", "point"], ["ptColRegister", "register"], ["ptColType", "dataType"], ["ptColAvail", "available"]];
const PAR_COLUMNS = [["parColUdt", "udt"], ["parColParent", "parent"]];
function columnsFrom(selects) {
  const picked = {};
  for (const [id, key] of selects) if ($(id).options.length) picked[key] = $(id).value;
  return picked;
}

$("ptFile").onchange = e => { files.points = e.target.files[0] || null; $("ptSheet").replaceChildren(el("option", { value: "", textContent: "first" })); for (const [id] of PT_COLUMNS) $(id).replaceChildren(); };
$("parFile").onchange = e => { files.parents = e.target.files[0] || null; $("parSheet").replaceChildren(el("option", { value: "", textContent: "first" })); for (const [id] of PAR_COLUMNS) $(id).replaceChildren(); };
$("ptSheet").onchange = () => { for (const [id] of PT_COLUMNS) $(id).replaceChildren(); $("ptRun").click(); };
$("parSheet").onchange = () => { for (const [id] of PAR_COLUMNS) $(id).replaceChildren(); $("parRun").click(); };

$("ptRun").onclick = async () => {
  if (!files.points) return log("Pick the points list first.", true);
  run("ptOut", "/api/v1/release/points", { slot: "a", typeId: $("ptType").value.trim(), name: files.points.name, data: await readBase64(files.points),
    sheet: $("ptSheet").value, columns: columnsFrom(PT_COLUMNS), offset: Number($("ptOffset").value) || 0 }, r => {
    fillSheets("ptSheet", r.sheets, r.sheet);
    fillColumns(r.header, r.columns, PT_COLUMNS);
    render("ptOut", r, r.rows, [["line", "Row"], ["point", "Point"], ["listRegister", "List register"], ["listType", "List type"], ["member", "UDT member"],
      ["udtAddress", "UDT address"], ["udtType", "UDT type"], ["status", "Result"], ["note", "Detail"]], r.typeId.split("/").pop() + "-points-check.csv");
  });
};

$("parRun").onclick = async () => {
  if (!files.parents) return log("Pick the parent type table first.", true);
  run("parOut", "/api/v1/release/parents", { slot: "a", name: files.parents.name, data: await readBase64(files.parents), sheet: $("parSheet").value, columns: columnsFrom(PAR_COLUMNS) }, r => {
    fillSheets("parSheet", r.sheets, r.sheet);
    fillColumns(r.header, r.columns, PAR_COLUMNS);
    render("parOut", r, r.rows, [["line", "Row"], ["udt", "UDT"], ["expected", "Table says"], ["actual", "Release has"], ["status", "Result"]], "parent-types-check.csv");
  });
};

$("cmpRun").onclick = () => run("cmpOut", "/api/v1/release/compare", { renames: $("cmpRenames").value }, r =>
  render("cmpOut", r, r.rows, [["kind", "Kind"], ["where", "Where"], ["what", "What"], ["a", "A: " + r.a], ["b", "B: " + r.b], ["status", "Result"]], "compare-releases.csv"));

$("almRun").onclick = () => {
  const diff = $("almDiff").checked;
  run("almOut", "/api/v1/release/alarms", { slot: "a", compare: diff, renames: $("almRenames").value }, r => diff
    ? render("almOut", r, r.rows, [["where", "Where"], ["alarm", "Alarm"], ["field", "Setting"], ["a", "Before (A)"], ["b", "After (B)"], ["status", "Result"]], "alarm-changes.csv")
    : render("almOut", r, r.rows, [["where", "Where"], ["alarm", "Alarm"], ["mode", "Mode"], ["setpoint", "Setpoint"], ["priority", "Priority"], ["other", "Other settings"]], "alarms.csv"));
};

call("GET", "/api/v1/release/slots").then(showSlots, error => log(error.message, true));
