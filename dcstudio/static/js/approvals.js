// Equipment definition approvals
let equipment = null;
let apSelected = null;
const AP_STATUS = { approved: ["ok", "Approved"], draft: ["warning", "Draft"], retired: ["info", "Retired"] };
async function openApprovals() {
  try {
    equipment = await call("GET", "/api/v1/equipment");
  } catch (error) {
    return log(error.message, true);
  }
  if (!apSelected && detail?.match?.definitionId) apSelected = detail.match.definitionId;
  renderApprovals();
  if (!$("apprDlg").open) $("apprDlg").showModal();
}
function renderApprovals() {
  $("apList").replaceChildren(...equipment.definitions.map(d => {
    const [cls, text] = AP_STATUS[d.status] || ["info", d.status];
    return el("tr", { className: d.id === apSelected ? "on" : "", onclick: () => { apSelected = d.id; renderApprovals(); } },
      el("td", {}, el("b", { textContent: d.name }), el("div", { className: "sub", textContent: d.id })),
      el("td", {}, pill(cls, text)),
      el("td", { textContent: d.matches.length || "none" }));
  }));
  const d = equipment.definitions.find(x => x.id === apSelected);
  if (!d) return $("apDetail").replaceChildren("Pick a definition on the left.");
  const approve = d.status === "draft";
  const by = el("input", { size: 26, value: localStorage.getItem("dcstudio.signer") || "", placeholder: "your full name", spellcheck: false });
  const reason = el("input", { size: 50, placeholder: approve ? "for example reviewed with the EPMS standard v2 at design review 12/3" : "why it is being pulled back", spellcheck: false });
  const sure = el("input", { type: "checkbox" });
  $("apDetail").replaceChildren(
    el("h3", { textContent: d.name }),
    ...(d.description ? [el("p", { className: "plain", textContent: d.description })] : []),
    el("div", { className: "muted", textContent: d.id + " · version " + d.version + " · " + d.points.filter(p => p.required).length + " required points" }),
    d.last ? el("div", { className: "plain", textContent: "Last decision: " + d.last.action + " by " + d.last.by + " on " + d.last.at.slice(0, 10) + ". " + d.last.reason }) : el("div", { className: "plain", textContent: "No decision recorded yet." }),
    el("div", { className: "plain", style: "margin-top:6px" }, "UDTs that match exactly: ", ...(d.matches.length ? d.matches.flatMap((id, i) => [i ? ", " : "", typeLinkIn("apprDlg", id)]) : ["none"])),
    el("details", {}, el("summary", { textContent: "Points (" + d.points.length + ")" }),
      el("ul", { className: "points" }, ...d.points.map(p => el("li", { textContent: p.name + "  " + p.dataType + (p.unit ? " " + p.unit : "") + (p.required ? "" : "  (optional)") })))),
    el("div", { className: "signoff" },
      el("b", { textContent: approve ? "Approve this definition" : d.status === "approved" ? "Revoke approval" : "This definition cannot be changed here" }),
      ...(approve || d.status === "approved" ? [
        el("div", { className: "row" }, el("label", {}, "Your name ", by)),
        el("div", { className: "row" }, el("label", {}, "Reason ", reason)),
        el("div", { className: "row" }, el("label", {}, sure, approve ? " I reviewed the point list, data types, and units, and they are right for this kind of equipment." : " I want this definition back to draft. Matching UDTs stop being production-ready.")),
        el("div", { className: "row" }, el("button", {
          className: approve ? "primary" : "",
          textContent: approve ? "Approve" : "Revoke",
          onclick: async () => {
            try {
              summary = await call("POST", "/api/v1/equipment/decide", { id: d.id, action: approve ? "approve" : "revoke", by: by.value, reason: reason.value, confirmed: sure.checked });
              localStorage.setItem("dcstudio.signer", by.value);
              log(d.id + (approve ? " approved" : " set back to draft") + " by " + by.value + ".");
              await render();
              await openApprovals();
            } catch (error) {
              log(error.message, true);
            }
          },
        })),
      ] : []),
    ),
  );
}
function typeLinkIn(dialogId, id) {
  return el("a", { className: "jump", textContent: id.split("/").pop(), title: "Open " + id, onclick: () => { $(dialogId).close(); go(id); } });
}
$("apprBtn").onclick = openApprovals;
$("apClose").onclick = () => $("apprDlg").close();
