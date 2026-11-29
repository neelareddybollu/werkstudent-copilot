"use strict";
/* Werkstudent Copilot web interface. Talks to the local API on the same address. */

const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const STATUSES = ["to review", "preparing", "applied", "interview", "offer", "rejected", "withdrawn"];
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("on"), 3500); }

async function api(method, path, body, isForm) {
  const opt = { method, headers: {} };
  if (body !== undefined) { if (isForm) opt.body = body; else { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; } }
  const r = await fetch(path, opt);
  if (r.status === 204) return null;
  const data = await r.json().catch(() => null);
  if (!r.ok) { const e = new Error((data && (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail))) || r.statusText); e.status = r.status; throw e; }
  return data;
}
const guard = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };
const busy = async (btn, label, fn) => { const old = btn.textContent; btn.disabled = true; btn.textContent = label; try { return await fn(); } catch (e) { toast(e.message); } finally { btn.disabled = false; btn.textContent = old; } };

let PROFILE = null;

/* ───────── routing ───────── */
const VIEWS = ["inbox", "companies", "documents", "tracker", "profile", "settings"];
function show(v) {
  ["welcome", ...VIEWS].forEach(x => $("#view-" + x).classList.toggle("on", x === v));
  document.querySelectorAll("nav.steps a").forEach(a => a.dataset.view === v ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  ({ inbox: renderInbox, companies: renderCompanies, documents: renderDocuments, tracker: renderTracker, profile: renderProfile, settings: renderSettings }[v] || (() => {}))();
}
function route() {
  if (!PROFILE) { show("welcome"); return; }
  show(VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "inbox");
}
addEventListener("hashchange", route);

/* ───────── profile: form <-> API model ───────── */
const linkOf = url => url ? { label: url.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""), url } : null;
const lines = s => String(s || "").split("\n").map(x => x.trim()).filter(Boolean);
const csvList = s => String(s || "").split(",").map(x => x.trim()).filter(Boolean);
function toForm(p) {
  return {
    name: p.name, email: p.email, phone: p.phone, location: p.location, linkedin: p.linkedin?.url || "", github: p.github?.url || "",
    german: p.german_level || "", extra: (p.header_extra || []).map(h => h.text).join("; "),
    roles: p.preferences.role_types, exclude: p.preferences.exclude_keywords.join(", "), include: p.preferences.include_keywords.join(", "),
    education: p.education.map(e => ({ ...e })), skills: p.skills.map(s => ({ ...s })),
    experience: p.experience.map(x => ({ role: x.role, employer: x.employer, tech: x.tech, date: x.date, bullets: x.bullets.join("\n"), result: x.result_pre, links: x.links.map(l => `${l.label} | ${l.url}`).join("\n") })),
    projects: p.projects.map(x => ({ title: x.title, tools: x.tools, date: x.date, bullets: x.bullets.join("\n") })),
    certifications: p.certifications.map(c => ({ ...c })), layout: p.layout
  };
}
function fromForm(f) {
  return {
    name: f.name.trim(), email: f.email.trim(), phone: f.phone.trim(), location: f.location.trim(),
    linkedin: linkOf(f.linkedin.trim()), github: linkOf(f.github.trim()),
    header_extra: f.extra.split(";").map(x => x.trim()).filter(Boolean).map(text => ({ icon: "", text })),
    german_level: f.german || null,
    education: f.education.filter(e => e.title.trim()), skills: f.skills.filter(s => s.label.trim() || s.items.trim()),
    experience: f.experience.filter(x => x.role.trim() || x.employer.trim()).map(x => ({ role: x.role, employer: x.employer, tech: x.tech, date: x.date, bullets: lines(x.bullets), result_pre: x.result,
      links: lines(x.links).map(l => { const [a, b] = l.split("|").map(s => s.trim()); return b ? { label: a, url: b } : { label: a.replace(/^https?:\/\//, ""), url: a }; }) })),
    projects: f.projects.filter(x => x.title.trim()).map(x => ({ title: x.title, tools: x.tools, date: x.date, bullets: lines(x.bullets) })),
    certifications: f.certifications.filter(c => c.title.trim()),
    preferences: { role_types: f.roles, exclude_keywords: csvList(f.exclude).map(x => x.toLowerCase()), include_keywords: csvList(f.include).map(x => x.toLowerCase()) },
    layout: f.layout || { line_spacing_scale: 1 }
  };
}
const BLANK = { name: "", email: "", phone: "", location: "", linkedin: null, github: null, header_extra: [], german_level: null, education: [], skills: [], experience: [], projects: [], certifications: [],
  preferences: { role_types: ["werkstudent", "internship"], include_keywords: [], exclude_keywords: [] }, layout: { line_spacing_scale: 1 } };
const EXAMPLE = { ...BLANK, name: "Alex Example", email: "alex.example@example.com", phone: "+49 151 00000000", location: "10115 Berlin (Germany)", german_level: "B1",
  linkedin: linkOf("https://linkedin.com/in/alex-example"), github: linkOf("https://github.com/alex-example"),
  education: [{ title: "M.Sc. Communications Engineering", institution: "Example University, Germany", date: "2025 – Present", subtitle: "Specialisation: Wireless Networks", coursework: "Relevant Coursework: Mobile Communication, Networking" }],
  skills: [{ label: "Networks", items: "TCP/IP, 5G NR, LTE, Wireshark" }, { label: "Programming", items: "Python, C++, Linux, Git, Docker" }, { label: "Languages", items: "English (C1), German (B1)" }],
  experience: [{ role: "Working Student", employer: "Example Telecom GmbH, Berlin", tech: "", date: "Oct 2025 – Present", bullets: ["**Automated lab test reports** in Python for the test team."], result_pre: "", links: [] }],
  projects: [{ title: "LTE Throughput Simulator", tools: "Python / NumPy", date: "03/2025 – 06/2025", bullets: ["Simulated downlink throughput under different schedulers."] }],
  certifications: [{ title: "Example Networking Certificate, Example Academy, 2025.", desc: "Routing, switching and IP addressing." }] };

let FORM = null;
const LISTS = {
  education: { label: "Education", one: "education entry", fields: [["title", "Degree"], ["institution", "University"], ["date", "Dates"], ["subtitle", "Specialisation line"], ["coursework", "Coursework line"]], blank: { title: "", institution: "", date: "", subtitle: "", coursework: "" } },
  skills: { label: "Skills", one: "skill row", fields: [["label", "Row label"], ["items", "Items, comma separated", "area"]], blank: { label: "", items: "" } },
  experience: { label: "Work experience", one: "job", fields: [["role", "Role"], ["employer", "Employer"], ["tech", "Tech (optional)"], ["date", "Dates"], ["bullets", "Bullets, one per line", "area"], ["result", "Line before links, e.g. Accepted by the maintainer:"], ["links", "Links: label | URL, one per line", "area"]], blank: { role: "", employer: "", tech: "", date: "", bullets: "", result: "", links: "" } },
  projects: { label: "Projects", one: "project", fields: [["title", "Title"], ["tools", "Tools line"], ["date", "Dates"], ["bullets", "Bullets, one per line", "area"]], blank: { title: "", tools: "", date: "", bullets: "" } },
  certifications: { label: "Certifications", one: "certification", fields: [["title", "Title, issuer, date"], ["desc", "One-line description"]], blank: { title: "", desc: "" } }
};
const BASICS = { "p-name": "name", "p-email": "email", "p-phone": "phone", "p-location": "location", "p-linkedin": "linkedin", "p-github": "github", "p-german": "german", "p-extra": "extra", "p-exclude": "exclude", "p-include": "include" };
let dirty = false;
function renderProfile() {
  FORM = toForm(PROFILE); dirty = false;
  for (const [id, k] of Object.entries(BASICS)) { const el = $("#" + id); el.value = FORM[k] || ""; el.oninput = el.onchange = () => { FORM[k] = el.value; dirty = true; }; }
  document.querySelectorAll("#p-roles input").forEach(cb => { cb.checked = FORM.roles.includes(cb.value); cb.onchange = () => { FORM.roles = [...document.querySelectorAll("#p-roles input:checked")].map(x => x.value); dirty = true; }; });
  renderLists();
}
function renderLists(openKey) {
  const host = $("#listEditors"); host.innerHTML = "";
  for (const [key, def] of Object.entries(LISTS)) {
    const d = document.createElement("details"); d.className = "sec"; d.open = key === openKey || (!openKey && (key === "experience" || key === "skills"));
    d.innerHTML = `<summary>${def.label} <span class="note">(${FORM[key].length})</span></summary>`;
    const box = document.createElement("div"); box.style.cssText = "display:grid;gap:10px";
    FORM[key].forEach((item, idx) => {
      const e = document.createElement("div"); e.className = "entry";
      e.innerHTML = `<div class="entry-head"><b></b><span class="row"><button type="button" class="btn small" data-up>Up</button><button type="button" class="btn small danger" data-del>Remove</button></span></div>`;
      const head = e.querySelector("b"); head.textContent = item[def.fields[0][0]] || "New " + def.one;
      const f = document.createElement("div"); f.className = "fields";
      def.fields.forEach(([fk, fl, kind]) => {
        const id = `l-${key}-${idx}-${fk}`, lab = document.createElement("label"); lab.className = "f"; lab.htmlFor = id; lab.textContent = fl;
        const inp = document.createElement(kind === "area" ? "textarea" : "input"); if (kind !== "area") inp.type = "text"; else lab.style.gridColumn = "1 / -1";
        inp.id = id; inp.value = item[fk] || "";
        inp.oninput = () => { item[fk] = inp.value; dirty = true; if (fk === def.fields[0][0]) head.textContent = inp.value || "New " + def.one; };
        lab.appendChild(inp); f.appendChild(lab);
      });
      e.appendChild(f);
      e.querySelector("[data-del]").onclick = () => { FORM[key].splice(idx, 1); dirty = true; renderLists(key); };
      e.querySelector("[data-up]").onclick = () => { if (idx) { const a = FORM[key]; [a[idx - 1], a[idx]] = [a[idx], a[idx - 1]]; dirty = true; renderLists(key); } };
      box.appendChild(e);
    });
    const add = document.createElement("button"); add.type = "button"; add.className = "btn small"; add.textContent = "Add " + def.one;
    add.onclick = () => { FORM[key].push({ ...def.blank }); dirty = true; renderLists(key); };
    box.appendChild(add); d.appendChild(box); host.appendChild(d);
  }
}
$("#saveProfile").onclick = () => busy($("#saveProfile"), "Saving…", async () => {
  const p = fromForm(FORM);
  if (!p.name || !p.email) { toast("Name and email are needed."); return; }
  PROFILE = await api("PUT", "/profile", p); dirty = false; toast("Profile saved. Jobs are re-checked against it the next time you open them.");
});
addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

/* ───────── welcome ───────── */
$("#startBlank").onclick = guard(async () => { PROFILE = await api("PUT", "/profile", { ...BLANK, name: "Your Name", email: "you@example.com" }); location.hash = "profile"; route(); });
$("#startExample").onclick = guard(async () => { PROFILE = await api("PUT", "/profile", EXAMPLE); location.hash = "inbox"; route(); toast("Example profile loaded. Replace it with yours in Profile."); });
async function restore(file) {
  const fd = new FormData(); fd.append("file", file);
  const r = await api("POST", "/import/backup", fd, true);
  PROFILE = await api("GET", "/profile").catch(() => null);
  toast(`Restored ${r.restored.jobs} jobs and ${r.restored.applications} applications.`); route();
}
$("#restoreFirst").onchange = guard(async e => { if (e.target.files[0]) await restore(e.target.files[0]); e.target.value = ""; });
$("#restoreFile").onchange = guard(async e => { if (e.target.files[0]) await restore(e.target.files[0]); e.target.value = ""; });

/* ───────── inbox ───────── */
let selectedJobId = null;
function fitColor(f) { return f >= 70 ? "var(--good)" : f >= 45 ? "var(--warn)" : "var(--bad)"; }
async function renderInbox() {
  const [items, fups] = await Promise.all([api("GET", "/inbox"), api("GET", "/followups")]).catch(e => { toast(e.message); return [[], []]; });
  $("#followups").innerHTML = fups.length ? `<div class="banner" style="margin-bottom:16px"><b>Follow up:</b> ${fups.map(f => `${esc(f.job?.company_name || "")} (${esc(f.job?.title || "")}): ${esc(f.reason)}`).join(" · ")}. <a href="#tracker">Open tracker</a></div>` : "";
  const list = $("#inboxList");
  if (!items.length) { list.innerHTML = `<div class="empty">No new jobs. Add companies and scan, or add a job by hand.</div>`; renderJobPanel(null); return; }
  list.innerHTML = "";
  items.forEach(({ job, fit }) => {
    const b = document.createElement("button"); b.type = "button"; b.className = "item"; b.setAttribute("aria-current", String(job.id === selectedJobId));
    b.innerHTML = `<span class="fit" style="color:${fitColor(fit || 0)}">${fit == null ? "–" : Math.round(fit) + "%"}</span><span style="min-width:0"><span class="t" style="display:block"></span><span class="s" style="display:block"></span></span><span class="pill"></span>`;
    b.querySelector(".t").textContent = job.title; b.querySelector(".s").textContent = [job.company_name, job.location].filter(Boolean).join(" · ") || job.source;
    b.querySelector(".pill").textContent = job.german_required ? "German " + job.german_required : "no German needed";
    b.onclick = () => { selectedJobId = job.id; list.querySelectorAll(".item").forEach(x => x.setAttribute("aria-current", "false")); b.setAttribute("aria-current", "true"); renderJobPanel(job.id); };
    list.appendChild(b);
  });
  if (!items.some(i => i.job.id === selectedJobId)) selectedJobId = items[0].job.id;
  list.querySelectorAll(".item")[items.findIndex(i => i.job.id === selectedJobId)]?.setAttribute("aria-current", "true");
  renderJobPanel(selectedJobId);
}
async function renderJobPanel(id) {
  const p = $("#jobPanel");
  if (!id) { p.innerHTML = `<h3>Job</h3><p class="note">Pick a job on the left.</p>`; return; }
  const { job, match } = await api("GET", "/jobs/" + id);
  const g = job.german_required, lvl = PROFILE.german_level;
  const gOk = !g || (lvl && "A1A2B1B2C1C2".indexOf(lvl) >= "A1A2B1B2C1C2".indexOf(g));
  p.innerHTML = `
    <div class="row" style="justify-content:space-between"><h3></h3><span class="pill">${esc(job.role_type)}</span></div>
    <p class="note" style="margin:0" id="jp-sub"></p>
    <div class="score"><span class="big" style="color:${fitColor(match?.score || 0)}">${match ? Math.round(match.score) + "%" : "–"}</span><span class="note">keyword fit with your profile</span></div>
    <div class="check ${job.passes_filters ? "good" : "bad"}"><span class="ic">${job.passes_filters ? "✓" : "✕"}</span><div><b>${job.passes_filters ? "Worth applying" : "Probably skip"}</b><small>${esc(job.filter_reason || "Passes your filters and your German level.")}</small></div></div>
    <div class="check ${gOk ? "good" : "bad"}"><span class="ic">${gOk ? "✓" : "✕"}</span><div><b>${g ? `Needs German ${esc(g)}; you have ${esc(lvl || "not set")}` : job.german_evidence ? "German is only a plus" : "No German requirement found"}</b>${job.german_evidence ? `<small>From the ad: "${esc(job.german_evidence)}"</small>` : ""}</div></div>
    <div><h3 style="margin-bottom:6px">You cover</h3><div class="chips">${(match?.matched || []).slice(0, 20).map(k => `<span class="chip hit">${esc(k)}</span>`).join("") || '<span class="note">nothing yet</span>'}</div></div>
    <div><h3 style="margin-bottom:6px">Missing from your profile</h3><div class="chips">${(match?.missing || []).slice(0, 15).map(k => `<span class="chip miss">${esc(k)}</span>`).join("") || '<span class="note">nothing important</span>'}</div>
      <p class="note" style="margin:8px 0 0">Add a missing keyword to your profile only if you really have that skill.</p></div>
    ${job.ad_text ? `<details><summary class="note" style="cursor:pointer">Ad text</summary><pre class="ad"></pre></details>` : `<p class="note health-warn" style="margin:0">The ad text couldn't be read, so the score is based on the title only. Open the ad and paste its text with "Add a job by hand".</p>`}
    <div class="row">
      <button class="btn primary" type="button" id="jp-docs">Prepare documents</button>
      <button class="btn" type="button" id="jp-track">Move to tracker</button>
      <button class="btn" type="button" id="jp-dismiss">Not for me</button>
      ${job.url ? `<a class="btn" style="text-decoration:none" target="_blank" rel="noopener" id="jp-open">Open the ad</a>` : ""}
    </div>`;
  p.querySelector("h3").textContent = job.title;
  $("#jp-sub").textContent = [job.company_name, job.location].filter(Boolean).join(" · ");
  if (job.ad_text) p.querySelector("pre.ad").textContent = job.ad_text;
  if (job.url) $("#jp-open").href = job.url;
  $("#jp-docs").onclick = guard(async () => { await api("POST", `/jobs/${id}/track`); DOC_JOB = id; location.hash = "documents"; });
  $("#jp-track").onclick = guard(async () => { await api("POST", `/jobs/${id}/track`); toast("Moved to your tracker."); renderInbox(); });
  $("#jp-dismiss").onclick = guard(async () => { await api("POST", `/jobs/${id}/dismiss`); renderInbox(); });
}
$("#scanAll").onclick = () => busy($("#scanAll"), "Scanning…", async () => {
  const res = await api("POST", "/scan");
  if (!res.length) { toast("Add companies with a careers page URL first."); location.hash = "companies"; return; }
  const n = res.reduce((a, r) => a + r.new.filter(x => x.passes).length, 0), errs = res.filter(r => r.error || r.hint).length;
  toast(`${n} new job${n === 1 ? "" : "s"} for you${errs ? `; ${errs} page${errs === 1 ? "" : "s"} couldn't be read (see Companies)` : ""}.`);
  renderInbox();
});
const dlg = $("#addJobDialog");
$("#addJobBtn").onclick = () => { $("#addJobForm").reset(); dlg.showModal(); };
$("#a-cancel").onclick = () => dlg.close();
$("#addJobForm").addEventListener("submit", e => {
  e.preventDefault();
  const btn = e.submitter || $("#addJobForm button[type=submit]");
  busy(btn, "Checking…", async () => {
    const body = { title: $("#a-title").value.trim(), company_name: $("#a-company").value.trim(), location: $("#a-location").value.trim(), url: $("#a-url").value.trim() };
    const ad = $("#a-ad").value.trim();
    if (!ad && !body.url) { toast("Paste the ad text or give a link."); return; }
    const r = ad ? await api("POST", "/jobs", { ...body, ad_text: ad }) : await api("POST", "/jobs/from-url", body);
    dlg.close(); selectedJobId = r.job.id; location.hash = "inbox"; renderInbox();
    if (!r.job.passes_filters) toast("Added, but it doesn't pass your filters: " + r.job.filter_reason);
  });
});

/* ───────── companies ───────── */
const ago = iso => { if (!iso) return "never"; const d = (Date.now() - new Date(iso)) / 36e5; return d < 1 ? "just now" : d < 24 ? Math.round(d) + " h ago" : Math.round(d / 24) + " days ago"; };
async function renderCompanies() {
  const cs = await api("GET", "/companies"), tb = $("#companyTable tbody");
  tb.innerHTML = cs.length ? "" : `<tr><td colspan="6" class="note">No companies yet. Add the ones you want to work for.</td></tr>`;
  cs.forEach(c => {
    const tr = document.createElement("tr");
    const status = c.last_error ? `<span class="health-bad">Couldn't read: ${esc(c.last_error.slice(0, 80))}</span>` : c.zero_runs >= 2 ? `<span class="health-warn">No jobs found ${c.zero_runs} times: check the URL</span>` : c.last_scanned ? "OK" : "";
    tr.innerHTML = `<td><b></b><div class="note"><a target="_blank" rel="noopener"></a></div></td><td>${ago(c.last_scanned)}</td><td class="num">${c.last_scanned ? c.last_found : ""}</td><td class="num">${c.last_scanned ? c.last_new : ""}</td><td>${status}</td>
      <td class="row" style="flex-wrap:nowrap"><button class="btn small" type="button" data-scan ${c.careers_url ? "" : "disabled"}>Scan</button><button class="btn small danger" type="button" data-del>Remove</button></td>`;
    tr.querySelector("b").textContent = c.name; const a = tr.querySelector("a"); a.textContent = c.careers_url || "no careers URL"; if (c.careers_url) a.href = c.careers_url;
    tr.querySelector("[data-scan]").onclick = e => busy(e.target, "…", async () => { const r = await api("POST", `/companies/${c.id}/scan`); toast(r.error ? "Couldn't read the page." : r.hint || `${r.new.filter(x => x.passes).length} new jobs for you.`); renderCompanies(); });
    tr.querySelector("[data-del]").onclick = guard(async () => { await api("DELETE", `/companies/${c.id}`); renderCompanies(); });
    tb.appendChild(tr);
  });
}
$("#companyForm").addEventListener("submit", e => { e.preventDefault(); guard(async () => {
  await api("POST", "/companies", { name: $("#c-name").value.trim(), careers_url: $("#c-url").value.trim() }); e.target.reset(); renderCompanies();
})(); });

/* ───────── documents ───────── */
let DOC_JOB = null;
async function renderDocuments() {
  const apps = await api("GET", "/applications"), sel = $("#d-job");
  const jobs = apps.map(a => a.job).filter(Boolean);
  sel.innerHTML = jobs.length ? jobs.map(j => `<option value="${j.id}">${esc(j.company_name || "Company")}: ${esc(j.title)}</option>`).join("") : `<option value="">Move a job to your tracker first</option>`;
  if (DOC_JOB && jobs.some(j => j.id === DOC_JOB)) sel.value = String(DOC_JOB);
  $("#d-scale").value = String(PROFILE.layout?.line_spacing_scale || 1);
  loadLetter();
}
async function loadLetter() {
  const id = $("#d-job").value; $("#draftHow").textContent = "";
  if (!id) { $("#d-cl").value = ""; return; }
  DOC_JOB = Number(id);
  const { job } = await api("GET", "/jobs/" + id); $("#d-cl").value = job.cover_letter_text || "";
}
$("#d-job").onchange = guard(loadLetter);
let clTimer;
$("#d-cl").oninput = () => { clearTimeout(clTimer); clTimer = setTimeout(guard(async () => { if (DOC_JOB) await api("PATCH", "/jobs/" + DOC_JOB, { cover_letter_text: $("#d-cl").value }); }), 600); };
$("#d-scale").onchange = guard(async () => { PROFILE = await api("PUT", "/profile", { ...PROFILE, layout: { line_spacing_scale: parseFloat($("#d-scale").value) } }); });
$("#draftBtn").onclick = () => busy($("#draftBtn"), "Writing…", async () => {
  if (!DOC_JOB) return toast("Choose a job first.");
  if ($("#d-cl").value.trim() && !$("#draftBtn").dataset.confirm) { $("#draftBtn").dataset.confirm = "1"; toast("This replaces your current text. Press again to continue."); setTimeout(() => delete $("#draftBtn").dataset.confirm, 4000); return; }
  delete $("#draftBtn").dataset.confirm;
  const r = await api("POST", `/jobs/${DOC_JOB}/cover-letter/draft`); $("#d-cl").value = r.text;
  $("#draftHow").textContent = r.how === "ai" ? "Drafted with AI from your profile. Check every sentence." : "Drafted offline from your profile. Add a key in Settings for better drafts.";
});
$("#makeDocs").onclick = () => busy($("#makeDocs"), "Creating…", async () => {
  if (!DOC_JOB) return toast("Choose a job first.");
  await api("PATCH", "/jobs/" + DOC_JOB, { cover_letter_text: $("#d-cl").value });
  const r = await api("POST", `/jobs/${DOC_JOB}/documents`, { tailor: $("#d-tailor").checked, cover_letter_paragraphs: [] });
  const file = (label, name) => name ? `<a class="btn" href="/jobs/${DOC_JOB}/files/${encodeURIComponent(name)}" download>${label}</a>` : "";
  const block = (title, d) => d ? `<div class="entry"><b>${title}</b><div class="files">${file("Word (.docx)", d.docx)}${file("PDF", d.pdf)}</div>
      ${d.pages ? `<span class="note">${d.pages} page${d.pages > 1 ? "s" : ""}</span>` : ""}
      ${d.problems.length ? `<div class="check bad"><span class="ic">✕</span><div>${d.problems.map(esc).join("<br>")}</div></div>` : `<div class="check good"><span class="ic">✓</span><div><b>Clean</b><small>One page, no em dashes or arrows, you are the file's author.</small></div></div>`}
      ${(d.notes || []).length ? `<span class="note">PDF skipped: install LibreOffice to get PDFs.</span>` : ""}</div>` : "";
  $("#docResult").innerHTML = `<h3>Files</h3>${block("CV", r.cv)}${block("Cover letter", r.cover_letter) || '<p class="note">No cover letter: write or draft one on the left.</p>'}
    <p class="note" style="margin:0">Saved in <code>data/applications/${DOC_JOB}/</code>. Submit them yourself on the company's form, then set the status to "applied" in Tracker.</p>`;
  const apps = await api("GET", "/applications"), a = apps.find(x => x.application.job_id === DOC_JOB)?.application;
  if (a && a.status === "to review") await api("PATCH", "/applications/" + a.id, { status: "preparing" });
});

/* ───────── tracker ───────── */
async function renderTracker() {
  const [apps, st] = await Promise.all([api("GET", "/applications"), api("GET", "/stats")]);
  $("#stats").innerHTML = [["Applications", st.total], ["Sent", st.sent], ["Reply rate", st.reply_rate == null ? "–" : st.reply_rate + "%"], ["Interview rate", st.interview_rate == null ? "–" : st.interview_rate + "%"]]
    .map(([l, v]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
  const tb = $("#appTable tbody");
  tb.innerHTML = apps.length ? "" : `<tr><td colspan="7" class="note">Nothing tracked yet. Move a job here from the inbox, or import your old tracker.</td></tr>`;
  for (const { application: a, job } of apps) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td></td><td></td><td class="num"></td><td><select aria-label="Status">${STATUSES.map(s => `<option${s === a.status ? " selected" : ""}>${s}</option>`).join("")}</select></td>
      <td><input type="date" aria-label="Applied on"></td><td><input type="date" aria-label="Follow up on"></td><td><input type="text" aria-label="Notes"></td>`;
    const [c1, c2, c3] = tr.querySelectorAll("td");
    c1.textContent = job?.company_name || "";
    if (job?.url) { const l = document.createElement("a"); l.href = job.url; l.target = "_blank"; l.rel = "noopener"; l.textContent = job.title; c2.appendChild(l); } else c2.textContent = job?.title || "";
    c3.textContent = "";
    const [sel, ap, fu, no] = tr.querySelectorAll("select, input");
    ap.value = a.applied_on || ""; fu.value = a.follow_up_on || ""; no.value = a.notes || "";
    const patch = guard(async body => { const r = await api("PATCH", "/applications/" + a.id, body); ap.value = r.applied_on || ""; });
    sel.onchange = () => patch({ status: sel.value }).then(renderStatsOnly);
    ap.onchange = () => patch({ applied_on: ap.value || null }); fu.onchange = () => patch({ follow_up_on: fu.value || null });
    let t; no.oninput = () => { clearTimeout(t); t = setTimeout(() => patch({ notes: no.value }), 600); };
    tb.appendChild(tr);
    if (job) api("GET", "/jobs/" + job.id).then(d => { c3.textContent = d.match ? Math.round(d.match.score) + "%" : ""; }).catch(() => {});
  }
}
async function renderStatsOnly() { const st = await api("GET", "/stats"); $("#stats").innerHTML = [["Applications", st.total], ["Sent", st.sent], ["Reply rate", st.reply_rate == null ? "–" : st.reply_rate + "%"], ["Interview rate", st.interview_rate == null ? "–" : st.interview_rate + "%"]].map(([l, v]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join(""); }
$("#importTracker").onchange = guard(async e => {
  const f = e.target.files[0]; if (!f) return; const fd = new FormData(); fd.append("file", f);
  const r = await api("POST", "/import/tracker", fd, true); toast(`Imported ${r.imported} applications.`); e.target.value = ""; renderTracker();
});

/* ───────── settings ───────── */
async function renderSettings() {
  const s = await api("GET", "/settings");
  $("#s-key").value = ""; $("#s-keyhint").textContent = s.ai_enabled ? `A key is saved (${s.api_key_hint}). Leave the field empty to keep it.` : "No key saved: drafts are written offline.";
  $("#s-model").value = s.ai_model; $("#s-scan").checked = s.scan_on_start;
}
$("#settingsForm").addEventListener("submit", e => { e.preventDefault(); guard(async () => {
  await api("PUT", "/settings", { anthropic_api_key: $("#s-key").value.trim(), ai_model: $("#s-model").value.trim(), scan_on_start: $("#s-scan").checked });
  toast("Settings saved."); renderSettings();
})(); });
$("#s-removekey").onclick = guard(async () => { await api("PUT", "/settings?keep_key=false", { anthropic_api_key: "", ai_model: $("#s-model").value.trim(), scan_on_start: $("#s-scan").checked }); toast("Key removed."); renderSettings(); });

/* ───────── start ───────── */
(async () => {
  try { PROFILE = await api("GET", "/profile"); } catch (e) { PROFILE = null; }
  route();
  if (PROFILE) {
    try {
      const s = await api("GET", "/settings");
      const last = sessionStorage.getItem("wsc-scanned");
      if (s.scan_on_start && !last) { sessionStorage.setItem("wsc-scanned", "1"); const r = await api("POST", "/scan"); const n = r.reduce((a, x) => a + x.new.filter(j => j.passes).length, 0); if (r.length) { toast(`Scanned ${r.length} companies: ${n} new job${n === 1 ? "" : "s"} for you.`); if (location.hash === "" || location.hash === "#inbox") renderInbox(); } }
    } catch (e) {}
  }
})();
