// The Graph page: draw equipment and links, associate UDTs, and check the graph.

const SVG = "http://www.w3.org/2000/svg";
const NODE_W = 160, NODE_H = 44;
let graphs = [], current = null, findings = [], selected = null;
let view = { x: -40, y: -40, scale: 1 };
let drag = null;

function sv(tag, attrs) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
  return node;
}
const editable = () => current && current.role !== "baseline";

async function refreshList() {
  const data = await call("GET", "/api/v1/graphs");
  graphs = data.graphs;
  $("graphCount").textContent = graphs.length ? graphs.length : "";
  $("list").replaceChildren(...(graphs.length ? graphs.map(g => el("button", {
    className: "item" + (current && current.id === g.id ? " active" : ""),
    onclick: () => openGraph(g.id),
  }, el("span", { className: "name", text: g.id }), el("span", { className: "meta", text: g.nodes + " nodes" }), el("span", { className: "pill " + (g.role === "baseline" ? "warning" : "info"), text: g.role }))) : [el("div", { className: "empty", text: "No graphs yet. Type an id above and click New." })]));
}

async function openGraph(id) {
  try {
    const data = await call("GET", "/api/v1/graphs/one?id=" + encodeURIComponent(id));
    current = data.graph;
    findings = data.findings || [];
    selected = null;
    fit();
    renderAll();
    await refreshList();
  } catch (error) { log(error.message, true); }
}

function show(data) {
  current = data.graph;
  if (data.findings) findings = data.findings;
  if (selected && selected.kind === "node" && !current.nodes.some(n => n.id === selected.id)) selected = null;
  if (selected && selected.kind === "rel" && !current.relationships.some(r => r.id === selected.id)) selected = null;
  renderAll();
  refreshList();
}

async function op(body, message) {
  if (!editable()) { log("This graph is a baseline. Clone it before editing.", true); return; }
  try {
    show(await call("POST", "/api/v1/graphs/op", { id: current.id, op: body }));
    if (message) log(message);
  } catch (error) { log(error.message, true); }
}

function renderAll() {
  const on = !!current;
  for (const id of ["undo", "redo", "validate", "generate", "export", "layout"]) $(id).disabled = !on;
  if (on && !editable()) { $("undo").disabled = true; $("redo").disabled = true; $("layout").disabled = true; }
  $("current").replaceChildren(...(on ? [el("span", { className: "mono", text: current.id }), " ", el("span", { className: "pill " + (current.role === "baseline" ? "warning" : "info"), text: current.role + " · v" + current.version })] : []));
  draw();
  renderSide();
  renderPop();
  renderFindings();
}

function badIds() {
  const ids = new Set();
  for (const f of findings) if (f.status === "failed") ids.add(String(f.path || "").split(".")[0]);
  return ids;
}

function draw() {
  const box = $("canvas");
  if (!current) { box.replaceChildren(startCard()); return; }
  if (!current.nodes.length) {
    box.replaceChildren(el("div", { className: "empty", text: editable() ? "This graph is empty. Add a node from the panel on the right." : "This baseline graph is empty." }));
    return;
  }
  const rect = box.getBoundingClientRect();
  const w = Math.max(rect.width, 200) / view.scale, h = Math.max(rect.height, 200) / view.scale;
  const svg = sv("svg", { viewBox: `${view.x} ${view.y} ${w} ${h}` });
  const defs = sv("defs");
  const marker = sv("marker", { id: "arrow", viewBox: "0 0 10 10", refX: "10", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" });
  marker.append(sv("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: "#7f8fa0" }));
  defs.append(marker);
  svg.append(defs);
  const byId = Object.fromEntries(current.nodes.map(n => [n.id, n]));
  for (const rel of current.relationships) {
    const a = byId[rel.source], b = byId[rel.target];
    if (!a || !b) continue;
    const [x1, y1, x2, y2] = edgePoints(a, b);
    const g = sv("g", { class: "gedge" });
    const line = sv("line", { x1, y1, x2, y2, "marker-end": "url(#arrow)" });
    if (selected && selected.kind === "rel" && selected.id === rel.id) line.setAttribute("style", "stroke: #f6b324; stroke-width: 3");
    const label = sv("text", { x: (x1 + x2) / 2 + 4, y: (y1 + y2) / 2 - 4 });
    label.textContent = rel.type;
    g.append(line, label);
    g.addEventListener("pointerdown", e => { e.stopPropagation(); selected = { kind: "rel", id: rel.id }; renderAll(); });
    svg.append(g);
  }
  const bad = badIds();
  for (const node of current.nodes) {
    const classes = ["gnode", node.type];
    if (selected && selected.kind === "node" && selected.id === node.id) classes.push("sel");
    if (bad.has(node.id)) classes.push("bad");
    const g = sv("g", { class: classes.join(" "), transform: `translate(${node.x},${node.y})` });
    g.append(sv("rect", { width: NODE_W, height: NODE_H, rx: 5 }));
    const t1 = sv("text", { x: 10, y: 18, class: "t1" });
    t1.textContent = clip(node.properties.name || node.id, 22);
    const t2 = sv("text", { x: 10, y: 34, class: "t2" });
    t2.textContent = clip(node.type + (node.properties.udtType ? " · " + node.properties.udtType.split("/").pop() : ""), 26);
    g.append(t1, t2);
    g.addEventListener("pointerdown", e => {
      e.stopPropagation();
      const again = selected && selected.kind === "node" && selected.id === node.id;
      selected = { kind: "node", id: node.id };
      drag = { kind: "node", id: node.id, sx: e.clientX, sy: e.clientY, x: node.x, y: node.y, moved: false };
      if (!again) renderPop();
      draw();
    });
    svg.append(g);
  }
  svg.addEventListener("pointerdown", e => {
    drag = { kind: "pan", sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y, moved: false };
    box.classList.add("panning");
  });
  svg.addEventListener("wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 1.1 : 0.9); }, { passive: false });
  box.replaceChildren(svg);
  positionPop();
}

function anchorFor() {
  if (!current || !selected) return null;
  if (selected.kind === "node") {
    const node = current.nodes.find(n => n.id === selected.id);
    return node ? { x: node.x, y: node.y, w: NODE_W, h: NODE_H } : null;
  }
  const rel = current.relationships.find(r => r.id === selected.id);
  const a = rel && current.nodes.find(n => n.id === rel.source), b = rel && current.nodes.find(n => n.id === rel.target);
  if (!a || !b) return null;
  const [x1, y1, x2, y2] = edgePoints(a, b);
  return { x: (x1 + x2) / 2, y: (y1 + y2) / 2, w: 0, h: 0 };
}
function positionPop() {
  const pop = $("pop");
  if (pop.hidden) return;
  const anchor = anchorFor();
  if (!anchor) { pop.hidden = true; return; }
  const canvas = $("canvas");
  const wrap = $("canvasWrap").getBoundingClientRect();
  const left0 = canvas.offsetLeft, top0 = canvas.offsetTop;
  const sx = left0 + (anchor.x - view.x) * view.scale, sy = top0 + (anchor.y - view.y) * view.scale;
  const width = pop.offsetWidth, height = pop.offsetHeight;
  let left = sx + anchor.w * view.scale + 14;
  if (left + width > wrap.width - 8) left = sx - width - 14;
  if (left < 8) left = Math.max(8, wrap.width - width - 8);
  let top = sy - 12;
  top = Math.max(top0 + 8, Math.min(top, wrap.height - height - 8));
  pop.style.left = left + "px";
  pop.style.top = top + "px";
}
function closePop() { selected = null; renderAll(); }

function edgePoints(a, b) {
  const ax = a.x + NODE_W / 2, ay = a.y + NODE_H / 2, bx = b.x + NODE_W / 2, by = b.y + NODE_H / 2;
  const clipTo = (cx, cy, dx, dy) => {
    const sx = dx ? (NODE_W / 2) / Math.abs(dx) : Infinity, sy = dy ? (NODE_H / 2) / Math.abs(dy) : Infinity;
    const s = Math.min(sx, sy);
    return [cx + dx * s, cy + dy * s];
  };
  const [x1, y1] = clipTo(ax, ay, bx - ax, by - ay);
  const [x2, y2] = clipTo(bx, by, ax - bx, ay - by);
  return [x1, y1, x2, y2];
}
function clip(text, n) { text = String(text); return text.length > n ? text.slice(0, n - 1) + "…" : text; }

window.addEventListener("pointermove", e => {
  if (!drag || !current) return;
  if (drag.kind === "pan") {
    if (Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) > 3) drag.moved = true;
    view.x = drag.vx - (e.clientX - drag.sx) / view.scale;
    view.y = drag.vy - (e.clientY - drag.sy) / view.scale;
    draw();
    return;
  }
  if (!editable()) return;
  const node = current.nodes.find(n => n.id === drag.id);
  if (!node) return;
  node.x = Math.round(drag.x + (e.clientX - drag.sx) / view.scale);
  node.y = Math.round(drag.y + (e.clientY - drag.sy) / view.scale);
  drag.moved = true;
  draw();
});
window.addEventListener("pointerup", async () => {
  const d = drag;
  drag = null;
  $("canvas").classList.remove("panning");
  if (d && d.kind === "pan" && !d.moved && selected) { closePop(); return; }
  if (!d || d.kind !== "node" || !d.moved || !editable()) return;
  const node = current.nodes.find(n => n.id === d.id);
  if (node) await op({ op: "move-node", id: node.id, x: node.x, y: node.y });
});

function zoom(factor) {
  const box = $("canvas").getBoundingClientRect();
  const cx = view.x + box.width / view.scale / 2, cy = view.y + box.height / view.scale / 2;
  view.scale = Math.min(3, Math.max(0.25, view.scale * factor));
  view.x = cx - box.width / view.scale / 2;
  view.y = cy - box.height / view.scale / 2;
  draw();
}
function fit() {
  if (!current || !current.nodes.length) { view = { x: -40, y: -40, scale: 1 }; return; }
  const xs = current.nodes.map(n => n.x), ys = current.nodes.map(n => n.y);
  const minX = Math.min(...xs) - 40, minY = Math.min(...ys) - 40;
  const maxX = Math.max(...xs) + NODE_W + 40, maxY = Math.max(...ys) + NODE_H + 40;
  const box = $("canvas").getBoundingClientRect();
  const scale = Math.min(1.25, Math.max(0.5, Math.min(box.width / (maxX - minX), box.height / (maxY - minY))));
  view = { x: minX, y: minY, scale: isFinite(scale) && scale > 0 ? scale : 1 };
}
$("zoomIn").onclick = () => zoom(1.2);
$("zoomOut").onclick = () => zoom(1 / 1.2);
$("fit").onclick = () => { fit(); draw(); };
$("layout").onclick = async () => {
  if (!editable()) return;
  await op({ op: "layout" }, "Arranged in tiers by what feeds what. Undo puts it back.");
  fit();
  draw();
};

function field(label, input) { return el("label", { className: "field" }, el("span", { text: label }), input); }

function renderSide() {
  const side = $("side");
  if (!current) { $("sideTitle").textContent = "Add to graph"; side.replaceChildren(el("div", { className: "empty", text: "Open or make a graph first." })); return; }
  $("sideTitle").textContent = "Add to graph";
  if (!editable()) {
    const newId = el("input", { className: "mono", placeholder: current.id + "-candidate", spellcheck: false });
    side.replaceChildren(el("div", { className: "card" },
      el("b", { text: "This is a baseline" }),
      el("div", { className: "plain", text: "Baselines are not edited. Clone it into a candidate, then edit the candidate. The baseline file stays as it is." }),
      el("div", { className: "row" }, newId, el("button", { className: "primary", text: "Clone", onclick: async () => {
        try { const d = await call("POST", "/api/v1/graphs/clone", { id: current.id, newId: newId.value || current.id + "-candidate" }); await refreshList(); await openGraph(d.graph.id); log("Cloned into " + d.graph.id + "."); }
        catch (error) { log(error.message, true); }
      } })),
    ));
    return;
  }
  const types = Object.keys(current.schema.nodeTypes);
  const nid = el("input", { className: "mono", placeholder: "ups-a", spellcheck: false });
  const ntype = el("select", {}, ...types.map(t => el("option", { value: t, text: t })));
  const nname = el("input", { placeholder: "UPS A" });
  const relTypes = Object.keys(current.schema.relationships);
  const rtype = el("select", {}, ...relTypes.map(t => el("option", { value: t, text: t })));
  const options = () => current.nodes.map(n => el("option", { value: n.id, text: n.id }));
  const rsrc = el("select", {}, ...options());
  const rdst = el("select", {}, ...options());
  if (current.nodes.length > 1) rdst.value = current.nodes[current.nodes.length - 1].id;
  const prefix = el("input", { className: "mono", placeholder: "row1", spellcheck: false });
  side.replaceChildren(
    el("div", { className: "card" },
      el("b", { text: "Node" }),
      field("Id", nid), field("Type", ntype), field("Name", nname),
      el("div", { className: "row" }, el("span", { className: "grow" }), el("button", { className: "primary", text: "Add node", onclick: async () => {
        const id = nid.value.trim();
        const count = current.nodes.length;
        await op({ op: "add-node", id, type: ntype.value, x: 40 + (count % 4) * (NODE_W + 40), y: 40 + Math.floor(count / 4) * (NODE_H + 70), properties: { name: nname.value.trim() } }, "Added node " + id + ".");
        selected = current.nodes.some(n => n.id === id) ? { kind: "node", id } : selected;
        renderAll();
      } })),
    ),
    el("div", { className: "card" },
      el("b", { text: "Relationship" }),
      current.nodes.length < 2 ? el("div", { className: "plain", text: "Add at least two nodes first." }) : el("div", {},
        field("Type", rtype), field("From", rsrc), field("To", rdst),
        el("div", { className: "row" }, el("span", { className: "grow" }), el("button", { className: "primary", text: "Add relationship", onclick: () => op({ op: "add-relationship", id: "r-" + rsrc.value + "-" + rdst.value, type: rtype.value, source: rsrc.value, target: rdst.value }, "Linked " + rsrc.value + " to " + rdst.value + ".") })),
      ),
    ),
    el("div", { className: "card" },
      el("b", { text: "Synthetic template" }),
      el("div", { className: "plain", text: "Adds a site that contains one equipment node. It is an example, not real topology." }),
      el("div", { className: "row" }, prefix, el("button", { text: "Add", onclick: async () => {
        try { show(await call("POST", "/api/v1/graphs/template", { id: current.id, template: "generic.site-equipment", prefix: prefix.value.trim() || "t" })); fit(); draw(); log("Added the template."); }
        catch (error) { log(error.message, true); }
      } })),
    ),
    el("div", { className: "plain pad", text: "Click a node or a link on the canvas to edit it. Click empty canvas or press Esc to close it." }),
  );
}

function renderPop() {
  const pop = $("pop");
  const node = current && selected && selected.kind === "node" ? current.nodes.find(n => n.id === selected.id) : null;
  const rel = current && selected && selected.kind === "rel" ? current.relationships.find(r => r.id === selected.id) : null;
  if (!node && !rel) { pop.hidden = true; pop.replaceChildren(); return; }
  pop.replaceChildren(...(node ? renderNode(node) : renderRel(rel)));
  pop.hidden = false;
  positionPop();
}
function popHead(title, tag) {
  return el("div", { className: "phead" }, el("b", { text: title, title }), tag ? el("span", { className: "pill", text: tag }) : null, el("button", { text: "×", title: "Close (Esc)", "aria-label": "Close", onclick: closePop }));
}

function renderNode(node) {
  const p = node.properties || {};
  const inputs = {
    name: el("input", { value: p.name || "" }),
    udtType: el("input", { className: "mono", value: p.udtType || "", placeholder: "type to search open UDTs", list: "udtList", spellcheck: false }),
    instanceName: el("input", { value: p.instanceName || "", placeholder: p.name || node.id }),
    tagPath: el("input", { className: "mono", value: p.tagPath || "", placeholder: "optional", spellcheck: false }),
    faceplate: el("input", { className: "mono", value: p.faceplate || "", placeholder: "optional", spellcheck: false }),
  };
  const ro = !editable();
  for (const input of Object.values(inputs)) if (ro) input.disabled = true;
  const save = () => {
    const props = { name: inputs.name.value.trim() };
    if (node.type === "equipment") for (const key of ["udtType", "instanceName", "tagPath", "faceplate"]) props[key] = inputs[key].value.trim();
    op({ op: "update-node", id: node.id, properties: props }, "Saved " + node.id + ".");
  };
  for (const input of Object.values(inputs)) input.addEventListener("keydown", e => { if (e.key === "Enter" && !ro) save(); });
  const rels = current.relationships.filter(r => r.source === node.id || r.target === node.id);
  const mine = findings.filter(f => String(f.path || "").split(".")[0] === node.id && f.status !== "information");
  const from = [p.kind, p.category, p.sourcePage ? (String(p.sourcePage).startsWith("row") ? p.sourcePage : "page " + p.sourcePage) : ""].filter(Boolean).join(" · ");
  return [
    popHead(p.name || node.id, node.type),
    el("div", { className: "pbody" },
      from ? el("div", { className: "plain", text: from, title: p.sourceLine || "" }) : null,
      field("Name", inputs.name),
      node.type === "equipment" ? el("div", {},
        field("UDT type", inputs.udtType),
        el("div", { className: "help", text: "Needed to generate an instance. The name is never used as a type." }),
        field("Instance", inputs.instanceName),
        field("Tag path", inputs.tagPath),
        field("Faceplate", inputs.faceplate),
      ) : null,
      ro ? el("div", { className: "plain", style: "margin-top:8px", text: "Baseline graph: read only. Clone it to edit." }) : el("div", { className: "actions" },
        el("button", { className: "danger", text: "Delete", onclick: () => { const id = node.id; selected = null; op({ op: "delete-node", id }, "Deleted " + id + " and its links."); } }),
        el("span", { className: "grow" }),
        el("button", { text: "Cancel", onclick: closePop }),
        el("button", { className: "primary", text: "Save", onclick: save }),
      ),
      el("div", { className: "sect" },
        el("b", { text: "Links (" + rels.length + ")" }),
        rels.length ? el("ul", { className: "rels" }, ...rels.map(r => el("li", {},
          el("span", { className: "mono", text: (r.source === node.id ? "→ " + r.target : "← " + r.source) }),
          el("span", { className: "pill info", text: r.type }),
          el("button", { className: "link", text: "Open", onclick: () => { selected = { kind: "rel", id: r.id }; renderAll(); } }),
        ))) : el("div", { className: "plain", text: "None yet. Add one from the panel on the right." }),
      ),
      mine.length ? el("div", { className: "sect" }, el("b", { text: "Findings" }), ...mine.map(f => el("div", { className: "finding-line" }, el("span", { className: "pill " + (f.severity === "Error" ? "error" : "warning"), text: f.severity }), " " + f.description))) : null,
    ),
  ];
}

function renderRel(rel) {
  const relTypes = Object.keys(current.schema.relationships);
  const type = el("select", {}, ...relTypes.map(t => el("option", { value: t, text: t, ...(t === rel.type ? { selected: "selected" } : {}) })));
  const note = el("input", { value: (rel.properties || {}).note || "", placeholder: "optional" });
  const wording = (rel.properties || {}).wording;
  if (!editable()) { type.disabled = true; note.disabled = true; }
  return [
    popHead(rel.source + " → " + rel.target, "link"),
    el("div", { className: "pbody" },
      wording ? el("div", { className: "plain", text: "Source: " + wording }) : null,
      field("Type", type),
      field("Note", note),
      editable() ? el("div", { className: "actions" },
        el("button", { className: "danger", text: "Delete", onclick: () => { const id = rel.id; selected = null; op({ op: "delete-relationship", id }, "Deleted link " + id + "."); } }),
        el("span", { className: "grow" }),
        el("button", { text: "Cancel", onclick: closePop }),
        el("button", { className: "primary", text: "Save", onclick: () => op({ op: "update-relationship", id: rel.id, type: type.value, properties: { note: note.value.trim() } }, "Saved link " + rel.id + ".") }),
      ) : el("div", { className: "plain", style: "margin-top:8px", text: "Baseline graph: read only." }),
      el("div", { className: "sect" },
        el("b", { text: "Ends" }),
        el("div", { className: "row" },
          el("button", { className: "link", text: "Open " + rel.source, onclick: () => { selected = { kind: "node", id: rel.source }; renderAll(); } }),
          el("button", { className: "link", text: "Open " + rel.target, onclick: () => { selected = { kind: "node", id: rel.target }; renderAll(); } }),
        ),
      ),
    ),
  ];
}

function renderFindings() {
  const list = findings.filter(f => f.status !== "information");
  const errors = list.filter(f => f.severity === "Error").length;
  $("findCount").textContent = current ? (errors ? errors + " error(s)" : list.length ? list.length + " note(s)" : "clean") : "";
  if (!current) { $("findings").replaceChildren(el("div", { className: "empty", text: "Validate to check this graph." })); return; }
  if (!list.length) { $("findings").replaceChildren(el("div", { className: "empty", text: "No problems found in this graph." })); return; }
  $("findings").replaceChildren(...list.map(f => el("div", { className: "finding" },
    el("div", { className: "head" }, el("span", { className: "pill " + (f.severity === "Error" ? "error" : f.severity === "Warning" ? "warning" : "info"), text: f.severity }), el("span", { className: "mono", text: f.path || "" })),
    el("div", { className: "msg", text: f.description }),
    f.action ? el("div", { className: "fix", text: f.action }) : null,
  )));
}

async function step(name) {
  try { show(await call("POST", "/api/v1/graphs/" + name, { id: current.id })); log(name === "undo" ? "Undone." : "Redone."); }
  catch (error) { log(error.message, true); }
}
$("undo").onclick = () => step("undo");
$("redo").onclick = () => step("redo");
$("validate").onclick = async () => {
  try {
    const data = await call("POST", "/api/v1/graphs/validate", { id: current.id });
    findings = data.findings;
    renderAll();
    const errors = findings.filter(f => f.status === "failed").length;
    log(errors ? "Validation found " + errors + " error(s). Saved to Evidence as " + data.evidence + "." : "Validation found no errors. Saved to Evidence as " + data.evidence + ".", !!errors);
  } catch (error) { log(error.message, true); }
};
function save(name, text, type) {
  const link = el("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  link.click();
  URL.revokeObjectURL(link.href);
}
$("generate").onclick = async () => {
  try {
    const data = await call("POST", "/api/v1/graphs/generate", { id: current.id });
    const count = data.document.tags.length;
    if (count) save(current.id + ".instances.json", JSON.stringify(data.document, null, 2) + "\n", "application/json");
    log(count ? "Downloaded " + count + " candidate instance(s). Import them in the Designer; nothing was written to a gateway." : "No instances: no equipment node has a UDT type that is open in the studio.", !count);
    for (const s of data.skipped) log("Skipped " + s.node + ": " + s.reason);
  } catch (error) { log(error.message, true); }
};
$("export").onclick = () => { save(current.id + ".graph.json", JSON.stringify(current, null, 2) + "\n", "application/json"); log("Exported " + current.id + ".graph.json."); };
$("create").onclick = async () => {
  const id = $("newId").value.trim();
  if (!id) { log("Type an id for the new graph first, for example site-a.", true); $("newId").focus(); return; }
  try { await call("POST", "/api/v1/graphs/create", { id, role: "candidate" }); $("newId").value = ""; await refreshList(); await openGraph(id); log("Made candidate graph " + id + "."); }
  catch (error) { log(error.message, true); }
};
$("newId").addEventListener("keydown", e => { if (e.key === "Enter") $("create").click(); });
$("importBtn").onclick = () => $("importFile").click();
$("importFile").onchange = async () => {
  const file = $("importFile").files[0];
  $("importFile").value = "";
  if (!file) return;
  try {
    const doc = JSON.parse(await file.text());
    const data = await call("POST", "/api/v1/graphs/import", { document: doc });
    await refreshList();
    await openGraph(data.graph.id);
    log("Imported " + data.graph.id + " from " + file.name + ".");
  } catch (error) { log("Import failed: " + error.message, true); }
};
let demoText = "";
function startCard() {
  return el("div", { className: "start" },
    el("h3", { text: graphs.length ? "Pick a graph on the left" : "Start a graph" }),
    el("p", { text: "Read a one-line or riser PDF and keep what's right, or try the demo first to see what an import produces. You can also start from an empty graph with New." }),
    el("div", { className: "row" },
      el("button", { className: "primary", text: "Try the demo", onclick: runDemo }),
      el("button", { text: "From PDF (OCR)", onclick: () => $("pdfFile").click() }),
    ),
    demoText ? el("div", {},
      el("div", { className: "plain", style: "margin-top:16px", text: "The demo reads this synthetic text, as if it came from a drawing:" }),
      el("div", { className: "demoPreview", text: demoText.trim() }),
    ) : null,
  );
}

let proposal = null;
function suggestId(source) {
  const base = String(source || "graph").replace(/\(.*\)/, "").replace(/\.[a-z0-9]+\s*$/i, "").toLowerCase().replace(/[^a-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "") || "graph";
  let id = base, n = 2;
  while (graphs.some(g => g.id === id)) id = base + "-" + n++;
  return id;
}
function openReview(data) {
  proposal = data;
  const rows = { nodes: [], links: [], site: null };
  const body = [];
  const table = data.kind === "table";
  const where = table ? "Row" : "Page";
  body.push(el("div", { className: data.synthetic ? "warnbox" : "note" },
    data.synthetic
      ? el("span", {}, el("b", { text: "Demo. " }), "This is a synthetic one-line, not a real site. Create it to see how a reviewed import looks, then delete it or keep it as a sandbox.")
      : el("span", {}, el("b", { text: data.source + ". " }), (data.pageCount || 0) + (table ? " row(s)" : " page(s)") + " read on this PC. " + data.note)));
  if (data.unresolved && data.unresolved.length) {
    body.push(el("div", { className: "warnbox" }, el("b", { text: data.unresolved.length + " link(s) point at tags with no row of their own. " }),
      "They are not created. Add those rows to the export, or draw the link after you check it: ",
      el("span", { className: "mono", text: data.unresolved.slice(0, 8).map(u => u.from + " → " + u.to + " (" + u.page + ")").join(", ") + (data.unresolved.length > 8 ? ", ..." : "") })));
  }
  if (data.synthetic && data.text) body.push(el("details", {}, el("summary", { className: "plain", text: "Show the text that was read" }), el("div", { className: "demoPreview", text: data.text.trim() })));
  if (!data.nodes.length) body.push(el("div", { className: "empty", text: table ? "No rows had a value in the tag column. Go back and pick the column that holds each item's tag." : "No equipment tags were found. The reader looks for tags like UPS-1A, PDU-2B, ATS-1, GEN-1, CRAH-01. A scanned drawing with small text may need a clearer copy." }));
  if (data.site) {
    const box = el("input", { type: "checkbox", checked: "checked" });
    rows.site = { box, item: data.site };
    body.push(el("h4", { text: "Site" }), el("table", {}, el("tbody", {}, el("tr", {},
      el("td", {}, box), el("td", { className: "mono", text: data.site.name }), el("td", { text: table ? data.site.page : "page " + data.site.page }), el("td", { className: "line", text: data.site.line, title: data.site.line })))));
  }
  if (data.nodes.length) {
    body.push(el("h4", { text: "Equipment and devices (" + data.nodes.length + ")" }));
    const tbody = el("tbody");
    for (const node of data.nodes) {
      const keep = el("input", { type: "checkbox", checked: "checked" });
      const name = el("input", { type: "text", value: node.name });
      const fromSource = node.suggestedUdt && node.udtInferred === false;
      const useUdt = el("input", { type: "checkbox", disabled: node.suggestedUdt ? null : "disabled", checked: fromSource ? "checked" : null });
      const row = el("tr", {},
        el("td", {}, keep),
        el("td", { className: "mono", text: node.id }),
        el("td", { text: node.kind + (node.category ? " · " + node.category : "") }),
        el("td", {}, name),
        el("td", {}, node.suggestedUdt
          ? el("label", { style: "display:flex;gap:4px;align-items:center", title: fromSource ? "Named in the export's UDT column." : "Inferred from the tag prefix. Tick only if this is the right UDT." }, useUdt, el("span", { className: "mono", text: node.suggestedUdt.split("/").slice(-1)[0] }), el("span", { className: "pill " + (fromSource ? "ok" : "info"), text: fromSource ? "from export" : "suggested" }))
          : node.udtMissing ? el("span", { className: "pill warning", title: "The export names this UDT, but it is not open in the studio.", text: "not open: " + node.udtMissing.split("/").slice(-1)[0] })
          : el("span", { className: "plain", text: "none" })),
        el("td", { text: table ? node.page : "p" + node.page }),
        el("td", { className: "line", text: node.line, title: node.line }),
      );
      keep.addEventListener("change", () => row.classList.toggle("off", !keep.checked));
      rows.nodes.push({ keep, name, useUdt, item: node });
      tbody.append(row);
    }
    body.push(el("table", {}, el("thead", {}, el("tr", {}, ...["Keep", "Tag", "Kind", "Name", "UDT type", where, table ? "Row in the export" : "Line on the page"].map(t => el("th", { text: t })))), tbody));
  }
  const links = [...data.relationships, ...data.siteLinks];
  if (links.length) {
    body.push(el("h4", { text: "Links (" + data.relationships.length + " from the wording" + (data.siteLinks.length ? ", " + data.siteLinks.length + " assumed" : "") + ")" }));
    const tbody = el("tbody");
    for (const link of links) {
      const keep = el("input", { type: "checkbox", checked: link.inferred ? null : "checked" });
      tbody.append(el("tr", {},
        el("td", {}, keep),
        el("td", { className: "mono", text: link.source }),
        el("td", {}, link.inferred ? el("span", { className: "pill warning", text: "contains (assumed)" }) : el("span", { className: "pill ok", text: link.type === "contains" ? "contains" : "feeds →", title: "Source: " + (link.wording || link.type) })),
        el("td", { className: "mono", text: link.target }),
        el("td", { text: table ? link.page : "p" + link.page }),
        el("td", { className: "line", text: link.inferred ? link.wording : link.line, title: link.line }),
      ));
      rows.links.push({ keep, item: link });
    }
    body.push(el("table", {}, el("thead", {}, el("tr", {}, ...["Keep", "From", "Link", "To", where, table ? "Row in the export" : "What the page says"].map(t => el("th", { text: t })))), tbody));
    body.push(el("div", { className: "plain", style: "margin-top:6px", text: table ? "Links come only from the column you picked. Site links come from the site column." : "Tags that only appear on the same line, such as 'CRAH-01 and CRAH-02', are not linked. Assumed site links are unticked; tick them if the drawing is one site." }));
  }
  $("rvBody").replaceChildren(...body);
  $("rvTitle").textContent = data.synthetic ? "Demo: review what was found" : (table ? "Review the export: " : "Review what was found in ") + data.source;
  $("rvId").value = suggestId(data.synthetic ? "demo-one-line" : data.source);
  $("rvCreate").disabled = !data.nodes.length;
  $("rvCreate").onclick = async () => {
    const nodes = rows.nodes.filter(r => r.keep.checked).map(r => ({ id: r.item.id, type: r.item.type, name: r.name.value.trim() || r.item.id, page: r.item.page, line: r.item.line, udtType: r.useUdt.checked ? r.item.suggestedUdt : "", category: r.item.category || "", manufacturer: r.item.manufacturer || "", model: r.item.model || "", kind: r.item.kind || "" }));
    if (rows.site && rows.site.box.checked) nodes.unshift({ id: "site", type: "site", name: rows.site.item.name, page: rows.site.item.page, line: rows.site.item.line });
    const relationships = rows.links.filter(r => r.keep.checked).map(r => r.item);
    try {
      const made = await call("POST", "/api/v1/graphs/from-ocr", { id: $("rvId").value.trim(), source: data.source, sha256: data.sha256 || "", picked: { nodes, relationships, kind: table ? "table" : "ocr" } });
      $("review").close();
      await refreshList();
      await openGraph(made.graph.id);
      log("Created " + made.graph.id + " with " + made.graph.nodes.length + " node(s) and " + made.graph.relationships.length + " link(s)." + (made.skipped.length ? " " + made.skipped.length + " link(s) skipped because an end was not kept." : ""));
    } catch (error) { log(error.message, true); }
  };
  $("review").showModal();
}
async function toBase64(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}
async function openMapping(file) {
  let data64, info;
  try {
    data64 = await toBase64(file);
    info = await call("POST", "/api/v1/graphs/table-columns", { name: file.name, data: data64 });
  } catch (error) { log("Could not read " + file.name + ": " + error.message, true); return; }
  const selects = {};
  const pick = (field) => {
    const select = el("select", {}, el("option", { value: "", text: field.id === "id" ? "pick a column" : "not in this file" }), ...info.columns.map(c => el("option", { value: c, text: c })));
    select.value = info.mapping[field.id] || "";
    selects[field.id] = select;
    return el("label", { className: "field" }, el("span", { text: field.label }), select);
  };
  const sampleCols = info.columns.slice(0, 10);
  $("mapTitle").textContent = "Which column is which? " + info.name + " (" + info.rows + " rows)";
  $("mapBody").replaceChildren(
    el("div", { className: "note" }, "Pick the columns that hold each item's tag and, if the file has one, the equipment it is fed from. The guesses below come from the header names only; check them. Links are made only from the column you pick, never from similar names."),
    el("div", { style: "display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 24px;max-width:820px" }, ...info.fields.map(pick)),
    el("h4", { text: "First rows of the file" }),
    el("div", { style: "overflow:auto" }, el("table", {},
      el("thead", {}, el("tr", {}, ...sampleCols.map(c => el("th", { text: c })))),
      el("tbody", {}, ...info.sample.map(row => el("tr", {}, ...sampleCols.map(c => el("td", { className: "line", text: row[c] || "", title: row[c] || "" }))))))),
  );
  $("mapGo").onclick = async () => {
    const mapping = Object.fromEntries(Object.entries(selects).map(([k, s]) => [k, s.value]).filter(([, v]) => v));
    if (!mapping.id) { log("Pick the column that holds each item's tag or id.", true); selects.id.focus(); return; }
    try {
      const proposal = await call("POST", "/api/v1/graphs/table", { name: file.name, data: data64, mapping });
      $("mapDlg").close();
      openReview(proposal);
    } catch (error) { log(error.message, true); }
  };
  $("mapDlg").showModal();
}
$("mapClose").onclick = () => $("mapDlg").close();
$("tableBtn").onclick = () => $("tableFile").click();
$("tableFile").onchange = async () => {
  const file = $("tableFile").files[0];
  $("tableFile").value = "";
  if (file) await openMapping(file);
};
async function runDemo() {
  try { openReview(await call("POST", "/api/v1/graphs/ocr-demo", {})); }
  catch (error) { log(error.message, true); }
}
$("demoBtn").onclick = runDemo;
$("rvClose").onclick = () => $("review").close();
$("pdfBtn").onclick = () => $("pdfFile").click();
$("pdfFile").onchange = async () => {
  const file = $("pdfFile").files[0];
  $("pdfFile").value = "";
  if (!file) return;
  const button = $("pdfBtn");
  button.disabled = true;
  button.textContent = "Reading...";
  log("Reading " + file.name + " on this PC. A scanned PDF can take a minute.");
  try {
    openReview(await call("POST", "/api/v1/graphs/ocr", { name: file.name, data: await toBase64(file) }));
  } catch (error) { log("Could not read " + file.name + ": " + error.message, true); }
  button.disabled = false;
  button.textContent = "From PDF (OCR)";
};
call("POST", "/api/v1/graphs/ocr-demo", {}).then(d => { demoText = d.text || ""; if (!current) draw(); }).catch(() => {});
call("GET", "/api/v1/workspace").then(w => {
  $("udtList").replaceChildren(...(w.types || []).map(t => el("option", { value: t.id })));
}).catch(() => {});
if (!localStorage.getItem("dcstudio.graphGuideSeen")) { $("guide").open = true; localStorage.setItem("dcstudio.graphGuideSeen", "1"); }
window.addEventListener("resize", () => draw());
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && selected && !document.querySelector("dialog[open]")) { closePop(); return; }
  if (e.target.matches("input, select, textarea")) return;
  const key = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && key === "z" && !$("undo").disabled) { e.preventDefault(); step("undo"); }
  if ((e.ctrlKey || e.metaKey) && key === "y" && !$("redo").disabled) { e.preventDefault(); step("redo"); }
  if (key === "escape") { selected = null; renderAll(); }
});
refreshList().then(() => log("Graphs are saved on this PC under work\\engineering\\graphs.")).catch(error => log(error.message, true));
