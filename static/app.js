const $ = selector => document.querySelector(selector);
const titles = ["Diagnostic LED pattern", "Underwater mapping", "Emergency return voltage", "Sustained wind limit", "Company leadership"];
const symbols = ["pulse", "waves", "bolt", "wind", "person"];
const examples = ["What does solid green mean?", "What voltage triggers critical auto-land?", "What smart batteries does the AeroVantage X9 utilize?"];
let questions = [], rows = [], busy = false, recent = [], provider = "";
const input = $("#question");

function el(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}
function page(number) {
  if (!number) return el("span", "—", "src");
  const a = el("a", "Page " + number, "source src");
  a.href = "/manual.pdf#page=" + number;
  a.target = "_blank";
  a.rel = "noopener";
  a.title = "Open manual on page " + number;
  a.append(icon("outside"));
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

function theme(dark) {
  document.documentElement.classList.toggle("dark", dark);
  $("#theme").replaceChildren(icon(dark ? "sun" : "moon"));
  $("#theme").title = "Switch to " + (dark ? "light" : "dark") + " mode";
  $("#theme").setAttribute("aria-label", $("#theme").title);
}
try { theme(localStorage.getItem("theme") === "dark"); } catch { theme(false); }
$("#theme").onclick = () => {
  const dark = !document.documentElement.classList.contains("dark");
  theme(dark);
  try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch { /* Private window */ }
};
$("#blueprint").onclick = () => {
  const active = $(".hero").classList.toggle("blueprint");
  $("#blueprint").setAttribute("aria-pressed", String(active));
  $("#blueprint span").textContent = active ? "Aircraft view" : "Blueprint";
};
if (/Mac|iPhone|iPad/.test(navigator.platform)) $("#mod").textContent = "⌘";

function report(note) {
  const results = $("#results");
  results.replaceChildren();
  questions.forEach((question, i) => {
    const r = rows[i];
    const row = el("div", "", "grid");
    const value = r ? r.answer : "—";
    const check = r ? el("span", r.passed ? "Pass" : "Review", r.passed ? "pass" : "fail") : el("span", "—");
    if (r?.passed) check.prepend(icon("ok"));
    row.append(el("span", "Q" + (i+1), "id"), el("div", question, "q"),
      el("div", value, value === "[not found]" ? "ans miss" : "ans"), page(r?.sources[0]), check);
    results.append(row);
  });
  const passed = rows.filter(r => r.passed).length;
  $("#score").textContent = passed + "/" + questions.length;
  $("#score").classList.toggle("partial", passed !== questions.length);
  $("#summary").textContent = (provider === "gemini_free" ? "Local selection · " : "") + note + " · " + passed + " of " + questions.length + " checks passed";
  $("#export").disabled = !rows.length || rows.length !== questions.length;
}
$("#export").onclick = () => {
  const reportRows = rows.map(({question,answer,sources,passed}) => ({question,answer,sources,passed}));
  const link = el("a", "");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(reportRows, null, 2)], {type:"application/json"}));
  link.download = "flightdeck-" + provider + "-results.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

function highlightQuestion(q) {
  document.querySelectorAll("#samples button").forEach((b,i) => b.classList.toggle("active", questions[i] === q));
}
function show(r) {
  const out = $("#output");
  const head = el("div", "", "row");
  head.append(el("span", r.evidence ? "Manual answer" : "No supporting passage", r.evidence ? "tag" : "tag absent"),
    el("small", r.seconds.toFixed(2) + " s"));
  out.replaceChildren(head, el("p", r.answer));
  if (provider === "gemini_free") {
    const note = r.keywords ? "Gemini keywords · " + (r.keywords.join(", ") || "No matching terms") : "Local lookup · No question sent to Google";
    out.append(el("div", note, "privacy-note"));
  }
  const links = el("div", "", "row");
  const copy = el("button", "Copy answer", "quiet");
  copy.prepend(icon("copy"));
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(r.answer + (r.sources.length ? " (Source: page " + r.sources[0] + ")" : ""));
      copy.replaceChildren(icon("ok"), "Copied");
    } catch { copy.textContent = "Select text to copy"; }
    setTimeout(() => copy.replaceChildren(icon("copy"), "Copy answer"), 2000);
  };
  links.append(r.evidence ? page(r.sources[0]) : el("span", "No page cited", "note"), copy);
  out.append(links);
  if (!r.evidence) return;
  const d = document.createElement("details");
  d.open = true;
  const e = r.evidence;
  const block = el("blockquote", "");
  const parts = e.text.split(e.span);
  block.append(parts[0], el("mark", e.span), parts[1] || "");
  d.append(el("summary", "Source passage · " + e.id), el("h4", e.heading), block,
    el("small", r.retrieved + " chunks retrieved · " + r.candidates + " candidate passage" + (r.candidates === 1 ? "" : "s")));
  out.append(d);
}

// Question history lives only in memory. Revisiting a result never calls the backend.
const dialog = $("dialog");
function renderHistory() {
  const list = $("#recent");
  list.replaceChildren();
  $("#clear").hidden = !recent.length;
  if (!recent.length) list.append(el("p", "No questions yet."));
  for (const result of recent) {
    const b = el("button", result.question);
    b.append(icon("arrow"));
    b.onclick = () => {
      input.value = result.question;
      resetConsent();
      highlightQuestion(result.question);
      $("#error").hidden = true;
      show(result);
      dialog.close();
      $("#output").scrollIntoView({block:"nearest"});
    };
    list.append(b);
  }
}
$("#history").onclick = () => { renderHistory(); dialog.showModal(); };
$("#dismiss").onclick = () => dialog.close();
$("#clear").onclick = () => { recent = []; renderHistory(); };

function lock(value) {
  busy = value;
  document.querySelectorAll("#ask,#run,#history,#samples button,[data-query]").forEach(b => b.disabled = value);
  input.readOnly = value;
  if (value) $("#error").hidden = true;
}
function error(err) {
  $("#error").textContent = err.message;
  $("#error").hidden = false;
  $("#error").scrollIntoView({block:"nearest"});
}
async function ask(question, publicKeywords = false) {
  const response = await fetch("/ask", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({question, public_keywords: publicKeywords})});
  const r = await response.json();
  if (!response.ok) throw Error(r.error || "Cannot reach the local service.");
  return r;
}
function resetConsent() {
  const consent = $("#public-keywords");
  consent.checked = false;
  consent.disabled = questions.includes(input.value.trim()) || !googleReady;
}
let googleReady = false;
input.oninput = () => {
  resetConsent();
  highlightQuestion(input.value.trim());
  $("#output").replaceChildren();
};
$("form").onsubmit = async event => {
  event.preventDefault();
  const q = input.value.trim();
  if (busy || !q) return;
  lock(true);
  highlightQuestion(q);
  const loading = el("div", "Searching the manual…", "idle");
  loading.prepend(el("span", "", "spin"));
  $("#output").replaceChildren(loading);
  try {
    const useGoogle = googleReady && $("#public-keywords").checked && !questions.includes(q);
    resetConsent();
    $("#public-keywords").disabled = true;
    const result = await ask(q, useGoogle);
    recent = [result, ...recent.filter(r => r.question !== q)].slice(0,15);
    show(result);
    if (!$("#lookup").hidden) $("#output").scrollIntoView({block:"nearest"});
  } catch (err) { $("#output").replaceChildren(); error(err); }
  finally { lock(false); resetConsent(); }
};
input.onkeydown = e => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); $("form").requestSubmit(); }
};
function preset(q) {
  input.value = q;
  resetConsent();
  $("form").requestSubmit();
  if (innerWidth <= 875) $("article").scrollIntoView({block:"start"});
}
$("#run").onclick = async () => {
  if (busy || !questions.length) return;
  lock(true);
  rows = [];
  try {
    for (const q of questions) {
      const note = "Running Q" + (rows.length + 1);
      $("#run span").textContent = note;
      report(note);
      rows.push(await ask(q));
    }
    report("Live run complete");
  } catch (err) { report("Run stopped"); error(err); }
  finally { $("#run span").textContent = "Run all five"; lock(false); }
};
async function init() {
  lock(true);
  const res = await fetch("/status");
  if (!res.ok) throw Error("Cannot read the local index.");
  const info = await res.json();
  questions = info.questions;
  rows = info.results;
  provider = info.provider || "ollama";
  document.body.classList.toggle("free-profile", provider === "gemini_free");
  googleReady = provider === "gemini_free" && info.keyConfigured;
  $("#google").hidden = provider !== "gemini_free";
  if (provider === "gemini_free" && !googleReady) {
    $("#privacy").textContent = "Set GOOGLE_API_KEY in .env to enable optional keywords. Local lookup is available.";
  }
  resetConsent();
  $("#status").textContent = googleReady ? "Gemini key configured" : provider === "gemini" ? "Gemini API" : "Local index";
  $(".online").classList.add("ready");
  $("#count").textContent = info.count + " chunks";
  $("#reader").textContent = ({"qwen2.5:3b":"Qwen 2.5 3B","gemini-3.1-flash-lite":"Gemini 3.1 Flash-Lite"})[info.model] || info.model;
  if (provider === "gemini_free") $("#reader").textContent = "Local retrieval";
  $("#stack").textContent = [info.embedding, "ChromaDB", provider === "gemini_free" ? "Optional keywords · " + info.model : info.model].join("  /  ");
  document.querySelectorAll("[data-query]").forEach((b, i) => b.onclick = () => preset(examples[i]));
  questions.forEach((q, i) => {
    const b = el("button", "");
    const badge = el("span", "", "symbol");
    badge.append(icon(symbols[i]));
    b.append(badge, titles[i], icon("outside"));
    b.title = q;
    b.onclick = () => preset(q);
    $("#samples").append(b);
  });
  report(rows.length ? "Saved run" : "Ready");
  lock(false);
}
init().catch(err => { $("#status").textContent = "Offline"; error(err); });
