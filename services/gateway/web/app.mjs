import {
  dimensionRows, dimensions, eventFromFrame, formattedDimensionScore, requireCompatibleApi, statusPresentation,
} from "./components.mjs";

const byId = (id) => document.getElementById(id);
const session = window.sessionStorage;
const selected = new Set();
let watchController;
const goalLabels = { course_project: "Course project", portfolio: "Portfolio", startup: "Startup" };

function node(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function message(text, error = false) {
  const status = byId("status");
  status.textContent = text;
  status.dataset.error = error;
}

async function api(path, { method = "GET", body, signal, stream = false, cursor } = {}) {
  const headers = new Headers();
  const token = session.getItem("verdict-token");
  if (token) headers.set("Authorization", "Bearer " + token);
  if (body) headers.set("Content-Type", "application/json");
  if (cursor) headers.set("Last-Event-ID", String(cursor));
  const response = await fetch(path, { method, headers, body: JSON.stringify(body), signal });
  if (response.ok) return stream ? response : response.json();
  if (response.status === 401 && token) switchAccount(false);
  const { detail } = await response.json().catch(() => ({}));
  throw new Error(Array.isArray(detail)
    ? detail.map((row) => row.field + " — " + row.message).join(". ")
    : detail || "VerdictAI returned HTTP " + response.status + ".");
}

function formAction(id, callback) {
  byId(id).addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    const buttons = [...form.querySelectorAll("button")];
    buttons.forEach((button) => { button.disabled = true; });
    try {
      message("");
      await callback(fields, event.submitter);
    } catch (error) {
      if (error.name !== "AbortError") message(error.message, true);
    } finally {
      buttons.forEach((button) => { button.disabled = false; });
    }
  });
}

function switchAccount(signedIn) {
  byId("account").hidden = signedIn;
  byId("workspace").hidden = !signedIn;
  byId("sign-out").hidden = !signedIn;
  if (!signedIn) {
    session.removeItem("verdict-token");
    watchController?.abort();
    selected.clear();
    byId("profile-form").reset();
    byId("idea-form").reset();
    byId("discover-form").reset();
    byId("history").replaceChildren();
    byId("run-metrics").replaceChildren();
    byId("result").hidden = true;
    byId("progress").hidden = true;
    byId("run-interaction").hidden = true;
    byId("run-empty").hidden = false;
    byId("profile-summary").hidden = true;
    setView("evaluate");
    setMode("validate");
  }
}

function setView(view, focus = false) {
  for (const button of document.querySelectorAll("[data-view]")) {
    const active = button.dataset.view === view;
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
    byId("view-" + button.dataset.view).hidden = !active;
  }
  if (focus) byId(view + "-heading").focus();
}

function setMode(mode) {
  for (const button of document.querySelectorAll("[data-mode]")) {
    const active = button.dataset.mode === mode;
    button.setAttribute("aria-pressed", String(active));
    byId("mode-" + button.dataset.mode).hidden = !active;
  }
}

for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => setView(button.dataset.view, true));
}
for (const button of document.querySelectorAll("[data-mode]")) {
  button.addEventListener("click", () => setMode(button.dataset.mode));
}
byId("edit-profile").addEventListener("click", () => setView("profile", true));

function showProfileSummary(profile) {
  byId("profile-goal").textContent = goalLabels[profile.goal] || profile.goal;
  const hours = profile.hours_per_week * profile.weeks_available * profile.team_size;
  byId("profile-capacity").textContent = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(hours) + " team hours";
  byId("profile-summary").hidden = false;
}

async function loadProfile() {
  const profile = await api("/profile");
  if (!profile) {
    setView("profile");
    return;
  }
  const fields = byId("profile-form").elements;
  for (const [name, value] of Object.entries(profile)) {
    if (fields.namedItem(name)) fields.namedItem(name).value = Array.isArray(value) ? value.join(", ") : value;
  }
  showProfileSummary(profile);
}

formAction("auth-form", async (fields, submitter) => {
  if (submitter?.value === "register") await api("/auth/register", { method: "POST", body: fields });
  const credentials = await api("/auth/login", { method: "POST", body: fields });
  session.setItem("verdict-token", credentials.access_token);
  byId("auth-form").reset();
  switchAccount(true);
  await Promise.all([loadProfile(), loadHistory()]);
});

byId("sign-out").addEventListener("click", () => { switchAccount(false); message("Signed out."); });

formAction("profile-form", async (fields) => {
  for (const key of ["hours_per_week", "weeks_available", "team_size"]) fields[key] = Number(fields[key]);
  for (const key of ["skills", "interests"]) fields[key] = fields[key].split(",").map((text) => text.trim()).filter(Boolean);
  const profile = await api("/profile", { method: "PUT", body: fields });
  showProfileSummary(profile);
  message("Profile saved at version " + profile.version + ".");
});

function makeTable(headers, matrix) {
  const table = node("table", "");
  const head = table.createTHead().insertRow();
  for (const title of headers) {
    const cell = node("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  const tbody = table.createTBody();
  for (const row of matrix) {
    const tr = tbody.insertRow();
    for (const value of row) tr.insertCell().textContent = value;
  }
  const scroll = node("div", "");
  scroll.className = "table-scroll";
  scroll.append(table);
  return scroll;
}

function badge(value) {
  const { label, tone } = statusPresentation(value);
  const element = node("span", label);
  element.className = "badge";
  element.dataset.tone = tone;
  return element;
}

function stat(label, value) {
  const element = node("div", "");
  element.className = "stat-card";
  element.append(node("span", label), node("strong", value));
  return element;
}

function meter(label, value, max) {
  const element = node("meter", value + " out of " + max);
  element.value = value;
  element.max = max;
  element.setAttribute("aria-label", label);
  return element;
}

function sectionTitle(text) {
  const heading = node("h3", text);
  heading.className = "section-title";
  return heading;
}

async function withButton(button, action, group = [button]) {
  group.forEach((item) => { item.disabled = true; });
  try {
    await action();
  } catch (error) {
    if (error.name !== "AbortError") message(error.message, true);
  } finally {
    group.forEach((item) => { item.disabled = false; });
  }
}

function showResult(result, second) {
  const region = byId("result");
  region.replaceChildren(node("h2", second ? "Compare verdicts" : "Verdict card"));
  byId("run-empty").hidden = true;
  region.hidden = false;
  if (second) {
    const statuses = node("div", "");
    statuses.className = "verdict-meta";
    statuses.append(node("span", "First run"), badge(result.verdict), node("span", "Second run"), badge(second.verdict));
    region.append(statuses, makeTable(["Dimension", "First run", "Second run"], dimensionRows(result, second)));
    return;
  }
  const fixture = result.scores.some((item) => item.model === "fixture@v1");
  const header = node("div", "");
  header.className = "verdict-top";
  const meta = node("div", "");
  meta.className = "verdict-meta";
  meta.append(badge(result.verdict));
  if (result.stability) meta.append(badge(result.stability));
  meta.append(node("span", "Version " + result.version));
  header.append(meta, node("p", result.reason));
  if (fixture) header.append(node("p", "Synthetic worked example using recorded scores and mock evidence."));
  if (result.score !== null) {
    const overview = node("div", "");
    overview.className = "verdict-summary";
    const weighted = stat("Weighted score", result.score.toFixed(1) + " / 100");
    weighted.append(meter("Weighted score", result.score, 100));
    overview.append(weighted, stat("Confidence", result.confidence == null
      ? "Unavailable" : Math.round(result.confidence * 100) + "%"));
    header.append(overview);
  }
  region.append(header);
  const gates = node("ul", "");
  gates.className = "gate-list";
  for (const [gate, state] of Object.entries(result.gates)) {
    const item = node("li", "");
    item.append(node("span", readableWord(gate)), badge(state));
    gates.append(item);
  }
  region.append(sectionTitle("Decision gates"), gates);

  const evidence = result.evidence ?? [];
  const citations = new Map(evidence.map((item, index) => [item.evidence_id, index + 1]));
  const scores = node("ul", "");
  scores.className = "dimension-list";
  for (const entry of result.scores) {
    const label = dimensions[entry.dimension];
    const item = node("li", "");
    const heading = node("div", "");
    heading.className = "dimension-line";
    heading.append(node("strong", label), node("span",
      formattedDimensionScore(entry.score) + " · " + result.weights[entry.dimension] + "% weight"));
    item.append(heading);
    if (entry.score !== null) item.append(meter(label, entry.score, 5));
    const details = node("details", "");
    details.open = entry.score === null;
    details.append(node("summary", "Evidence and reasoning"), node("p", entry.reason));
    const actions = node("div", "");
    actions.className = "dimension-actions";
    const references = node("span", "");
    references.className = "citation-links";
    for (const id of new Set(entry.evidence_ids)) {
      const index = citations.get(id);
      if (index == null) continue;
      const link = node("a", "Source " + index);
      link.href = "#verdict-source-" + index;
      references.append(link);
    }
    if (references.childElementCount) actions.append(references);
    if (entry.score !== null) {
      const challenge = node("button", "Challenge");
      challenge.setAttribute("aria-label", "Challenge " + label);
      challenge.addEventListener("click", () => withButton(challenge, async () => {
        const review = await api("/ideas/" + result.idea_id + "/challenge", {
          method: "POST", body: { version: result.version, dimension: entry.dimension },
        });
        message(review.reason);
        if (review.revision) await trackRun(review.revision);
      }));
      actions.append(challenge);
    }
    details.append(actions);
    item.append(details);
    scores.append(item);
  }
  region.append(sectionTitle("Dimension scores"), scores);

  if (result.sensitivity?.scenarios?.length) {
    const details = node("details", "");
    details.className = "sensitivity";
    const list = node("ul", "");
    for (const flip of result.sensitivity.scenarios) {
      list.append(node("li", dimensions[flip.dimension] + " " + flip.adjustment + " " + flip.direction +
        " → " + statusPresentation(flip.verdict).label));
    }
    details.append(node("summary", result.sensitivity.flipped + " of " + result.sensitivity.runs +
      " sensitivity scenarios change the verdict"), list);
    region.append(details);
  }
  if (evidence.length) {
    const list = node("ol", "");
    list.className = "evidence-list";
    for (const [index, source] of evidence.entries()) {
      const item = node("li", "");
      item.id = "verdict-source-" + (index + 1);
      const heading = node("div", "");
      heading.className = "evidence-meta";
      heading.append(node("strong", "Source " + (index + 1)), node("span", readableWord(source.source)));
      if (!fixture) {
        const link = node("a", "Open source");
        link.href = source.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        heading.append(link);
      }
      item.append(heading, node("blockquote", source.quote));
      list.append(item);
    }
    region.append(sectionTitle("Evidence"), list);
  }
  if (result.what_would_make_go?.length || result.what_if_reason) {
    region.append(sectionTitle("What would make this GO?"));
    if (result.what_if_reason) region.append(node("p", result.what_if_reason));
    for (const [index, proposal] of result.what_would_make_go.entries()) {
      region.append(node("p", proposal.change + " Hypothetical score: " + proposal.new_score.toFixed(1) + "."));
      const button = node("button", "Apply change and validate");
      button.addEventListener("click", () => withButton(button, async () => {
        const revised = await api("/ideas/" + result.idea_id + "/whatif", {
          method: "POST", body: { version: result.version, proposal: index },
        });
        await trackRun(revised);
      }));
      region.append(button);
    }
  }
}

function readableWord(word) {
  return String(word).replaceAll("_", " ").replace(/^./, (char) => char.toUpperCase());
}

async function watchRun(id, signal, progress) {
  const response = await api("/runs/" + id + "/events", { signal, stream: true, cursor: progress.cursor });
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  let finished = false;
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      pending += value;
      const frames = pending.split("\n\n");
      pending = frames.pop();
      for (const frame of frames) {
        const event = eventFromFrame(frame);
        if (event?.type === "done") finished = true;
        if (event?.type !== "trace") continue;
        const entry = event.data;
        progress.cursor = entry.step_id;
        progress.spend += entry.cost_usd;
        byId("spend").textContent = "Spend $" + progress.spend.toFixed(4);
        const line = node("li", "");
        line.append(node("strong", readableWord(entry.agent)));
        const detail = [entry.tool ?? entry.kind, entry.output?.disposition, entry.error]
          .filter(Boolean).map(readableWord).join(" · ");
        if (detail) line.append(" · " + detail);
        byId("trace").append(line);
      }
    }
  } finally {
    reader.releaseLock();
  }
  return finished;
}

async function trackRun(run) {
  watchController?.abort();
  watchController = new AbortController();
  const { signal } = watchController;
  setView("evaluate");
  byId("run-empty").hidden = true;
  byId("run-interaction").hidden = true;
  byId("result").hidden = true;
  byId("trace").replaceChildren();
  byId("spend").textContent = "Spend $0.0000";
  byId("progress").hidden = false;
  if (window.matchMedia("(max-width: 660px)").matches) {
    byId("progress").scrollIntoView({ block: "nearest" });
  }
  const progress = { cursor: 0, spend: 0 };
  while (!await watchRun(run.run_id, signal, progress)) {
    if (signal.aborted) return;
  }
  const status = await api("/runs/" + run.run_id, { signal });
  if (status.result) showResult(status.result);
  else if (status.recommendations && status.status === "completed") showRecommendations(status);
  else if (status.question || status.estimate_usd !== null) showInterruption(status);
  else message("Run " + status.status + ".", status.status === "failed");
  await loadHistory();
}

function showRecommendations(discovery) {
  const region = byId("result");
  region.replaceChildren(node("h2", "Discover results"), node("p", discovery.note));
  region.hidden = false;
  const list = node("ol", "");
  list.className = "suggestions";
  for (const idea of discovery.recommendations) {
    const entry = node("li", "");
    const heading = node("div", "");
    heading.className = "dimension-line";
    heading.append(node("h3", idea.title), badge(idea.verdict));
    entry.append(heading, node("p", idea.reason), node("p", idea.gap.claim));
    const open = node("button", "View verdict");
    open.addEventListener("click", () => withButton(open, async () => {
      const status = await api("/runs/" + idea.run_id);
      if (status.result) showResult(status.result);
    }));
    entry.append(open);
    list.append(entry);
  }
  region.append(list);
}

function showInterruption(run) {
  const region = byId("run-interaction");
  region.hidden = false;
  region.replaceChildren();
  if (!byId("view-evaluate").hidden) region.scrollIntoView({ block: "nearest" });
  if (run.question) {
    region.append(node("h2", "Build estimate"));
    const form = node("form", "");
    const label = node("label", run.question);
    const estimate = node("input", "");
    estimate.type = "number";
    estimate.min = "0";
    estimate.max = "100000";
    estimate.step = "0.5";
    estimate.required = true;
    label.append(estimate);
    const submit = node("button", "Continue validation");
    form.append(label, submit);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      withButton(submit, async () => {
        await trackRun(await api("/runs/" + run.run_id + "/answer", {
          method: "POST", body: { estimated_hours: Number(estimate.value) },
        }));
      });
    });
    region.append(form);
    return;
  }
  const deep = run.approval_action === "deep_search";
  region.append(
    node("h2", deep ? "Approve public deep search" : "Approve hosted fallback"),
    node("p", deep
      ? "Search approved public sources using up to " + run.estimate_requests + " requests. Estimated provider cost: $" + run.estimate_usd.toFixed(2) + "."
      : "If local scoring fails, hosted scoring may cost up to $" + run.estimate_usd.toFixed(2) + "."),
  );
  const actions = node("div", "");
  actions.className = "actions";
  for (const decision of ["approve", "decline"]) {
    const button = node("button", decision === "approve" ? "Approve" : "Decline");
    button.addEventListener("click", () => withButton(button, async () => {
      const action = run.approval_action;
      await trackRun(await api("/runs/" + run.run_id + "/approve", { method: "POST", body: { action, decision } }));
    }, Array.from(actions.querySelectorAll("button"))));
    actions.append(button);
  }
  region.append(actions);
}

formAction("idea-form", async (fields) => {
  fields.estimated_hours = fields.estimated_hours === "" ? null : Number(fields.estimated_hours);
  fields.request_hosted = fields.request_hosted === "on";
  fields.request_deep_search = fields.request_deep_search === "on";
  await trackRun(await api("/validate", { method: "POST", body: fields }));
});

formAction("discover-form", async (fields) => {
  const niche = fields.niche.trim();
  await trackRun(await api("/discover", { method: "POST", body: { niche: niche || null } }));
});

byId("replay-button").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    message("");
    await trackRun(await api("/demo/replay", { method: "POST" }));
  } catch (error) {
    if (error.name !== "AbortError") message(error.message, true);
  } finally {
    button.disabled = false;
  }
});

async function loadHistory() {
  const list = byId("history");
  const token = session.getItem("verdict-token");
  const ideas = await api("/ideas");
  const runs = [];
  for (const idea of ideas) {
    const versions = await api("/ideas/" + idea.idea_id + "/versions");
    for (const version of versions) {
      if (version.result) runs.push({ title: idea.title, version });
    }
  }
  if (token !== session.getItem("verdict-token")) return;
  selected.clear();
  byId("compare-button").disabled = true;
  list.replaceChildren();
  if (!runs.length) list.append(node("p", "No saved verdicts yet."));
  byId("compare-hint").hidden = runs.length < 2;
  for (const { title, version } of runs) {
    const row = node("div", "");
    row.className = "history-row";
    const checkbox = node("input", "");
    checkbox.type = "checkbox";
    checkbox.setAttribute("aria-label", "Select " + title + " version " + version.version);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked && selected.size === 2) {
        checkbox.checked = false;
        message("Deselect a verdict before choosing a different comparison.");
        return;
      }
      if (checkbox.checked) selected.add(version.run_id);
      else selected.delete(version.run_id);
      byId("compare-button").disabled = selected.size !== 2;
    });
    const button = node("button", title + " · v" + version.version);
    button.addEventListener("click", () => {
      setView("evaluate", true);
      showResult(version.result);
    });
    row.append(checkbox, button, badge(version.result.verdict));
    list.append(row);
  }
}

byId("compare-button").addEventListener("click", async () => {
  try {
    const [left, right] = selected;
    const comparison = await api("/compare?" + new URLSearchParams({ left, right }));
    setView("evaluate", true);
    showResult(comparison.left, comparison.right);
  } catch (error) {
    message(error.message, true);
  }
});

byId("metrics-button").addEventListener("click", (event) => withButton(event.currentTarget, async () => {
  const metrics = await api("/metrics");
  const region = byId("run-metrics");
  if (!metrics.sample_size) {
    region.replaceChildren(node("p", "Run an evaluation to collect metrics."));
    return;
  }
  const cards = node("div", "");
  cards.className = "metric-grid";
  cards.append(
    stat("Cost per verdict", "$" + metrics.cost_per_verdict_usd.toFixed(4)),
    stat("Cache hits", Math.round(metrics.cache_hit_rate * 100) + "%"),
    stat("Hosted fallbacks", metrics.fallbacks),
    stat("Approved / declined", (metrics.approvals.approve || 0) + " / " + (metrics.approvals.decline || 0)),
    stat("Blocked injections", metrics.blocked_injections),
    stat("Recorded steps", metrics.sample_size),
  );
  const latency = node("section", "");
  latency.className = "panel";
  latency.append(node("h2", "Agent latency"), makeTable(["Agent", "Average latency"],
    Object.entries(metrics.average_latency_ms).map(([agent, time]) => [readableWord(agent), Math.round(time) + " ms"])));
  region.replaceChildren(cards, latency);
}));

async function initialize() {
  const config = requireCompatibleApi(await api("/app-config"));
  const { replay_enabled, hosted_enabled, deep_search_enabled } = config;
  byId("replay-button").hidden = !replay_enabled;
  byId("hosted-choice").hidden = !hosted_enabled;
  byId("deep-search-choice").hidden = !deep_search_enabled;
  const signedIn = Boolean(session.getItem("verdict-token"));
  switchAccount(signedIn);
  message("");
  if (signedIn) await Promise.all([loadProfile(), loadHistory()]);
}

initialize().catch((error) => message(error.message, true));
