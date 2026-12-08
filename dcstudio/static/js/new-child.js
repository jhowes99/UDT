// New child UDT
$("newChild").onclick = () => {
  if (!detail) return;
  const leaf = detail.id.split("/").pop();
  $("ntHelp").textContent = "The new UDT inherits every member and parameter from " + leaf + ". Change only what differs, for example the address parameters for one manufacturer's model.";
  $("ntName").value = leaf + "_";
  $("ntFolder").value = detail.id.split("/").slice(0, -1).join("/");
  $("ntDoc").value = "";
  $("childDlg").showModal();
  $("ntName").focus();
};
$("ntClose").onclick = () => $("childDlg").close();
$("ntCreate").onclick = async () => {
  const name = $("ntName").value.trim();
  const folder = $("ntFolder").value.trim().replace(/^\/+|\/+$/g, "");
  try {
    summary = await call("POST", "/api/v1/udts/edit", { op: "addType", parent: detail.id, name, folder, documentation: $("ntDoc").value.trim() });
    $("childDlg").close();
    log("Created " + (folder ? folder + "/" : "") + name + " inheriting " + detail.id);
    await go((folder ? folder + "/" : "") + name);
  } catch (error) {
    log(error.message, true);
  }
};
$("ntName").onkeydown = e => { if (e.key === "Enter") $("ntCreate").click(); };
