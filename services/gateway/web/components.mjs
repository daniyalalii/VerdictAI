export const dimensions = {
  demand_pain: "Demand and pain",
  competition: "Competition",
  differentiation: "Differentiation",
  feasibility: "Feasibility",
  risk: "Risk",
  learning: "Learning and portfolio value",
};

export function statusPresentation(status) {
  const known = {
    GO: ["GO", "positive"],
    PIVOT: ["PIVOT", "warning"],
    "NO-GO": ["NO-GO", "negative"],
    INSUFFICIENT_EVIDENCE: ["Insufficient evidence", "neutral"],
    BORDERLINE: ["Borderline", "warning"],
    STABLE: ["Stable", "positive"],
    pass: ["Pass", "positive"],
    fail: ["Fail", "negative"],
    not_checked: ["Unchecked", "neutral"],
    unknown: ["Unknown", "neutral"],
  };
  const [label, tone] = known[status] ?? [String(status ?? "").replaceAll("_", " "), "neutral"];
  return { label, tone };
}

export function formattedDimensionScore(value) {
  return value == null ? "Abstained" : value.toFixed(1) + " / 5";
}

export function requireCompatibleApi(config) {
  if (config?.api_revision !== "verdictai-ui-v2") {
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
