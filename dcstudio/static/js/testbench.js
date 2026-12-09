// The test bench page: what the checks run on, every UDT against every check, and each result in detail.
// Checks run on the studio, one at a time, so this page only queues them and shows what comes back.

let bench = null;        // GET /api/v1/testbench
let services = null;     // GET /api/v1/testbench/status
let open = null;         // the cell shown in the drawer: {target, check, runId}
let lastFinished = 0;    // runner.done when last seen, to log each result once
let timer = null;

const STATUS_TEXT = { pass: "Pass", fail: "Fail", error: "Error", skipped: "Skipped", notrun: "Not run", queued: "Queued", running: "Running" };
const SIM_CARD = { modbus: "svcModbus", bacnet: "svcBacnet", opcua: "svcOpcua" };

function ago(iso) {
  if (!iso) return "";
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return Math.round(seconds / 60) + " min ago";
  if (seconds < 86400) return Math.round(seconds / 3600) + " h ago";
  return new Date(iso).toLocaleDateString();
}

function duration(seconds) {
  if (seconds === undefined || seconds === null) return "";
  return seconds < 90 ? seconds + " s" : Math.round(seconds / 60) + " min";
}

function checkLabel(target, check) {
  const list = target === bench.library ? bench.libraryChecks : bench.checks;
  return (list.find(c => c.id === check) || { label: check }).label;
}

function checkWhat(target, check) {
  const list = target === bench.library ? bench.libraryChecks : bench.checks;
  return (list.find(c => c.id === check) || { what: "" }).what;
}

function targetName(target) {
  return target === bench.library ? "Whole library" : target.split("/").pop();
}

// The state of one cell: running, queued, or its newest result.
function cellState(target, check) {
  const runner = bench.runner;
  if (runner.running && runner.running.target === target && runner.running.check === check) return { state: "running" };
  if (runner.queued.some(j => j.target === target && j.check === check)) return { state: "queued" };
  const latest = (bench.latest[target] || {})[check];
  return latest ? { state: latest.status, latest } : { state: "notrun" };
}

function chip(state, extra) {
  return el("span", { className: "chip " + state, text: (STATUS_TEXT[state] || state) + (extra ? " " + extra : "") });
}

function cellContent(target, check) {
  const { state, latest } = cellState(target, check);
  const parts = [chip(state, state === "running" && bench.runner.running.seconds ? duration(bench.runner.running.seconds) : "")];
  if (latest && state !== "running" && state !== "queued") {
    parts.push(el("span", { className: "when", text: ago(latest.startedAt), title: new Date(latest.startedAt).toLocaleString() + " · took " + duration(latest.seconds) }));
    if (latest.previous === "pass" && latest.status !== "pass") parts.push(el("span", { className: "worse", text: "was Pass", title: "The run before this one passed." }));
    else if (latest.previous && latest.previous !== "pass" && latest.status === "pass") parts.push(el("span", { className: "better", text: "fixed" }));
  }
  return parts;
}

// --- The top: status of the studio, the sandbox and each simulator -------------------------------

function card(id, health, name, lines) {
  const box = $(id);
  box.replaceChildren(
    el("div", { className: "top" }, el("span", { className: "dot " + health }), el("span", { className: "name", text: name })),
    ...lines.filter(Boolean).map(line => typeof line === "string" ? el("div", { className: "line", text: line, title: line }) : line),
  );
}

function line(label, value, title) {
  return el("div", { className: "line", title: title || (label + " " + value) }, label + " ", el("b", { text: value }));
}

function renderServices() {
  if (bench) {
    card("svcStudio", bench.unsaved ? "warn" : "ok", "Studio", [
      line("Checks", bench.source),
      bench.unsaved ? "Has unsaved edits. Checks use them as they are." : "No unsaved edits.",
      line("UDTs", String(bench.rows.length)),
    ]);
  }
  if (!services) return;
  const g = services.gateway;
  const trial = g.trial || {};
  const running = g.state === "RUNNING" && !g.problem;
  card("svcGateway", running ? (trial.expired ? "warn" : "ok") : "bad", "Sandbox gateway", [
    line("State", g.state),
    trial.licenseMode === "Trial" ? line("Trial", trial.expired ? "expired (a check restarts it)" : Math.round((trial.trialSecondsLeft || 0) / 60) + " min left") : (trial.licenseMode ? line("License", trial.licenseMode) : ""),
    g.problem ? el("div", { className: "line", text: g.problem, title: g.problem }) : "Ignition 8.3.6, on this PC only.",
  ]);
  for (const sim of services.simulators) {
    const h = sim.health.state;
    const dot = h === "healthy" ? "ok" : h === "unhealthy" || h === "disabled" ? "bad" : "warn";
    const serving = sim.serving.points ? sim.serving.points + " DEMONSTRATION point(s)" : "nothing yet";
    const lines = [
      line(sim.speaks + " via", sim.name, sim.health.message ? sim.name + ": " + sim.health.message : sim.name),
      line("Sandbox says", h + (sim.health.message && h !== "not set up" ? " · " + sim.health.message : ""), sim.health.message),
      line("Serving", serving, sim.serving.file + (sim.serving.changedAt ? ", changed " + new Date(sim.serving.changedAt).toLocaleString() : "")),
      sim.lastUsedBy ? line("Last loaded by", targetName(sim.lastUsedBy.target) + " · " + ago(sim.lastUsedBy.startedAt), sim.lastUsedBy.target + " (" + checkLabel(sim.lastUsedBy.target, sim.lastUsedBy.check) + ")") : "",
    ];
    if (sim.faults) {
      const units = Object.entries(sim.faults.units).map(([u, m]) => "unit " + u + " " + m);
      const text = [sim.faults.mode === "normal" ? "none" : sim.faults.mode, ...units].join(", ");
      lines.push(line("Faults", text));
    }
    card(SIM_CARD[sim.id], dot, sim.label, lines);
  }
  $("sandboxLink").href = services.sandboxUrl || bench.sandboxUrl;
}

// --- Totals per check --------------------------------------------------------------------------

function renderTotals() {
  const columns = [...bench.checks.map(c => ({ ...c, library: false })), ...bench.libraryChecks.filter(c => c.id === "faceplates").map(c => ({ ...c, library: true }))];
  $("totals").replaceChildren(...columns.map(c => {
    const targets = c.library ? [bench.library] : bench.rows.filter(r => r.checks.includes(c.id)).map(r => r.id);
    let pass = 0, fail = 0, other = 0;
    for (const t of targets) {
      const s = ((bench.latest[t] || {})[c.id] || {}).status;
      if (s === "pass") pass++; else if (s === "fail" || s === "error") fail++; else if (s) other++;
    }
    const total = targets.length || 1;
    return el("div", { className: "total", title: c.what },
      el("div", { className: "label", text: c.label }),
      el("div", { className: "big", text: pass + " / " + targets.length }),
      el("div", { className: "label", text: (fail ? fail + " failing · " : "") + (targets.length - pass - fail - other) + " not run" }),
      el("div", { className: "stack" },
        el("i", { className: "p", style: "width:" + (100 * pass / total) + "%" }),
        el("i", { className: "f", style: "width:" + (100 * fail / total) + "%" }),
        el("i", { className: "s", style: "width:" + (100 * other / total) + "%" })));
  }));
  // The whole-library build is shown in its own box below, not as a total.
}

// --- The whole-library checks ------------------------------------------------------------------

function renderLibrary() {
  $("libraryCells").replaceChildren(...bench.libraryChecks.map(c => {
    const box = el("div", { className: "libCell", tabIndex: 0, title: "Click for the detail and history", onclick: () => showCell(bench.library, c.id) },
      el("b", { text: c.label }),
      el("span", {}, ...cellContent(bench.library, c.id)),
      el("div", { className: "what", text: c.what }));
    box.addEventListener("keydown", e => { if (e.key === "Enter") showCell(bench.library, c.id); });
    return box;
  }));
}

// --- The grid ----------------------------------------------------------------------------------

function visibleRows() {
  const words = $("filter").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const proto = $("protocolFilter").value;
  const wanted = $("statusFilter").value;
  return bench.rows.filter(row => {
    if (words.some(w => !row.id.toLowerCase().includes(w))) return false;
    if (proto === "none" ? row.protocol : proto && row.protocol !== proto) return false;
    if (!wanted) return true;
    const results = row.checks.map(c => (bench.latest[row.id] || {})[c]);
    if (wanted === "fail") return results.some(r => r && (r.status === "fail" || r.status === "error"));
    if (wanted === "regressed") return results.some(r => r && r.previous === "pass" && r.status !== "pass");
    if (wanted === "notrun") return results.some(r => !r);
    if (wanted === "pass") return results.every(r => r && r.status === "pass");
    return true;
  });
}

function renderGrid() {
  $("gridHead").replaceChildren(
    el("th", { text: "UDT" }),
    el("th", { text: "Protocol", title: "The protocol whose simulator can serve this UDT's addresses" }),
    ...bench.checks.map(c => el("th", { title: c.what }, c.label,
      el("button", { className: "small colRun", text: "Run", title: "Queue " + c.label + " for every row shown that it applies to", onclick: () => runColumn(c.id) }))),
    el("th", { text: "" }),
  );
  const rows = visibleRows();
  $("shown").textContent = rows.length + " of " + bench.rows.length + " UDTs";
  const body = [];
  let folder = null;
  for (const row of rows) {
    if (row.folder !== folder) {
      folder = row.folder;
      body.push(el("tr", { className: "group" }, el("td", { colSpan: bench.checks.length + 3, text: folder || "(top level)" })));
    }
    const cells = bench.checks.map(c => {
      if (!row.checks.includes(c.id)) {
        const why = c.id === "faults" ? "Fault checks use the Modbus simulator." : "No simulator speaks this UDT's protocol.";
        return el("td", { className: "na", text: "n/a", title: why });
      }
      const td = el("td", { className: "cell", title: "Click for the detail and history", onclick: () => showCell(row.id, c.id) }, ...cellContent(row.id, c.id));
      if (open && open.target === row.id && open.check === c.id) td.classList.add("selected");
      return td;
    });
    body.push(el("tr", { className: "udt" },
      el("td", { className: "name", text: row.name, title: row.id }),
      el("td", { className: "proto", text: row.protocol || "—" }),
      ...cells,
      el("td", {}, el("button", { className: "small", text: "Run row", title: "Queue every check for " + row.name, onclick: () => queue(row.checks.map(check => ({ target: row.id, check }))) }))));
  }
  $("gridBody").replaceChildren(...body);
}

// --- Running checks ----------------------------------------------------------------------------

function averageSeconds(check) {
  const times = [];
  for (const cells of Object.values(bench.latest)) if (cells[check] && cells[check].seconds) times.push(cells[check].seconds);
  return times.length ? times.reduce((a, b) => a + b, 0) / times.length : { build: 10, sim: 25, opcua: 25, faults: 300, faceplates: 20 }[check] || 30;
}

async function queue(jobs, ask = true) {
  if (!jobs.length) { log("Nothing to run: none of those checks apply to the rows shown.", true); return; }
  const minutes = Math.round(jobs.reduce((sum, j) => sum + averageSeconds(j.check), 0) / 60);
  if (ask && jobs.length > 3 && !confirm("Queue " + jobs.length + " checks? That is about " + (minutes || 1) + " min on the sandbox. You can keep working, and press Stop at any time.")) return;
  try {
    bench.runner = await call("POST", "/api/v1/testbench/run", { jobs });
    log("Queued " + jobs.length + " check(s).");
    render();
    poll();
  } catch (error) {
    log(error.message, true);
  }
}

function runColumn(check) {
  queue(visibleRows().filter(r => r.checks.includes(check)).map(r => ({ target: r.id, check })));
}

$("runShown").onclick = () => queue(visibleRows().flatMap(r => r.checks.map(check => ({ target: r.id, check }))));

$("stop").onclick = async () => {
  try {
    bench.runner = await call("POST", "/api/v1/testbench/stop", {});
    log("Stopped. The check that was running finishes first.");
    render();
  } catch (error) {
    log(error.message, true);
  }
};

function renderRunner() {
  const r = bench.runner;
  const busy = !!(r.running || r.queued.length);
  $("stop").hidden = !busy;
  if (!busy) {
    $("runnerState").replaceChildren(r.total ? el("span", { text: "Last batch: " + r.done + " run, " + r.failed + " failed" }) : "");
    return;
  }
  const now = r.running ? targetName(r.running.target) + " · " + checkLabel(r.running.target, r.running.check) : "starting";
  $("runnerState").replaceChildren(
    el("span", { text: "Running " + now }),
    el("span", { className: "bar", title: r.done + " of " + r.total + " done" }, el("i", { style: "width:" + (r.total ? 100 * r.done / r.total : 0) + "%" })),
    el("span", { text: r.done + " / " + r.total }),
  );
}

// --- The drawer: one result, its detail and its history ------------------------------------------

function detailTable(headers, rows, bad) {
  return el("table", { className: "detail" },
    el("thead", {}, el("tr", {}, ...headers.map(h => el("th", { text: h })))),
    el("tbody", {}, ...rows.map(cells => {
      const tr = el("tr", {}, ...cells.map(c => el("td", { className: typeof c === "string" && c.length > 40 ? "" : "mono" }, c === null || c === undefined ? "" : String(c))));
      if (bad(cells)) tr.className = "bad";
      return tr;
    })));
}

function renderDetail(check, detail) {
  const out = [];
  if (detail.points) {
    out.push(el("h3", { text: "Points (" + detail.points.length + ")" }));
    out.push(detailTable(["Member", "Address", "Type", "Expected", "Quality", "Read back", ""],
      detail.points.map(p => [p.member, p.address, p.dataType, p.expected, p.quality, p.value, p.ok === undefined ? "" : p.ok ? "OK" : "No"]),
      row => row[6] === "No"));
  }
  if (detail.skipped && detail.skipped.length) {
    out.push(el("h3", { text: "Not checked (" + detail.skipped.length + ")" }));
    out.push(detailTable(["Member", "Why"], detail.skipped.map(s => [s.member, s.reason]), () => false));
  }
  if (detail.scenarios) {
    out.push(el("h3", { text: "Fault scenarios" }));
    out.push(detailTable(["Scenario", "Unit 0 expected", "Unit 0 seen", "Unit 2 expected", "Unit 2 seen", "Recovered", ""],
      detail.scenarios.map(s => [s.scenario, s.unit0.expected, s.unit0.observed, s.unit2.expected, s.unit2.observed,
        s.recovered === undefined ? "" : (s.recovered ? "yes, " + s.recoverySeconds + " s" : "no"), s.ok ? "OK" : "No"]),
      row => row[6] === "No"));
  }
  if (detail.checks) {
    out.push(el("h3", { text: "Checks" }));
    out.push(detailTable(["Check", "Result", "Summary"], detail.checks.map(c => [c.title, c.status, c.summary]), row => row[1] === "fail"));
    if (detail.build) out.push(el("p", { className: "muted", text: "Evidence for build " + detail.build + " is in the studio under Evidence." }));
  }
  if (detail.views) {
    out.push(el("h3", { text: "Views (" + detail.views.length + ")" }));
    const s = detail.sandbox || {};
    const problems = new Set([...(s.missing || []), ...(s.changed || [])]);
    out.push(detailTable(["View", "In the sandbox"], detail.views.map(v => [v, problems.has(v) ? "missing or changed" : s.status === "pass" ? "read back unchanged" : ""]), row => row[1] === "missing or changed"));
    if (s.previewUrl) out.push(el("p", {}, "Live preview: ", el("a", { href: s.previewUrl, target: "_blank", rel: "noopener", text: s.previewUrl })));
  }
  if (detail.details && detail.details.length) {
    out.push(el("h3", { text: "What the sandbox refused" }));
    out.push(el("pre", { className: "mono", text: JSON.stringify(detail.details, null, 1) }));
  }
  return out;
}

async function showCell(target, check, runId) {
  open = { target, check, runId: runId || null };
  $("drawer").hidden = false;
  $("drawerTitle").textContent = targetName(target) + " · " + checkLabel(target, check);
  $("drawerTitle").title = target || "every UDT";
  $("drawerWhat").textContent = checkWhat(target, check);
  $("drawerRun").onclick = () => queue([{ target, check }], false);
  renderGrid();
  const { state } = cellState(target, check);
  try {
    const { history } = await call("GET", "/api/v1/testbench/history?target=" + encodeURIComponent(target) + "&check=" + encodeURIComponent(check));
    const chosen = runId || (history[0] && history[0].id);
    const run = chosen ? await call("GET", "/api/v1/testbench/run?id=" + encodeURIComponent(chosen)) : null;
    if (!open || open.target !== target || open.check !== check) return;  // the user moved on
    open.runId = chosen || null;
    const body = [];
    if (state === "running" || state === "queued") body.push(el("div", { className: "summary" }, chip(state), " This check is " + state + ". The result appears here when it finishes."));
    if (!run) {
      body.push(el("p", { className: "muted", text: "Not run yet. Press Run again to queue it." }));
    } else {
      body.push(el("div", { className: "summary" }, chip(run.status), " ", run.summary));
      body.push(el("div", { className: "facts" },
        el("span", { text: "Ran" }), el("span", { text: new Date(run.startedAt).toLocaleString() + " · took " + duration(run.seconds) }),
        el("span", { text: "Checked" }), el("span", { text: (run.source || "") + (run.unsaved ? " with unsaved edits" : "") + (run.commit ? " · commit " + run.commit : "") }),
        el("span", { text: "Target" }), el("span", { className: "mono", text: target || "every UDT in the studio" })));
      body.push(...renderDetail(check, run.detail || {}));
      body.push(el("p", { className: "muted", text: run.note || bench.note }));
    }
    if (history.length) {
      body.push(el("h3", { text: "History (" + history.length + ")" }));
      body.push(el("div", { className: "trend", title: "Oldest to newest" }, ...history.slice().reverse().map(h => el("i", { className: h.status, title: h.status + " · " + new Date(h.startedAt).toLocaleString() }))));
      body.push(el("div", { className: "history" }, ...history.map(h => el("button", {
        className: h.id === chosen ? "current" : "",
        onclick: () => showCell(target, check, h.id),
      }, chip(h.status), el("span", { text: new Date(h.startedAt).toLocaleString() }), el("span", { className: "text", text: h.summary, title: h.summary })))));
    }
    $("drawerBody").replaceChildren(...body);
  } catch (error) {
    $("drawerBody").replaceChildren(el("p", { className: "muted", text: error.message }));
  }
}

function closeDrawer() {
  open = null;
  $("drawer").hidden = true;
  renderGrid();
}
$("drawerClose").onclick = closeDrawer;
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("drawer").hidden) closeDrawer(); });

// --- Loading and polling -----------------------------------------------------------------------

function render() {
  renderRunner();
  renderServices();
  renderTotals();
  renderLibrary();
  renderGrid();
}

function logFinished(before, after) {
  // Each finished check appears in the grid; the activity log names the failures so they are not missed.
  if (after.runner.done > lastFinished) {
    for (const [target, cells] of Object.entries(after.latest)) {
      for (const [check, item] of Object.entries(cells)) {
        const old = before && (before.latest[target] || {})[check];
        if (!old || old.id !== item.id) log(targetName(target) + " · " + checkLabel(target, check) + ": " + (STATUS_TEXT[item.status] || item.status) + ". " + item.summary, item.status === "fail" || item.status === "error");
      }
    }
  }
  lastFinished = after.runner.done;
}

async function load() {
  const before = bench;
  const was = open && before && ((before.latest[open.target] || {})[open.check] || {}).id;
  bench = await call("GET", "/api/v1/testbench");
  if (before) logFinished(before, bench); else lastFinished = bench.runner.done;
  $("source").textContent = bench.source + (bench.unsaved ? " (unsaved edits)" : "");
  $("note").textContent = bench.note;
  render();
  if (open && !open.runId) showCell(open.target, open.check);
  else if (open && ((bench.latest[open.target] || {})[open.check] || {}).id !== was) showCell(open.target, open.check);
}

async function loadServices() {
  try {
    services = await call("GET", "/api/v1/testbench/status");
    if (bench) renderServices();
  } catch (error) {
    log("Could not read the sandbox status: " + error.message, true);
  }
}

function poll() {
  clearTimeout(timer);
  const busy = bench && (bench.runner.running || bench.runner.queued.length);
  timer = setTimeout(async () => {
    try { await load(); } catch (error) { log(error.message, true); }
    if (busy) loadServices();
    poll();
  }, busy ? 2000 : 10000);
}

for (const id of ["filter", "protocolFilter", "statusFilter"]) $(id).addEventListener("input", renderGrid);
setInterval(loadServices, 15000);

(async () => {
  try {
    await load();
    log("Loaded " + bench.rows.length + " UDTs from " + bench.source + ". Click any cell for its detail and history.");
  } catch (error) {
    log(error.message, true);
  }
  loadServices();
  poll();
})();
