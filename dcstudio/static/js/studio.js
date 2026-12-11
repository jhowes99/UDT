// The editor: shared state, the UDT tree, the members table, parameters, validation and equipment match.

const DATA_TYPES = ["Boolean","Int1","Int2","Int4","Int8","Float4","Float8","String","DateTime","DataSet","Document",
  "Int1Array","Int2Array","Int4Array","Int8Array","Float4Array","Float8Array","BooleanArray","StringArray","DateTimeArray","ByteArray"];
const SOURCES = ["memory","opc","expr","reference","derived","db"];
const SOURCE_LABELS = { memory: "memory (stored)", opc: "opc (device)", expr: "expr (calculated)", reference: "reference (another tag)", derived: "derived (converted tag)", db: "db (SQL query)" };
const RANK = { blocking: 3, error: 2, warning: 1, info: 0 };
const PROVIDER = "[default]_types_/";
let summary = null;
let selected = null;
let detail = null;

function pill(severity, text, title) { return el("span", { className: "pill " + severity, textContent: text, title: title || "" }); }
function counts(c) {
  const out = [];
  const bad = (c.blocking || 0) + (c.error || 0);
  if (bad) out.push(pill("error", bad + (bad === 1 ? " error" : " errors")));
  if (c.warning) out.push(pill("warning", c.warning + (c.warning === 1 ? " warning" : " warnings")));
  return out;
}
async function edit(change, note) {
  try {
    summary = await call("POST", "/api/v1/udts/edit", change);
    log(note);
  } catch (error) {
    log(error.message, true);
  }
  await render();
}
async function command(path, note) {
  try {
    summary = await call("POST", path, {});
    log(typeof note === "function" ? note() : note);
    await render();
  } catch (error) {
    log(error.message, true);
  }
}
async function copy(text, what) {
  try { await navigator.clipboard.writeText(text); log("Copied " + what); } catch { log("Clipboard is not available here.", true); }
}
function options(values, current, labels = {}) {
  const list = values.includes(current) || !current ? values : [current, ...values];
  return list.map(v => el("option", { value: v, textContent: labels[v] || v, selected: v === current }));
}
function rowId(path) { return "member-" + encodeURIComponent(path); }
function issueId(issue) { return "issue-" + encodeURIComponent(issue.where + "|" + issue.code); }

// A short badge for the members table. Hover shows the full title and message; a click opens it in the Issues tab.
function issueBadge(issue) {
  const help = ISSUE_HELP[issue.code] || {};
  const badge = pill(issue.severity, help.short || help.title || issue.code, (help.title || issue.code) + "\n" + issue.message + "\nClick for why it matters and how to fix it.");
  badge.classList.add("jump");
  badge.onclick = () => {
    showPane("issues");
    const card = document.getElementById(issueId(issue));
    if (!card) return;
    card.scrollIntoView({ block: "center", behavior: "smooth" });
    card.classList.add("flash");
    setTimeout(() => card.classList.remove("flash"), 1500);
  };
  return badge;
}
function showRow(path) {
  const row = document.getElementById(rowId(path));
  if (!row) return;
  row.scrollIntoView({ block: "center", behavior: "smooth" });
  row.classList.add("flash");
  setTimeout(() => row.classList.remove("flash"), 1500);
}
async function fixReadOnly(paths) {
  for (const path of paths) {
    try {
      summary = await call("POST", "/api/v1/udts/edit", { op: "setMember", typeId: detail.id, path, field: "readOnly", value: true });
      log(path + " set to Read Only");
    } catch (error) {
      log(error.message, true);
    }
  }
  await render();
}

async function load() {
  summary = await call("GET", "/api/v1/workspace");
  if (summary.sandboxUrl) $("pullUrl").value = $("chUrl").value = summary.sandboxUrl;
  const asked = new URLSearchParams(location.search).get("udt");  // /?udt=<type id>, used by the Learn page's links
  if (asked && summary.types.some(t => t.id === asked)) selected = asked;
  if (!selected && summary.types.length) selected = summary.types[0].id;
  await render();
  await renderLibrary();
  log("Loaded " + summary.loadedFrom + ". Only Verify & build and Pull contact a gateway, and only one on this PC.");
}

function renderHeader() {
  const savedAt = summary.savedAt ? new Date(summary.savedAt).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : null;
  const every = summary.autosaveSeconds ? "Auto-saves every " + Math.round(summary.autosaveSeconds / 60 * 10) / 10 + " min" : "Auto-save off";
  $("saved").textContent = summary.autosaveError ? "Auto-save failed" : (savedAt ? "Saved " + savedAt : every);
  $("saved").title = (summary.autosaveError ? summary.autosaveError + "\n" : "") + every + ".\nWorking copy: " + summary.savePath + "\nThe source file is never overwritten.";
  $("saved").style.color = summary.autosaveError ? "var(--bad)" : "";
  $("totals").replaceChildren();
  $("undo").disabled = !summary.canUndo;
  $("redo").disabled = !summary.canRedo;
}

const collapsed = new Set(JSON.parse(localStorage.getItem("dcstudio.collapsed") || "[]"));
const PROTOCOLS = ["Modbus", "BACnet", "SNMP", "MQTT"];
function protocolOf(id) {
  const leaf = id.split("/").pop();
  return PROTOCOLS.find(p => leaf.includes("_" + p)) || "";
}
function fuzzy(text, query) {
  const t = text.toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every(word => t.includes(word));
}
function visibleTypes() {
  const filter = $("filter").value.trim();
  return summary.types.filter(t => !filter || fuzzy(t.id, filter));
}
function renderTree() {
  const filter = $("filter").value.trim();
  const types = visibleTypes();
  const items = [el("div", { className: "root", textContent: PROVIDER })];
  const perFolder = {};
  for (const t of types) {
    const folder = t.id.split("/").slice(0, -1).join("/");
    perFolder[folder] = (perFolder[folder] || 0) + 1;
  }
  let lastFolder = null;
  let lastGroup = null;
  for (const t of types) {
    const folder = t.id.split("/").slice(0, -1).join("/");
    const closed = !filter && collapsed.has(folder) && t.id !== selected;
    const group = t.id.startsWith("DataCenter/") ? "Data center library" : "Imported types";
    if (group !== lastGroup) {
      items.push(el("div", {
        className: "group",
        textContent: group,
        title: group === "Imported types" ? "UDTs you brought in from a file, a backup, or a gateway. They are not part of the DataCenter library." : "The DataCenter library UDTs.",
      }));
      lastGroup = group;
    }
    if (folder !== lastFolder) {
      items.push(el("div", {
        className: "folder",
        title: "Click to open or close",
        onclick: () => {
          collapsed.has(folder) ? collapsed.delete(folder) : collapsed.add(folder);
          localStorage.setItem("dcstudio.collapsed", JSON.stringify([...collapsed]));
          renderTree();
        },
      },
        el("span", { className: "caret", textContent: !filter && collapsed.has(folder) ? "▸" : "▾" }),
        el("span", { textContent: (folder || "(root)") + "/" }),
        el("span", { className: "n", textContent: perFolder[folder] })));
      lastFolder = folder;
    }
    if (closed) continue;
    const proto = protocolOf(t.id);
    items.push(el("button", {
      className: t.id === selected ? "active" : "",
      title: PROVIDER + t.id + (t.parent ? "\nInherits " + t.parent : ""),
      onclick: async () => { selected = t.id; await render(); },
    },
      el("span", { className: "name", textContent: t.id.split("/").pop() }),
      proto ? el("span", { className: "proto", textContent: proto }) : null,
      el("span", { className: "count", textContent: t.memberCount }),
    ));
  }
  $("tree").replaceChildren(...items);
}

async function render() {
  if (selected && !summary.types.some(t => t.id === selected)) selected = summary.types[0]?.id || null;
  renderHeader();
  renderTree();
  if (!selected) return;
  try {
    detail = await call("GET", "/api/v1/udts/detail?id=" + encodeURIComponent(selected));
  } catch (error) {
    log(error.message, true);
    return;
  }
  $("tagPath").textContent = PROVIDER + detail.id;

  const bad = detail.issues.filter(i => RANK[i.severity] >= RANK.error).length;
  const warn = detail.issues.filter(i => i.severity === "warning").length;
  const reasons = [];
  if (bad) reasons.push([bad + (bad === 1 ? " problem" : " problems") + " must be fixed.", "issues"]);
  if (detail.match && !detail.match.productionExportAllowed) {
    reasons.push([detail.match.classification === "exact_match"
      ? "The equipment definition it matches is not approved yet."
      : "It is not an exact match to an approved equipment definition.", "match"]);
  }
  if (warn) reasons.push([warn + (warn === 1 ? " warning" : " warnings") + " to check.", "issues"]);
  const ready = !bad && detail.match && detail.match.productionExportAllowed;
  $("status").replaceChildren(el("div", { className: "status " + (ready ? "ready" : "notready") },
    el("strong", { textContent: ready ? "Ready for production export." : "Not ready for production export yet." }),
    ...reasons.map(([text, pane]) => el("a", { className: "why", textContent: text, title: "Show it in the " + PANE_NAMES[pane] + " tab", onclick: () => showPane(pane) })),
  ));

  const parentSelect = el("select", {
    onchange: e => edit({ op: "setParent", typeId: detail.id, parent: e.target.value }, "Parent of " + detail.id + " set to " + (e.target.value || "none")),
  }, el("option", { value: "", textContent: "(no parent)" }), ...summary.types.filter(t => t.id !== detail.id).map(t => el("option", { value: t.id, textContent: t.id, selected: t.id === detail.parent })));
  const chip = (id, current) => el("span", {
    className: "chip" + (current ? " current" : ""),
    textContent: id.split("/").pop(),
    title: PROVIDER + id + (current ? "" : "\nClick to open"),
    onclick: current ? undefined : () => go(id),
  });
  const chain = [...detail.ancestors].reverse();
  $("crumbs").replaceChildren(
    el("span", { className: "muted", textContent: "Inherits:" }),
    ...(chain.length ? chain.flatMap(id => [chip(id), el("span", { className: "sep", textContent: "→" })]) : [el("span", { className: "muted", textContent: "nothing (root type)" }), el("span", { className: "sep", textContent: "·" })]),
    chip(detail.id, true),
    ...(detail.children.length ? [el("span", { className: "sep", textContent: "  Children:" }), ...detail.children.map(id => chip(id))] : []),
  );
  $("typeDoc").textContent = detail.documentation || "";
  $("inherit").replaceChildren(
    el("span", { className: "muted", textContent: detail.members.length + " set here, " + detail.inheritedMemberCount + " inherited" }),
    el("label", { title: "The Parent Data Type this UDT inherits from" }, "Parent", parentSelect),
  );

  const byMember = {};
  for (const issue of detail.issues) (byMember[issue.where] ||= []).push(issue);
  const memberQuery = $("memberFilter").value.trim();
  const keep = m => !memberQuery || fuzzy(m.path + " " + (m.opcItemPath || "") + " " + (m.sourceTagPath || "") + " " + (m.expression || ""), memberQuery);
  const addressOf = m => m.valueSource === "reference" ? ["sourceTagPath", m.sourceTagPath] : ["opcItemPath", m.opcItemPath];

  const inheritedRows = !$("showInherited").checked ? [] : detail.inherited.filter(keep).map(m => {
    const [, address] = addressOf(m);
    const shown = m.valueSource === "expr" ? m.expression : (m.value !== undefined && m.value !== null ? (typeof m.value === "object" ? JSON.stringify(m.value) : String(m.value)) : "");
    return el("tr", { className: "inherited", id: rowId(m.path) },
      el("td", {}, el("code", { textContent: m.path.split("/").pop(), title: m.documentation || m.path }),
        el("div", { className: "from" }, (m.path.includes("/") ? m.path.split("/").slice(0, -1).join("/") + "/ · " : ""), "from ",
          el("a", { textContent: m.from.split("/").pop(), title: "Open " + m.from, onclick: () => go(m.from, m.path) })), alarmLine(m)),
      el("td", { textContent: m.tagType === "AtomicTag" ? m.dataType : m.tagType }),
      el("td", { textContent: m.valueSource || "" }),
      el("td", {}, el("code", { textContent: address || "" })),
      el("td", {}, el("code", { textContent: shown })),
      el("td", { textContent: m.engUnit || "" }),
      el("td", { className: "center", textContent: m.readOnly ? "✓" : "" }),
      el("td", {}),
      el("td", {}, m.tagType === "AtomicTag" ? el("button", {
        className: "link", textContent: "Override",
        title: "Copy this member onto " + detail.id.split("/").pop() + " so you can change it here. Everything you do not change still comes from " + m.from.split("/").pop() + ".",
        onclick: () => edit({ op: "overrideMember", typeId: detail.id, path: m.path }, m.path + " overridden on " + detail.id),
      }) : ""),
    );
  });

  $("members").replaceChildren(...detail.members.filter(keep).map(m => {
    const atomic = m.tagType === "AtomicTag";
    const issues = byMember[detail.id + "/" + m.path] || [];
    const worst = issues.reduce((w, i) => RANK[i.severity] > RANK[w] ? i.severity : w, "info");
    const field = (name, value, placeholder, mono) => el("input", {
      type: "text",
      className: mono ? "mono" : "",
      value: value ?? "",
      placeholder: placeholder || "",
      spellcheck: false,
      disabled: !atomic,
      onchange: e => edit({ op: "setMember", typeId: detail.id, path: m.path, field: name, value: e.target.value }, m.path + " " + name + " changed"),
    });
    const valueField = m.valueSource === "expr"
      ? field("expression", m.expression, "expression", true)
      : field("value", typeof m.value === "object" && m.value !== null ? JSON.stringify(m.value) : m.value, "value");
    const folder = m.path.includes("/") ? m.path.split("/").slice(0, -1).join("/") + "/" : "";
    return el("tr", { className: issues.length ? worst : "", id: rowId(m.path) },
      el("td", {},
        el("input", {
          type: "text", value: m.path.split("/").pop(), title: m.path, spellcheck: false,
          onchange: e => edit({ op: "renameMember", typeId: detail.id, path: m.path, name: e.target.value }, m.path + " renamed to " + e.target.value),
        }),
        folder || !atomic ? el("div", { className: "sub", textContent: folder + (atomic ? "" : "UDT instance of " + m.typeId) }) : null,
        alarmLine(m),
        m.overrides ? el("div", { className: "sub override" }, "overrides ", el("a", { className: "jump", textContent: m.overrides.split("/").pop(), onclick: () => go(m.overrides, m.path) })) : null),
      el("td", {}, atomic ? el("select", { onchange: e => edit({ op: "setMember", typeId: detail.id, path: m.path, field: "dataType", value: e.target.value }, m.path + " data type changed") }, ...options(DATA_TYPES, m.dataType)) : ""),
      el("td", {}, atomic ? el("select", { onchange: e => edit({ op: "setMember", typeId: detail.id, path: m.path, field: "valueSource", value: e.target.value }, m.path + " value source changed") }, ...options(SOURCES, m.valueSource, SOURCE_LABELS)) : m.valueSource),
      el("td", {}, field(addressOf(m)[0], addressOf(m)[1], ["opc", "reference"].includes(m.valueSource) ? "not set" : "", true)),
      el("td", {}, valueField),
      el("td", {}, field("engUnit", m.engUnit, "")),
      el("td", { className: "center" }, atomic ? el("input", {
        type: "checkbox", checked: m.readOnly,
        title: m.writePermissions ? "writePermissions is set on this member" : "readOnly",
        onchange: e => edit({ op: "setMember", typeId: detail.id, path: m.path, field: "readOnly", value: e.target.checked }, m.path + " readOnly " + e.target.checked),
      }) : ""),
      el("td", {}, el("div", { className: "issues" }, ...issues.map(issueBadge))),
      el("td", {}, el("button", {
        className: "link",
        textContent: m.overrides ? "Revert" : "Remove",
        title: m.overrides ? "Drop the change here. The member goes back to what " + m.overrides.split("/").pop() + " defines." : "Delete this member from the UDT",
        onclick: () => edit({ op: "removeMember", typeId: detail.id, path: m.path }, m.path + (m.overrides ? " reverted to " + m.overrides : " removed")),
      })),
    );
  }), ...inheritedRows);

  const paramQuery = $("paramFilter").value.trim();
  const allParams = Object.entries(detail.effectiveParameters);
  $("paramFilter").hidden = allParams.length < 8;
  $("params").replaceChildren(...allParams.filter(([key]) => !paramQuery || fuzzy(key, paramQuery)).map(([key, p]) => {
    const own = key in detail.parameters;
    const source = own ? detail.parameterOverrides[key] : detail.parameterSources[key];
    const value = p && p.value !== undefined && p.value !== null ? String(p.value) : "";
    return el("tr", { className: own ? "" : "inherited" },
      el("td", { className: "key", title: (p && p.dataType) || "String" }, "{" + key + "}",
        source ? el("div", { className: "psrc" }, own ? "overrides " : "from ",
          el("a", { className: "jump", textContent: source.split("/").pop(), onclick: () => go(source) })) : null),
      el("td", {}, el("input", {
        type: "text",
        value: own ? value : "",
        placeholder: own ? "no default" : (value ? value + " (inherited)" : "no default, type to set here"),
        title: own ? "" : "Typing a value sets it on " + detail.id.split("/").pop() + " only",
        spellcheck: false,
        onchange: e => edit({ op: "setParameter", typeId: detail.id, key, dataType: (p && p.dataType) || "String", value: e.target.value }, "{" + key + "} set on " + detail.id.split("/").pop()),
      })),
      el("td", {}, own ? el("button", {
        className: "link",
        textContent: source ? "Revert" : "Remove",
        onclick: () => edit({ op: "removeParameter", typeId: detail.id, key }, "{" + key + "} " + (source ? "reverted to " + source : "removed from " + detail.id)),
      }) : ""),
    );
  }));
  $("stdBtn").hidden = !detail.standard;
  $("simBtn").hidden = !detail.simulator;
  const addr = detail.addresses;
  $("addrBtn").hidden = !addr.length;
  const empty = addr.filter(a => a.status === "empty").length;
  const signed = addr.filter(a => a.status === "verified").length;
  $("addrBtn").querySelector("b").textContent = "Device addresses (" + signed + "/" + addr.length + " signed off)";
  $("inheritedParams").textContent = addr.length
    ? addr.length + " device addresses: " + signed + " signed off, " + (addr.length - signed - empty) + " filled but not signed off, " + empty + " empty. Use Tools, Device addresses to fill them from the register map."
    : "";

  const v = [];
  for (const c of summary.inheritanceCycles) v.push(el("div", { className: "issue" }, el("div", { className: "head" }, pill("blocking", "blocking"), el("code", { textContent: "inheritance-cycle" })), el("div", { className: "msg", textContent: c })));
  const sorted = [...detail.issues].sort((a, b) => RANK[b.severity] - RANK[a.severity]);
  const writeOpen = sorted.filter(i => i.code === "write-open" && i.where !== detail.id).map(i => i.where.slice(detail.id.length + 1));
  const unbound = sorted.filter(i => i.code === "parameter-not-bound").length;
  if (unbound) {
    v.push(el("div", { className: "row" }, el("button", {
      className: "primary",
      textContent: "Fix " + unbound + " address" + (unbound === 1 ? "" : "es") + " on this UDT",
      title: "Turns each {parameter} address into a parameter binding, the form Ignition fills in. One undo step.",
      onclick: () => edit({ op: "bindParameters", typeId: detail.id }, "Addresses on " + detail.id.split("/").pop() + " now use parameter bindings."),
    }), el("button", {
      textContent: "Fix every UDT",
      onclick: () => edit({ op: "bindParameters", typeId: "*" }, "Addresses on every UDT now use parameter bindings."),
    })));
  }
  if (writeOpen.length > 1) {
    v.push(el("div", { className: "row" }, el("button", {
      textContent: "Make all " + writeOpen.length + " writable members Read Only",
      title: "Ticks Read Only on each one. Each change can be undone.",
      onclick: () => fixReadOnly(writeOpen),
    })));
  }
  for (const i of sorted) {
    const member = i.where === detail.id ? "" : i.where.slice(detail.id.length + 1);
    const help = ISSUE_HELP[i.code];
    v.push(el("div", {
      id: issueId(i),
      className: "issue" + (member ? " clickable" : ""),
      title: member ? "Click to show this member" : "",
      onclick: member ? () => showRow(member) : undefined,
    },
      el("div", { className: "head" }, pill(i.severity, i.severity), el("span", { className: "title", textContent: help ? help.title : i.code })),
      el("div", { className: "muted", textContent: member ? "Member: " + member : "The whole definition" }),
      ...(help ? [
        el("div", { className: "why" }, el("b", { textContent: "Why it matters: " }), help.why),
        el("div", { className: "why" }, el("b", { textContent: "How to fix: " }), help.fix),
      ] : []),
      ...(ISSUE_DOCS[i.code] ? [el("div", { className: "why" }, el("a", {
        href: ISSUE_DOCS[i.code], target: "_blank", rel: "noopener", textContent: "Ignition docs",
        onclick: e => e.stopPropagation(),
      }))] : []),
      el("div", { className: "tech", textContent: i.code + ": " + i.message }),
      ...(i.code === "write-open" && member ? [el("div", { className: "fix" }, el("button", {
        textContent: "Make Read Only",
        onclick: e => { e.stopPropagation(); fixReadOnly([member]); },
      }))] : []),
    ));
  }
  if (!sorted.length && !summary.inheritanceCycles.length) v.push(el("div", {}, pill("ok", "No issues on this type")));
  v.push(el("div", { className: "muted", style: "margin-top:6px", textContent: "Studio checks against the Ignition 8.3.6 Standard rules. Not a gateway result." }));
  $("validation").replaceChildren(...v);
  const errors = sorted.filter(i => RANK[i.severity] >= RANK.error).length + summary.inheritanceCycles.length;
  $("issueCount").replaceChildren(...(errors ? [pill("error", String(errors))] : sorted.length ? [pill("warning", String(sorted.length))] : []));
  $("matchMark").replaceChildren(...(detail.match ? [pill(detail.match.productionExportAllowed ? "ok" : "warning", detail.match.productionExportAllowed ? "✓" : "!")] : []));

  if (detail.match) {
    const allowed = detail.match.productionExportAllowed;
    $("match").replaceChildren(
      el("div", { className: "row" }, pill(allowed ? "ok" : "error", allowed ? "Production export allowed" : "Production export blocked"), el("strong", { textContent: detail.match.classification.replaceAll("_", " ") })),
      el("div", { textContent: MATCH_HELP[detail.match.classification] || "" }),
      el("div", { className: "plain", textContent: "Compared with the equipment definition " + (detail.match.definitionId || "(none)") + ". Production export needs an exact match to an approved definition, so a template is never shipped on a guess." }),
      el("div", { className: "plain", style: "margin-top:6px", textContent: "Details:" }),
      el("ul", { className: "reasons" }, ...detail.match.reasons.map(r => el("li", { textContent: r }))),
    );
  } else {
    $("match").replaceChildren(el("div", { className: "muted", textContent: "No equipment library loaded." }));
  }

  $("native").textContent = JSON.stringify(detail.native, null, 2);
}

$("newType").append(...options(DATA_TYPES, "Float4"));
$("newSource").append(...options(SOURCES, "memory", SOURCE_LABELS));
$("resources").replaceChildren(...RESOURCES.map(g => el("div", { className: "group" },
  el("b", { textContent: g.group }),
  el("ul", {}, ...g.links.map(([title, href, desc]) => el("li", {},
    el("a", { href, target: "_blank", rel: "noopener", textContent: title }),
    el("span", { className: "desc", textContent: " " + desc }),
  ))),
)));
$("menuBtn").onclick = () => $("menu").showModal();
$("menuClose").onclick = () => $("menu").close();
for (const tab of document.querySelectorAll("#menu .tab")) {
  tab.onclick = () => {
    for (const other of document.querySelectorAll("#menu .tab")) other.classList.toggle("active", other === tab);
    $("tab-howto").hidden = tab.dataset.tab !== "howto";
    $("tab-links").hidden = tab.dataset.tab !== "links";
  };
}
if (!localStorage.getItem("dcstudio.seenMenu") && !location.search.includes("tour=")) { localStorage.setItem("dcstudio.seenMenu", "1"); $("menu").showModal(); }
$("addMember").onclick = () => edit({
  op: "addMember", typeId: selected, folder: $("newFolder").value, name: $("newName").value,
  dataType: $("newType").value, valueSource: $("newSource").value,
}, "Added " + $("newName").value);
$("addParam").onclick = () => edit({ op: "setParameter", typeId: selected, key: $("paramKey").value, dataType: "String", value: $("paramValue").value }, "Parameter " + $("paramKey").value + " set");
$("undo").onclick = () => command("/api/v1/undo", "Undo");
$("redo").onclick = () => command("/api/v1/redo", "Redo");
$("save").onclick = () => command("/api/v1/save", () => "Saved to " + summary.savePath);
$("filter").oninput = renderTree;
$("memberFilter").oninput = () => render();
$("paramFilter").oninput = () => render();

// Right column: one tab at a time. The choice is remembered.
const PANE_NAMES = { params: "Parameters", issues: "Issues", match: "Equipment" };
function showPane(name) {
  if (!PANE_NAMES[name]) name = "params";
  for (const tab of document.querySelectorAll(".ptab")) tab.classList.toggle("active", tab.dataset.pane === name);
  for (const key of Object.keys(PANE_NAMES)) $("pane-" + key).hidden = key !== name;
  localStorage.setItem("dcstudio.pane", name);
}
for (const tab of document.querySelectorAll(".ptab")) tab.onclick = () => showPane(tab.dataset.pane);
showPane(localStorage.getItem("dcstudio.pane"));

// Bottom strip: native JSON and the log stay folded until asked for. Clicking the open one folds it again.
function showFoot(name) {
  const open = ["native", "log"].includes(name) && $(name).hidden ? name : "";
  for (const tab of document.querySelectorAll(".ftab")) tab.classList.toggle("active", tab.dataset.pane === open);
  for (const pane of document.querySelectorAll(".fpane")) pane.hidden = pane.id !== open;
  $("foot").classList.toggle("open", !!open);
  localStorage.setItem("dcstudio.foot", open);
}
for (const tab of document.querySelectorAll(".ftab")) tab.onclick = () => showFoot(tab.dataset.pane);
$("lastLog").onclick = () => { if ($("log").hidden) showFoot("log"); };
showFoot(localStorage.getItem("dcstudio.foot") || "");
$("showInherited").checked = localStorage.getItem("dcstudio.showInherited") !== "0";
$("showInherited").onchange = e => { localStorage.setItem("dcstudio.showInherited", e.target.checked ? "1" : "0"); render(); };

async function go(id, path) {
  if (!summary.types.some(t => t.id === id)) return log(id + " is not in this document.", true);
  selected = id;
  $("memberFilter").value = "";
  await render();
  document.querySelector("#tree button.active")?.scrollIntoView({ block: "nearest" });
  if (path) {
    const row = document.getElementById(rowId(path));
    if (row) { row.scrollIntoView({ block: "center" }); row.classList.add("flash"); setTimeout(() => row.classList.remove("flash"), 1500); }
  }
}

$("stdBtn").onclick = () => detail && edit({ op: "applyStandard", typeId: detail.id },
  "Standard alarms and history added to " + detail.id.split("/").pop() + ". Alarm limits are starting values: confirm them in Parameters.");
function alarmLine(m) {
  const parts = [...(m.alarms || []).map(name => "alarm: " + name), ...(m.history ? ["history"] : [])];
  return parts.length ? el("div", { className: "sub alarmline", textContent: parts.join(" · ") }) : null;
}
$("copyJson2").onclick = () => detail && copy(JSON.stringify(detail.native, null, 2), "native JSON for " + detail.id);

window.addEventListener("beforeunload", e => { if (summary?.dirty && !summary.autosaveSeconds) e.preventDefault(); });
setInterval(async () => {
  try {
    const fresh = await call("GET", "/api/v1/workspace");
    if (fresh.savedAt !== summary?.savedAt || fresh.dirty !== summary?.dirty || fresh.autosaveError !== summary?.autosaveError) { summary = fresh; renderHeader(); }
  } catch { /* editor stopped; the next action reports it */ }
}, 20000);

document.addEventListener("DOMContentLoaded", () => load().catch(error => log(error.message, true)));
