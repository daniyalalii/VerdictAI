import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  dimensionRows, dimensions, eventFromFrame, formattedDimensionScore, requireCompatibleApi, statusPresentation,
} from "../../services/gateway/web/components.mjs";

const result = {
  scores: Object.keys(dimensions).map((dimension) => ({ dimension, score: null, reason: "Missing evidence" })),
  weights: Object.fromEntries(Object.keys(dimensions).map((dimension) => [dimension, 15])),
};

test("the verdict card preserves six abstentions and their weights", () => {
  assert.equal(dimensionRows(result).length, 6);
  assert.deepEqual(dimensionRows(result)[0], ["Demand and pain", "Abstained", "15%", "Missing evidence"]);
});

test("comparison aligns by dimension and preserves a scored zero", () => {
  const second = { ...result, scores: [{ dimension: "demand_pain", score: 0 }] };
  assert.deepEqual(dimensionRows(result, second)[0], ["Demand and pain", "Abstained", 0]);
});

test("SSE event frames preserve agent, spend and completion", () => {
  assert.deepEqual(eventFromFrame('id: 1\nevent: trace\ndata: {"agent":"evidence","cost_usd":0.001}'), {
    type: "trace", data: { agent: "evidence", cost_usd: 0.001 },
  });
  assert.equal(eventFromFrame(": heartbeat"), null);
});

test("the UI accepts a matching gateway and reports a stale backend", () => {
  const config = { api_revision: "verdictai-ui-v2", replay_enabled: true };
  assert.equal(requireCompatibleApi(config), config);
  assert.throws(() => requireCompatibleApi({ replay_enabled: true }), /different versions/);
  assert.throws(() => requireCompatibleApi({ api_revision: "unexpected" }), /different versions/);
});

test("verdict and gate states have readable labels independently of colour", () => {
  assert.deepEqual(statusPresentation("INSUFFICIENT_EVIDENCE"), { label: "Insufficient evidence", tone: "neutral" });
  assert.deepEqual(statusPresentation("NO-GO"), { label: "NO-GO", tone: "negative" });
  assert.deepEqual(statusPresentation("not_checked"), { label: "Unchecked", tone: "neutral" });
  assert.equal(formattedDimensionScore(0), "0.0 / 5");
  assert.equal(formattedDimensionScore(null), "Abstained");
});

test("workspace navigation targets a unique view and keeps both run modes", () => {
  const html = readFileSync(new URL("../../services/gateway/web/index.html", import.meta.url), "utf8");
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]);
  assert.equal(new Set(ids).size, ids.length);
  const views = [...html.matchAll(/\bdata-view="([^"]+)"/g)].map((match) => match[1]);
  assert.deepEqual(views, ["evaluate", "profile", "history", "metrics"]);
  for (const view of views) {
    assert.ok(ids.includes("view-" + view));
    assert.ok(ids.includes(view + "-heading"));
  }
  for (const id of ["mode-validate", "mode-discover", "idea-form", "discover-form", "run-interaction", "result"]) {
    assert.ok(ids.includes(id));
  }
});
