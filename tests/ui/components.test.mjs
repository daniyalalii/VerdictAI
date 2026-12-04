import assert from "node:assert/strict";
import test from "node:test";
import { dimensionRows, dimensions, eventFromFrame, requireCompatibleApi } from "../../services/gateway/web/components.mjs";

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
  const config = { api_revision: "verdictai-ui-v1", replay_enabled: true };
  assert.equal(requireCompatibleApi(config), config);
  assert.throws(() => requireCompatibleApi({ replay_enabled: true }), /different versions/);
  assert.throws(() => requireCompatibleApi({ api_revision: "unexpected" }), /different versions/);
});
