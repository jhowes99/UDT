// Sparkplug B birth message -> MQTT UDT
function spBody(preview) {
  let document;
  try {
    document = JSON.parse($("spText").value);
  } catch {
    throw new Error("That is not JSON. Paste the decoded DBIRTH message or an MQTT Engine tag export.");
  }
  return { document, udtName: $("spName").value.trim(), parent: $("spParent").value, folder: $("spFolder").value.trim(), preview };
}
$("spBtn").onclick = () => {
  const classes = summary.types.filter(t => !/_(Modbus|SNMP|BACnet)|RFC1628/.test(t.id));
  const guess = selected && classes.some(t => t.id === selected) ? selected : "";
  $("spParent").replaceChildren(el("option", { value: "", textContent: "(nothing, a stand-alone UDT)" }), ...classes.map(t => el("option", { value: t.id, textContent: t.id, selected: t.id === guess })));
  $("spFolder").value = guess ? guess.split("/").slice(0, -1).join("/") : "MQTT";
  $("spCreate").disabled = true;
  $("spResult").replaceChildren();
  $("spDlg").showModal();
};
$("spParent").onchange = () => { if ($("spParent").value) $("spFolder").value = $("spParent").value.split("/").slice(0, -1).join("/"); $("spCreate").disabled = true; };
$("spText").oninput = () => { $("spCreate").disabled = true; };
$("spClose").onclick = () => $("spDlg").close();
$("spLoad").onclick = () => $("spFile").click();
$("spFile").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (file) $("spText").value = await file.text();
  $("spCreate").disabled = true;
};
$("spPreview").onclick = async () => {
  try {
    const p = await call("POST", "/api/v1/sparkplug", spBody(true));
    const list = (title, items, note) => items.length ? el("details", { open: items.length < 12 }, el("summary", { textContent: title + " (" + items.length + ")" }),
      note ? el("div", { className: "plain", textContent: note }) : null,
      el("ul", { className: "detailList" }, ...items.map(i => el("li", { textContent: typeof i === "string" ? i : i.path + ": parent says " + i.parent + ", device sends " + i.device })))) : null;
    $("spResult").replaceChildren(
      el("div", { className: "verdict good" }, pill("ok", "Preview"), el("div", {}, el("b", { textContent: p.metricCount + " metrics read. Will create " + p.typeId + "." }),
        el("div", { className: "plain", textContent: p.matched.length + " match points the parent already has, " + p.added.length + " are new members." }))),
      list("Bound to parent points", p.matched),
      list("New members from the device", p.added),
      list("Data type differs from the parent", p.retyped, "The device's type is used. Check the equipment definition still fits."),
      list("Parent points the device does not send", p.unbound, "These stay as the parent defines them, usually an empty placeholder."),
    );
    $("spCreate").disabled = false;
  } catch (error) {
    $("spResult").replaceChildren(el("div", { className: "verdict bad" }, pill("error", "Cannot use this"), el("b", { textContent: error.message })));
  }
};
$("spCreate").onclick = async () => {
  try {
    const body = spBody(false);
    summary = await call("POST", "/api/v1/sparkplug", body);
    const id = (body.folder ? body.folder.replace(/^\/+|\/+$/g, "") + "/" : "") + body.udtName;
    $("spDlg").close();
    log("Created " + id + " from a Sparkplug birth message. Set SpGroup, SpEdgeNode and SpDevice per instance.");
    await go(id);
  } catch (error) {
    log(error.message, true);
  }
};
