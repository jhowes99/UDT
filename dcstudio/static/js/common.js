// Helpers shared by the studio and the Graph page.
const $ = id => document.getElementById(id);

// Make an element. Keys starting with "on" add listeners, "text" sets the text,
// keys with a dash and "list" become attributes, and every other key is set as a property.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null) continue;
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "text") node.textContent = v;
    else if (k.includes("-") || k === "list") node.setAttribute(k, v);
    else node[k] = v;
  }
  for (const child of children) if (child !== null && child !== undefined && child !== false) node.append(child);
  return node;
}

function log(message, error = false) {
  const line = new Date().toLocaleTimeString() + "  " + message;
  $("log").prepend(el("div", { className: error ? "error" : "", textContent: line }));
  const last = $("lastLog");  // the studio's folded log strip shows the newest line
  if (last) { last.textContent = line; last.title = line; last.classList.toggle("error", error); }
}

async function call(method, url, body) {
  const response = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}
