// Device addresses: values from a register map, each with its source, then a named sign-off
const ADDR_KINDS = { Addr_: ["ignition-modbus", "modbus-register"], Oid_: ["snmp-oid"], Obj_: ["bacnet-object"] };
const ADDR_STATUS = {
  verified: ["ok", "Signed off"],
  unverified: ["warning", "Not signed off"],
  changed: ["warning", "Changed after its source was recorded"],
  "no-source": ["warning", "No source recorded"],
  empty: ["info", "Empty"],
};
let addrDoc = null;
let addrMib = null;
let addrPending = {};
function words(text) {
  return String(text).replace(/([a-z])([A-Z])/g, "$1 $2").replace(/([A-Za-z])(\d)/g, "$1 $2").toLowerCase().split(/[^a-z0-9]+/).filter(w => w.length > 1);
}
function suggestionsFor(row) {
  if (!addrDoc) return [];
  const prefix = Object.keys(ADDR_KINDS).find(p => row.key.startsWith(p));
  const kinds = ADDR_KINDS[prefix] || [];
  const want = words(row.point);
  return addrDoc.points.filter(p => kinds.includes(p.kind)).map(p => {
    const have = new Set(words((p.name || "") + " " + (p.line || "")));
    return { p, score: want.filter(w => have.has(w)).length };
  }).sort((a, b) => b.score - a.score).slice(0, 25);
}
function openAddresses() {
  if (!detail) return;
  addrPending = {};
  const leaf = detail.id.split("/").pop();
  $("adTitle").textContent = "Device addresses: " + leaf;
  const generic = detail.children.length || /_(Modbus|SNMP|BACnet)$/.test(leaf);
  $("adOem").hidden = !generic;
  $("adOem").replaceChildren(
    "Addresses usually belong on an OEM child, one UDT per manufacturer model, so " + leaf + " stays a clean template. ",
    el("button", { textContent: "Make an OEM child of " + leaf, onclick: () => { $("addrDlg").close(); $("newChild").click(); } }),
  );
  renderAddresses();
  $("addrDlg").showModal();
}
function renderAddresses() {
  const rows = detail.addresses;
  $("adRows").replaceChildren(...rows.map(row => {
    const pending = addrPending[row.key];
    const [cls, text] = ADDR_STATUS[row.status] || ["info", row.status];
    const record = row.record;
    const statusText = row.status === "verified" ? text + " by " + record.verifiedBy : text;
    const value = el("input", {
      type: "text", className: "mono", spellcheck: false,
      value: pending ? pending.value : row.value,
      placeholder: "empty",
      oninput: e => {
        addrPending[row.key] = { value: e.target.value, source: { document: $("adDoc").value.trim(), sha256: addrDoc && $("adDoc").value.trim() === addrDoc.source ? addrDoc.sha256 : "", page: page.value } };
        tr.classList.add("pending");
        $("adPending").textContent = Object.keys(addrPending).length + " not saved yet";
      },
    });
    const page = el("input", { type: "text", size: 3, value: pending ? pending.source.page || "" : (record?.source?.page ?? ""), placeholder: "page", oninput: () => { if (addrPending[row.key]) addrPending[row.key].source.page = page.value; } });
    const options = suggestionsFor(row);
    const mibRow = addrMib && addrMib.typeId === detail.id && addrMib.rows[row.key];
    const pick = mibRow ? (mibRow.candidates.length ? el("select", {
      onchange: e => {
        const c = mibRow.candidates[Number(e.target.value)];
        if (!c) return;
        const module = addrMib.modules.find(m => m.file === c.file) || {};
        value.value = c.address;
        page.value = "";
        addrPending[row.key] = { value: c.address, source: { document: c.file + " (" + c.module + ")", sha256: module.sha256 || "", line: c.definition + (c.syntax ? "  SYNTAX " + c.syntax : "") + (c.units ? "  UNITS " + c.units : ""), kind: "mib" } };
        tr.classList.add("pending");
        $("adPending").textContent = Object.keys(addrPending).length + " not saved yet";
        if (c.notes.length) log(row.point.replace(/_/g, "/") + ": " + c.notes.join(" "), true);
      },
    }, el("option", { value: "", textContent: "pick from the MIB" }), ...mibRow.candidates.map((c, i) => el("option", { value: i, title: c.description, textContent: c.name + "  " + c.address + (c.units ? "  (" + c.units + ")" : "") + (c.notes.length > (c.units ? 1 : 0) ? "  ⚠" : "") })))
      : el("span", { className: "muted", textContent: "not in this MIB" })) : options.length ? el("select", {
      onchange: e => {
        const chosen = options[Number(e.target.value)]?.p;
        if (!chosen) return;
        if (chosen.kind === "modbus-register") {
          log("Register " + chosen.address + " is a raw register number. Type the Ignition address yourself using the map's offset rules, for example HRF" + chosen.address + " may need an offset.", true);
        }
        value.value = chosen.kind === "modbus-register" ? "" : chosen.address;
        page.value = chosen.page ?? "";
        addrPending[row.key] = { value: value.value, source: { document: addrDoc.source, sha256: addrDoc.sha256, page: chosen.page, line: chosen.line, kind: chosen.kind } };
        tr.classList.add("pending");
        $("adPending").textContent = Object.keys(addrPending).length + " not saved yet";
      },
    }, el("option", { value: "", textContent: "pick from " + addrDoc.source }), ...options.map((o, i) => el("option", { value: i, textContent: (o.score ? "★ " : "") + o.p.address + "  " + (o.p.name || o.p.line).slice(0, 60) + "  (p." + o.p.page + ")" }))) : el("span", { className: "muted", textContent: record?.source ? record.source.document : (addrDoc ? "nothing that fits" : "") });
    const tr = el("tr", { className: pending ? "pending" : "" },
      el("td", {}, row.value && row.setOn === detail.id ? el("input", { type: "checkbox", className: "adTick", value: row.key, checked: row.status === "unverified" }) : ""),
      el("td", { className: "pt", textContent: row.key, title: row.setOn && row.setOn !== detail.id ? "Value set on " + row.setOn : "" }),
      el("td", { className: "pt", textContent: row.point.replace(/_/g, "/") }),
      el("td", {}, value),
      el("td", {}, pick),
      el("td", {}, page),
      el("td", {}, pill(cls, statusText, record ? "From " + record.source.document + (record.source.page ? " page " + record.source.page : "") + (record.source.line ? "\n" + record.source.line : "") + (record.verifiedAt ? "\nSigned " + record.verifiedAt + (record.note ? ": " + record.note : "") : "") : ""),
        row.setOn && row.setOn !== detail.id ? el("div", { className: "from" }, "set on ", el("a", { textContent: row.setOn.split("/").pop(), onclick: () => { $("addrDlg").close(); go(row.setOn); } })) : null),
    );
    return tr;
  }));
  $("adPending").textContent = Object.keys(addrPending).length ? Object.keys(addrPending).length + " not saved yet" : "";
}
$("addrBtn").onclick = openAddresses;
$("simBtn").onclick = async () => {
  $("simOut").replaceChildren();
  $("simState").textContent = "";
  $("simFaults").hidden = detail.simulator !== "Modbus";
  $("simDlg").showModal();
  if (detail.simulator === "Modbus") showFaultMode(await call("GET", "/api/v1/sim/faults").catch(() => null));
};
function showFaultMode(faults) {
  if (!faults) return;
  const units = Object.entries(faults.units || {}).filter(([, f]) => f.mode !== "normal").map(([u, f]) => "unit " + u + " " + f.mode);
  $("simFaultNow").textContent = "Now: " + [faults.default.mode === "normal" ? "normal" : "every unit " + faults.default.mode, ...units].join(", ") + ".";
}
$("simFaultSet").onclick = async () => {
  const mode = $("simFaultMode").value, unit = $("simFaultUnit").value;
  try {
    const faults = await call("POST", "/api/v1/sim/faults", unit ? { mode: "normal", units: { [unit]: mode } } : { mode });
    showFaultMode(faults);
    log("Modbus simulator: " + $("simFaultNow").textContent, mode !== "normal");
  } catch (error) {
    log(error.message, true);
  }
};
$("simFaultRun").onclick = async () => {
  $("simFaultRun").disabled = $("simRun").disabled = $("simRunOpc").disabled = true;
  $("simState").textContent = "Running the fault checks. This takes about 2 minutes...";
  $("simOut").replaceChildren();
  try {
    const r = await call("POST", "/api/v1/sim/faults/check", { typeId: detail.id });
    $("simState").textContent = "";
    const want = { good: "Good", bad: "Bad", any: "not judged" };
    $("simOut").replaceChildren(
      el("div", { className: "status " + (r.status === "pass" ? "ready" : "notready") }, el("strong", { textContent: r.summary })),
      el("table", {},
        el("thead", {}, el("tr", {}, ...["Scenario", "Unit 0", "Unit 2", "Recovered", ""].map(h => el("th", { textContent: h })))),
        el("tbody", {}, ...(r.scenarios || []).map(s => el("tr", { className: s.ok ? "" : "error", title: s.meaning },
          el("td", { textContent: s.scenario + " (" + s.seconds + " s)" }),
          el("td", { textContent: "Want " + want[s.unit0.expected] + ". " + s.unit0.observed }),
          el("td", { textContent: "Want " + want[s.unit2.expected] + ". " + s.unit2.observed }),
          el("td", { textContent: s.recovered === undefined ? "" : s.recovered ? "Yes, " + s.recoverySeconds + " s" : "No" }),
          el("td", { textContent: s.ok ? "✓" : "✗" }))))),
      el("p", { className: "muted", textContent: r.note || "" }),
    );
    showFaultMode(await call("GET", "/api/v1/sim/faults").catch(() => null));
    log(r.summary, r.status !== "pass");
  } catch (error) {
    $("simState").textContent = "";
    log(error.message, true);
  }
  $("simFaultRun").disabled = $("simRun").disabled = $("simRunOpc").disabled = false;
};
$("simClose").onclick = () => $("simDlg").close();
$("simRun").onclick = () => runProof("");
$("simRunOpc").onclick = () => runProof("opcua");
async function runProof(via) {
  $("simRun").disabled = $("simRunOpc").disabled = true;
  $("simState").textContent = "Running. This takes 5 to 45 seconds...";
  $("simOut").replaceChildren();
  try {
    const r = await call("POST", "/api/v1/sim/prove", { typeId: detail.id, via });
    $("simState").textContent = "";
    $("simOut").replaceChildren(
      el("div", { className: "status " + (r.status === "pass" ? "ready" : "notready") }, el("strong", { textContent: r.summary })),
      el("table", {},
        el("thead", {}, el("tr", {}, ...["Member", "Demo address", "Data type", "Expected", "Quality", "Read", ""].map(h => el("th", { textContent: h })))),
        el("tbody", {}, ...(r.points || []).map(p => el("tr", { className: p.ok ? "" : "error" },
          el("td", {}, el("code", { textContent: p.member })), el("td", {}, el("code", { textContent: p.address })),
          el("td", { textContent: p.dataType }), el("td", { textContent: String(p.expected) }),
          el("td", { textContent: p.quality || "" }), el("td", { textContent: p.value ?? "" }), el("td", { textContent: p.ok ? "✓" : p.ok === false ? "✗" : "" }))))),
      el("p", { className: "muted", textContent: r.note || "" }),
    );
    log(r.summary, r.status !== "pass");
  } catch (error) {
    $("simState").textContent = "";
    log(error.message, true);
  }
  $("simRun").disabled = $("simRunOpc").disabled = false;
}
$("adClose").onclick = () => {
  if (Object.keys(addrPending).length && !confirm("Close without saving " + Object.keys(addrPending).length + " address(es)?")) return;
  $("addrDlg").close();
};
$("adRead").onclick = () => $("adFile").click();
$("adFile").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  $("adBusy").hidden = false;
  $("adBusy").textContent = "Reading " + file.name + " with OCR on this PC...";
  try {
    addrDoc = await call("POST", "/api/v1/extract", { name: file.name, data: await base64Of(file) });
    $("adDoc").value = addrDoc.source;
    log("Read " + file.name + ": " + addrDoc.points.length + " address(es) found. Pick one per row; nothing is filled in for you.");
    renderAddresses();
  } catch (error) {
    log("Could not read " + file.name + ": " + error.message, true);
  }
  $("adBusy").hidden = true;
};
$("adMib").onclick = () => $("adMibFile").click();
$("adMibFile").onchange = async e => {
  const files = [...e.target.files];
  e.target.value = "";
  if (!files.length) return;
  $("adBusy").hidden = false;
  $("adBusy").textContent = "Reading " + files.map(f => f.name).join(", ") + "...";
  try {
    const r = await call("POST", "/api/v1/mib", { typeId: detail.id, files: await Promise.all(files.map(async f => ({ name: f.name, data: await base64Of(f) }))) });
    addrMib = { typeId: detail.id, modules: r.modules, rows: Object.fromEntries(r.rows.map(row => [row.key, row])) };
    $("adDoc").value = r.modules.map(m => m.file + " (" + m.module + ")").join(", ");
    const found = r.rows.filter(row => row.candidates.length).length;
    log("Read " + r.modules.map(m => m.module).join(", ") + ": " + r.objects + " readable objects. " + found + " of " + r.rows.length + " points have a likely match. Pick one per row; nothing is filled in for you."
      + (r.unresolved.length ? " Some OIDs could not be placed because a parent is defined in another MIB (" + r.unresolved.slice(0, 4).join(", ") + "). Load that MIB file together with this one." : ""), r.unresolved.length > 0);
    renderAddresses();
  } catch (error) {
    log("Could not read the MIB: " + error.message, true);
  }
  $("adBusy").hidden = true;
};
$("adSources").onclick = async () => {
  try {
    const s = await call("GET", "/api/v1/oem/sources");
    $("srcOut").replaceChildren(
      el("p", { className: "muted", textContent: s.note }),
      ...s.vendors.map(v => el("details", {},
        el("summary", {}, el("b", { textContent: v.vendor }), el("span", { className: "muted", textContent: "  " + v.families })),
        v.sources.length ? el("ul", {}, ...v.sources.map(src => el("li", {},
          el("span", { className: "pill info", textContent: { mib: "MIB", modbus: "Modbus map", guide: "Guide" }[src.kind] || src.kind }), " ",
          el("a", { href: src.url, target: "_blank", rel: "noopener noreferrer", textContent: src.title }),
          src.ref ? el("span", { className: "muted", textContent: "  " + src.ref }) : null,
          src.note ? el("div", { className: "muted", textContent: src.note }) : null))) : null,
        v.rfc1628 ? el("p", {}, el("b", { textContent: "Standard UPS-MIB (RFC 1628): " }), v.rfc1628) : null,
        v.note ? el("p", { className: "muted", textContent: v.note }) : null)),
      el("p", {}, el("a", { href: s.standard.url, target: "_blank", rel: "noopener noreferrer", textContent: s.standard.title }), el("span", { className: "muted", textContent: "  " + s.standard.note })),
    );
    $("srcDlg").showModal();
  } catch (error) {
    log(error.message, true);
  }
};
$("srcClose").onclick = () => $("srcDlg").close();
$("adSave").onclick = async () => {
  const rows = Object.entries(addrPending).filter(([, p]) => p.value.trim() !== "").map(([key, p]) => ({
    typeId: detail.id, key, value: p.value.trim(), source: { ...p.source, document: p.source.document || $("adDoc").value.trim() },
  }));
  if (!rows.length) return log("Nothing to save. Type or pick a value first.", true);
  if (rows.some(r => !r.source.document)) return log("Fill in Source document so everyone knows where the addresses came from.", true);
  try {
    summary = await call("POST", "/api/v1/addresses/record", { rows });
    addrPending = {};
    log("Saved " + rows.length + " address(es) on " + detail.id + " with their source. They still need a sign-off.");
    await render();
    renderAddresses();
  } catch (error) {
    log(error.message, true);
  }
};
$("adSign").onclick = async () => {
  const keys = [...document.querySelectorAll(".adTick:checked")].map(i => i.value);
  if (!keys.length) return log("Tick the addresses you checked.", true);
  if (!$("adConfirm").checked) return log("Tick the box that says you compared the addresses with the document.", true);
  try {
    summary = await call("POST", "/api/v1/addresses/verify", { typeId: detail.id, keys, by: $("adBy").value, note: $("adNote").value });
    localStorage.setItem("dcstudio.signer", $("adBy").value);
    $("adConfirm").checked = false;
    log(keys.length + " address(es) on " + detail.id + " signed off by " + $("adBy").value + ".");
    await render();
    renderAddresses();
  } catch (error) {
    log(error.message, true);
  }
};
$("adBy").value = localStorage.getItem("dcstudio.signer") || "";
