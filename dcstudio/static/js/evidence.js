// Evidence written by Verify & build, reuse search, and baseline snapshots.

async function downloadEvidence(build) {
  try {
    const file = await call("GET", "/api/v1/evidence/export?build=" + encodeURIComponent(build));
    const bytes = Uint8Array.from(atob(file.data), c => c.charCodeAt(0));
    const link = el("a", { href: URL.createObjectURL(new Blob([bytes], { type: "application/zip" })), download: file.name });
    link.click();
    URL.revokeObjectURL(link.href);
    log("Exported " + file.name + ". It stays local unless you attach it to a pull request yourself.");
  } catch (error) {
    log("Evidence export failed: " + error.message, true);
  }
}
async function openEvidence() {
  $("evidenceDlg").showModal();
  $("reuseOut").replaceChildren();
  $("evList").replaceChildren(el("div", { className: "muted", textContent: "Loading evidence..." }));
  try {
    const data = await call("GET", "/api/v1/evidence");
    const runs = data.runs.slice().reverse();
    $("evList").replaceChildren(
      el("div", { className: "plain", textContent: data.snapshots.length + " snapshot(s), " + runs.length + " verification run(s)." }),
      ...runs.map(run => el("div", { className: "check" },
        el("div", { className: "head" }, el("b", { textContent: run.stateLabel || run.state }), el("span", { className: "muted", textContent: run.builtAt || run.id })),
        el("div", { className: "plain", textContent: (run.typeCount || 0) + " UDTs. Git " + ((run.git && run.git.commit) || "unknown") + "." }),
        el("button", { textContent: "Download", onclick: () => downloadEvidence(run.id) }),
      )),
    );
  } catch (error) {
    $("evList").replaceChildren(el("div", { className: "bad", textContent: error.message }));
  }
}
$("evidenceBtn").onclick = openEvidence;
$("evClose").onclick = () => $("evidenceDlg").close();
$("reuseBtn").onclick = async () => {
  try {
    const data = await call("GET", "/api/v1/engineering/search?q=" + encodeURIComponent($("reuseQ").value));
    $("reuseOut").replaceChildren(...data.suggestions.map(item => el("div", { className: "plain" },
      el("b", { textContent: item.suggestion }),
      item.type ? el("span", {}, " ", el("a", { className: "jump", textContent: item.type, onclick: () => { $("evidenceDlg").close(); go(item.type); } })) : "",
    )));
  } catch (error) {
    log(error.message, true);
  }
};
$("bSnapshot").onclick = async () => {
  try {
    const saved = await call("POST", "/api/v1/engineering/snapshot", { role: "baseline" });
    log("Baseline snapshot " + saved.id + " saved. Later builds compare against it and do not change it.");
  } catch (error) {
    log(error.message, true);
  }
};
