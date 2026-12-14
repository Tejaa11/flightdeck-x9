const $ = selector => document.querySelector(selector);
const titles = ["Diagnostic LED pattern", "Underwater mapping", "Emergency return voltage", "Sustained wind limit", "Company leadership"];
let questions = [], rows = [], busy = false;
function el(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function page(number) {
  if (!number) return el("span", "—", "src");
  const a = el("a", "p. " + number + " ↗", "source src");
  a.href = "/manual.pdf#page=" + number;
  a.target = "_blank";
  a.rel = "noopener";
  a.title = "Open manual on page " + number;
  return a;
}
function route() {
  const report = location.hash === "#report";
  document.body.classList.toggle("report", report);
  $("#lookup").hidden = report;
  $("#report").hidden = !report;
  document.querySelectorAll("nav a").forEach(a => {
    if (a.hash === (report ? "#report" : "#lookup")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);
route();
function report(note) {
  const results = $("#results");
  results.replaceChildren();
  questions.forEach((question, i) => {
    const r = rows[i];
    const row = el("div", "", "grid");
    const value = r ? r.answer : "—";
    row.append(el("small", "Q" + (i+1)), el("div", question, "q"),
      el("div", value, value === "[not found]" ? "ans miss" : "ans"),
      page(r?.sources[0]), r ? el("span", r.passed ? "✓ Pass" : "Review", r.passed ? "pass" : "fail") : el("span", "—"));
    results.append(row);
  });
  $("#summary").textContent = note + "  ·  " + rows.filter(r => r.passed).length + " of " + questions.length + " checks passed";
}
function show(r) {
  const out = $("#output");
  const head = el("div", "", "row");
  head.append(el("span", r.evidence ? "Manual answer" : "No supporting passage", "tag"),
    el("small", r.seconds.toFixed(2) + " s"));
  out.replaceChildren(head, el("p", r.answer));
  if (!r.evidence) return;
  out.append(page(r.sources[0]));
  const d = document.createElement("details");
  d.open = true;
  const e = r.evidence;
  const block = el("blockquote", "");
  const parts = e.text.split(e.span);
  block.append(parts[0], el("mark", e.span), parts[1]);
  d.append(el("summary", "View evidence · " + e.id), el("h4", e.heading), block,
    el("small", r.retrieved + " chunks retrieved  /  " + r.candidates + " candidate passages"));
  out.append(d);
}
function lock(value) {
  busy = value;
  document.querySelectorAll("button").forEach(b => b.disabled = value);
  $("#question").readOnly = value;
  if (value) $("#error").hidden = true;
}
function error(err) {
  $("#error").textContent = err.message;
  $("#error").hidden = false;
}
async function ask(question) {
  const response = await fetch("/ask", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({question})});
  const r = await response.json();
  if (!response.ok) throw Error(r.error || "Cannot reach the local service.");
  return r;
}
$("form").onsubmit = async event => {
  event.preventDefault();
  const q = $("#question").value.trim();
  if (busy || !q) return;
  lock(true);
  $("#output").replaceChildren(el("span", "Searching the manual…", "tag"));
  try { show(await ask(q)); }
  catch (err) { $("#output").replaceChildren(); error(err); }
  finally { lock(false); }
};
$("#question").onkeydown = e => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); $("form").requestSubmit(); }
};
$("#run").onclick = async () => {
  if (busy || !questions.length) return;
  lock(true);
  rows = [];
  try {
    for (const q of questions) {
      report("Running Q" + (rows.length + 1));
      rows.push(await ask(q));
    }
    report("Live run complete");
  } catch (err) { report("Run stopped"); error(err); }
  finally { lock(false); }
};
async function init() {
  lock(true);
  const res = await fetch("/status");
  if (!res.ok) throw Error("Cannot read the local index.");
  const info = await res.json();
  questions = info.questions;
  rows = info.results;
  $("#status").textContent = info.provider === "gemini" ? "Gemini API" : "Local index";
  $(".online").classList.add("ready");
  $("#count").textContent = info.count + " chunks";
  $("#stack").textContent = [info.embedding, "ChromaDB", info.model].join("   /   ");
  questions.forEach((q, i) => {
    const b = el("button", "");
    b.append(el("small", "0" + (i+1)), titles[i]);
    b.title = q;
    b.onclick = () => {
      $("#question").value = q;
      $("form").requestSubmit();
      if (innerWidth <= 900) $("article").scrollIntoView({block:"start"});
    };
    $("#samples").append(b);
  });
  report(rows.length ? "Saved run" : "Ready");
  lock(false);
}
init().catch(error);
