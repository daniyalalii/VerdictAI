import { dimensionRows, dimensions, eventFromFrame, requireCompatibleApi } from "./components.mjs";

const byId = (id) => document.getElementById(id);
const session = window.sessionStorage;
const selected = new Set();
let watchController;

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
  const { detail } = await response.json();
  throw new Error(Array.isArray(detail) ? detail.map((row) => row.field + " — " + row.message).join(". ") : detail);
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
  }
}

async function loadProfile() {
  const profile = await api("/profile");
  if (!profile) return;
  const fields = byId("profile-form").elements;
  for (const [name, value] of Object.entries(profile)) {
    if (fields.namedItem(name)) fields.namedItem(name).value = Array.isArray(value) ? value.join(", ") : value;
  }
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
  message("Profile saved at version " + profile.version + ".");
});

function makeTable(headers, matrix) {
  const table = node("table", "");
  const head = table.createTHead().insertRow();
  for (const title of headers) head.append(node("th", title));
  const tbody = table.createTBody();
  for (const row of matrix) {
    const tr = tbody.insertRow();
    for (const value of row) tr.insertCell().textContent = value;
  }
  return table;
}

async function withButton(button, action) {
  button.disabled = true;
  try {
    await action();
  } catch (error) {
    if (error.name !== "AbortError") message(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function showResult(result, second) {
  const region = byId("result");
  region.replaceChildren(node("h2", second ? "Compare verdicts" : "Verdict card"));
  region.hidden = false;
  if (second) {
    region.append(makeTable(["Dimension", "First run", "Second run"], dimensionRows(result, second)));
    return;
  }
  const fixture = result.scores.some((item) => item.model === "fixture@v1");
  if (fixture) region.append(node("p", "Synthetic worked example using recorded scores and mock evidence."));
  region.append(node("h3", result.verdict.replaceAll("_", " ")), node("p", result.reason));
  if (result.score !== null) {
    region.append(node("p", "Score " + result.score.toFixed(1) + " · Confidence " +
      Math.round(result.confidence * 100) + "% · " + (result.stability ?? "Unclassified")));
  }
  region.append(
    makeTable(["Gate", "Status"], Object.entries(result.gates).map(([gate, status]) => [gate, status.replaceAll("_", " ")])),
    makeTable(["Dimension", "Score", "Weight", "Reason"], dimensionRows(result)),
  );
  const revision = node("p", "Idea version " + result.version);
  region.append(revision);
  if (result.scores.some((entry) => entry.score !== null)) {
    const actions = node("div", "");
    actions.className = "verdict-actions";
    for (const entry of result.scores.filter((score) => score.score !== null)) {
      const button = node("button", "Challenge " + dimensions[entry.dimension]);
      button.addEventListener("click", () => withButton(button, async () => {
        const review = await api("/ideas/" + result.idea_id + "/challenge", {
          method: "POST", body: { version: result.version, dimension: entry.dimension },
        });
        message(review.reason);
        if (review.revision) await trackRun(review.revision);
      }));
      actions.append(button);
    }
    region.append(actions);
  }
  if (result.evidence?.length) {
    const list = node("ul", "");
    for (const evidence of result.evidence) {
      const item = node("li", evidence.evidence_id + " · " + evidence.quote);
      if (!fixture) {
        const link = node("a", evidence.source);
        link.href = evidence.url;
        item.append(" ", link);
      }
      list.append(item);
    }
    region.append(node("h3", "Evidence"), list);
  }
  if (result.what_would_make_go?.length || result.what_if_reason) {
    region.append(node("h3", "What would make this GO?"));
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
        byId("trace").append(node("li", [entry.agent, entry.tool ?? entry.kind, entry.error].filter(Boolean).join(" · ")));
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
  byId("run-interaction").hidden = true;
  byId("result").hidden = true;
  byId("trace").replaceChildren();
  byId("spend").textContent = "Spend $0.0000";
  byId("progress").hidden = false;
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
  for (const idea of discovery.recommendations) {
    const entry = node("li", "");
    entry.append(node("h3", idea.title), node("p", idea.verdict.replaceAll("_", " ") + " · " + idea.reason),
      node("p", idea.gap.claim));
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
    }));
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
  const ideas = await api("/ideas");
  selected.clear();
  byId("compare-button").disabled = true;
  list.replaceChildren();
  if (!ideas.length) list.append(node("p", "Saved runs appear here."));
  byId("compare-hint").hidden = ideas.length < 2;
  for (const idea of ideas) {
    const versions = await api("/ideas/" + idea.idea_id + "/versions");
    for (const version of versions) {
      if (!version.result) continue;
      const row = node("div", "");
      row.className = "history-row";
      const checkbox = node("input", "");
      checkbox.type = "checkbox";
      checkbox.setAttribute("aria-label", "Select " + idea.title + " version " + version.version);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) selected.add(version.run_id);
        else selected.delete(version.run_id);
        byId("compare-button").disabled = selected.size !== 2;
      });
      const button = node("button", idea.title + " · v" + version.version);
      button.addEventListener("click", () => showResult(version.result));
      row.append(checkbox, button);
      list.append(row);
    }
  }
}

byId("compare-button").addEventListener("click", async () => {
  try {
    const [left, right] = selected;
    const comparison = await api("/compare?" + new URLSearchParams({ left, right }));
    showResult(comparison.left, comparison.right);
  } catch (error) {
    message(error.message, true);
  }
});

byId("metrics-button").addEventListener("click", (event) => withButton(event.currentTarget, async () => {
  const metrics = await api("/metrics");
  byId("run-metrics").replaceChildren(makeTable(["Metric", "Value"], [
    ["Cost per verdict", "$" + metrics.cost_per_verdict_usd.toFixed(4)],
    ["Cache hits", Math.round(metrics.cache_hit_rate * 100) + "%"],
    ["Hosted fallbacks", metrics.fallbacks],
    ["Approved / declined", (metrics.approvals.approve || 0) + " / " + (metrics.approvals.decline || 0)],
    ["Blocked injections", metrics.blocked_injections],
    ...Object.entries(metrics.average_latency_ms).map(([agent, time]) => [agent, Math.round(time) + " ms"]),
  ]));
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
