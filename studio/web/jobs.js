// Render jobs (audition, build + preview, approve) and the Listen panel.
import { $, h, api, toast, dialog } from "./dom.js";
import { SLUG_RE } from "./model.js";
import { S } from "./state.js";
import { field } from "./widgets.js";

let onFinished = () => {};
export const onJobFinished = (fn) => (onFinished = fn);

export function drawRenderButtons() {
  const box = $("#auditionBtns"); if (!box) return;
  const b = (label, kind, index, title) => h("button", { class: "small", type: "button", "data-needs-valid": true, title, onclick: () => startJob(kind, index) }, label);
  box.replaceChildren(
    ...[0, 1, 2, 3].map((i) => b(`Chord ${i + 1}`, "pad", i, `Render pad${i + 1} through Surge (45 s loop, raw)`)),
    ...[0, 1].map((i) => b(`Air ${i + 1}`, "air", i, `Render air${i + 1} (30 s loop, raw)`)),
    ...(S.prog.arp ? [0, 1, 2, 3].map((i) => b(`Arp ${i + 1}`, "arp", i, `Render arp${i + 1}`)) : []));
  validateButtons();
}

// render and approve need a valid program and no running job
export function validateButtons() {
  document.querySelectorAll("[data-needs-valid]").forEach((b) => (b.disabled = !!S.errors.length || !!S.job));
}

export async function startJob(kind, index = 0) {
  if (kind === "full" && S.library.builtin.some((p) => p.slug === S.prog.slug) && !S.warnedBuiltin[S.prog.slug]) {
    const msg = h("p", {}, `This rebuilds deepwave.${S.prog.slug}, the pack of the built-in theme, from this program. Duplicate first to keep both.`);
    if ((await dialog("Rebuild a built-in pack?", msg, "Build anyway")) === null) return;
    S.warnedBuiltin[S.prog.slug] = true;
  }
  await submit({ program: S.prog, kind, index, minutes: Number($("#renderMinutes").value) });
}

async function submit(body) {
  try { follow(await api("POST", "/api/jobs", body)); } catch (e) { toast(e.message, "bad"); }
}

function follow(job) { S.job = job; validateButtons(); showJob(job); pollJob(); }

export function cancelJob() {
  if (S.job) api("DELETE", `/api/jobs/${S.job.id}`).catch((e) => toast(`Cancel failed: ${e.message}`, "bad"));
}

function showJob(job) {
  $("#job").hidden = false;
  const what = { full: "Build + preview", approve: "Approve" }[job.kind] || `${job.kind}${job.index + 1}`;
  $("#jobStage").textContent = `${what} · ${job.slug}: ${job.stage}`;
  $("#jobElapsed").textContent = `${Math.round(job.elapsed)} s`;
  $("#jobSpin").hidden = job.status !== "running";
  $("#btnCancel").hidden = job.status !== "running";
  const log = $("#jobLog"), atBottom = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
  log.textContent = job.log.join("\n");
  if (atBottom) log.scrollTop = log.scrollHeight;
  $("#job").className = `job ${job.status}`;
}

let pollTimer = null;
function pollJob() {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(async () => {
    let job;
    try { job = await api("GET", `/api/jobs/${S.job.id}`); }
    catch (e) {
      if (e.status === 404) {        // the server restarted and forgot the job: stop polling
        S.job = null; validateButtons();
        $("#jobSpin").hidden = true; $("#btnCancel").hidden = true;
        $("#jobStage").textContent += " (lost: the server no longer knows this job)";
        return;
      }
      return pollJob();              // server busy or briefly down: keep trying
    }
    showJob(job);
    if (job.status === "running") return pollJob();
    S.job = null; validateButtons();
    const done = job.kind === "approve" ? ["Approved for release", "Not approved: see the log"] : ["Render finished", "Render failed: see the log"];
    toast(job.status === "done" ? done[0] : done[1], job.status === "done" ? "ok" : "bad");
    if (job.slug === S.prog.slug) loadRenders();
    onFinished(job);
  }, 1000);
}

export async function resumeJobs() {
  const jobs = await api("GET", "/api/jobs").catch(() => []);
  const running = jobs.find((j) => j.status === "running");
  if (running) follow(running);
}

// ── results ──────────────────────────────────────────────────────────────────
let rendersTimer, rendersSeq = 0;
export function loadRendersSoon() { clearTimeout(rendersTimer); rendersTimer = setTimeout(loadRenders, 400); }
export async function loadRenders() {
  const slug = S.prog.slug, seq = ++rendersSeq;
  if (!SLUG_RE.test(slug)) return;
  const r = await api("GET", `/api/renders/${slug}`).catch(() => null);
  if (seq !== rendersSeq) return;    // a newer request (another slug) answered first
  S.renders = r;
  drawResults();
}

function audioRow(label, f, extra) {
  return h("div", { class: "track" }, h("div", { class: "track-name" }, label, extra || null), h("audio", { controls: true, preload: "none", src: f.url, "aria-label": label }));
}

function drawResults() {
  const r = S.renders, body = $("#resultsBody");
  $("#resultsFor").textContent = S.prog.slug;
  if (!r || (!r.mixes.length && !r.auditions.length)) { body.className = "muted"; body.replaceChildren("Nothing rendered for this slug yet."); return; }
  body.className = "";
  const kids = [h("div", { class: "stale", id: "stale", hidden: true }, "The program has changed since this render.")];
  if (r.mixes.length) {
    const pv = r.preview || {}, qa = r.qa;
    const label = { mix: "Mix (as the app plays it)", mix_open: "Mix, no global low-pass", mix_shipped: "Mix from the encoded OGGs" };
    kids.push(h("div", { class: "meta" },
      qa ? h("span", { class: `qa ${qa.verdict}` }, `QA ${qa.verdict}`) : null,
      pv.globalLowPassHz ? h("span", {}, `global LP ${pv.globalLowPassHz} Hz`) : null,
      pv.minutes ? h("span", {}, `${pv.minutes} min`) : null,
      approvalBadge(r.approval),
      r.program && r.approval?.state !== "approved" && qa?.verdict !== "fail"
        ? h("button", { class: "small", type: "button", "data-needs-valid": true, id: "btnApprove",
            title: "Record that you listened to this build and it can ship: runs the release gates and copies the program into the app repo",
            onclick: approve }, "Approve for release") : null));
    if (qa?.issues?.length) kids.push(h("details", { class: "qa-issues" }, h("summary", {}, `${qa.issues.length} QA note(s)`), h("ul", {}, qa.issues.map((i) => h("li", {}, i)))));
    r.mixes.forEach((m) => kids.push(audioRow(label[m.name] || m.name, m)));
    const lufs = (name) => (pv.stemLufs && name in pv.stemLufs
      ? h("span", { class: "muted" }, pv.stemLufs[name] === null ? " silent in this preview" : ` ${pv.stemLufs[name]} LUFS`) : null);
    if (r.stems.length) kids.push(h("h4", {}, "Stems"), ...r.stems.map((s) => audioRow(s.name, s, lufs(s.name))));
    if (r.layers.length) kids.push(h("details", {}, h("summary", {}, `Loops (${r.layers.length})`), ...r.layers.map((s) => audioRow(s.name, s))));
  }
  if (r.auditions.length) kids.push(h("h4", {}, "Auditions (raw loops)"), ...r.auditions.map((s) => audioRow(s.name, s)));
  body.replaceChildren(...kids);
  validateButtons();
  markStale();
}

export function markStale() {
  const el = $("#stale"); if (!el || !S.renders?.program) return;
  el.hidden = JSON.stringify(S.renders.program) === JSON.stringify(S.prog);
  const btn = $("#btnApprove"); if (btn) btn.hidden = !el.hidden;   // approve only what you heard
}

function approvalBadge(a) {
  if (!a) return null;
  const text = { approved: `approved v${a.version}`, stale: `rebuilt since approval (v${a.version})`, none: `v${a.version} not approved` }[a.state];
  const title = a.approvedAt ? `${a.approvedBy}, ${a.approvedAt}${a.notes ? ` — ${a.notes}` : ""}` : "Not approved for release yet";
  return h("span", { class: `approval ${a.state}`, title }, text, a.published ? ` · live v${a.published}` : "");
}

async function approve() {
  const notes = h("input", { placeholder: "e.g. headphones + phone speaker, 15 min" });
  const msg = h("div", {},
    h("p", {}, `Approve deepwave.${S.prog.slug} for release? This records your listening sign-off for exactly this build, runs the release gates (QA, pack validation, licence) and saves the program into the app repo's compose/programs/.`),
    field("What you checked", notes));
  if ((await dialog("Approve for release", msg, "Approve")) === null) return;
  await submit({ program: S.prog, kind: "approve", notes: notes.value });
}
