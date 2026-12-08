// Verify & build: run every check, prove it in the sandbox, and show the report.

const STATUS_PILL = { pass: ["ok", "Pass"], warn: ["warning", "Check"], fail: ["error", "Fail"], skipped: ["skipped", "Skipped"] };
const MATCH_LABEL = {
  exact_match: "Matches",
  compatible_through_parameterization: "Matches except parameters",
  compatible_through_manufacturer_mapping: "Matches, addresses not verified",
  compatible_through_approved_extension: "Matches plus approved extras",
  requires_new_inherited_definition: "Has extra members, needs its own definition",
  requires_new_equipment_definition: "No definition for this equipment",
  insufficient_information: "Not enough to tell what equipment this is",
  "no-library": "No equipment definitions loaded",
};
function typeLink(id) {
  return el("a", { className: "jump", textContent: id, title: "Open " + id, onclick: () => { $("build").close(); go(id); } });
}
function detailLine(d) {
  if (d.type && d.classification) {
    const base = summary.types.some(t => t.parent === d.type);
    const label = base && d.classification === "insufficient_information"
      ? "Base type. Its children are matched, not this one."
      : (MATCH_LABEL[d.classification] || d.classification) + (d.definition ? " (" + d.definition + ")" : "");
    const why = (d.reasons || []).filter(r => !/^Production export stays blocked/.test(r));
    return el("li", {}, typeLink(d.type), ": ", el("b", { textContent: label }),
      why.length && !base ? el("div", { className: "muted", textContent: why.join(" ") }) : null);
  }
  if (d.parameter && d.status) return el("li", {}, typeLink(d.where), ": {" + d.parameter + "} = " + d.value + " is " + (ADDR_STATUS[d.status] || ["", d.status])[1].toLowerCase());
  if (d.parameters) return el("li", {}, typeLink(d.where), ": no value for " + d.parameters.map(p => "{" + p + "}").join(", "));
  if (d.unverified) return el("li", {}, typeLink(d.where.split("/").slice(0, -1).join("/") || d.where), ": " + d.where.split("/").pop() + " is marked UNVERIFIED");
  if (d.message) return el("li", {}, el("b", { textContent: (d.severity || "") + " " }), (d.where ? d.where + ": " : "") + d.message);
  if (d.path && d.kind) return el("li", {}, el("code", { textContent: d.path }), " " + ({ missing: "is missing in Ignition", changed: "was changed by Ignition", unexpected: "was added by Ignition" }[d.kind] || d.kind)
    + (d.expected !== undefined ? ". Sent " + JSON.stringify(d.expected) : "") + (d.actual !== undefined ? ", got " + JSON.stringify(d.actual) : ""));
  return el("li", {}, el("code", { textContent: JSON.stringify(d) }));
}
let lastBuild = null;

function openBuild() {
  $("bScope").value = selected ? "type" : "all";
  $("bTitle").textContent = "Verify & build";
  $("bVerdict").replaceChildren(el("div", { className: "muted", textContent: "Runs five checks: structure, Ignition 8.3 rules, device addresses, equipment match, and a round trip through the sandbox gateway. A build that passes is written to work\\builds with its verification report." }));
  $("bChecks").replaceChildren();
  $("bFiles").replaceChildren();
  $("build").showModal();
}

async function runBuild() {
  const typeId = $("bScope").value === "type" ? selected : "";
  $("bRun").disabled = true;
  $("bVerdict").replaceChildren(el("div", { className: "busy", textContent: "Checking" + (typeId ? " " + typeId : " every UDT") + " and importing into the sandbox..." }));
  try {
    lastBuild = await call("POST", "/api/v1/build", { typeId });
    const r = lastBuild;
    const good = r.readyForTest;
    $("bTitle").textContent = "Verify & build: " + r.typeCount + " UDT" + (r.typeCount === 1 ? "" : "s");
    $("bVerdict").replaceChildren(el("div", { className: "verdict " + (good ? "good" : "bad") },
      pill(good ? "ok" : "error", good ? "Ready for test" : "Not ready"),
      el("div", {},
        el("b", { textContent: good ? "Ignition accepted these UDTs unchanged." : (r.studioChecksPassed ? "Studio checks passed, but the sandbox did not prove it." : "Fix the failed checks below first.") }),
        el("div", { className: "plain", textContent: (r.localVerificationLabel || "Not verified") + ". This is a local check. It is not formal QA, and it is not a release approval." }),
      ),
    ));
    $("bChecks").replaceChildren(...r.checks.map(c => {
      const [cls, text] = STATUS_PILL[c.status] || ["info", c.status];
      return el("div", { className: "check" },
        el("div", { className: "head" }, pill(cls, text), el("b", { textContent: c.title })),
        el("div", { className: "plain", textContent: c.summary }),
        c.details.length ? el("details", {}, el("summary", { textContent: "Details (" + c.details.length + ")" }),
          el("ul", { className: "detailList" }, ...c.details.slice(0, 300).map(detailLine))) : null,
      );
    }));
    const files = [];
    if (r.udtFile) files.push(el("button", { className: "primary", textContent: "Download " + r.udtFile, onclick: () => download("/api/v1/build/file?build=" + encodeURIComponent(r.build) + "&name=" + encodeURIComponent(r.udtFile), r.udtFile) }));
    files.push(el("button", { textContent: "Download verification report", onclick: () => download("/api/v1/build/file?build=" + encodeURIComponent(r.build) + "&name=verification.json", r.build + ".verification.json") }));
    files.push(el("button", { textContent: "Download evidence", onclick: () => downloadEvidence(r.build) }));
    files.push(el("span", { className: "muted", textContent: "Saved in " + r.folder }));
    $("bFiles").replaceChildren(...files);
    log("Build " + r.build + ": " + (r.localVerificationLabel || "not verified") + ".");
  } catch (error) {
    $("bVerdict").replaceChildren(el("div", { className: "verdict bad" }, pill("error", "Failed"), el("b", { textContent: error.message })));
    log("Build failed: " + error.message, true);
  }
  $("bRun").disabled = false;
}

$("buildBtn").onclick = openBuild;
$("bRun").onclick = runBuild;
$("bClose").onclick = () => $("build").close();
