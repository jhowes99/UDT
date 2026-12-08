// The main menu: exports for the Designer, and how every dropdown closes.

$("exportFaceplates").onclick = async () => {
  $("mainMenu").open = false;
  log("Making faceplates and checking them in the sandbox...");
  try {
    const r = await call("POST", "/api/v1/faceplates", { typeId: detail ? detail.id : "" });
    const bytes = Uint8Array.from(atob(r.data), c => c.charCodeAt(0));
    const link = el("a", { href: URL.createObjectURL(new Blob([bytes], { type: "application/zip" })), download: "StudioFaceplates.zip" });
    link.click();
    URL.revokeObjectURL(link.href);
    log("Downloaded StudioFaceplates.zip with " + r.views.length + " faceplate view(s). Gateway web page: Projects, Import, pick the zip. Views take one parameter, tagPath, the path of a UDT instance.");
    if (r.sandbox.status === "pass") {
      log(r.sandbox.summary + " Live preview of " + r.sandbox.previewClass.split("/").pop() + ": " + r.sandbox.previewUrl);
    } else {
      log(r.sandbox.summary, r.sandbox.status === "fail");
    }
  } catch (error) {
    log(error.message, true);
  }
};
async function download(url, filename) {
  try {
    const data = await call("GET", url);
    const link = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" })), download: filename });
    link.click();
    URL.revokeObjectURL(link.href);
    log("Exported " + filename + ". Import it in the Designer: Tag Browser, UDT Definitions, right-click, Import Tags.");
  } catch (error) {
    log("Export failed: " + error.message, true);
  }
  $("mainMenu").open = false;
}
$("exportType").onclick = () => selected
  ? download("/api/v1/udts/export?id=" + encodeURIComponent(selected), selected.split("/").pop() + ".udt.json")
  : log("Pick a UDT first.", true);
$("exportAll").onclick = () => download("/api/v1/udts/export", (summary.source.split(/[\\/]/).pop().replace(/\.json$/i, "") || "udts") + ".export.json");

// Every dropdown (the main menu, Tools): close it after a pick, on a click outside it, and on Esc.
const dropdowns = [...document.querySelectorAll("details.dropdown")];
document.addEventListener("click", e => { for (const menu of dropdowns) if (!menu.contains(e.target)) menu.open = false; });
for (const menu of dropdowns) {
  menu.querySelector(".menuList").addEventListener("click", e => { if (e.target.closest("button:not(:disabled), a")) menu.open = false; });
}
document.addEventListener("keydown", e => { if (e.key === "Escape") for (const menu of dropdowns) menu.open = false; });
