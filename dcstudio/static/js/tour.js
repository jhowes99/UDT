// Guided tours on the real screens. A tour is started with ?tour=<id> (and optionally &step=<step id>) in the address.
// Each step dims the page, outlines one element, and explains it. The page stays usable underneath.
// The tours themselves are in js/lessons.js (TOURS).

const Tour = (() => {
  let tour = null;
  let index = 0;
  let spot = null;
  let card = null;

  function here(page) {
    const path = location.pathname === "/index.html" ? "/" : location.pathname;
    return path === page;
  }

  async function act(command) {
    for (const part of (command || "").split(";").filter(Boolean)) {
      const [verb, ...rest] = part.split(":");
      const arg = rest.join(":");
      const node = document.getElementById(arg);
      if (verb === "select" && typeof go === "function") await go(arg);
      else if (verb === "pane" && typeof showPane === "function") showPane(arg);
      else if (verb === "foot" && typeof showFoot === "function" && node && node.hidden) showFoot(arg);
      else if (verb === "open" && node) node.open = true;
      else if (verb === "close" && node) node.open = false;
      else if (verb === "cell" && typeof showCell === "function") { const [target, check] = arg.split("|"); await showCell(target, check); }
    }
  }

  async function waitFor(id, ms = 6000) {
    const until = Date.now() + ms;
    while (Date.now() < until) {
      const node = document.getElementById(id);
      if (node && !node.hidden && node.getBoundingClientRect().height > 0) return node;
      await new Promise(resolve => setTimeout(resolve, 150));
    }
    return document.getElementById(id);
  }

  function place() {
    if (!tour) return;
    const step = tour.steps[index];
    const node = document.getElementById(step.target);
    const box = node && node.getBoundingClientRect();
    const visible = box && box.width > 0 && box.height > 0;
    const pad = 6;
    if (visible) {
      const top = Math.max(4, box.top - pad), left = Math.max(4, box.left - pad);
      const height = Math.min(innerHeight - 8 - top, box.height + 2 * pad), width = Math.min(innerWidth - 8 - left, box.width + 2 * pad);
      Object.assign(spot.style, { top: top + "px", left: left + "px", width: width + "px", height: height + "px", opacity: 1 });
      // Below the element, else above it, else beside it, so the card never covers what it explains.
      const cw = card.offsetWidth, ch = card.offsetHeight;
      const clampX = x => Math.min(Math.max(8, x), innerWidth - cw - 8);
      let x, y;
      if (top + height + 10 + ch <= innerHeight - 8) { y = top + height + 10; x = clampX(left); }
      else if (top - ch - 10 >= 8) { y = top - ch - 10; x = clampX(left); }
      else {
        y = Math.min(Math.max(8, top + 12), innerHeight - ch - 8);
        if (left + width + 10 + cw <= innerWidth - 8) x = left + width + 10;
        else if (left - cw - 10 >= 8) x = left - cw - 10;
        else x = innerWidth - cw - 16;
      }
      Object.assign(card.style, { top: y + "px", left: x + "px" });
    } else {
      Object.assign(spot.style, { top: "50%", left: "50%", width: "0px", height: "0px" });
      Object.assign(card.style, { top: Math.max(8, (innerHeight - card.offsetHeight) / 2) + "px", left: Math.max(8, (innerWidth - card.offsetWidth) / 2) + "px" });
    }
  }

  async function show(i) {
    index = Math.max(0, Math.min(i, tour.steps.length - 1));
    const step = tour.steps[index];
    card.querySelector(".tourCount").textContent = "Step " + (index + 1) + " of " + tour.steps.length + " · " + tour.title;
    card.querySelector(".tourTitle").textContent = step.title;
    card.querySelector(".tourText").textContent = "Working…";
    await act(step.do);
    const node = await waitFor(step.target);
    if (!tour) return;
    if (node) {
      // Scroll only when it is off screen: scrolling a wide element into view can shift the whole page sideways.
      const box = node.getBoundingClientRect();
      if (box.top < 0 || box.top > innerHeight - 40) node.scrollIntoView({ block: box.height > innerHeight ? "start" : "center" });
    }
    card.querySelector(".tourText").textContent = step.text;
    card.querySelector(".tourBack").disabled = index === 0;
    const last = index === tour.steps.length - 1;
    card.querySelector(".tourNext").textContent = last ? "Finish" : "Next";
    card.querySelector(".tourLearn").hidden = !last;
    requestAnimationFrame(place);
  }

  function end() {
    tour = null;
    spot?.remove();
    card?.remove();
    spot = card = null;
    removeEventListener("resize", place);
    removeEventListener("scroll", place, true);
    const url = new URL(location.href);
    url.searchParams.delete("tour");
    url.searchParams.delete("step");
    history.replaceState(null, "", url);
  }

  function start(id, stepId) {
    const found = (typeof TOURS !== "undefined" ? TOURS : []).find(t => t.id === id);
    if (!found) return false;
    if (!here(found.page)) {
      location.href = found.page + "?tour=" + encodeURIComponent(id) + (stepId ? "&step=" + encodeURIComponent(stepId) : "");
      return true;
    }
    if (tour) end();
    for (const open of document.querySelectorAll("dialog[open]")) open.close();  // a modal would sit above the tour
    tour = found;
    spot = el("div", { className: "tourSpot" });
    card = el("div", { className: "tourCard", role: "dialog", "aria-live": "polite" },
      el("div", { className: "tourCount" }),
      el("div", { className: "tourTitle" }),
      el("div", { className: "tourText" }),
      el("div", { className: "tourButtons" },
        el("button", { className: "tourExit", text: "Exit tour", onclick: end }),
        el("span", { className: "tourGap" }),
        el("a", { className: "tourLearn", href: "/learn.html", text: "Back to Learn", hidden: true }),
        el("button", { className: "tourBack", text: "Back", onclick: () => show(index - 1) }),
        el("button", { className: "tourNext primary", text: "Next", onclick: () => (index === tour.steps.length - 1 ? end() : show(index + 1)) })));
    document.body.append(spot, card);
    addEventListener("resize", place);
    addEventListener("scroll", place, true);
    const at = Math.max(0, found.steps.findIndex(s => s.id === stepId));
    // Starting part way through: open the UDT the earlier steps would have opened.
    const earlier = found.steps.slice(0, at).flatMap(s => (s.do || "").split(";")).filter(part => part.startsWith("select:"));
    act(earlier.join(";")).then(() => show(at));
    return true;
  }

  document.addEventListener("keydown", e => {
    if (!tour) return;
    if (e.key === "Escape") end();
    else if (e.key === "ArrowRight" && !e.target.closest?.("input, textarea, select")) show(index + 1);
    else if (e.key === "ArrowLeft" && !e.target.closest?.("input, textarea, select")) show(index - 1);
  });

  // Start the tour named in the address once the page has drawn its data.
  addEventListener("load", () => {
    const params = new URLSearchParams(location.search);
    if (params.get("tour")) setTimeout(() => start(params.get("tour"), params.get("step")), 400);
  });

  return { start, end };
})();
