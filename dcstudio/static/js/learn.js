// The Learn page: short lessons that use the real library, a self-check per lesson, and links into guided tours.
// Lessons, the glossary and the tours are in js/lessons.js. Progress is kept in this browser only.

const EXAMPLE = "DataCenter/Electrical/UPS/UPS_Modbus";
const CLASS = "DataCenter/Electrical/UPS/UPS";
const DONE_KEY = "dcstudio.learn.done";
const done = new Set(JSON.parse(localStorage.getItem(DONE_KEY) || "[]"));
const cache = {};

function save() { localStorage.setItem(DONE_KEY, JSON.stringify([...done])); }

// `code` and **bold** in lesson text. Everything else is plain text.
function rich(text) {
  const out = el("span");
  for (const [i, part] of text.split(/(`[^`]+`|\*\*[^*]+\*\*)/).entries()) {
    if (!part) continue;
    if (i % 2 && part.startsWith("`")) out.append(el("code", { text: part.slice(1, -1) }));
    else if (i % 2) out.append(el("b", { text: part.slice(2, -2) }));
    else out.append(part);
  }
  return out;
}

async function get(url) {
  if (!cache[url]) cache[url] = call("GET", url);
  return cache[url];
}
const detailOf = id => get("/api/v1/udts/detail?id=" + encodeURIComponent(id));
const shortName = id => id.split("/").pop();

function table(headers, rows) {
  return el("table", { className: "data" },
    el("thead", {}, el("tr", {}, ...headers.map(h => el("th", { text: h })))),
    el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map(c => el("td", {}, c instanceof Node ? c : el("span", { text: c === null || c === undefined ? "" : String(c) })))))));
}
const json = value => el("pre", { className: "json", text: JSON.stringify(value, null, 2) });
const note = text => el("p", { className: "muted small", text });
const code = text => el("code", { text });

function findTag(node, path) {
  let current = node;
  for (const part of path.split("/")) {
    current = (current.tags || []).find(t => t.name === part);
    if (!current) return null;
  }
  return current;
}
function withoutChildren(tag) {
  const copy = { ...tag };
  delete copy.tags;
  return copy;
}

// --- Live panels: each returns nodes built from the real library or the test bench ---------------

const LIVE = {
  async "udt-card"() {
    const d = await detailOf(EXAMPLE);
    const members = [...d.members, ...d.inherited];
    return [
      el("div", { className: "facts" },
        el("span", { text: "Type id" }), code(d.id),
        el("span", { text: "Folder" }), code(d.id.split("/").slice(0, -1).join("/")),
        el("span", { text: "Name" }), code(shortName(d.id)),
        el("span", { text: "Members" }), el("span", { text: members.length + " (" + d.members.length + " defined or overridden here, " + d.inherited.length + " inherited)" }),
        el("span", { text: "Parameters" }), el("span", { text: Object.keys(d.effectiveParameters).length + " (each instance can fill them in)" })),
      el("p", { text: "An instance named UPS_A1 made from it would have these tags, and " + (members.length - 6) + " more:" }),
      el("ul", { className: "mono" }, ...members.slice(0, 6).map(m => el("li", { text: "UPS_A1/" + m.path }))),
    ];
  },

  async "value-sources"() {
    const d = await detailOf(EXAMPLE);
    const members = [...d.members, ...d.inherited];
    const by = {};
    for (const m of members) (by[m.valueSource || "(none)"] ||= []).push(m);
    return [
      el("p", { text: "The value sources in " + shortName(EXAMPLE) + ", with one example of each:" }),
      table(["Value source", "Members", "Example", "Data type", "Address or formula"], Object.entries(by).map(([source, list]) => {
        const m = list[0];
        return [source, list.length, code(m.path), m.dataType, code(m.opcItemPath || m.expression || m.sourceTagPath || (m.value === null || m.value === undefined ? "" : String(m.value)))];
      })),
    ];
  },

  async family() {
    const [d, cls, summary] = await Promise.all([detailOf(EXAMPLE), detailOf(CLASS), get("/api/v1/workspace")]);
    const count = id => (summary.types.find(t => t.id === id) || {}).memberCount;
    const top = d.ancestors[d.ancestors.length - 1];
    const line = (id, depth, mark) => el("div", { className: "treeLine" + (id === EXAMPLE ? " here" : ""), style: "padding-left:" + (depth * 22) + "px" },
      el("span", { className: "twig", text: depth ? "└ " : "" }), code(shortName(id)), el("span", { className: "muted", text: "  " + (count(id) ?? "?") + " members defined here" + (mark || "") }));
    return [
      el("p", { text: "The UPS family in this library. Each line inherits everything from the line above it." }),
      el("div", { className: "treeBox" },
        line(top, 0, ", what every device has"),
        line(CLASS, 1, ", the protocol-neutral UPS point list"),
        ...cls.children.map(child => line(child, 2, child === EXAMPLE ? ", the one used in these lessons" : ""))),
      el("p", { className: "small", text: cls.documentation || "" }),
    ];
  },

  async "member-json"() {
    const d = await detailOf(EXAMPLE);
    const tag = findTag(d.native, "Input/VoltageL1") || (d.native.tags || [])[0];
    return [
      el("p", {}, "The top of ", code(shortName(EXAMPLE)), "'s JSON: it is a ", code(d.native.tagType), " whose parent is ", code(d.native.typeId), ", with " + Object.keys(d.native.parameters || {}).length + " parameters and these members:"),
      el("p", { className: "mono small", text: (d.native.tags || []).map(t => t.name + (t.tagType === "Folder" ? "/" : "")).join("  ") }),
      el("p", {}, "One member, ", code("Input/VoltageL1"), ", exactly as the Designer imports it:"),
      json(withoutChildren(tag)),
    ];
  },

  async parameters() {
    const d = await detailOf(EXAMPLE);
    const entries = Object.entries(d.effectiveParameters);
    const plain = entries.filter(([k]) => !k.startsWith("Addr_"));
    const addr = entries.filter(([k]) => k.startsWith("Addr_"));
    return [
      table(["Parameter", "Declared in", "Default"], [
        ...plain.map(([k, v]) => [code(k), shortName(d.parameterSources[k]), v.value === "" ? "(empty)" : v.value]),
        ...addr.slice(0, 3).map(([k, v]) => [code(k), shortName(d.parameterSources[k]), v.value === "" ? "(empty: not known yet)" : v.value]),
      ]),
      note("…and " + (addr.length - 3) + " more Addr_ parameters, one per point."),
    ];
  },

  async binding() {
    const d = await detailOf(EXAMPLE);
    const row = [...d.members, ...d.inherited].find(m => m.path === "Input/VoltageL1");
    const tag = findTag(d.native, "Input/VoltageL1");
    return [
      el("p", {}, "The studio's members table shows ", code("Input/VoltageL1"), "'s address as text:"),
      el("pre", { className: "json", text: row ? row.opcItemPath : "" }),
      el("p", { text: "In the JSON it is kept as bindings, which is what Ignition needs:" }),
      json({ opcItemPath: tag && tag.opcItemPath, opcServer: tag && tag.opcServer }),
    ];
  },

  async protocols() {
    const summary = await get("/api/v1/workspace");
    const ids = summary.types.map(t => t.id);
    const pick = [EXAMPLE, ids.find(id => id.endsWith("_BACnet")), ids.find(id => id === "DataCenter/Electrical/UPS/UPS_SNMP"), ids.find(id => id === "DataCenter/Electrical/UPS/UPS_MQTT")].filter(Boolean);
    const details = await Promise.all(pick.map(detailOf));
    return details.map(d => {
      const m = [...d.members, ...d.inherited].find(x => x.opcItemPath && x.path !== "AlarmSummary") || [...d.members, ...d.inherited].find(x => x.opcItemPath || x.sourceTagPath);
      return el("div", { className: "protoCard" },
        el("div", { className: "protoHead" }, code(shortName(d.id)), el("span", { className: "muted", text: d.simulator ? " · has a " + d.simulator + " simulator" : " · no simulator" })),
        el("p", { className: "small", text: d.documentation || "(no description)" }),
        m ? el("p", { className: "small" }, "Example: ", code(m.path), " reads ", code(m.opcItemPath || m.sourceTagPath)) : "");
    });
  },

  async "address-status"() {
    const d = await detailOf(EXAMPLE);
    const label = { empty: "empty, not known yet", unverified: "not signed off", verified: "signed off" };
    const counts = {};
    for (const row of d.addresses) counts[row.status] = (counts[row.status] || 0) + 1;
    return [
      el("p", { text: "Address parameters in " + shortName(EXAMPLE) + " today:" }),
      table(["State", "Parameters"], Object.entries(counts).map(([k, n]) => [label[k] || k, n])),
      table(["Parameter", "Member", "Value", "State"], d.addresses.slice(0, 5).map(r => [code(r.key), r.point, r.value || "", label[r.status] || r.status])),
      note("The library is generic, so its addresses are empty on purpose. An OEM child or a site fills them in from the manufacturer's document."),
    ];
  },

  async "standard-alarms"() {
    const p = await get("/api/v1/learn/standard?id=" + encodeURIComponent(CLASS));
    const withAlarm = p.members.filter(m => m.native.alarms);
    const fixed = withAlarm.find(m => typeof m.native.alarms[0].setpointA !== "object");
    const limit = withAlarm.find(m => typeof m.native.alarms[0].setpointA === "object");
    return [
      el("p", { text: "What the " + p.status + " standard says a UPS should alarm on:" }),
      table(["Member", "Alarm", "Mode", "Setpoint", "Priority"], p.standard.alarms.map(a => [code(a.member), a.name, a.mode,
        a.limit ? el("span", {}, "from ", code(a.limit.parameter), " (starts at " + a.limit.startingValue + ")") : String(a.setpointA), a.priority])),
      el("p", { text: "Applied to a copy of UPS (nothing is changed), a fixed setpoint and one from a parameter come out as:" }),
      fixed ? json({ member: fixed.path, alarms: fixed.native.alarms }) : "",
      limit ? json({ member: limit.path, alarms: limit.native.alarms }) : "",
      el("p", { text: "And the parameters it adds, all String:" }),
      json(p.parameters),
    ];
  },

  async "standard-history"() {
    const p = await get("/api/v1/learn/standard?id=" + encodeURIComponent(CLASS));
    const one = p.members.find(m => m.native.historyEnabled);
    return [
      el("div", { className: "facts" },
        el("span", { text: "Logged types" }), el("span", { text: (p.history.dataTypes || []).join(", ") }),
        el("span", { text: "Skipped folders" }), el("span", { text: (p.history.skipFolders || []).join(", ") || "none" }),
        el("span", { text: "Provider parameter" }), code(p.history.parameter || ""),
        el("span", { text: "On UPS" }), el("span", { text: p.result.historyTurnedOn + " members would keep history" })),
      one ? json({ member: one.path, historyEnabled: one.native.historyEnabled, historyProvider: one.native.historyProvider }) : "",
    ];
  },

  async issues() {
    const [d, summary] = await Promise.all([detailOf(EXAMPLE), get("/api/v1/workspace")]);
    const help = code => (typeof ISSUE_HELP !== "undefined" && ISSUE_HELP[code]) || {};
    const out = [el("p", { text: "Across the open library the studio finds: " + Object.entries(summary.validation || {}).filter(([, n]) => typeof n === "number").map(([k, n]) => n + " " + k).join(", ") + "." })];
    if (d.issues.length) {
      out.push(el("p", { text: shortName(EXAMPLE) + " has these, each with its explanation:" }));
      out.push(table(["Severity", "Issue", "Why it matters", "Fix"], d.issues.slice(0, 6).map(i => [i.severity, help(i.code).title || i.code, help(i.code).why || i.message, help(i.code).fix || ""])));
    } else {
      out.push(el("p", { text: "Two of the issues you are most likely to meet, as the Issues tab explains them:" }));
      out.push(table(["Issue", "Why it matters", "Fix"], ["parameter-not-bound", "write-open"].filter(c => help(c).title).map(c => [help(c).title, help(c).why, help(c).fix])));
    }
    return out;
  },

  "release-rules"() {
    const help = code => (typeof ISSUE_HELP !== "undefined" && ISSUE_HELP[code]) || {};
    const codes = ["nested-self", "memory-device-point", "summary-alert-constant", "command-saved-on", "name-whitespace", "reference-missing"];
    return [
      el("p", { text: "The checks added after these defects were found in released artifacts. Each runs in the Issues tab, in Verify & build, and in the clean release check. The library in this studio has none of them." }),
      table(["Issue", "Why it matters", "Fix"], codes.filter(c => help(c).title).map(c => [help(c).title, help(c).why, help(c).fix])),
    ];
  },

  async "release-page"() {
    const slots = await get("/api/v1/release/slots");
    const held = ["a", "b"].map(s => slots[s] ? s.toUpperCase() + ": " + slots[s].name + " (" + slots[s].types + " UDTs)" : s.toUpperCase() + ": nothing loaded");
    return [
      table(["Check", "What it answers"], [
        ["Clean release", "Does this artifact carry anything production should not: unused UDTs, unused or simulator devices, extra users, secrets, the release defects?"],
        ["Points list", "Does each point in the vendor's list read the register and type the vendor gives?"],
        ["Compare A and B", "Which addresses, sources and parameters differ between two releases?"],
        ["Alarms", "Which alarms are in the release, and what changed from before to after?"],
        ["Parent types", "Does each UDT inherit from the parent the parent type table says?"],
      ]),
      el("p", { text: "Right now the page holds " + held.join("; ") + "." }),
      el("p", {}, el("a", { href: "/release.html", text: "Open the Release checks page" })),
    ];
  },

  rules() {
    return [table(["Rule", "Why"], [
      ["This PC only", "The studio talks only to gateways on this PC, and refuses any request not addressed to this PC."],
      ["Never invent", "Register addresses, OIDs, OPC paths and API fields come from a named document, or stay unknown."],
      ["People sign", "Only a named person approves an equipment definition or signs off an address, through the UI."],
      ["Nothing is production-ready yet", "Not until definitions are approved and addresses signed off."],
      ["No secrets in git", ".env, sandbox/secrets/, work/ and *.gwbk are never committed."],
      ["People push", "The studio commits and never pushes. A person runs git push."],
    ])];
  },
};

// The newest test bench result of one check on the example UDT, with a button to run it.
async function bench(check) {
  const data = await call("GET", "/api/v1/testbench");
  const latest = (data.latest[EXAMPLE] || {})[check];
  const label = (data.checks.find(c => c.id === check) || {}).label || check;
  const out = [];
  const run = el("button", { className: "primary", text: "Run " + label + " on " + shortName(EXAMPLE) + " now", onclick: async () => {
    run.disabled = true;
    try {
      await call("POST", "/api/v1/testbench/run", { jobs: [{ target: EXAMPLE, check }] });
      run.replaceWith(el("span", {}, "Queued. Watch it on the ", el("a", { href: "/test.html", text: "test bench" }), ", then come back and reload this lesson."));
    } catch (error) {
      run.disabled = false;
      run.after(note(error.message));
    }
  } });
  if (!latest) {
    out.push(el("p", { text: "This check has not been run on " + shortName(EXAMPLE) + " yet." }));
    out.push(el("div", { className: "row" }, run));
    return out;
  }
  const detail = (await call("GET", "/api/v1/testbench/run?id=" + encodeURIComponent(latest.id))).detail || {};
  out.push(el("div", { className: "result" }, el("span", { className: "chip " + latest.status, text: latest.status }), " ", latest.summary));
  out.push(note("Ran " + new Date(latest.startedAt).toLocaleString() + " on the sandbox, against " + (latest.source || "the open library") + (latest.unsaved ? " with unsaved edits" : "") + "."));
  if (detail.points) out.push(table(["Member", "Address", "Expected", "Quality", "Read back"], detail.points.slice(0, 8).map(p => [code(p.member), code(String(p.address)), p.expected, p.quality, p.value])), note("First 8 of " + detail.points.length + " points. The test bench shows them all."));
  if (detail.scenarios) out.push(table(["Scenario", "Unit 0", "Unit 2", "Recovered", "Result"], detail.scenarios.map(s => [s.scenario, s.unit0.observed, s.unit2.observed, s.recovered === undefined ? "" : s.recovered ? "yes" : "no", s.ok ? "OK" : "No"])));
  if (detail.checks) out.push(table(["Check", "Result", "Summary"], detail.checks.map(c => [c.title, c.status, c.summary])));
  out.push(el("div", { className: "row" }, run));
  return out;
}

// --- The page ------------------------------------------------------------------------------------

function renderNav(current) {
  const nav = $("nav");
  nav.replaceChildren(el("a", { className: "navHome" + (current ? "" : " active"), href: "#", text: "Start here" }));
  for (const module of MODULES) {
    const lessons = LESSONS.filter(l => l.module === module.id);
    nav.append(el("div", { className: "navModule", text: module.title + "  " + lessons.filter(l => done.has(l.id)).length + "/" + lessons.length }));
    for (const lesson of lessons) {
      nav.append(el("a", { className: "navLesson" + (lesson.id === current ? " active" : "") + (done.has(lesson.id) ? " done" : ""), href: "#" + lesson.id, text: lesson.title }));
    }
  }
  nav.append(el("div", { className: "navModule", text: "Guided tours" }));
  for (const tour of TOURS) nav.append(el("a", { className: "navLesson tour", href: tour.page + "?tour=" + tour.id, text: tour.title }));
  nav.append(el("div", { className: "navModule", text: "Look things up" }), el("a", { className: "navLesson" + (current === "glossary" ? " active" : ""), href: "#glossary", text: "Glossary" }));
  $("progress").textContent = done.size + " of " + LESSONS.length + " lessons done";
}

function renderHome() {
  const next = LESSONS.find(l => !done.has(l.id));
  $("lesson").replaceChildren(
    el("h1", { text: "Learn UDTs with the real library" }),
    el("p", { className: "lead", text: "Short lessons for anyone new to Ignition UDTs. Each one shows the idea on the data center library that is open in the studio, lets you try it on the real screens, and ends with a quick self-check." }),
    el("div", { className: "row" },
      el("a", { className: "btn primary", href: "#" + (next || LESSONS[0]).id, text: next && done.size ? "Carry on: " + next.title : "Start the first lesson" }),
      el("button", { text: "Take the studio tour", onclick: () => Tour.start("studio") })),
    el("div", { className: "modules" }, ...MODULES.map(module => {
      const lessons = LESSONS.filter(l => l.module === module.id);
      const finished = lessons.filter(l => done.has(l.id)).length;
      return el("a", { className: "moduleCard", href: "#" + lessons[0].id },
        el("div", { className: "moduleTitle", text: module.title }),
        el("div", { className: "muted", text: module.blurb }),
        el("div", { className: "bar" }, el("i", { style: "width:" + (100 * finished / lessons.length) + "%" })),
        el("div", { className: "small muted", text: finished + " of " + lessons.length + " lessons · about " + lessons.reduce((s, l) => s + l.minutes, 0) + " min" }));
    })),
    el("h2", { text: "Guided tours of the real screens" }),
    el("div", { className: "modules" }, ...TOURS.map(tour => el("button", { className: "moduleCard", onclick: () => Tour.start(tour.id) },
      el("div", { className: "moduleTitle", text: tour.title }),
      el("div", { className: "muted", text: tour.steps.length + " steps on " + (tour.page === "/" ? "the studio" : "the test bench") + ". Use Next, Back, the arrow keys, or Esc to stop." })))),
    el("p", { className: "muted small", text: "Your progress is kept in this browser only. Nothing here changes the library: the live examples read it, and the only thing that runs is a test bench check you ask for." }),
  );
}

function renderGlossary() {
  $("lesson").replaceChildren(
    el("h1", { text: "Glossary" }),
    el("dl", { className: "glossary" }, ...GLOSSARY.flatMap(([term, meaning]) => [el("dt", { text: term }), el("dd", { text: meaning })])),
  );
}

function renderQuiz(lesson) {
  const box = el("div", { className: "quiz" });
  const right = new Set();
  lesson.quiz.forEach((item, qi) => {
    const result = el("div", { className: "answer" });
    const options = item.options.map((text, oi) => el("button", { className: "option", text, onclick: () => {
      for (const b of options) b.classList.remove("picked", "right", "wrong");
      const ok = oi === item.answer;
      options[oi].classList.add("picked", ok ? "right" : "wrong");
      result.replaceChildren(el("b", { text: ok ? "Right. " : "Not quite. " }), item.why);
      result.className = "answer " + (ok ? "right" : "wrong");
      if (ok) right.add(qi); else right.delete(qi);
      if (right.size === lesson.quiz.length && !done.has(lesson.id)) { done.add(lesson.id); save(); renderNav(lesson.id); markButton(); }
    } }));
    box.append(el("div", { className: "question" }, el("p", { className: "q", text: (qi + 1) + ". " + item.q }), el("div", { className: "options" }, ...options), result));
  });
  return box;
}

let markButton = () => {};

async function renderLesson(lesson) {
  const i = LESSONS.indexOf(lesson);
  const module = MODULES.find(m => m.id === lesson.module);
  const live = el("div", { className: "live" }, el("p", { className: "muted", text: "Reading the library…" }));
  const mark = el("button", {});
  markButton = () => {
    mark.textContent = done.has(lesson.id) ? "Done ✓ (click to undo)" : "Mark as done";
    mark.className = done.has(lesson.id) ? "doneBtn" : "";
  };
  mark.onclick = () => { done.has(lesson.id) ? done.delete(lesson.id) : done.add(lesson.id); save(); renderNav(lesson.id); markButton(); };
  markButton();
  const tryButtons = lesson.try.map(t => t.tour
    ? el("button", { className: "primary", text: t.label, onclick: () => Tour.start(t.tour, t.step) })
    : el("a", { className: "btn", href: t.href, text: t.label }));
  $("lesson").replaceChildren(
    el("div", { className: "crumb muted", text: module.title + " · lesson " + (i + 1) + " of " + LESSONS.length + " · about " + lesson.minutes + " min" }),
    el("h1", { text: lesson.title }),
    el("div", { className: "learnBox" }, el("b", { text: "You will learn" }), el("ul", {}, ...lesson.learn.map(t => el("li", {}, rich(t))))),
    ...lesson.body.map(t => el("p", {}, rich(t))),
    el("h2", { text: "See it in the real library" }),
    live,
    el("h2", { text: "Try it yourself" }),
    el("div", { className: "row" }, ...tryButtons),
    el("div", { className: "watch" }, el("b", { text: "Watch out" }), el("ul", {}, ...lesson.watch.map(t => el("li", {}, rich(t))))),
    el("h2", { text: "Check yourself" }),
    renderQuiz(lesson),
    el("div", { className: "pager" },
      i > 0 ? el("a", { className: "btn", href: "#" + LESSONS[i - 1].id, text: "← " + LESSONS[i - 1].title }) : el("span"),
      mark,
      i < LESSONS.length - 1 ? el("a", { className: "btn primary", href: "#" + LESSONS[i + 1].id, text: LESSONS[i + 1].title + " →" }) : el("a", { className: "btn primary", href: "#", text: "Back to the start" })),
  );
  $("lesson").focus({ preventScroll: true });
  scrollTo(0, 0);
  try {
    const nodes = lesson.live.startsWith("bench:") ? await bench(lesson.live.slice(6)) : await LIVE[lesson.live]();
    live.replaceChildren(...[].concat(nodes).filter(Boolean));
  } catch (error) {
    live.replaceChildren(note("Could not read the example: " + error.message + ". Is the studio running?"));
  }
}

function route() {
  const id = decodeURIComponent(location.hash.slice(1));
  const lesson = LESSONS.find(l => l.id === id);
  renderNav(lesson ? lesson.id : id);
  if (lesson) renderLesson(lesson);
  else if (id === "glossary") renderGlossary();
  else renderHome();
}

addEventListener("hashchange", route);
route();
