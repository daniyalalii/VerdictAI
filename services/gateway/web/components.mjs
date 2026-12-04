export const dimensions = {
  demand_pain: "Demand and pain",
  competition: "Competition",
  differentiation: "Differentiation",
  feasibility: "Feasibility",
  risk: "Risk",
  learning: "Learning and portfolio value",
};

export function requireCompatibleApi(config) {
  if (config?.api_revision !== "verdictai-ui-v1") {
    throw new Error("This page and its backend are running different versions. Open the current VerdictAI instance or restart the backend from the same checkout, then reload.");
  }
  return config;
}

export function dimensionRows(result, comparison) {
  const right = new Map(comparison?.scores.map((item) => [item.dimension, item]));
  return result.scores.map((item) => [
    dimensions[item.dimension],
    item.score ?? "Abstained",
    ...(comparison
      ? [right.get(item.dimension)?.score ?? "Abstained"]
      : [result.weights[item.dimension] + "%", item.reason]),
  ]);
}

export function eventFromFrame(frame) {
  const lines = frame.trim().split("\n");
  const type = lines.find((line) => line.startsWith("event: "))?.slice(7);
  const data = lines.find((line) => line.startsWith("data: "))?.slice(6);
  return type && data ? { type, data: JSON.parse(data) } : null;
}
