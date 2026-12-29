import test from "node:test";
import assert from "node:assert/strict";
import {
  formatCurrency,
  formatPercent,
  formatShortDate,
  formatUnitCost,
} from "../src/utils/formatters.js";

test("formatters render INR currency, unit costs, percents, and daily/monthly labels", () => {
  assert.equal(formatCurrency(476250.39, "INR"), "₹4,76,250.39");
  assert.equal(formatCurrency(null, "INR"), "Unavailable");
  assert.equal(formatUnitCost(0.008766, "INR", 6), "₹0.008766");
  assert.equal(formatUnitCost(undefined, "INR"), "Unavailable");
  assert.equal(formatPercent(69.9, 1), "69.9%");
  assert.equal(formatShortDate("2026-12-10"), "Dec 10");
  assert.equal(formatShortDate("2026-12"), "Dec 2026");
});

test("finopsApi builds query strings and surfaces HTTP 400 validation errors cleanly", async () => {
  // Stub import.meta.env for Node ESM execution
  const originalFetch = globalThis.fetch;
  const calledUrls = [];

  globalThis.fetch = async (url) => {
    calledUrls.push(url);
    return {
      ok: true,
      json: async () => ({ ok: true }),
    };
  };

  try {
    // Dynamically read finopsApi source without Vite transform by replacing import.meta.env
    const fs = await import("node:fs");
    const path = await import("node:path");
    const src = fs
      .readFileSync(path.resolve("src/services/finopsApi.js"), "utf8")
      .replace("import.meta.env.VITE_API_BASE_URL", '""');
    const modUrl = `data:text/javascript;base64,${Buffer.from(src).toString("base64")}`;
    const { fetchFinOpsAnalytics } = await import(modUrl);

    await fetchFinOpsAnalytics({
      provider: "AWS",
      startDate: "2026-12-01",
      endDate: "2026-12-14",
      granularity: "monthly",
    });

    assert.equal(calledUrls.length, 5);
    assert.ok(calledUrls.some((u) => u === "/api/cost/trends?start_date=2026-12-01&end_date=2026-12-14&provider=AWS&granularity=monthly"));
    assert.ok(calledUrls.some((u) => u === "/api/unit-economics?start_date=2026-12-01&end_date=2026-12-14&granularity=monthly"));

    // Verify 400 error preserves status and detail message
    globalThis.fetch = async () => ({
      ok: false,
      status: 400,
      json: async () => ({ detail: { message: "start_date cannot be after end_date." } }),
    });
    await assert.rejects(
      () => fetchFinOpsAnalytics({ provider: "ALL", startDate: "2026-12-14", endDate: "2026-12-01", granularity: "daily" }),
      (err) => err.status === 400 && err.message.includes("start_date cannot be after end_date.")
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});
